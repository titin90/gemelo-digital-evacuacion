"""Asignación de población a nodos de la red peatonal (P3-M2).

Cada manzana (o edificio) reparte sus personas en partes iguales entre los nodos a pie
a menos de `radio_m` metros de ella (de su borde o adentro). Si no hay ninguno, todo va
al nodo más cercano. La suma total se conserva.
"""
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import shape
from shapely.strtree import STRtree

RADIO_M = 15
CRS_METROS = 32719  # UTM 19S
_A_METROS = Transformer.from_crs(4326, CRS_METROS, always_xy=True)


def _a_metros(geom):
    def f(c):
        x, y = _A_METROS.transform(c[:, 0], c[:, 1])
        return np.column_stack([x, y])
    return shapely.transform(geom, f)


def leer_unidades(path):
    """GeoJSON de manzanas o edificios → lista de (geometría lon/lat, personas)."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    unidades = []
    for f in data.get('features', []):
        if f.get('geometry'):
            unidades.append((shape(f['geometry']), float((f.get('properties') or {}).get('personas') or 0)))
    return unidades


def asignar_a_nodos(unidades, grafo_pie, radio_m=RADIO_M):
    """unidades: iterable de (geometría lon/lat, personas). Devuelve {nodo: personas}.

    Los nodos del grafo deben tener `x` (lon) e `y` (lat), como los de OSMnx.
    """
    ids = list(grafo_pie.nodes)
    if not ids:
        raise ValueError('el grafo a pie no tiene nodos')
    lon = np.array([grafo_pie.nodes[n]['x'] for n in ids], dtype=float)
    lat = np.array([grafo_pie.nodes[n]['y'] for n in ids], dtype=float)
    x, y = _A_METROS.transform(lon, lat)
    tree = STRtree(shapely.points(x, y))

    resultado = defaultdict(float)
    for geom, personas in unidades:
        if not personas or geom is None or geom.is_empty:
            continue
        g = _a_metros(geom)
        cerca = tree.query(g, predicate='dwithin', distance=radio_m)
        if len(cerca) == 0:
            cerca = [int(tree.nearest(g))]
        parte = personas / len(cerca)
        for i in cerca:
            resultado[ids[i]] += parte
    return dict(resultado)
