"""Tests de B2: salidas del cerro, sectores por salida, fusión/división, destinos y sumideros."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import networkx as nx
import pytest
from shapely.geometry import box

from src.gemelo import sectores as S

LON0, LAT0, D = -71.49, -33.03, 0.001  # D ≈ 93 m en lon y 111 m en lat
ZONA = box(LON0 - 1.5 * D, LAT0 - 1.5 * D, LON0 + 1.5 * D, LAT0 + 1.5 * D)
AREA = box(LON0 - 5.5 * D, LAT0 - 5.5 * D, LON0 + 5.5 * D, LAT0 + 5.5 * D)  # extremos de las cadenas a ~50 m del borde


def _nodo(i, j):
    return 1000 + 100 * (i + 10) + (j + 10)


def _add(G, a, b, t, hw='residential', name=''):
    G.add_edge(a, b, time=t, highway=hw, name=name)
    G.add_edge(b, a, time=t, highway=hw, name=name)


def _grafo():
    """Zona de 3×3 nodos y 3 salidas (norte, este, sur) con cadenas hacia afuera.

    Costos hasta cada destino: N = 10·dist + 30, E = 10·dist + 25, S = 10·dist + 20, con
    dist la distancia en la grilla a la salida (0,1), (1,0) o (0,-1). Resultado esperado:
      N: (-1,1), (0,1)    E: (1,1), (1,0)    S: los otros 5
    """
    G = nx.DiGraph()
    for i in range(-5, 6):
        for j in range(-5, 6):
            G.add_node(_nodo(i, j), x=LON0 + i * D, y=LAT0 + j * D)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            if i < 1:
                _add(G, _nodo(i, j), _nodo(i + 1, j), 10)
            if j < 1:
                _add(G, _nodo(i, j), _nodo(i, j + 1), 10)
    # cadenas de salida: costo total 30 (N), 25 (E), 20 (S) hasta el destino
    _add(G, _nodo(0, 1), _nodo(0, 2), 10, 'primary', 'Av. Norte')
    _add(G, _nodo(0, 2), _nodo(0, 5), 20, 'primary', 'Av. Norte')
    _add(G, _nodo(1, 0), _nodo(2, 0), 10, 'residential', 'Calle Este')
    _add(G, _nodo(2, 0), _nodo(5, 0), 15, 'residential', 'Calle Este')
    _add(G, _nodo(0, -1), _nodo(0, -2), 10, 'tertiary', 'Av. Sur')
    _add(G, _nodo(0, -2), _nodo(0, -5), 10, 'tertiary', 'Av. Sur')
    # las vías siguen hasta afuera del área del grafo (estrategia de vías completas de B1)
    for nodo, (i, j), extremo, hw, nombre in [(9101, (0, 6), (0, 5), 'primary', 'Av. Norte'),
                                              (9102, (6, 0), (5, 0), 'residential', 'Calle Este'),
                                              (9103, (0, -6), (0, -5), 'tertiary', 'Av. Sur')]:
        G.add_node(nodo, x=LON0 + i * D, y=LAT0 + j * D)
        _add(G, _nodo(*extremo), nodo, 10, hw, nombre)
    G.remove_nodes_from([n for n in list(G.nodes) if G.degree(n) == 0])
    return G


DESTINOS = [{'id': 'n', 'lat': LAT0 + 5 * D, 'lon': LON0},
            {'id': 'e', 'lat': LAT0, 'lon': LON0 + 5 * D},
            {'id': 's', 'lat': LAT0 - 5 * D, 'lon': LON0}]
DENTRO = [_nodo(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)]


def _asignacion(G):
    dentro = S.nodos_dentro(G, ZONA)
    salidas = S.salidas_del_cerro(G, dentro)
    destinos = {S.nodo_mas_cercano(G, d['lon'], d['lat']) for d in DESTINOS}
    return S.asignar_salidas(G, {n: 1 for n in DENTRO}, destinos, dentro, salidas), salidas


def test_salidas_del_cerro():
    _, salidas = _asignacion(_grafo())
    assert salidas == {_nodo(0, 1): 'Av. Norte', _nodo(1, 0): 'Calle Este', _nodo(0, -1): 'Av. Sur'}


def test_asignacion_de_nodos_a_salidas():
    asig, _ = _asignacion(_grafo())
    esperado = {_nodo(-1, 1): (0, 1), _nodo(0, 1): (0, 1), _nodo(1, 1): (1, 0), _nodo(1, 0): (1, 0)}
    for n in DENTRO:
        assert asig[n] == _nodo(*esperado.get(n, (0, -1))), n


def test_fusion_hasta_n_sectores():
    G = _grafo()
    asig, _ = _asignacion(G)
    pesos = {n: 1.0 for n in DENTRO}
    pesos[_nodo(1, 1)] = pesos[_nodo(1, 0)] = 2.0  # E = 4, N = 2, S = 5
    grupos = S.agrupar_sectores(G, asig, pesos, n_sectores=2)
    assert len(grupos) == 2
    # N (el menos poblado) se junta con E, su salida más cercana
    norte_este = next(g for g in grupos if _nodo(0, 1) in g['nodos'])
    assert norte_este['nodos'] == {_nodo(-1, 1), _nodo(0, 1), _nodo(1, 1), _nodo(1, 0)}
    assert sum(len(g['nodos']) for g in grupos) == 9


def test_division_si_faltan_sectores():
    G = _grafo()
    asig, _ = _asignacion(G)
    pesos = {n: 1.0 for n in DENTRO}
    grupos = S.agrupar_sectores(G, asig, pesos, n_sectores=4)
    assert len(grupos) == 4
    tamanos = sorted(len(g['nodos']) for g in grupos)
    assert tamanos == [2, 2, 2, 3]  # el sector sur (5 nodos) se parte en 2 y 3
    assert set().union(*(g['nodos'] for g in grupos)) == set(DENTRO)


def test_sectorizar_formato_i2():
    G = _grafo()
    pesos = {n: 1.0 for n in DENTRO}
    sectores, salidas = S.sectorizar(G, ZONA, pesos, DESTINOS, n_sectores=3)
    assert len(sectores) == 3 and len(salidas) == 3
    ids = {s['id'] for s in sectores}
    assert ids == {'N', 'E', 'S'}
    sur = next(s for s in sectores if s['id'] == 'S')
    assert len(sur['nodos']) == 5 and sur['poblacion_exacta'] == 5
    assert sur['salida']['calle'] == 'Av. Sur' and 'Av. Sur' in sur['nombre']
    assert sur['centro'][0] < LAT0 + 1e-9  # centro en un nodo del sector, al sur
    for s in sectores:
        assert s['polygon'].startswith('POLYGON')
        assert {'id', 'nombre', 'centro', 'bbox', 'nodos'} <= set(s)


def test_sumideros_en_vias_principales_que_salen():
    G = _grafo()
    # otra tertiary que sale al sur a ~93 m de la Av. Sur: se agrupa con ella
    G.add_node(_nodo(1, -5), x=LON0 + D, y=LAT0 - 5 * D)
    G.add_node(9105, x=LON0 + D, y=LAT0 - 6 * D)
    _add(G, _nodo(0, -5), _nodo(1, -5), 10, 'tertiary', 'Pasaje')
    _add(G, _nodo(1, -5), 9105, 10, 'tertiary', 'Pasaje')
    # primary de un solo sentido que ENTRA por el oeste: no es sumidero
    G.add_node(9104, x=LON0 - 6 * D, y=LAT0)
    G.add_node(_nodo(-5, 0), x=LON0 - 5 * D, y=LAT0)
    G.add_edge(9104, _nodo(-5, 0), time=10, highway='primary', name='Av. Entrada')
    G.add_edge(_nodo(-5, 0), _nodo(-1, 0), time=40, highway='primary', name='Av. Entrada')
    sums = S.calcular_sumideros(G, AREA, ZONA)
    assert [(s['rumbo'], s['via']) for s in sums] == [('N', 'primary'), ('S', 'tertiary')]
    assert all(s['tipo'] == 'sumidero' and s['capacidad'] is None for s in sums)
    assert [s['id'] for s in sums] == ['sumidero_1', 'sumidero_2']


def test_destinos_capacidad_area_sobre_m2(tmp_path):
    p = tmp_path / 'destinos.geojson'
    p.write_text(json.dumps({'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [LON0, LAT0 + 4 * D]},
         'properties': {'id': 'cancha', 'tipo': 'punto', 'direccion': 'norte', 'area_m2': 3001}},
        {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [LON0 + 4 * D, LAT0]},
         'properties': {'id': 'plaza', 'tipo': 'punto', 'direccion': 'este'}}]}))
    d = {x['id']: x for x in S.leer_destinos(p, 2)}
    assert d['cancha']['capacidad'] == 1500 and d['cancha']['tipo'] == 'punto'
    assert d['plaza']['capacidad'] is None
    assert S.leer_destinos(tmp_path / 'no.geojson', 2) is None


def test_destinos_para_sector_dos_sumideros_mas_cercanos():
    destinos = [{'id': 'p1', 'tipo': 'punto', 'lat': LAT0, 'lon': LON0},
                {'id': 's_lejos', 'tipo': 'sumidero', 'lat': LAT0 + 9 * D, 'lon': LON0},
                {'id': 's_cerca', 'tipo': 'sumidero', 'lat': LAT0 + 1 * D, 'lon': LON0},
                {'id': 's_medio', 'tipo': 'sumidero', 'lat': LAT0 + 3 * D, 'lon': LON0}]
    elegidos = S.destinos_para_sector({'centro': [LAT0, LON0]}, destinos)
    assert [d['id'] for d in elegidos] == ['p1', 's_cerca', 's_medio']


def test_sectores_manuales(tmp_path):
    G = _grafo()
    p = tmp_path / 'sectores.geojson'
    oeste = box(LON0 - 1.6 * D, LAT0 - 1.6 * D, LON0 - 0.5 * D, LAT0 + 1.6 * D)
    p.write_text(json.dumps({'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'id': 'O', 'nombre': 'Oeste'}, 'geometry': oeste.__geo_interface__}]}))
    sectores = S.sectores_manuales(p, G, {n: 1.0 for n in DENTRO})
    assert len(sectores) == 1 and sectores[0]['id'] == 'O'
    assert set(sectores[0]['nodos']) == {_nodo(-1, j) for j in (-1, 0, 1)}
    assert S.sectores_manuales(tmp_path / 'no.geojson', G, {}) is None
