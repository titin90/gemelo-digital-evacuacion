"""Visor: serie minuto a minuto y datos del mapa animado."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import networkx as nx

from src.simulacion.simulador import simular
from src.visor.mapa import datos_visor, html_visor
from src.visor.registro import simular_registrado


def _grafo():
    G = nx.MultiDiGraph()
    for n, (x, y) in {'a': (-71.50, -33.03), 'b': (-71.49, -33.03), 'c': (-71.48, -33.03)}.items():
        G.add_node(n, x=x, y=y)
    G.add_edge('a', 'b', key=0, length=800.0, highway='residential', lanes=1)
    G.add_edge('b', 'c', key=0, length=800.0, highway='residential', lanes=1)
    return G


def _catalogo():
    return {
        'sectores': {'s1': {'poblacion': 500}},
        'rutas': [{'id': 'r1', 'sector': 's1', 'destino': 'd1', 'modo': 'pie',
                   'tramos': ['a-b-0', 'b-c-0'], 'tiempo_libre': 20.0}],
    }


PARAMS = {'hora_alerta': '18:00', 'pct_sale_antes': 0.0, 'pct_no_sale': 0.0, 'pct_obedece': 1.0,
          'proporcion_auto_pie': 0.0, 'duracion': 90, 'paso': 1}
CIERRES = [{'edge': 'b-c-0', 'closes_at': '2024-02-02T18:40:00-03:00'}]


def test_serie_calza_con_el_simulador():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    base = simular(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    con = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    assert con['personas_evacuadas_por_sector'] == base['personas_evacuadas_por_sector']
    assert con['personas_en_riesgo_por_sector'] == base['personas_en_riesgo_por_sector']
    serie = con['serie']
    assert serie[-1]['t'] == 90
    ts = [f['t'] for f in serie]
    assert ts == sorted(ts) and len(set(ts)) == len(ts)
    assert any(f['ocupacion'] for f in serie)
    ev = [f['evacuados'] for f in serie]
    assert ev == sorted(ev)


def test_datos_del_mapa():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    gemelo = {
        'bbox': {'lat_min': -33.04, 'lat_max': -33.02, 'lon_min': -71.51, 'lon_max': -71.47},
        'sectores': [{'id': 's1', 'nombre': 'Uno', 'poblacion': 500,
                      'polygon': 'POLYGON ((-71.51 -33.04, -71.47 -33.04, -71.47 -33.02, -71.51 -33.02, -71.51 -33.04))'}],
        'destinos': [{'id': 'd1', 'nombre': 'Plaza', 'lat': -33.03, 'lon': -71.48, 'capacidad': 1000}],
    }
    iso = {'features': [{'type': 'Feature', 'properties': {'hora': '2024-02-02T18:30:00-03:00'},
                         'geometry': {'type': 'Polygon', 'coordinates': [[[-71.49, -33.04], [-71.47, -33.04],
                                                                          [-71.47, -33.02], [-71.49, -33.04]]]}}]}
    d = datos_visor(gemelo, grafos, res, CIERRES, iso, '18:00')
    assert len(d['tramos']) == 2
    assert list(d['cierre'].values()) == [40.0]
    assert d['frentes'][0]['t'] == 30.0
    assert len(d['cuadros']) == len(res['serie'])
    html = html_visor(d)
    assert '/*__DATOS__*/' not in html
    assert json.dumps(d['alerta']) in html
