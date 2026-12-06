"""Visor: serie minuto a minuto y datos del mapa animado."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import networkx as nx
import pytest

from src.simulacion.simulador import Simulador, simular
from src.visor.mapa import _Tramos, datos_visor, html_visor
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
    # la línea de tiempo termina poco después del resultado final: es un prefijo de la serie
    ts = [c['t'] for c in d['cuadros']]
    assert ts and ts == [f['t'] for f in res['serie']][:len(ts)]
    assert ts[-1] >= max(e['t'] for e in d['eventos'])
    html = html_visor(d)
    assert '/*__DATOS__*/' not in html
    assert json.dumps(d['alerta']) in html


def _gemelo():
    return {
        'bbox': {'lat_min': -33.04, 'lat_max': -33.02, 'lon_min': -71.51, 'lon_max': -71.47},
        'sectores': [{'id': 's1', 'nombre': 'Uno', 'poblacion': 500,
                      'polygon': 'POLYGON ((-71.51 -33.04, -71.47 -33.04, -71.47 -33.02, -71.51 -33.02, -71.51 -33.04))'}],
        'destinos': [{'id': 'd1', 'nombre': 'Plaza', 'lat': -33.03, 'lon': -71.48, 'capacidad': 1000}],
    }


def test_flujo_cuadra_con_la_ocupacion():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    for fila in res['serie']:
        flujo = fila.get('flujo', [])
        total = sum(et + ec for _, _, et, ec in flujo)
        assert abs(total - fila['en_camino']) <= 1
        for edge_id, modo, et, ec in flujo:
            assert modo == 'pie'
            assert edge_id in {'a-b-0', 'b-c-0'}


def test_tiempos_de_tramo():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    sim = Simulador(grafos, _catalogo(), CIERRES, PARAMS)
    assert res['tiempos_tramo']['a-b-0']['pie'] == sim._t('a-b-0', 'pie')
    assert res['tiempos_tramo']['a-b-0']['pie'] > 0


def test_sentido_de_los_tramos():
    G = nx.MultiDiGraph()
    for n, (x, y) in {'a': (-71.50, -33.03), 'b': (-71.49, -33.03), 'c': (-71.48, -33.03)}.items():
        G.add_node(n, x=x, y=y)
    G.add_edge('a', 'b', key=0, length=800.0, highway='residential', lanes=1)
    G.add_edge('b', 'a', key=0, length=800.0, highway='residential', lanes=1)
    tramos = _Tramos({'auto': G, 'pie': G})
    assert tramos.id('a-b-0') == tramos.id('b-a-0')
    assert tramos.sentido('a-b-0') == 1
    assert tramos.sentido('b-a-0') == -1


def test_datos_del_mapa_con_fl_y_tt():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    d = datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00')
    assert set(d['tt'].keys()) == {'0|pie', '1|pie'}
    assert all(v > 0 for v in d['tt'].values())
    for c in d['cuadros']:
        for i, sentido, modo, et, ec in c['fl']:
            assert sentido == 1
            assert modo == 'pie'


def test_javascript_valido():
    import os
    import re
    import shutil
    import subprocess
    import tempfile

    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    d = datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00')
    html = html_visor(d)
    m = re.search(r'<script>([\s\S]*?)</script>', html)
    assert m
    if shutil.which('node') is None:
        pytest.skip('node no disponible')
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
        f.write(m.group(1))
        path = f.name
    try:
        subprocess.run(['node', '--check', path], check=True, capture_output=True)
    finally:
        os.unlink(path)


def test_puntos_y_eventos_del_relato():
    from src.visor.mapa import _eventos
    gemelo = {'sectores': [{'id': 'S1', 'nombre': 'Sur · salida por A',
                            'polygon': 'POLYGON ((0 0, 1 0, 1 1, 0 1, 0 0))'}]}
    grupos = [{'id': 'S1', 'sector': 'S1', 'campamento': False, 'n': 10, 'total': 100}]
    cuadros = [{'t': float(t), 'ev': ev, 'ri': ri, 'ca': ca, 'sg': [[ev, ri, ca]]}
               for t, ev, ri, ca in ((-2, 0, 0, 0), (0, 0, 0, 10), (5, 30, 10, 40), (10, 60, 20, 0), (15, 60, 20, 0))]
    ev = _eventos(gemelo, cuadros, grupos, [], {}, 'el fuego', 100)
    tipos = [e['tipo'] for e in ev]
    assert tipos[0] == 'alerta' and tipos[-1] == 'final'
    assert [e['t'] for e in ev] == sorted(e['t'] for e in ev)
    final = ev[-1]
    assert final['t'] == 10.0  # cuando las cifras dejan de cambiar
    assert '60 personas a salvo' in final['texto'] and '20 en riesgo' in final['texto']
