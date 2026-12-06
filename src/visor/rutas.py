"""Visor de rutas y congestión: todos los cambios del plan en una sola página Leaflet.

Antes cada cambio de paso re-ejecutaba Streamlit y redibujaba un mapa folium (3-5 s por clic).
Aquí se precalculan todos los pasos y el navegador cambia de uno a otro sin volver al servidor.
"""
import json
from datetime import datetime
from pathlib import Path

from shapely import wkt
from shapely.geometry import Point
from shapely.ops import unary_union

from src.simulacion.tramos import parse_edge_id
from src.visor.mapa import COLORES_SECTOR

PLANTILLA = Path(__file__).with_name('plantilla_rutas.html')
MODO_TXT = {'pie': 'A pie', 'auto': 'Auto'}


def cambios_de_plan(hist):
    """Minutos en que cambia la asignación, con lo que cambió: [(t, [(clave, antes, ahora)])]."""
    cambios, previo = [], None
    for paso in hist:
        actual = {k: tuple(sorted(v)) for k, v in paso.get('asignacion', {}).items()}
        if previo is not None and actual != previo:
            difs = [(k, previo.get(k, ()), actual.get(k, ())) for k in sorted(set(actual) | set(previo))
                    if actual.get(k) != previo.get(k)]
            cambios.append((paso['t'], difs))
        previo = actual
    return cambios


def minutos_cierre(cierres, hora_alerta):
    """{edge: minutos desde la alerta en que se corta}."""
    out = {}
    hh, mm = map(int, hora_alerta.split(':'))
    for c in cierres:
        cierra = datetime.fromisoformat(c['closes_at'])
        alerta = cierra.replace(hour=hh, minute=mm, second=0, microsecond=0)
        out[c['edge']] = (cierra - alerta).total_seconds() / 60
    return out


def paso_convergencia(hist, t_min):
    return min(hist, key=lambda e: abs(e['t'] - t_min)) if hist else None


def margen_txt(m):
    if m is None:
        return 'Sin cierre en la ruta'
    if m <= -9999:
        return 'Cortada'
    if m < 0:
        return f'Se corta {abs(m):.0f} min antes'
    return f'{m:.0f} min'


def _hora(hora_alerta, t_min):
    hh, mm = map(int, hora_alerta.split(':'))
    total = hh * 60 + mm + int(t_min)
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def _pt(G, n):
    return [round(G.nodes[n]['y'], 6), round(G.nodes[n]['x'], 6)]


def _coords_ruta(G, tramos):
    """Polilínea sobre los nodos de los tramos; salta los nodos ausentes."""
    if G is None:
        return []
    coords = []
    for e in tramos:
        u, v, _ = parse_edge_id(e)
        for n in (u, v):
            if n in G.nodes:
                c = _pt(G, n)
                if not coords or coords[-1] != c:
                    coords.append(c)
    return coords if len(coords) >= 2 else []


def nombres_cortos_sector(gemelo):
    cortos = [s['nombre'].split('·')[0].strip() for s in gemelo['sectores']]
    nombres = {s['id']: (c if cortos.count(c) == 1 else f"{c} ({s['nombre'].split('salida por')[-1].strip()})")
               for s, c in zip(gemelo['sectores'], cortos)}
    nombres.update({f"{k}-campamento": f"{v} (campamento)" for k, v in nombres.items()})
    return nombres


def _filas_plan(paso, nombre_sector, orden, nombre_ruta):
    filas = []
    decision = set(paso.get('decision_humana', []))
    for clave, reparto in paso.get('asignacion', {}).items():
        sector, modo = clave.split('|', 1)
        for rid, fraccion in (reparto or {}).items():
            filas.append(dict(sector=sector, modo=modo, destino=nombre_ruta(rid), reparto=round(fraccion, 3),
                              margen=margen_txt(paso.get('margenes', {}).get(rid)),
                              estado='confirmar' if clave in decision else 'ok'))
    for clave in decision:
        sector, modo = clave.split('|', 1)
        if not paso.get('asignacion', {}).get(clave):
            filas.append(dict(sector=sector, modo=modo, destino='', reparto=None, margen='', estado='humana'))
    for f in filas:
        f['sector_txt'] = nombre_sector.get(f['sector'], f['sector'])
    filas.sort(key=lambda f: (orden.get(f['sector'], 99), f['modo'] != 'pie', -(f['reparto'] or 0)))
    return filas


def datos_rutas(gemelo, resultado, grafos, cierres, hora_alerta, nombre_ruta, umbral, titulo=''):
    """Todo lo que el visor necesita para recorrer los cambios del plan sin volver al servidor."""
    hist = resultado.get('convergencia') or []
    cambios = cambios_de_plan(hist)
    momentos = [0] + [int(t) for t, _ in cambios if int(t) > 0]
    difs_en = {int(t): difs for t, difs in cambios}

    sectores, color = [], {}
    for i, s in enumerate(gemelo.get('sectores', [])):
        color[s['id']] = COLORES_SECTOR[i % len(COLORES_SECTOR)]
        sectores.append(dict(id=s['id'], nombre=s['nombre'], poblacion=s.get('poblacion', 0), color=color[s['id']],
                             geo=wkt.loads(s['polygon']).__geo_interface__))
    for sid, c in list(color.items()):
        color[f"{sid}-campamento"] = c
    nombre_sector = nombres_cortos_sector(gemelo)
    orden = {s['id']: i for i, s in enumerate(gemelo.get('sectores', []))}
    orden.update({f"{k}-campamento": v + 0.5 for k, v in orden.items()})

    rutas_tramos = resultado.get('rutas_tramos', {})
    rutas = {}

    def ruta(rid):
        if rid not in rutas:
            info = rutas_tramos.get(rid)
            coords = _coords_ruta(grafos.get(info['modo']), info['tramos']) if info else []
            rutas[rid] = dict(nombre=nombre_ruta(rid), coords=coords) if coords else None
        return rid if rutas[rid] else None

    pasos = []
    for i, t in enumerate(momentos):
        paso = paso_convergencia(hist, t) or {}
        asignacion = []
        for clave, reparto in paso.get('asignacion', {}).items():
            sector, modo = clave.split('|', 1)
            for rid, fraccion in (reparto or {}).items():
                if ruta(rid):
                    asignacion.append(dict(sector=sector, modo=modo, ruta=rid, fraccion=round(fraccion, 3)))
        # a pie primero (línea ancha abajo), auto encima
        asignacion.sort(key=lambda a: a['modo'] == 'auto')
        difs = difs_en.get(t) if i > 0 else None
        pasos.append(dict(
            t=t, hora=_hora(hora_alerta, t),
            descartadas=[r for r in paso.get('descartadas', []) if ruta(r)],
            asignacion=asignacion,
            cambios=[dict(sector=nombre_sector.get(k.split('|', 1)[0], k.split('|', 1)[0]),
                          clave=k, modo=MODO_TXT.get(k.split('|', 1)[1], k.split('|', 1)[1]),
                          de=', '.join(nombre_ruta(r) for r in antes),
                          a=', '.join(nombre_ruta(r) for r in ahora))
                     for k, antes, ahora in (difs or [])],
            filas=_filas_plan(paso, nombre_sector, orden, nombre_ruta) if paso else [],
        ))

    cortadas, dibujadas = [], set()
    for edge, m in sorted(minutos_cierre(cierres, hora_alerta).items(), key=lambda kv: kv[1]):
        if m > momentos[-1]:
            continue
        u, v, _ = parse_edge_id(edge)
        if (v, u) in dibujadas or (u, v) in dibujadas:
            continue
        dibujadas.add((u, v))
        G = grafos.get('auto') if u in grafos.get('auto', {}) else grafos.get('pie')
        if G is None or u not in G.nodes or v not in G.nodes:
            continue
        cortadas.append([round(m, 1), _pt(G, u), _pt(G, v)])

    desbordes = []
    for d in resultado.get('desbordes_por_tramo', []):
        G = grafos.get(d.get('modo'))
        if G is None or not d.get('tramo'):
            continue
        u, v, _ = parse_edge_id(d['tramo'])
        if u in G.nodes and v in G.nodes:
            desbordes.append(dict(coords=[_pt(G, u), _pt(G, v)],
                                  texto=f"Cola desbordada: {d['max_personas']:.0f} personas, "
                                        f"caben {d['almacenamiento']:.0f}"))

    destinos = [dict(lat=d['lat'], lon=d['lon'], nombre=d['nombre'], sumidero=d.get('tipo') == 'sumidero',
                     capacidad=d.get('capacidad') or 0) for d in gemelo.get('destinos', [])]

    # encuadre en sectores y destinos (donde van las rutas); el bbox del gemelo abarca toda la red vial
    puntos_rutas = [Point(lon, lat) for r in rutas.values() if r for lat, lon in r['coords']]
    zona = unary_union([wkt.loads(s['polygon']) for s in gemelo.get('sectores', [])] + puntos_rutas)
    if zona.is_empty:
        b = gemelo['bbox']
        x0, y0, x1, y1 = b['lon_min'], b['lat_min'], b['lon_max'], b['lat_max']
    else:
        x0, y0, x1, y1 = zona.buffer(0.002).bounds
    return dict(titulo=titulo, umbral=umbral, bbox=[[y0, x0], [y1, x1]],
                sectores=sectores, colores=color, nombres_sector=nombre_sector, destinos=destinos,
                rutas={k: v for k, v in rutas.items() if v}, pasos=pasos, cortadas=cortadas, desbordes=desbordes)


def html_rutas(datos):
    return PLANTILLA.read_text(encoding='utf-8').replace(
        '/*__DATOS__*/null', json.dumps(datos, ensure_ascii=False, separators=(',', ':')))
