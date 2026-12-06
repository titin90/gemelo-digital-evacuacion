"""Tests de B3: asignación de población a nodos, suma por sector y normalización del censo."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

import networkx as nx
import pytest
from shapely.geometry import Polygon, box

from src.gemelo.grafo import definir_sectores, poblacion_nodos, poblacion_por_sector
from src.poblacion.asignar import asignar_a_nodos

# A 1e-4° de lat ≈ 11 m y de lon ≈ 9,3 m a esta latitud
MANZANA = box(-71.4950, -33.0300, -71.4945, -33.0296)  # ≈ 47 × 44 m
EDIFICIO = box(-71.49005, -33.02505, -71.48995, -33.02495)  # ≈ 9 × 11 m


def _grafo():
    G = nx.MultiDiGraph()
    G.add_node('A', x=-71.4950, y=-33.0300)   # esquina de la manzana
    G.add_node('B', x=-71.4945, y=-33.0296)   # esquina opuesta
    G.add_node('C', x=-71.4930, y=-33.0300)   # a ~190 m de la manzana
    G.add_node('D', x=-71.4890, y=-33.0250)   # a ~90 m del edificio
    G.add_node('E', x=-71.4870, y=-33.0250)   # más lejos del edificio
    return G


def test_manzana_con_dos_nodos_en_el_borde_mitad_cada_uno():
    r = asignar_a_nodos([(MANZANA, 100)], _grafo())
    assert r == pytest.approx({'A': 50, 'B': 50})


def test_edificio_sin_nodos_cerca_va_al_mas_cercano():
    r = asignar_a_nodos([(EDIFICIO, 3.1)], _grafo())
    assert r == pytest.approx({'D': 3.1})


def test_total_se_conserva_y_unidades_vacias_se_ignoran():
    unidades = [(MANZANA, 100), (EDIFICIO, 7), (MANZANA, 0)]
    r = asignar_a_nodos(unidades, _grafo())
    assert sum(r.values()) == pytest.approx(107)


def test_radio_configurable():
    # con 200 m, el nodo C también queda cerca de la manzana
    r = asignar_a_nodos([(MANZANA, 90)], _grafo(), radio_m=200)
    assert r == pytest.approx({'A': 30, 'B': 30, 'C': 30})


def test_poblacion_nodos_filtra_por_zona():
    zona = box(-71.4960, -33.0310, -71.4935, -33.0290)  # contiene la manzana, no el edificio
    r, n = poblacion_nodos([(MANZANA, 100), (EDIFICIO, 7)], _grafo(), zona)
    assert n == 1
    assert sum(r.values()) == pytest.approx(100)


def test_poblacion_por_sector_poligonos_y_nodos():
    G = _grafo()
    bbox = (-33.0310, -33.0240, -71.4960, -71.4860)  # lat_min, lat_max, lon_min, lon_max
    sectores = definir_sectores(bbox)  # NE, NW, SE, SW
    pob = {'A': 10, 'C': 5, 'D': 1}
    G.add_node('F', x=-71.4800, y=-33.0200)  # fuera de todos los sectores
    pob['F'] = 2
    tot = poblacion_por_sector(sectores, pob, G)
    assert sum(tot.values()) == pytest.approx(18)  # el total se conserva
    assert tot['SW'] == pytest.approx(15)  # A y C
    assert tot['NE'] == pytest.approx(3)   # D, y F por centro más cercano
    # un sector con `nodos` (B2) usa esos nodos y no su polígono
    sectores[0]['nodos'] = ['A']
    tot = poblacion_por_sector(sectores, pob, G)
    assert tot['NE'] == pytest.approx(13) and tot['SW'] == pytest.approx(5)


def test_censo_normaliza_coordenadas_y_filtra_por_area():
    from poblacion_censo2017 import a_unidades
    coords = [[-71.4950, -33.0300, 0, None], [-71.4945, -33.0300, 0, None],
              [-71.4945, -33.0296, 0, None], [-71.4950, -33.0296, 0, None], [-71.4950, -33.0300, 0, None]]
    lejos = [[x + 0.1, y, z, m] for x, y, z, m in coords]
    feats = [
        {'type': 'Feature', 'properties': {'MANZENT': 1, 'COMUNA': 'VIÑA DEL MAR', 'TOTAL_PERSONAS': 40,
                                           'TOTAL_VIVIENDAS': 12, 'VIV_TIPO_MEDIAGUA': 1},
         'geometry': {'type': 'Polygon', 'coordinates': [coords]}},
        {'type': 'Feature', 'properties': {'MANZENT': 2, 'TOTAL_PERSONAS': None},
         'geometry': {'type': 'Polygon', 'coordinates': [lejos]}},
    ]
    out = a_unidades(feats, box(-71.50, -33.04, -71.49, -33.02))
    assert len(out) == 1
    p = out[0]['properties']
    assert p == {'manzent': 1, 'comuna': 'VIÑA DEL MAR', 'personas': 40, 'viviendas': 12, 'mediaguas': 1}
    assert all(len(c) == 2 for c in out[0]['geometry']['coordinates'][0])
