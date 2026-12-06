"""Mapa animado de la simulación: fuego, calles cerradas, gente en las calles y rutas asignadas.

Genera una página HTML autónoma (Leaflet) con un slider de tiempo. Se abre sola en el
navegador o se embebe en Streamlit con `st.components.v1.html(html, height=...)`.

    python -m src.visor.mapa --alerta 18:00 --salida data/visor_vina_2024.html
"""
import argparse
import base64
import json
import math
import random
from pathlib import Path

import numpy as np
import pyproj
from shapely import wkt
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import unary_union
from shapely.prepared import prep

from src.simulacion.tramos import parse_edge_id, par

PLANTILLA = Path(__file__).with_name('plantilla.html')
COLORES_SECTOR = ['#2563eb', '#7c3aed', '#0d9488', '#db2777', '#475569', '#0891b2']
PERSONAS_POR_PUNTO = 10
SUFIJO_CAMPAMENTO = '-campamento'
MARGEN_ANTES_ALERTA_MIN = 20

_TRANSFORM_IN = pyproj.Transformer.from_crs('EPSG:4326', 'EPSG:32719', always_xy=True)


def fuego_para_visor(llegada, bbox, hora_alerta, paso_grados=0.0002, margen_grados=0.003):
    """Raster de llegada del fuego como grilla regular lat/lon para el visor.

    Devuelve {'bounds': [[lat_sur, lon_oeste], [lat_norte, lon_este]], 'w': columnas,
    'h': filas, 'datos': base64 de int16 little-endian en décimas de minuto}, o None si
    llegada es None o ninguna celda tiene fuego. Fila 0 = latitud máxima (norte).
    """
    if llegada is None:
        return None
    lat_min = bbox['lat_min'] - margen_grados
    lat_max = bbox['lat_max'] + margen_grados
    lon_min = bbox['lon_min'] - margen_grados
    lon_max = bbox['lon_max'] + margen_grados
    paso_lat = paso_grados
    paso_lon = paso_grados * 1.2   # ~22 m en ambos ejes a esta latitud
    h = int(math.ceil((lat_max - lat_min) / paso_lat))
    w = int(math.ceil((lon_max - lon_min) / paso_lon))
    lat_centers = lat_max - (np.arange(h) + 0.5) * paso_lat
    lon_centers = lon_min + (np.arange(w) + 0.5) * paso_lon
    lons, lats = np.meshgrid(lon_centers, lat_centers)
    x, y = _TRANSFORM_IN.transform(lons.ravel(), lats.ravel())
    col = np.floor((x - llegada.x0) / llegada.celda).astype(int).reshape(h, w)
    fila = np.floor((y - llegada.y0) / llegada.celda).astype(int).reshape(h, w)
    nx, ny = llegada.nx, llegada.ny
    valido = (col >= 0) & (col < nx) & (fila >= 0) & (fila < ny)
    minutos = np.full((h, w), np.nan, dtype=np.float32)
    minutos[valido] = llegada.minutos[fila[valido], col[valido]]
    hh, mm = map(int, hora_alerta.split(':'))
    alerta = llegada.t_ref.replace(hour=hh, minute=mm, second=0, microsecond=0)
    delta = (llegada.t_ref - alerta).total_seconds() / 60.0
    minutos = minutos + delta
    valido = np.isfinite(minutos)
    if not valido.any():
        return None
    codificados = np.full((h, w), 32767, dtype=np.int32)
    codificados[valido] = np.clip(np.round(minutos[valido] * 10), -32000, 32000)
    codificados = codificados.astype('<i2')
    b64 = base64.b64encode(codificados.tobytes(order='C')).decode('ascii')
    return {'bounds': [[lat_min, lon_min], [lat_max, lon_max]], 'w': w, 'h': h, 'datos': b64}


def aluvion_para_visor(trayectoria_path, velocidad_ms, adelantar_min=0, ancho_m=50):
    """Trayectoria del aluvión para el visor, desde el mismo insumo que usan sus cierres
    (scripts/cierres_aluvion.py): {'linea': [[lat, lon], ...] desde la boca, 'hora': ISO de
    llegada a la boca (adelantada como los cierres), 'vel_ms', 'ancho_m'}. None si falta el archivo."""
    from datetime import datetime, timedelta
    path = Path(trayectoria_path)
    if not path.is_file():
        return None
    fc = json.loads(path.read_text(encoding='utf-8'))
    feats = fc['features'] if fc.get('type') == 'FeatureCollection' else [fc]
    linea = next((f for f in feats if f['geometry']['type'] == 'LineString'), None)
    hora = linea and (linea.get('properties') or {}).get('hora')
    if not hora:
        return None
    hora = (datetime.fromisoformat(hora) - timedelta(minutes=adelantar_min)).isoformat()
    return {'linea': [[round(lat, 6), round(lon, 6)] for lon, lat in linea['geometry']['coordinates']],
            'hora': hora, 'vel_ms': float(velocidad_ms), 'ancho_m': float(ancho_m)}


def _minutos_desde(iso, hora_alerta):
    if isinstance(iso, (int, float)):
        return float(iso)
    h, m = map(int, hora_alerta.split(':'))
    hh, mm = int(iso[11:13]), int(iso[14:16])
    ss = int(iso[17:19]) if len(iso) >= 19 and iso[16] == ':' else 0
    return (hh * 60 + mm + ss / 60) - (h * 60 + m)


def _geometria_tramo(grafos, edge_id):
    u, v, k = str(edge_id).split('-')
    if u.isdigit() and v.isdigit():
        u, v = int(u), int(v)
    for G in grafos.values():
        claves = [(u, v, kk) for kk in ((k, int(k)) if k.isdigit() else (k,))] if G.is_multigraph() else [(u, v)]
        for clave in claves:
            if G.has_edge(*clave):
                d = G.edges[clave]
                if d.get('geometry'):
                    geom = d['geometry'] if isinstance(d['geometry'], LineString) else wkt.loads(d['geometry'])
                    return [[round(y, 5), round(x, 5)] for x, y in geom.coords]
                return [[round(float(G.nodes[n]['y']), 5), round(float(G.nodes[n]['x']), 5)] for n in (u, v)]
    return None


class _Tramos:
    """Índice de tramos sin sentido: ambos sentidos comparten id y geometría."""

    def __init__(self, grafos):
        self.grafos = grafos
        self.idx = {}
        self.geoms = []
        self.origen = {}

    def id(self, edge_id):
        p = par(edge_id)
        if p not in self.idx:
            geom = _geometria_tramo(self.grafos, edge_id)
            if geom is None:
                return None
            self.idx[p] = len(self.geoms)
            self.geoms.append(geom)
            self.origen[self.idx[p]] = edge_id
        return self.idx[p]

    def sentido(self, edge_id):
        """1 si edge_id va u→v igual que el origen del índice; -1 si va al revés."""
        i = self.idx.get(par(edge_id))
        if i is None:
            return None
        u, v, _ = parse_edge_id(edge_id)
        ou, ov, _ = parse_edge_id(self.origen[i])
        if u == ou and v == ov:
            return 1
        if u == ov and v == ou:
            return -1
        return None


def _punto_en(poligono, rng):
    minx, miny, maxx, maxy = poligono.bounds
    pp = prep(poligono)
    for _ in range(200):
        x, y = rng.uniform(minx, maxx), rng.uniform(miny, maxy)
        if pp.contains(Point(x, y)):
            return y, x
    c = poligono.representative_point()
    return c.y, c.x


def _puntos_grupo(sector, n, grafos, poblacion_nodos, rng):
    """n puntos sobre los nodos del sector, repartidos según la población de cada nodo."""
    G = grafos.get('pie') or next(iter(grafos.values()))
    nodos = []
    for nodo in sector.get('nodos', []):
        p = poblacion_nodos.get(str(nodo), 0)
        clave = nodo if nodo in G.nodes else (int(nodo) if str(nodo).isdigit() and int(nodo) in G.nodes else None)
        if p > 0 and clave is not None:
            nodos.append((float(G.nodes[clave]['y']), float(G.nodes[clave]['x']), p))
    if not nodos:
        poligono = wkt.loads(sector['polygon'])
        return [_punto_en(poligono, rng) for _ in range(n)]
    total = sum(p for *_, p in nodos)
    puntos = []
    for lat, lon, _ in rng.choices(nodos, weights=[p / total for *_, p in nodos], k=n):
        # dispersión de ~25 m: la gente vive en la manzana, no en la esquina
        puntos.append((lat + rng.uniform(-2.2e-4, 2.2e-4), lon + rng.uniform(-2.6e-4, 2.6e-4)))
    return puntos


def _puntos_campamento(sector, n, campamentos, rng):
    poligono = wkt.loads(sector['polygon'])
    zonas = [c.intersection(poligono) for c in campamentos if c.intersects(poligono)]
    zonas = [z for z in zonas if not z.is_empty and z.area > 0]
    if not zonas:
        return [_punto_en(poligono, rng) for _ in range(n)]
    elegidas = rng.choices(zonas, weights=[z.area for z in zonas], k=n)
    return [_punto_en(z, rng) for z in elegidas]


def _poblacion_en_puntos(gemelo, grafos, resultado, frentes_geom, poblacion_nodos, campamentos, t_llegada=None):
    """Un punto cada PERSONAS_POR_PUNTO residentes, donde viven. Dentro de cada grupo los puntos
    van ordenados por la hora en que los alcanza la amenaza (los primeros, primero)."""
    rng = random.Random(42)
    sectores = {s['id']: s for s in gemelo['sectores']}
    balance = resultado.get('balance_por_sector') or {}
    grupos, puntos = [], []
    for gid, personas in balance.items():
        padre = gid[:-len(SUFIJO_CAMPAMENTO)] if gid.endswith(SUFIJO_CAMPAMENTO) else gid
        sector = sectores.get(padre)
        n = round((personas or 0) / PERSONAS_POR_PUNTO)
        if sector is None or n <= 0:
            continue
        es_campamento = gid != padre
        pts = (_puntos_campamento(sector, n, campamentos, rng) if es_campamento
               else _puntos_grupo(sector, n, grafos, poblacion_nodos, rng))

        def llegada(p):
            if t_llegada is not None:
                t = t_llegada(Point(p[1], p[0]), 15)
                return float('inf') if t is None else t
            for t, geom in frentes_geom:
                if geom.contains(Point(p[1], p[0])):
                    return t
            return float('inf')
        pts.sort(key=lambda p: (llegada(p), rng.random()))
        k = len(grupos)
        grupos.append({'id': gid, 'sector': padre, 'campamento': es_campamento, 'n': len(pts),
                       'total': round(personas)})
        puntos.extend([round(lat, 5), round(lon, 5), k] for lat, lon in pts)
    return grupos, puntos


def _eventos(gemelo, cuadros, grupos, frentes_geom, cierre, amenaza, total, t_llegada=None, frentes_raw=()):
    """Momentos clave para el relato: cada uno con minuto, título y texto."""
    def casa_en(c):
        return max(total - c['ev'] - c['ri'] - c['ca'], 0)

    def cuadro_en(t):
        return min(cuadros, key=lambda c: abs(c['t'] - t))

    def miles(n):
        return f"{n:,.0f}".replace(',', '.')

    ev = []
    viviendas = unary_union([wkt.loads(s['polygon']) for s in gemelo['sectores']])
    lejanos = [(t, g) for t, g in frentes_raw if not g.intersects(viviendas)]
    if lejanos and cuadros and lejanos[0][0] >= cuadros[0]['t']:
        t, g = lejanos[0]
        km = g.distance(viviendas) * 111
        ev.append({'t': t, 'tipo': 'amenaza', 'titulo': f"{amenaza[0].upper() + amenaza[1:]} avanza hacia las viviendas",
                   'texto': f"Está a {km:.1f} km de los sectores poblados. Nadie ha recibido aviso todavía.".replace('.', ',', 1)})
    previos = [c for c in cuadros if c['t'] < 0 and c['ca'] > 0]
    if previos:
        c = previos[0]
        ev.append({'t': c['t'], 'tipo': 'previo', 'titulo': 'Sin alerta, algunos vecinos salen por su cuenta',
                   'texto': f"Ven {amenaza} acercarse y se van antes del aviso oficial. "
                            f"{miles(casa_en(c))} personas siguen en sus casas."})
    cortos = [s['nombre'].split('·')[0].strip() for s in gemelo['sectores']]
    llegadas = {}
    for s, corto in zip(gemelo['sectores'], cortos):
        poligono = wkt.loads(s['polygon'])
        if t_llegada is not None:
            t = t_llegada(poligono, 0)
        else:
            t = next((t for t, g in frentes_geom if g.intersects(poligono)), None)
        if t is None or not cuadros or t > cuadros[-1]['t']:
            continue
        nombre = corto if cortos.count(corto) == 1 else f"{corto} ({s['nombre'].split('salida por')[-1].strip()})"
        llegadas.setdefault(round(t), []).append((s, nombre))
    for t, lista in sorted(llegadas.items()):
        c = cuadro_en(t)
        ids = {s['id'] for s, _ in lista}
        n_casa = sum(max(g['total'] - sum(c['sg'][k]), 0) for k, g in enumerate(grupos) if g['sector'] in ids)
        nombres = [n for _, n in lista]
        lugar = (f"al sector {nombres[0]}" if len(nombres) == 1
                 else f"a los sectores {', '.join(nombres[:-1])} y {nombres[-1]}")
        ev.append({'t': t, 'tipo': 'amenaza', 'sectores': sorted(ids),
                   'titulo': f"{amenaza[0].upper() + amenaza[1:]} llega {lugar}",
                   'texto': f"{miles(n_casa)} de sus residentes todavía están en sus casas."})
    c0 = cuadro_en(0)
    ev.append({'t': 0, 'tipo': 'alerta', 'titulo': 'Se emite la alerta SAE',
               'texto': f"{miles(casa_en(c0))} personas aún en sus casas"
                        + (f" y {miles(c0['ri'])} en riesgo." if c0['ri'] >= 5 else ".")})
    if cierre:
        t = min(cierre.values())
        ev.append({'t': t, 'tipo': 'cierre', 'titulo': f"{amenaza[0].upper() + amenaza[1:]} corta las primeras calles del área",
                   'texto': 'Las calles cortadas obligan a buscar otro camino; algunas rutas quedan aisladas.'})
    if cuadros:
        pico = max(cuadros, key=lambda c: c['ca'])
        if pico['ca'] > 0:
            ev.append({'t': pico['t'], 'tipo': 'pico', 'titulo': 'Máximo de personas en la calle',
                       'texto': f"{miles(pico['ca'])} personas evacuando al mismo tiempo: se forman colas."})
        fin = cuadros[-1]
        # el resultado se fija cuando las cifras dejan de cambiar
        t_fin = next((c['t'] for c in cuadros if c['ev'] == fin['ev'] and c['ri'] == fin['ri']
                      and c['ca'] == fin['ca']), fin['t'])
        camp = sum(fin['sg'][k][1] for k, g in enumerate(grupos) if g['campamento'])
        texto = f"{miles(fin['ev'])} personas en bajo riesgo y {miles(fin['ri'])} en riesgo"
        texto += f" ({miles(camp)} de ellas en campamentos)." if camp else "."
        casa = casa_en(fin)
        if casa >= 5:
            texto += f" {miles(casa)} nunca salieron de sus casas."
        ev.append({'t': t_fin, 'tipo': 'final', 'titulo': 'Resultado de la evacuación', 'texto': texto})
    ev.sort(key=lambda e: e['t'])
    return ev


def datos_visor(gemelo, grafos, resultado, cierres, isocronas, hora_alerta, titulo='', amenaza='el fuego',
                data_dir=None, llegada=None, aluvion=None, recortar=True):
    """Todo lo que la página necesita, en un dict serializable."""
    tramos = _Tramos(grafos)

    cierre = {}
    for c in cierres:
        i = tramos.id(c['edge'])
        if i is not None:
            m = _minutos_desde(c['closes_at'], hora_alerta)
            cierre[i] = min(cierre.get(i, m), m)

    cuadros = []
    for f in resultado.get('serie', []):
        occ = {}
        for e, p in f['ocupacion'].items():
            i = tramos.id(e)
            if i is not None:
                occ[i] = occ.get(i, 0) + p
        fl = []
        for edge_id, modo, et, ec in f.get('flujo', []):
            i = tramos.id(edge_id)
            if i is None:
                continue
            et_i, ec_i = round(et), round(ec)
            if et_i == 0 and ec_i == 0:
                continue
            fl.append([i, tramos.sentido(edge_id), modo, et_i, ec_i])
        cuadros.append({'t': f['t'], 'ev': round(f['evacuados']), 'ri': round(f['en_riesgo']),
                        'ca': round(f['en_camino']), 'oc': {str(i): round(p) for i, p in occ.items()},
                        'fl': fl})

    tt = {}
    for edge_id, modos in (resultado.get('tiempos_tramo') or {}).items():
        i = tramos.id(edge_id)
        if i is None:
            continue
        for modo, minutos in modos.items():
            key = f'{i}|{modo}'
            m = round(minutos, 3)
            tt[key] = min(tt[key], m) if key in tt else m

    rutas = {}
    for rid, r in (resultado.get('rutas_tramos') or {}).items():
        ids = [tramos.id(e) for e in r['tramos']]
        rutas[rid] = [i for i in ids if i is not None]

    plan = [{'t': h['t'], 'asig': {k: v for k, v in h['asignacion'].items() if v},
             'dh': h['decision_humana']} for h in resultado.get('convergencia', [])]

    sectores = [{'id': s['id'], 'nombre': s['nombre'], 'pob': s['poblacion'],
                 'color': COLORES_SECTOR[i % len(COLORES_SECTOR)],
                 'geom': json.loads(json.dumps(wkt.loads(s['polygon']).__geo_interface__))}
                for i, s in enumerate(gemelo['sectores'])]
    destinos = [{'id': d['id'], 'nombre': d['nombre'], 'tipo': d.get('tipo', 'punto'),
                 'lat': d['lat'], 'lon': d['lon'], 'cap': d.get('capacidad')}
                for d in gemelo['destinos']]

    frentes, frentes_geom = [], []
    for f in sorted(isocronas.get('features', []), key=lambda f: f['properties']['hora']):
        t_f = round(_minutos_desde(f['properties']['hora'], hora_alerta), 1)
        geom = shape(f['geometry'])
        frentes_geom.append((t_f, prep(geom)))
        frentes.append({'t': t_f, 'hora': f['properties']['hora'][11:16],
                        'geom': geom.simplify(0.0001).__geo_interface__})

    # con campamentos (A5) el resultado trae más personas que los sectores del gemelo
    total = round(sum((resultado.get('balance_por_sector') or {}).values())) or \
        sum(s['poblacion'] for s in gemelo['sectores'])
    poblacion_nodos, campamentos = {}, []
    if data_dir is not None:
        d = Path(data_dir)
        if (d / 'poblacion_nodos.json').exists():
            poblacion_nodos = json.loads((d / 'poblacion_nodos.json').read_text(encoding='utf-8'))
        if (d / 'campamentos_por_sector.json').exists():
            ruta = Path(json.loads((d / 'campamentos_por_sector.json').read_text(encoding='utf-8')).get('campamentos', ''))
            if not ruta.is_absolute():
                ruta = Path(__file__).resolve().parents[2] / ruta
            if ruta.is_file():
                campamentos = [shape(f['geometry']).buffer(0)
                               for f in json.loads(ruta.read_text(encoding='utf-8'))['features']]
    t_llegada = None
    if llegada is not None:
        def t_llegada(geom, radio_m):
            hora, _ = llegada.minima_cerca(geom, radio_m)
            return None if hora is None else round(_minutos_desde(hora.isoformat(), hora_alerta), 1)
    grupos, puntos = _poblacion_en_puntos(gemelo, grafos, resultado, frentes_geom, poblacion_nodos,
                                          campamentos, t_llegada)
    for c, f in zip(cuadros, resultado.get('serie', [])):
        por = f.get('sectores', {})
        c['sg'] = [[round(v) for v in por.get(g['id'], [0, 0, 0])] for g in grupos]
    # minutos previos sin movimiento: la amenaza ya avanza y corta calles antes de que alguien salga
    if cuadros:
        antes = [t for t in [*cierre.values(), *(f['t'] for f in frentes)] if t < cuadros[0]['t']]
        inicio = int(min(cuadros[0]['t'], -MARGEN_ANTES_ALERTA_MIN))
        if antes:
            inicio = min(inicio, max(-60, int(min(antes)) - 3))
        if inicio < cuadros[0]['t']:
            vacios = [{'t': float(t), 'ev': 0, 'ri': 0, 'ca': 0, 'oc': {}, 'fl': [],
                       'sg': [[0, 0, 0] for _ in grupos]} for t in range(inicio, int(cuadros[0]['t']))]
            cuadros = vacios + cuadros
    viviendas = unary_union([wkt.loads(s['polygon']) for s in gemelo['sectores']]).buffer(0.003)
    cierre_area = {i: t for i, t in cierre.items()
                   if any(viviendas.contains(Point(lon, lat)) for lat, lon in tramos.geoms[i])}
    frentes_raw = [(f['t'], shape(f['geom'])) for f in frentes]
    eventos = _eventos(gemelo, cuadros, grupos, frentes_geom, cierre_area, amenaza, total, t_llegada, frentes_raw)
    datos_aluvion = None
    if aluvion:
        t0 = round(_minutos_desde(aluvion['hora'], hora_alerta), 1)
        datos_aluvion = {'linea': aluvion['linea'], 't0': t0, 'vel_m_min': aluvion['vel_ms'] * 60,
                         'ancho_m': aluvion.get('ancho_m', 50)}
        if cuadros and cuadros[0]['t'] <= t0 <= cuadros[-1]['t']:
            km_h = aluvion['vel_ms'] * 3.6
            eventos.append({'t': t0, 'tipo': 'amenaza', 'titulo': 'El aluvión baja por la quebrada',
                            'texto': f"Avanza por el cauce a unos {km_h:.0f} km/h y corta las calles que cruza."})
            eventos.sort(key=lambda e: e['t'])
    # ventana natural: [ini, fin] en minutos del día (hora de la alerta + t)
    hh, mm = map(int, hora_alerta.split(':'))
    alert_min = hh * 60 + mm
    if eventos and cuadros:
        t_fin_natural = max(e['t'] for e in eventos) + 12
    else:
        t_fin_natural = cuadros[-1]['t'] if cuadros else 0.0
    ventana_natural = [alert_min + cuadros[0]['t'] if cuadros else alert_min,
                       alert_min + t_fin_natural]
    # sin cola muerta: la línea de tiempo termina poco después de que las cifras dejan de cambiar
    if recortar and eventos and cuadros:
        t_fin = max(e['t'] for e in eventos) + 12
        cuadros = [c for c in cuadros if c['t'] <= t_fin]

    b = gemelo['bbox']
    # vista cercana: sectores y puntos de encuentro (el bbox del gemelo incluye toda la red vial)
    cerca = unary_union([wkt.loads(s['polygon']) for s in gemelo['sectores']]
                        + [Point(d['lon'], d['lat']) for d in gemelo['destinos'] if d.get('tipo') != 'sumidero']
                        + ([LineString([(lon, lat) for lat, lon in aluvion['linea']])] if aluvion else []))
    cx0, cy0, cx1, cy1 = cerca.buffer(0.002).bounds
    # la vista incluye el avance de la amenaza hasta la alerta, para ver cómo se acerca
    zona = box(b['lon_min'], b['lat_min'], b['lon_max'], b['lat_max'])
    previos = [g for t, g in frentes_raw if t <= 0]
    if previos:
        # recortada a ~2 km: el frente completo deja los sectores diminutos
        zona = unary_union([zona, *previos]).intersection(zona.buffer(0.02))
    x0, y0, x1, y1 = zona.bounds
    # el raster del fuego cubre todas las isócronas, no solo las previas a la alerta: así no depende
    # de la hora de alerta y dos mapas lado a lado muestran el mismo fuego (si no, el de alerta más
    # temprana deja zonas con el contorno de la isócrona y sin relleno)
    base = box(b['lon_min'], b['lat_min'], b['lon_max'], b['lat_max'])
    zona_fuego = unary_union([zona, *(g for _, g in frentes_raw)]).intersection(base.buffer(0.02))
    fx0, fy0, fx1, fy1 = zona_fuego.bounds
    return {
        'vista': [[y0, x0], [y1, x1]], 'cerca': [[cy0, cx0], [cy1, cx1]],
        'titulo': titulo, 'alerta': hora_alerta, 'total': total, 'amenaza': amenaza,
        'bbox': [[b['lat_min'], b['lon_min']], [b['lat_max'], b['lon_max']]],
        'tramos': tramos.geoms, 'cierre': {str(k): round(v, 1) for k, v in cierre.items()},
        'cuadros': cuadros, 'rutas': rutas, 'plan': plan, 'tt': tt,
        'sectores': sectores, 'destinos': destinos, 'frentes': frentes,
        'grupos': grupos, 'puntos': puntos, 'personas_por_punto': PERSONAS_POR_PUNTO, 'eventos': eventos,
        'ventana_natural': ventana_natural,
        # el fuego cubre también la vista amplia (avance antes de la alerta), no solo el bbox del gemelo
        'aluvion': datos_aluvion,
        'fuego': fuego_para_visor(llegada, {'lat_min': fy0, 'lat_max': fy1, 'lon_min': fx0, 'lon_max': fx1},
                                  hora_alerta),
    }


def aplicar_ventana(datos, ini_dia, fin_dia):
    """Recorta los datos de un visor a la ventana [ini_dia, fin_dia] (minutos del día).

    Convierte a minutos desde la alerta de esos datos, quita los cuadros y eventos fuera
    de la ventana, rellena al principio con cuadros vacíos (minuto a minuto) y al final
    con las cifras del último cuadro. Devuelve los datos modificados.
    """
    hh, mm = map(int, datos['alerta'].split(':'))
    alert_min = hh * 60 + mm
    ini = round(ini_dia - alert_min)
    fin = round(fin_dia - alert_min)
    cuadros = [c for c in datos['cuadros'] if ini <= c['t'] <= fin]
    eventos = [e for e in datos['eventos'] if ini <= e['t'] <= fin]
    grupos = datos['grupos']
    if cuadros:
        vacios = [{'t': float(t), 'ev': 0, 'ri': 0, 'ca': 0, 'oc': {}, 'fl': [],
                   'sg': [[0, 0, 0] for _ in grupos]} for t in range(ini, int(cuadros[0]['t']))]
        cuadros = vacios + cuadros
        ultimo = cuadros[-1]
        llenos = []
        for t in range(int(ultimo['t']) + 1, fin + 1):
            llenos.append({'t': float(t), 'ev': ultimo['ev'], 'ri': ultimo['ri'], 'ca': 0,
                           'oc': {}, 'fl': [], 'sg': [list(x) for x in ultimo['sg']]})
        cuadros = cuadros + llenos
    datos = dict(datos)
    datos['cuadros'] = cuadros
    datos['eventos'] = eventos
    return datos


def html_visor(datos):
    return PLANTILLA.read_text(encoding='utf-8').replace(
        '/*__DATOS__*/null', json.dumps(datos, ensure_ascii=False, separators=(',', ':')))


def main():
    from src.config.escenario import ConfigEscenario
    from src.gemelo.adapter import cargar_catalogo, cargar_gemelo, construir_catalogo_simulador
    from src.visor.registro import simular_registrado

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--escenario', default='ejemplo_vina_2024')
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--cierres', default='cierres_vina_2024.json')
    ap.add_argument('--isocronas', default='insumos/isocronas_2024.geojson')
    ap.add_argument('--raster', default='data/llegada_vina_2024.npz',
                    help='Raster de llegada del fuego (.npz); si no existe, se ignora')
    ap.add_argument('--trayectoria', help='Trayectoria del aluvión (GeoJSON); la velocidad sale del contrato de cierres')
    ap.add_argument('--amenaza', default='el fuego')
    ap.add_argument('--alerta', help='HH:MM; por defecto la del escenario')
    ap.add_argument('--comportamiento', default='base')
    ap.add_argument('--salida', default='data/visor_vina_2024.html')
    args = ap.parse_args()

    d = Path(args.data_dir)
    gemelo, Ga, Gp = cargar_gemelo(d)
    catalogo = construir_catalogo_simulador(gemelo, cargar_catalogo(d))
    contrato = json.loads((d / args.cierres).read_text(encoding='utf-8'))
    cierres = contrato['closures']
    aluvion = (aluvion_para_visor(args.trayectoria, contrato.get('velocidad_ms', 3.0))
               if args.trayectoria else None)
    esc = ConfigEscenario().load(args.escenario)
    esc.aplicar_comportamiento(args.comportamiento)
    if args.alerta:
        esc.hora_alerta = args.alerta
    grafos = {'auto': Ga, 'pie': Gp}
    resultado = simular_registrado(grafos, catalogo, cierres, esc.parametros_simulacion(semilla=42), semilla=42)
    iso = json.loads(Path(args.isocronas).read_text(encoding='utf-8')) if Path(args.isocronas).exists() else {}
    raster_path = Path(args.raster)
    llegada = None
    if raster_path.exists():
        from src.amenaza.llegada import LlegadaFuego
        llegada = LlegadaFuego.cargar(raster_path)
    datos = datos_visor(gemelo, grafos, resultado, cierres, iso, esc.hora_alerta,
                        titulo=f'{args.escenario} · alerta {esc.hora_alerta} · comportamiento {args.comportamiento}',
                        amenaza=args.amenaza, llegada=llegada, aluvion=aluvion)
    Path(args.salida).write_text(html_visor(datos), encoding='utf-8')
    print(f'{args.salida}: {len(datos["cuadros"])} minutos, {len(datos["tramos"])} tramos')


if __name__ == '__main__':
    main()
