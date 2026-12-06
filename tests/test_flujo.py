"""Tests del modelo de flujo (A0c): paquetes, tiempo de viaje y capacidad compartida."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import networkx as nx
import pytest

from src.simulacion.simulador import simular

P = {'proporcion_auto_pie': 1.0, 'pct_obedece': 1.0, 'pct_sale_antes': 0.0, 'pct_no_sale': 0.0,
     'distribucion_salida': 'uniforme', 'tiempo_salida': (0, 0.001), 'duracion': 60,
     'convergencia': {'activa': False}}


def _grafo(edges):
    """Grafo multigrafo con 'time' en segundos y 'capacidad' en personas/min."""
    G = nx.MultiDiGraph()
    for u, v, time, capacidad, length, lanes in edges:
        G.add_node(u)
        G.add_node(v)
        G.add_edge(u, v, key=0, time=time, capacidad=capacidad, length=length,
                   highway='residential', lanes=lanes)
    return G


def _catalogo(sector, poblacion, ruta_id, tramos, destino='d', modo='auto'):
    return {'sectores': {sector: {'poblacion': poblacion}},
            'rutas': [{'id': ruta_id, 'sector': sector, 'destino': destino, 'modo': modo,
                       'tramos': list(tramos), 'tiempo_libre': 2.0, 'capacidad_cuello': 10.0}]}


def _catalogo_dos(sector, poblacion, rutas):
    return {'sectores': {sector: {'poblacion': poblacion}},
            'rutas': [{'id': rid, 'sector': sector, 'destino': destino, 'modo': modo,
                       'tramos': list(tramos), 'tiempo_libre': 2.0, 'capacidad_cuello': 10.0}
                      for rid, destino, tramos, modo in rutas]}


def test_tiempo_de_viaje():
    G = _grafo([('o', 'v', 90.0, 1000, 100.0, 2), ('v', 'd', 90.0, 1000, 100.0, 2)])
    cat = _catalogo('s1', 10, 'r1', ['o-v-0', 'v-d-0'], 'd')
    res = simular(G, cat, [], P, semilla=1)
    assert res['tiempo_evacuacion'] == pytest.approx(3.0, abs=0.01)


def test_capacidad():
    G = _grafo([('o', 'd', 120.0, 10, 100.0, 1)])
    cat = _catalogo('s1', 100, 'r1', ['o-d-0'], 'd')
    res = simular(G, cat, [], P, semilla=1)
    assert res['tiempo_evacuacion'] == pytest.approx(11.0, abs=0.01)


def test_invariancia_a_los_grupos():
    for n in (1, 10, 40):
        G = _grafo([('o', 'd', 120.0, 10, 100.0, 1)])
        cat = _catalogo('s1', 100, 'r1', ['o-d-0'], 'd')
        res = simular(G, cat, [], {**P, 'cohortes_salida': n}, semilla=1)
        assert res['tiempo_evacuacion'] == pytest.approx(11.0, abs=0.01), f'cohortes={n}'


def test_capacidad_compartida_entre_sectores():
    G = _grafo([('a', 'c', 60.0, 1000, 100.0, 2), ('b', 'c', 60.0, 1000, 100.0, 2),
                ('c', 'd', 60.0, 10, 100.0, 2)])
    cat = {'sectores': {'s1': {'poblacion': 50}, 's2': {'poblacion': 50}},
           'rutas': [{'id': 'r1', 'sector': 's1', 'destino': 'd', 'modo': 'auto',
                      'tramos': ['a-c-0', 'c-d-0'], 'tiempo_libre': 2.0, 'capacidad_cuello': 10.0},
                     {'id': 'r2', 'sector': 's2', 'destino': 'd', 'modo': 'auto',
                      'tramos': ['b-c-0', 'c-d-0'], 'tiempo_libre': 2.0, 'capacidad_cuello': 10.0}]}
    res = simular(G, cat, [], P, semilla=1)
    assert res['tiempo_evacuacion'] == pytest.approx(11.0, abs=0.01)


def test_cierre_con_gente_en_el_tramo():
    G = _grafo([('o', 'd', 120.0, 10, 100.0, 1)])
    cat = _catalogo('s1', 100, 'r1', ['o-d-0'], 'd')
    res = simular(G, cat, [{'edge': 'o-d-0', 'closes_at': 5, 'reaches_at': 5}], P, semilla=1)
    assert res['personas_evacuadas_por_sector']['s1'] == pytest.approx(30.0)
    assert res['personas_en_riesgo_por_sector']['s1'] == pytest.approx(70.0)


def test_cierre_en_ambos_sentidos():
    G = _grafo([('o', 'd', 120.0, 10, 100.0, 1)])
    cat = _catalogo('s1', 100, 'r1', ['o-d-0'], 'd')
    res = simular(G, cat, [{'edge': 'd-o-0', 'closes_at': 5, 'reaches_at': 5}], P, semilla=1)
    assert res['personas_evacuadas_por_sector']['s1'] == pytest.approx(30.0)
    assert res['personas_en_riesgo_por_sector']['s1'] == pytest.approx(70.0)


def test_reruta_por_el_catalogo():
    G = _grafo([('o', 'v', 60.0, 1000, 100.0, 2), ('v', 'd1', 60.0, 1000, 100.0, 2),
                ('v', 'd2', 60.0, 1000, 100.0, 2)])
    cat = _catalogo_dos('s1', 100, [
        ('r1', 'd1', ['o-v-0', 'v-d1-0'], 'auto'),
        ('r2', 'd2', ['o-v-0', 'v-d2-0'], 'auto'),
    ])
    res = simular(G, cat, [{'edge': 'v-d1-0', 'closes_at': 1, 'reaches_at': 1}], P, semilla=1)
    assert res['personas_evacuadas_por_sector']['s1'] == pytest.approx(100.0)
    assert res['personas_en_riesgo_por_sector'].get('s1', 0.0) == pytest.approx(0.0)
    assert res['tiempo_evacuacion'] == pytest.approx(2.0, abs=0.01)


def test_reruta_por_el_grafo():
    G = _grafo([('o', 'v', 60.0, 1000, 100.0, 2), ('v', 'd1', 60.0, 1000, 100.0, 2),
                ('v', 'd2', 60.0, 1000, 100.0, 2), ('o', 'w', 60.0, 1000, 100.0, 2),
                ('w', 'd2', 60.0, 1000, 100.0, 2)])
    cat = _catalogo_dos('s1', 100, [
        ('r1', 'd1', ['o-v-0', 'v-d1-0'], 'auto'),
        ('r2', 'd2', ['o-w-0', 'w-d2-0'], 'auto'),
    ])
    res = simular(G, cat, [{'edge': 'v-d1-0', 'closes_at': 1, 'reaches_at': 1}], P, semilla=1)
    assert res['personas_evacuadas_por_sector']['s1'] == pytest.approx(100.0)
    assert res['personas_en_riesgo_por_sector'].get('s1', 0.0) == pytest.approx(0.0)


def test_atrapados():
    G = _grafo([('o', 'v', 60.0, 1000, 100.0, 2), ('v', 'd1', 60.0, 1000, 100.0, 2),
                ('o', 'w', 60.0, 1000, 100.0, 2), ('w', 'd2', 60.0, 1000, 100.0, 2)])
    cat = _catalogo_dos('s1', 100, [
        ('r1', 'd1', ['o-v-0', 'v-d1-0'], 'auto'),
        ('r2', 'd2', ['o-w-0', 'w-d2-0'], 'auto'),
    ])
    res = simular(G, cat, [{'edge': 'v-d1-0', 'closes_at': 1, 'reaches_at': 1}], P, semilla=1)
    assert res['personas_en_riesgo_por_sector']['s1'] == pytest.approx(100.0)
    assert res['personas_evacuadas_por_sector'].get('s1', 0.0) == pytest.approx(0.0)


def test_salida_antes_de_la_alerta():
    G = _grafo([('o', 'd', 120.0, 1000, 100.0, 1)])
    cat = _catalogo('s1', 100, 'r1', ['o-d-0'], 'd')
    res = simular(G, cat, [{'edge': 'o-d-0', 'closes_at': 0}],
                  {**P, 'pct_sale_antes': 1.0}, semilla=1)
    assert res['personas_evacuadas_por_sector']['s1'] == pytest.approx(100.0)
    assert res['personas_en_riesgo_por_sector'].get('s1', 0.0) == pytest.approx(0.0)


def test_balance():
    from tests.test_simulacion import _grafo_pequeno, _catalogo_pequeno, _parametros
    G = _grafo_pequeno()
    cat = _catalogo_pequeno()
    res = simular(G, cat, [{'edge': 'sector-destino-0', 'closes_at': 15}],
                  {**_parametros(), 'pct_no_sale': 0.1}, semilla=42)
    for sector, valor in res['balance_por_sector'].items():
        assert valor == pytest.approx(100.0), sector


def test_obediencia_solo_con_la_alerta():
    from tests.test_simulacion import _grafo_pequeno, _catalogo_pequeno
    G = _grafo_pequeno()
    cat = _catalogo_pequeno()
    res = simular(G, cat, [], {'proporcion_auto_pie': 1.0, 'pct_sale_antes': 0.2, 'pct_no_sale': 0.1,
                              'pct_obedece': 0.5, 'tiempo_salida': (10, 20), 'duracion': 120},
                  semilla=42)
    grupos = res['grupos']
    obedecen = sum(g['tamano'] for g in grupos if g['obedece_ruta'])
    assert obedecen == pytest.approx(35.0)
    pre = sum(g['tamano'] for g in grupos if g['tiempo_salida'] < 0)
    assert pre == pytest.approx(20.0)
    assert all(not g['obedece_ruta'] for g in grupos if g['tiempo_salida'] < 0)
    inf = sum(g['tamano'] for g in grupos if g['tiempo_salida'] == float('inf'))
    assert inf == pytest.approx(10.0)
    assert all(not g['obedece_ruta'] for g in grupos if g['tiempo_salida'] == float('inf'))


def test_cola_desbordada():
    G = _grafo([('o', 'd', 120.0, 10, 100.0, 1)])
    cat = _catalogo('s1', 100, 'r1', ['o-d-0'], 'd')
    res = simular(G, cat, [], P, semilla=1)
    desbordes = res['desbordes_por_tramo']
    assert len(desbordes) == 1
    d = desbordes[0]
    assert d['tramo'] == 'o-d-0'
    assert d['max_personas'] == pytest.approx(90.0)
    assert d['razon'] == pytest.approx(2.7, abs=0.01)

    G2 = _grafo([('o', 'd', 120.0, 1000, 100.0, 1)])
    cat2 = _catalogo('s1', 10, 'r1', ['o-d-0'], 'd')
    res2 = simular(G2, cat2, [], P, semilla=1)
    assert res2['desbordes_por_tramo'] == []


def test_varios_tramos_en_un_paso():
    G = _grafo([('o', 'a', 6.0, 1000, 100.0, 1), ('a', 'b', 6.0, 1000, 100.0, 1),
                ('b', 'c', 6.0, 1000, 100.0, 1), ('c', 'd', 6.0, 1000, 100.0, 1),
                ('d', 'f', 6.0, 1000, 100.0, 1)])
    cat = _catalogo('s1', 10, 'r1', ['o-a-0', 'a-b-0', 'b-c-0', 'c-d-0', 'd-f-0'], 'f')
    res = simular(G, cat, [], P, semilla=1)
    assert res['tiempo_evacuacion'] == pytest.approx(0.5, abs=0.01)


if __name__ == '__main__':
    for nombre, f in list(globals().items()):
        if nombre.startswith('test_'):
            f()
    print('OK')
