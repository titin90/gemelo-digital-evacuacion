"""Gemelo de la red vial: carga, atributos por tramo/nodo, sectores y destinos."""
import json
import math
import sys
from datetime import date
from pathlib import Path

import networkx as nx
import osmnx as ox
from shapely import wkt
from shapely.geometry import Point, box, shape
from shapely.ops import unary_union

from src.gemelo import sectores as sectores_mod
from src.gemelo.sectores import N_SECTORES
from src.poblacion.asignar import asignar_a_nodos, leer_unidades

REPO_ROOT = Path(__file__).resolve().parents[2]
ZONA_DEFAULT = REPO_ROOT / 'insumos' / 'zona_evacuacion.geojson'
AREA_DEFAULT = REPO_ROOT / 'insumos' / 'area_grafo.geojson'
DESTINOS_DEFAULT = REPO_ROOT / 'insumos' / 'destinos.geojson'
SECTORES_DEFAULT = REPO_ROOT / 'insumos' / 'sectores.geojson'  # ajuste manual (opcional)
# Sumideros dentro de la amenaza no sirven de salida (Viña: zona quemada; aluvión: aguas abajo)
AMENAZA_DEFAULT = REPO_ROOT / 'insumos' / 'perimetro_2024.geojson'
POBLACION_ARCHIVO = 'poblacion_2017.geojson'  # scripts/poblacion_censo2017.py
DEM_ARCHIVO = 'dem.tif'  # scripts/dem.py

# Respaldo si no hay zona: BBOX Nominatim de El Olivar (lat_min, lat_max, lon_min, lon_max)
BBOX = (-33.0400006, -33.0200006, -71.5027405, -71.4827405)
LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = BBOX

SPEED_KMH = {
    'residential': 30, 'living_street': 20, 'tertiary': 50, 'secondary': 60,
    'primary': 70, 'service': 20, 'track': 15, 'unclassified': 40,
    'motorway': 100, 'trunk': 80, 'motorway_link': 60, 'trunk_link': 60,
    'primary_link': 70, 'secondary_link': 60, 'tertiary_link': 50,
}
DEFAULT_SPEED_KMH = 40
WALK_SPEED_KMH = 5.0

CAPACITY_LANES = {
    'residential': 2, 'living_street': 1, 'tertiary': 2, 'secondary': 2,
    'primary': 3, 'service': 1, 'track': 1, 'unclassified': 2,
    'motorway': 4, 'trunk': 3, 'motorway_link': 2, 'trunk_link': 2,
    'primary_link': 2, 'secondary_link': 2, 'tertiary_link': 2,
}
DEFAULT_CAPACITY = 2

PEDESTRIAN_ONLY = {'steps', 'footway', 'path', 'pedestrian'}

POBLACION_SECTOR = 300
CAPACIDAD_DESTINO = 1000


def _simplificar(G, modo):
    """Devuelve un nx.DiGraph: copia todos los nodos y conserva, por par dirigido
    (u, v), solo la arista paralela con menor time (atributo key = clave original
    en el MultiDiGraph). En 'a_pie', las aristas sin su inversa se completan con
    una copia de los mismos atributos y reverso=True. En 'autos' no se agregan
    inversas: solo existen los sentidos que trae OSM.
    """
    H = nx.DiGraph()
    for n, d in G.nodes(data=True):
        H.add_node(n, **d)
    mejores = {}
    for u, v, k, d in G.edges(keys=True, data=True):
        prev = mejores.get((u, v))
        if prev is None or d.get('time', float('inf')) < prev[0].get('time', float('inf')):
            mejores[(u, v)] = (d, k)
    for (u, v), (d, k) in mejores.items():
        attrs = dict(d)
        attrs['key'] = k
        H.add_edge(u, v, **attrs)
    if modo == 'a_pie':
        inversas = [(u, v) for u, v in list(H.edges()) if not H.has_edge(v, u)]
        for u, v in inversas:
            attrs = dict(H[u][v])
            attrs['reverso'] = True
            H.add_edge(v, u, **attrs)
    return H


# Orden entre tipos solo peatonales cuando un tramo simplificado junta varios:
# la escalera solo gana si el tramo es enteramente escalera.
_ORDEN_PEATONAL = ('footway', 'path', 'pedestrian', 'steps')


def tipo_highway(valor):
    """Tipo único de un tramo. OSMnx deja una lista cuando simplifica tramos de tipos
    distintos, en un orden que cambia entre corridas; la elección es determinista:
    si hay algún tipo solo peatonal, gana ese (los autos no pasan); si no, el más lento."""
    if not isinstance(valor, list):
        return valor or '?'
    tipos = sorted({v for v in valor if v})
    if not tipos:
        return '?'
    peatonales = [t for t in _ORDEN_PEATONAL if t in tipos]
    if peatonales:
        return peatonales[0]
    return min(tipos, key=lambda t: (SPEED_KMH.get(t, DEFAULT_SPEED_KMH), t))


def _red_vial(red_vial=None):
    from src.config.escenario import Escenario
    rv = Escenario._defaults_red_vial()
    rv.update(red_vial or {})
    return rv


def agregar_elevacion(G, dem):
    """Elevación (`elevation`, m) de cada nodo desde un raster DEM. Necesita rasterio."""
    ox.elevation.add_node_elevations_raster(G, str(dem))
    return G


def _elevacion(G, n):
    z = G.nodes[n].get('elevation')
    try:
        z = float(z)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(z) else z


def tobler_kmh(pendiente):
    """Velocidad a pie (P7-M2): v = 6 · e^(−3,5 · |S + 0,05|) km/h, S con signo según el avance."""
    return 6.0 * math.exp(-3.5 * abs(pendiente + 0.05))


def aplicar_pendiente(H, modo, red_vial=None):
    """Pendiente por arista dirigida y tiempos según el sentido (punto 7).

    Se aplica sobre el DiGraph ya simplificado, para que las inversas a pie tengan la
    pendiente de su propio sentido. Necesita `elevation` en los nodos. Devuelve True si
    se aplicó; con `efecto_pendiente` falso o sin elevaciones, deja los tiempos planos.
    - a pie: Tobler; en `steps`, `velocidad_escaleras_ms` fija.
    - autos: si |S| > `umbral_pendiente_autos`, velocidad libre × `factor_pendiente_autos`.
    S = desnivel / max(largo, `largo_minimo_pendiente_m`), por la resolución del DEM (30 m).
    """
    rv = _red_vial(red_vial)
    H.graph['pendiente'] = False
    if not rv.get('efecto_pendiente', True):
        return False
    if not any(_elevacion(H, n) is not None for n in H.nodes):
        return False
    for u, v, d in H.edges(data=True):
        zu, zv = _elevacion(H, u), _elevacion(H, v)
        largo = d.get('length', 0.0)
        # el DEM no resuelve pendientes en menos de su celda: el desnivel se reparte en
        # al menos `largo_minimo_pendiente_m` (el tiempo sigue usando el largo real)
        base = max(largo, rv['largo_minimo_pendiente_m'])
        s = (zv - zu) / base if zu is not None and zv is not None and base > 0 else 0.0
        d['pendiente'] = s
        if modo == 'a_pie':
            if d.get('highway') == 'steps':
                speed = rv['velocidad_escaleras_ms'] * 3.6
            else:
                speed = tobler_kmh(s)
        else:
            speed = SPEED_KMH.get(d.get('highway'), DEFAULT_SPEED_KMH)
            if abs(s) > rv['umbral_pendiente_autos']:
                speed *= rv['factor_pendiente_autos']
        d['speed_kmh'] = speed
        d['time'] = largo / (speed / 3.6)
    H.graph['pendiente'] = True
    return True


def preparar_grafo(G, modo, dem=None, red_vial=None):
    """Añade lat/lon, tipo, tiempo y capacidad a cada arista de un MultiDiGraph ya
    cargado y devuelve el DiGraph simplificado (ver _simplificar).

    modo: 'autos' o 'a_pie'. En 'autos' las vías solo peatonales se marcan
    con pedestrian_only=True (no son transitables por autos).
    Si los nodos traen `elevation` (o se pasa `dem`), los tiempos consideran la
    pendiente de cada sentido (aplicar_pendiente), salvo que `red_vial` la desactive.
    """
    if dem is not None:
        agregar_elevacion(G, dem)
    for n, d in G.nodes(data=True):
        d['lat'] = d['y']
        d['lon'] = d['x']

    for u, v, d in G.edges(data=True):
        tipo = tipo_highway(d.get('highway', '?'))
        d['highway'] = tipo
        length = d.get('length')
        if length is None or length <= 0:
            length = ox.distance.great_circle(
                G.nodes[u]['lat'], G.nodes[u]['lon'],
                G.nodes[v]['lat'], G.nodes[v]['lon'],
            )
            d['length'] = length
        ped = tipo in PEDESTRIAN_ONLY
        d['pedestrian_only'] = ped
        if modo == 'a_pie':
            speed = WALK_SPEED_KMH
            capacity = 1
        else:
            speed = SPEED_KMH.get(tipo, DEFAULT_SPEED_KMH)
            capacity = CAPACITY_LANES.get(tipo, DEFAULT_CAPACITY)
            if ped:
                capacity = 0
        d['speed_kmh'] = speed
        d['time'] = length / (speed / 3.6)
        d['capacity'] = capacity
    H = _simplificar(G, modo)
    aplicar_pendiente(H, modo, red_vial)
    return H


def cargar_grafo(path, modo, dem=None, red_vial=None):
    """Carga el grafo desde path (GraphML de OSMnx) y devuelve el DiGraph
    simplificado con atributos de tiempo, capacidad y tipo.

    modo: 'autos' o 'a_pie'. En 'autos' las vías solo peatonales se marcan
    con pedestrian_only=True (no son transitables por autos).
    """
    G = ox.load_graphml(str(path))
    if G.number_of_nodes() == 0:
        raise ValueError(f'grafo vacío: {path}')
    return preparar_grafo(G, modo, dem=dem, red_vial=red_vial)


def geometria_zona(path=ZONA_DEFAULT):
    """Polígono (lon/lat) de la zona de evacuación, o None si el archivo no existe."""
    if path is None or not Path(path).exists():
        return None
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    feats = data['features'] if data.get('type') == 'FeatureCollection' else [data]
    return unary_union([shape(f.get('geometry', f)) for f in feats])


def bbox_zona(path=ZONA_DEFAULT):
    """(lat_min, lat_max, lon_min, lon_max) de la zona de evacuación.

    Si el archivo no existe (o es None), devuelve el BBOX fijo de El Olivar.
    """
    zona = geometria_zona(path)
    if zona is None:
        return BBOX
    lon_min, lat_min, lon_max, lat_max = zona.bounds
    return (lat_min, lat_max, lon_min, lon_max)


def poblacion_nodos(unidades, grafo_pie, zona=None):
    """{nodo: personas} de las manzanas cuyo punto interior cae en la zona (P3-M2).

    `unidades`: lista de (geometría lon/lat, personas). Sin zona, se usan todas.
    """
    if zona is not None:
        unidades = [(g, p) for g, p in unidades if zona.contains(g.representative_point())]
    return asignar_a_nodos(unidades, grafo_pie), len(unidades)


def poblacion_por_sector(sectores, pob_nodos, grafo):
    """Suma la población de los nodos de cada sector.

    Si el sector trae `nodos` (B2), se usan esos. Si no, cada nodo va al primer sector
    cuyo polígono lo contiene, o al de centro más cercano si no cae en ninguno, para
    que el total se conserve.
    """
    totales = {s['id']: 0.0 for s in sectores}
    con_nodos = {s['id']: set(s['nodos']) for s in sectores if s.get('nodos')}
    poligonos = [(s['id'], wkt.loads(s['polygon'])) for s in sectores
                 if s['id'] not in con_nodos and s.get('polygon')]
    for nodo, personas in pob_nodos.items():
        sid = next((k for k, ns in con_nodos.items() if nodo in ns), None)
        if sid is None and poligonos:
            p = Point(grafo.nodes[nodo]['x'], grafo.nodes[nodo]['y'])
            sid = next((k for k, poly in poligonos if poly.covers(p)), None)
            if sid is None:
                sid = min(sectores, key=lambda s: (s['centro'][0] - p.y) ** 2 + (s['centro'][1] - p.x) ** 2)['id']
        if sid is not None:
            totales[sid] += personas
    return totales


def definir_sectores(bbox=BBOX):
    """Cuadrantes del bbox: NE, NW, SE, SW. Población placeholder."""
    LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = bbox
    mid_lat = (LAT_MIN + LAT_MAX) / 2
    mid_lon = (LON_MIN + LON_MAX) / 2
    cuadrantes = [
        ('NE', 'Nordeste', mid_lat, LAT_MAX, mid_lon, LON_MAX),
        ('NW', 'Noroeste', mid_lat, LAT_MAX, LON_MIN, mid_lon),
        ('SE', 'Sudeste', LAT_MIN, mid_lat, mid_lon, LON_MAX),
        ('SW', 'Sudoeste', LAT_MIN, mid_lat, LON_MIN, mid_lon),
    ]
    sectores = []
    for sid, nombre, lat_min, lat_max, lon_min, lon_max in cuadrantes:
        sectores.append({
            'id': sid,
            'nombre': nombre,
            'bbox': [lat_min, lat_max, lon_min, lon_max],
            'centro': [(lat_min + lat_max) / 2, (lon_min + lon_max) / 2],
            'poblacion': POBLACION_SECTOR,
            'polygon': box(lon_min, lat_min, lon_max, lat_max).wkt,
        })
    return sectores


def definir_destinos(bbox=BBOX):
    """3 destinos seguros: norte, sur y este del bbox."""
    LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = bbox
    mid_lat = (LAT_MIN + LAT_MAX) / 2
    mid_lon = (LON_MIN + LON_MAX) / 2
    return [
        {'id': 'norte', 'nombre': 'Destino Norte', 'lat': LAT_MAX - 0.0015,
         'lon': mid_lon, 'capacidad': CAPACIDAD_DESTINO},
        {'id': 'sur', 'nombre': 'Destino Sur', 'lat': LAT_MIN + 0.0015,
         'lon': mid_lon, 'capacidad': CAPACIDAD_DESTINO},
        {'id': 'este', 'nombre': 'Destino Este', 'lat': mid_lat,
         'lon': LON_MAX - 0.0015, 'capacidad': CAPACIDAD_DESTINO},
    ]


def construir_gemelo(data_dir='data', zona=ZONA_DEFAULT, poblacion=None, area=AREA_DEFAULT,
                     destinos=DESTINOS_DEFAULT, sectores_manual=SECTORES_DEFAULT,
                     n_sectores=N_SECTORES, m2_por_persona=None, red_vial=None,
                     amenaza=AMENAZA_DEFAULT, margen_amenaza_m=100):
    """Carga ambos grafos, define sectores/destinos y guarda data/gemelo.json.

    - Población (B3): `poblacion` (por defecto `<data_dir>/poblacion_2017.geojson`) se asigna a
      los nodos a pie y se guarda en `<data_dir>/poblacion_nodos.json`. Sin ese archivo, cada
      nodo dentro de la zona pesa 1 y cada sector queda con POBLACION_SECTOR (aviso).
    - Destinos (B2): los de `destinos` (GeoJSON) con capacidad = area_m2 / m2_por_persona; si
      no existe, los 3 del bbox. Sumideros desde el área del grafo (`area`), si existe.
    - Sectores (B2): `sectores_manual` si existe; si no, automáticos por salida del cerro
      (necesita la zona). Sin zona, los cuadrantes del bbox de siempre.
    - Pendiente (B4): si los GraphML traen elevación, los tiempos la consideran, salvo que
      `red_vial` (grupo del escenario) traiga `efecto_pendiente: False`.
    - Amenaza: los sumideros dentro de `amenaza` (GeoJSON) o a menos de `margen_amenaza_m`
      se descartan (el mismo margen de calor que cierra las calles); `None` no descarta.
    """
    from src.config.escenario import Escenario

    data_dir = Path(data_dir)
    poblacion = Path(poblacion) if poblacion else data_dir / POBLACION_ARCHIVO
    if m2_por_persona is None:
        m2_por_persona = Escenario._defaults_poblacion()['m2_por_persona_destino']
    bbox = bbox_zona(zona)
    LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = bbox
    zona_geom = geometria_zona(zona)
    G_autos = cargar_grafo(data_dir / 'grafo_autos.graphml', 'autos', red_vial=red_vial)
    G_pie = cargar_grafo(data_dir / 'grafo_a_pie.graphml', 'a_pie', red_vial=red_vial)

    # población por nodo
    if poblacion.exists():
        fuente = json.loads(poblacion.read_text(encoding='utf-8')).get('fuente', 'censo_2017')
        pob_nodos, n_unidades = poblacion_nodos(leer_unidades(poblacion), G_pie, zona_geom)
        (data_dir / 'poblacion_nodos.json').write_text(
            json.dumps({str(n): round(p, 3) for n, p in pob_nodos.items()}), encoding='utf-8')
        info_poblacion = {'fuente': fuente, 'archivo': poblacion.name, 'unidades': n_unidades,
                          'total': int(round(sum(pob_nodos.values())))}
        pesos = pob_nodos
    else:
        print(f'AVISO: no existe {poblacion}; cada sector queda con {POBLACION_SECTOR} personas '
              '(placeholder). Genera la población con scripts/poblacion_censo2017.py.', file=sys.stderr)
        info_poblacion = {'fuente': 'placeholder', 'archivo': None, 'unidades': 0, 'total': None}
        pob_nodos = None
        pesos = ({n: 1.0 for n, d in sectores_mod.nodos_dentro(G_pie, zona_geom).items() if d}
                 if zona_geom is not None else {})

    # destinos físicos y sumideros
    puntos = sectores_mod.leer_destinos(destinos, m2_por_persona)
    if puntos is None:
        puntos = [d | {'tipo': 'punto'} for d in definir_destinos(bbox)]
    area_geom = sectores_mod.leer_geojson(area)
    sumideros = (sectores_mod.calcular_sumideros(G_autos, area_geom, zona_geom)
                 if area_geom is not None and zona_geom is not None else [])
    amenaza_geom = sectores_mod.leer_geojson(amenaza) if amenaza else None
    if amenaza_geom is not None:
        from src.amenaza.aluvion import a_metros
        amenaza_m = a_metros(amenaza_geom)
        sumideros = [s for s in sumideros
                     if amenaza_m.distance(a_metros(Point(s['lon'], s['lat']))) > margen_amenaza_m]
    todos_destinos = puntos + sumideros

    # sectores
    salidas = []
    sectores = sectores_mod.sectores_manuales(sectores_manual, G_pie, pesos) if pesos else None
    if sectores:
        origen_sectores = 'manual'
    elif zona_geom is not None and pesos:
        sectores, salidas = sectores_mod.sectorizar(G_pie, zona_geom, pesos, todos_destinos, n_sectores)
        origen_sectores = 'automatico'
    else:
        sectores = definir_sectores(bbox)
        origen_sectores = 'cuadrantes'
        if pob_nodos is not None:
            por_sector = poblacion_por_sector(sectores, pob_nodos, G_pie)
            for s in sectores:
                s['poblacion_exacta'] = por_sector[s['id']]
    for s in sectores:
        exacta = s.pop('poblacion_exacta', None)
        s['poblacion'] = int(round(exacta)) if pob_nodos is not None and exacta is not None else POBLACION_SECTOR
    if info_poblacion['total'] is None:
        info_poblacion['total'] = POBLACION_SECTOR * len(sectores)

    def info(G, modo):
        ped = sum(1 for _, _, d in G.edges(data=True) if d.get('pedestrian_only'))
        return {
            'modo': modo,
            'nodos': G.number_of_nodes(),
            'aristas': G.number_of_edges(),
            'aristas_solo_pie': ped,
            'pendiente': G.graph.get('pendiente', False),
            'fuente': f'data/grafo_{"autos" if modo == "autos" else "a_pie"}.graphml',
        }

    gemelo = {
        'version': '1.1.0',
        'fecha': str(date.today()),
        'bbox': {'lat_min': LAT_MIN, 'lat_max': LAT_MAX,
                 'lon_min': LON_MIN, 'lon_max': LON_MAX},
        'sectores': sectores,
        'sectores_origen': origen_sectores,
        'destinos': todos_destinos,
        'salidas_cerro': salidas,
        'poblacion': info_poblacion,
        'grafo': {'autos': info(G_autos, 'autos'), 'a_pie': info(G_pie, 'a_pie')},
    }

    out = data_dir / 'gemelo.json'
    out.write_text(json.dumps(gemelo, indent=2, ensure_ascii=False, default=_json_default), encoding='utf-8')
    return gemelo, G_autos, G_pie


def _json_default(o):
    import numpy as np
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    raise TypeError(f'no serializable: {type(o)}')


if __name__ == '__main__':
    gemelo, G_autos, G_pie = construir_gemelo()
    print(f'gemelo guardado en data/gemelo.json')
    print(f'autos: {G_autos.number_of_nodes()} nodos, {G_autos.number_of_edges()} aristas')
    print(f'a pie: {G_pie.number_of_nodes()} nodos, {G_pie.number_of_edges()} aristas')
    tipos = [d.get('tipo', 'punto') for d in gemelo['destinos']]
    print(f'sectores ({gemelo["sectores_origen"]}): {len(gemelo["sectores"])}; destinos: '
          f'{tipos.count("punto")} físicos y {tipos.count("sumidero")} sumideros')
    print(f'población ({gemelo["poblacion"]["fuente"]}): '
          + ', '.join(f'{s["id"]} {s["poblacion"]}' for s in gemelo['sectores']))
