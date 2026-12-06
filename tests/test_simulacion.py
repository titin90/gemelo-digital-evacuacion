"""Tests básicos de la simulación con un grafo pequeño."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import networkx as nx

from src.simulacion.simulador import simular


def _grafo_pequeno():
    G = nx.MultiDiGraph()
    G.add_node('sector')
    G.add_node('destino')
    G.add_node('medio')
    G.add_edge('sector', 'destino', key=0, length=1000.0, highway='residential', lanes=2)
    G.add_edge('sector', 'destino', key=1, length=1000.0, highway='footway', lanes=1)
    G.add_edge('sector', 'medio', key=0, length=500.0, highway='residential', lanes=2)
    G.add_edge('medio', 'destino', key=0, length=500.0, highway='residential', lanes=2)
    return G


def _catalogo_pequeno():
    return {
        'sectores': {'s1': {'poblacion': 100}},
        'destinos': {'d1': {'capacidad': 500}},
        'rutas': [
            {'id': 'r_auto', 'sector': 's1', 'destino': 'd1', 'modo': 'auto',
             'tramos': ['sector-destino-0'], 'tiempo_libre': 5.0, 'capacidad_cuello': 160.0},
            {'id': 'r_auto_alt', 'sector': 's1', 'destino': 'd1', 'modo': 'auto',
             'tramos': ['sector-medio-0', 'medio-destino-0'], 'tiempo_libre': 8.0,
             'capacidad_cuello': 120.0},
            {'id': 'r_pie', 'sector': 's1', 'destino': 'd1', 'modo': 'pie',
             'tramos': ['sector-destino-1'], 'tiempo_libre': 12.0, 'capacidad_cuello': 60.0},
        ],
    }


def _parametros():
    return {
        'proporcion_auto_pie': 0.5,
        'pct_sale_antes': 0.0,
        'pct_no_sale': 0.0,
        'pct_obedece': 1.0,
        'tiempo_salida': (10, 20),
        'duracion': 120,
    }


def test_simulacion_basica():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    res = simular(G, catalogo, [], _parametros(), semilla=42)
    evac = res['personas_evacuadas_por_sector']
    assert evac.get('s1', 0) > 0, 'debe haber gente evacuada'
    assert res['tiempo_evacuacion'] > 0
    assert res['colas_por_tramo'] is not None


def test_cierre_de_ruta():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    cierres = [{'edge': 'sector-destino-0', 'closes_at': 30.0}]
    res = simular(G, catalogo, cierres, _parametros(), semilla=42)
    # La ruta principal de auto se cierra a los 30 min: el grupo debe recalcularse
    # y/o quedar en riesgo. Debe haber gente evacuada por la ruta alternativa.
    evac = res['personas_evacuadas_por_sector']
    assert evac.get('s1', 0) > 0
    riesgo = res['personas_en_riesgo_por_sector']
    assert 's1' in riesgo


def test_sin_ruta_disponible():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    # Cierra todo: sin rutas abiertas
    cierres = [
        {'edge': 'sector-destino-0', 'closes_at': 10.0},
        {'edge': 'sector-medio-0', 'closes_at': 10.0},
        {'edge': 'medio-destino-0', 'closes_at': 10.0},
        {'edge': 'sector-destino-1', 'closes_at': 10.0},
    ]
    res = simular(G, catalogo, cierres, _parametros(), semilla=42)
    assert res['personas_en_riesgo_por_sector'].get('s1', 0) > 0


if __name__ == '__main__':
    test_simulacion_basica()
    test_cierre_de_ruta()
    test_sin_ruta_disponible()
    print('OK: 3 tests pasaron')
