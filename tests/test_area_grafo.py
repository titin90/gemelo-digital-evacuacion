"""Tests de B1: área del grafo, filtro de vías completas, filtro por highway y bbox desde la zona."""
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

import networkx as nx
import pytest
from shapely.geometry import Polygon, box

import area_grafo
from build_grafo import DRIVE_TYPES, WALK_TYPES, filter_by_highway
from src.gemelo.grafo import BBOX, bbox_zona, definir_destinos, definir_sectores

# Zona sintética en forma de L (no convexa), cerca de El Olivar
ZONA = Polygon([(-71.500, -33.035), (-71.490, -33.035), (-71.490, -33.030),
                (-71.495, -33.030), (-71.495, -33.020), (-71.500, -33.020)])


def _escribir_zona(tmp_path, geom=ZONA):
    p = tmp_path / 'zona.geojson'
    p.write_text(json.dumps({'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {}, 'geometry': geom.__geo_interface__}]}))
    return p


def test_area_contiene_zona_y_buffer_1500(tmp_path):
    zona = area_grafo.leer_geometria(_escribir_zona(tmp_path))
    area = area_grafo.area_grafo(zona, 1500)
    assert area.contains(zona)
    zm, am = area_grafo.a_metros(zona), area_grafo.a_metros(area)
    # el borde del área más cercano a la zona está a 1500 m...
    assert am.exterior.distance(zm) == pytest.approx(1500, abs=1)
    # ...y ningún vértice del borde está más lejos que 1500 m
    from shapely.geometry import Point
    lejos = max(zm.distance(Point(c)) for c in am.exterior.coords)
    assert lejos == pytest.approx(1500, abs=1)


def test_area_grafo_cli_guarda_lonlat(tmp_path):
    zona_path = _escribir_zona(tmp_path)
    salida = tmp_path / 'area.geojson'
    area_grafo.main(['--zona', str(zona_path), '--salida', str(salida)])
    fc = json.loads(salida.read_text())
    assert fc['features'][0]['properties']['buffer_m'] == 1500
    x0, y0, x1, y1 = area_grafo.leer_geometria(salida).bounds
    assert -72 < x0 < x1 < -71 and -34 < y0 < y1 < -33  # sigue en lon/lat


OSM_MINIMO = """<?xml version='1.0' encoding='UTF-8'?>
<osm version="0.6" generator="test">
  <node id="1" version="1" lat="-33.030" lon="-71.495"/>
  <node id="2" version="1" lat="-33.030" lon="-71.470"/>
  <node id="3" version="1" lat="-33.010" lon="-71.470"/>
  <node id="4" version="1" lat="-33.010" lon="-71.460"/>
  <node id="5" version="1" lat="-33.031" lon="-71.496"/>
  <node id="6" version="1" lat="-33.031" lon="-71.495"/>
  <way id="10" version="1"><nd ref="1"/><nd ref="2"/><tag k="highway" v="residential"/></way>
  <way id="20" version="1"><nd ref="3"/><nd ref="4"/><tag k="highway" v="residential"/></way>
  <way id="30" version="1"><nd ref="1"/><nd ref="5"/><tag k="highway" v="footway"/></way>
  <way id="40" version="1"><nd ref="1"/><nd ref="5"/><nd ref="6"/><nd ref="1"/><tag k="leisure" v="pitch"/></way>
</osm>
"""


def test_filtro_vias_completas(tmp_path):
    pytest.importorskip('osmium')
    from filter_pbf import filtrar
    src = tmp_path / 'entrada.osm'
    src.write_text(OSM_MINIMO)
    out = tmp_path / 'salida.osm'
    area = box(-71.50, -33.035, -71.49, -33.025)  # contiene los nodos 1 y 5
    n_nodos, n_vias, n_dentro = filtrar(src, out, area)

    root = ET.parse(out).getroot()
    nodos = {n.get('id') for n in root.iter('node')}
    vias = {w.get('id'): [nd.get('ref') for nd in w.iter('nd')] for w in root.iter('way')}
    # la vía 10 cruza el borde: se conserva completa, con el nodo 2 de afuera
    assert vias['10'] == ['1', '2']
    assert {'1', '2'} <= nodos
    # la vía 30 está entera adentro; la 40 es cerrada (pyosmium arma áreas con ellas)
    assert '30' in vias and '40' in vias
    # la vía 20 está toda afuera: se descarta con sus nodos
    assert '20' not in vias and not {'3', '4'} & nodos
    assert (n_nodos, n_vias, n_dentro) == (4, 3, 3)


def test_filter_by_highway_no_arrastra_otros_tipos():
    G = nx.MultiDiGraph()
    G.add_edge(1, 2, highway='residential')
    G.add_edge(2, 1, highway='footway')  # entre dos nodos de calle, pero no es de autos
    G.add_edge(2, 3, highway=['steps', 'footway'])
    H = filter_by_highway(G, {'residential'})
    assert set(H.edges(keys=True)) == {(1, 2, 0)}
    assert set(H.nodes) == {1, 2}


def test_bbox_desde_zona(tmp_path):
    lat_min, lat_max, lon_min, lon_max = bbox_zona(_escribir_zona(tmp_path))
    assert (lat_min, lat_max, lon_min, lon_max) == pytest.approx((-33.035, -33.020, -71.500, -71.490))
    assert bbox_zona(tmp_path / 'no_existe.geojson') == BBOX
    bbox = (lat_min, lat_max, lon_min, lon_max)
    sectores = definir_sectores(bbox)
    assert sectores[0]['bbox'][1] == pytest.approx(lat_max)  # NE llega al norte de la zona
    destinos = {d['id']: d for d in definir_destinos(bbox)}
    assert destinos['este']['lon'] == pytest.approx(lon_max - 0.0015)


def test_a_pie_incluye_avenidas_y_no_autopistas():
    # sin avenidas, el grafo a pie del cerro se parte en ~100 componentes
    assert {'primary', 'secondary', 'tertiary'} <= WALK_TYPES
    assert not {'motorway', 'trunk'} & WALK_TYPES
    assert {'footway', 'steps', 'path'}.isdisjoint(DRIVE_TYPES)


def test_filter_by_highway_listas_exigen_todos_los_tipos():
    G = nx.MultiDiGraph()
    G.add_edge(1, 2, highway=['residential', 'footway'])  # tramo simplificado mixto
    G.add_edge(2, 3, highway=['tertiary', 'residential'])
    autos = filter_by_highway(G, DRIVE_TYPES)
    pie = filter_by_highway(G, WALK_TYPES)
    assert set(autos.edges(keys=True)) == {(2, 3, 0)}  # los autos no pasan por la parte peatonal
    assert set(pie.edges(keys=True)) == {(1, 2, 0), (2, 3, 0)}
