"""Escenarios lado a lado: serie por minuto y comparación base."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import networkx as nx

from src.comparacion.curvas import comparar_escenarios, figuras_lado_a_lado, simular_con_serie
from src.simulacion.simulador import simular


def _grafo():
    G = nx.MultiDiGraph()
    G.add_edge('sector', 'destino', key=0, length=1000.0, highway='residential', lanes=2)
    G.add_edge('sector', 'destino', key=1, length=1000.0, highway='footway', lanes=1)
    G.add_edge('sector', 'medio', key=0, length=500.0, highway='residential', lanes=2)
    G.add_edge('medio', 'destino', key=0, length=500.0, highway='residential', lanes=2)
    return G


def _catalogo():
    return {
        'sectores': {'s1': {'poblacion': 100}},
        'rutas': [
            {'id': 'lenta', 'sector': 's1', 'destino': 'd1', 'modo': 'auto',
             'tramos': ['sector-medio-0', 'medio-destino-0'], 'tiempo_libre': 8.0},
            {'id': 'rapida', 'sector': 's1', 'destino': 'd1', 'modo': 'auto',
             'tramos': ['sector-destino-0'], 'tiempo_libre': 5.0},
            {'id': 'pie', 'sector': 's1', 'destino': 'd1', 'modo': 'pie',
             'tramos': ['sector-destino-1'], 'tiempo_libre': 12.0},
        ],
    }


PARAMS = {'hora_alerta': '18:00', 'pct_sale_antes': 0.0, 'pct_no_sale': 0.0,
          'pct_obedece': 1.0, 'duracion': 60, 'paso': 1}


def test_serie_no_cambia_el_resultado():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    base = simular(grafos, _catalogo(), [], PARAMS, semilla=1)
    con = simular_con_serie(grafos, _catalogo(), [], PARAMS, semilla=1)
    assert con['personas_evacuadas_por_sector'] == base['personas_evacuadas_por_sector']
    assert con['personas_en_riesgo_por_sector'] == base['personas_en_riesgo_por_sector']


def test_serie_por_minuto_y_monotona():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    serie = simular_con_serie(grafos, _catalogo(), [], PARAMS, semilla=1)['serie']
    assert [p['t'] for p in serie] == list(range(1, 61))
    pct = [p['pct_evacuado'] for p in serie]
    assert pct == sorted(pct)
    assert 0 <= pct[-1] <= 100


def test_comparacion_base_a_usa_la_ruta_mas_rapida():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    comp = comparar_escenarios(grafos, _catalogo(), [], PARAMS, semilla=1)
    rutas_a = {g['ruta_id'] for g in comp['a']['grupos'] if g['modo'] == 'auto'}
    rutas_b = {g['ruta_id'] for g in comp['b']['grupos'] if g['modo'] == 'auto'}
    assert rutas_a == {'rapida'}
    assert rutas_b == {'lenta'}


def test_figuras_con_mismos_ejes():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    comp = comparar_escenarios(grafos, _catalogo(), [], PARAMS, semilla=1,
                               cambios_b={'pct_obedece': 0.5})
    fa, fb = figuras_lado_a_lado(comp)
    assert fa.layout.xaxis.range == fb.layout.xaxis.range
    assert tuple(fa.layout.yaxis.range) == (0, 100)
