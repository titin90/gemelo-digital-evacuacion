"""Mapa animado de la simulación: fuego, calles cerradas, gente en las calles y rutas asignadas.

Genera una página HTML autónoma (Leaflet) con un slider de tiempo. Se abre sola en el
navegador o se embebe en Streamlit con `st.components.v1.html(html, height=...)`.

    python -m src.visor.mapa --alerta 18:00 --salida data/visor_vina_2024.html
"""
import argparse
import base64
import json
import math
from pathlib import Path

import numpy as np
import pyproj
from shapely import wkt
from shapely.geometry import LineString, shape

from src.simulacion.tramos import parse_edge_id, par

PLANTILLA = Path(__file__).with_name('plantilla.html')
COLORES_SECTOR = ['#2563eb', '#7c3aed', '#0d9488', '#db2777', '#475569', '#0891b2']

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


def datos_visor(gemelo, grafos, resultado, cierres, isocronas, hora_alerta, titulo='', amenaza='el fuego',
                llegada=None):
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

    frentes = []
    for f in sorted(isocronas.get('features', []), key=lambda f: f['properties']['hora']):
        frentes.append({'t': round(_minutos_desde(f['properties']['hora'], hora_alerta), 1),
                        'hora': f['properties']['hora'][11:16],
                        'geom': shape(f['geometry']).simplify(0.0001).__geo_interface__})

    total = sum(s['poblacion'] for s in gemelo['sectores'])
    b = gemelo['bbox']
    return {
        'titulo': titulo, 'alerta': hora_alerta, 'total': total, 'amenaza': amenaza,
        'bbox': [[b['lat_min'], b['lon_min']], [b['lat_max'], b['lon_max']]],
        'tramos': tramos.geoms, 'cierre': {str(k): round(v, 1) for k, v in cierre.items()},
        'cuadros': cuadros, 'rutas': rutas, 'plan': plan, 'tt': tt,
        'sectores': sectores, 'destinos': destinos, 'frentes': frentes,
        'fuego': fuego_para_visor(llegada, gemelo['bbox'], hora_alerta),
    }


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
    ap.add_argument('--alerta', help='HH:MM; por defecto la del escenario')
    ap.add_argument('--comportamiento', default='base')
    ap.add_argument('--salida', default='data/visor_vina_2024.html')
    args = ap.parse_args()

    d = Path(args.data_dir)
    gemelo, Ga, Gp = cargar_gemelo(d)
    catalogo = construir_catalogo_simulador(gemelo, cargar_catalogo(d))
    cierres = json.loads((d / args.cierres).read_text(encoding='utf-8'))['closures']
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
                        llegada=llegada)
    Path(args.salida).write_text(html_visor(datos), encoding='utf-8')
    print(f'{args.salida}: {len(datos["cuadros"])} minutos, {len(datos["tramos"])} tramos')


if __name__ == '__main__':
    main()
