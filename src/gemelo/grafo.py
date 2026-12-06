"""Gemelo de la red vial: carga, atributos por tramo/nodo, sectores y destinos."""
import json
from datetime import date
from pathlib import Path

import networkx as nx
import osmnx as ox
from shapely.geometry import box, shape
from shapely.ops import unary_union

REPO_ROOT = Path(__file__).resolve().parents[2]
ZONA_DEFAULT = REPO_ROOT / 'insumos' / 'zona_evacuacion.geojson'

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


def tipo_highway(valor):
    if isinstance(valor, list):
        valor = valor[0] if valor else '?'
    return valor or '?'


def preparar_grafo(G, modo):
    """Añade lat/lon, tipo, tiempo y capacidad a cada arista de un MultiDiGraph ya
    cargado y devuelve el DiGraph simplificado (ver _simplificar).

    modo: 'autos' o 'a_pie'. En 'autos' las vías solo peatonales se marcan
    con pedestrian_only=True (no son transitables por autos).
    """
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
    return _simplificar(G, modo)


def cargar_grafo(path, modo):
    """Carga el grafo desde path (GraphML de OSMnx) y devuelve el DiGraph
    simplificado con atributos de tiempo, capacidad y tipo.

    modo: 'autos' o 'a_pie'. En 'autos' las vías solo peatonales se marcan
    con pedestrian_only=True (no son transitables por autos).
    """
    G = ox.load_graphml(str(path))
    if G.number_of_nodes() == 0:
        raise ValueError(f'grafo vacío: {path}')
    return preparar_grafo(G, modo)


def bbox_zona(path=ZONA_DEFAULT):
    """(lat_min, lat_max, lon_min, lon_max) de la zona de evacuación.

    Si el archivo no existe (o es None), devuelve el BBOX fijo de El Olivar.
    """
    if path is None or not Path(path).exists():
        return BBOX
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    feats = data['features'] if data.get('type') == 'FeatureCollection' else [data]
    geoms = [shape(f.get('geometry', f)) for f in feats]
    lon_min, lat_min, lon_max, lat_max = unary_union(geoms).bounds
    return (lat_min, lat_max, lon_min, lon_max)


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


def construir_gemelo(data_dir='data', zona=ZONA_DEFAULT):
    """Carga ambos grafos, define sectores/destinos y guarda data/gemelo.json.

    El bbox de sectores y destinos sale de `zona` (GeoJSON) si existe; si no, del BBOX fijo.
    """
    data_dir = Path(data_dir)
    bbox = bbox_zona(zona)
    LAT_MIN, LAT_MAX, LON_MIN, LON_MAX = bbox
    G_autos = cargar_grafo(data_dir / 'grafo_autos.graphml', 'autos')
    G_pie = cargar_grafo(data_dir / 'grafo_a_pie.graphml', 'a_pie')

    sectores = definir_sectores(bbox)
    destinos = definir_destinos(bbox)

    def info(G, modo):
        ped = sum(1 for _, _, d in G.edges(data=True) if d.get('pedestrian_only'))
        return {
            'modo': modo,
            'nodos': G.number_of_nodes(),
            'aristas': G.number_of_edges(),
            'aristas_solo_pie': ped,
            'fuente': f'data/grafo_{"autos" if modo == "autos" else "a_pie"}.graphml',
        }

    gemelo = {
        'version': '1.0.0',
        'fecha': str(date.today()),
        'bbox': {'lat_min': LAT_MIN, 'lat_max': LAT_MAX,
                 'lon_min': LON_MIN, 'lon_max': LON_MAX},
        'sectores': sectores,
        'destinos': destinos,
        'grafo': {'autos': info(G_autos, 'autos'), 'a_pie': info(G_pie, 'a_pie')},
    }

    out = data_dir / 'gemelo.json'
    out.write_text(json.dumps(gemelo, indent=2, ensure_ascii=False), encoding='utf-8')
    return gemelo, G_autos, G_pie


if __name__ == '__main__':
    gemelo, G_autos, G_pie = construir_gemelo()
    print(f'gemelo guardado en data/gemelo.json')
    print(f'autos: {G_autos.number_of_nodes()} nodos, {G_autos.number_of_edges()} aristas')
    print(f'a pie: {G_pie.number_of_nodes()} nodos, {G_pie.number_of_edges()} aristas')
    print(f'sector/destino: {len(gemelo["sectores"])} sectores, {len(gemelo["destinos"])} destinos')
