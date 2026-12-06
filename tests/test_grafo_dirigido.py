"""Tests del grafo dirigido: preparar_grafo, rutas y simulación de punta a punta."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import networkx as nx
import pytest

from src.gemelo.grafo import preparar_grafo
from src.generador.rutas import ruta_principal, _ruta_json
from src.intervenciones.intervenciones import cortar_accesos
from src.simulacion.simulador import simular, _tramos_de, _parse_edge_id


def _grafo_sintetico():
    """MultiDiGraph sintético: nodos x/y cerca de -71.49, -33.03."""
    G = nx.MultiDiGraph()
    # x = lon, y = lat
    G.add_node(1, x=-71.490, y=-33.030)
    G.add_node(2, x=-71.4905, y=-33.0305)
    G.add_node(3, x=-71.491, y=-33.031)
    G.add_node(4, x=-71.4915, y=-33.0315)
    # calle de un solo sentido 1 → 2
    G.add_edge(1, 2, length=100.0, highway='residential')
    # desvío de doble sentido: 2 ↔ 3 y 3 ↔ 1
    G.add_edge(2, 3, length=300.0, highway='residential')
    G.add_edge(3, 2, length=300.0, highway='residential')
    G.add_edge(3, 1, length=300.0, highway='residential')
    G.add_edge(1, 3, length=300.0, highway='residential')
    # dos aristas paralelas 1 → 4: key 0 residential 500m, key 1 tertiary 500m
    G.add_edge(1, 4, key=0, length=500.0, highway='residential')
    G.add_edge(1, 4, key=1, length=500.0, highway='tertiary')
    # escalera 4 → 2, solo en ese sentido
    G.add_edge(4, 2, length=50.0, highway='steps')
    return G


def test_preparar_grafo_autos_dirigido():
    G = preparar_grafo(_grafo_sintetico(), 'autos')
    assert isinstance(G, nx.DiGraph)
    assert G.has_edge(1, 2)
    assert not G.has_edge(2, 1)


def test_ruta_principal_autos_pasa_por_3():
    G = preparar_grafo(_grafo_sintetico(), 'autos')
    ruta = ruta_principal(G, 2, 1, modo='autos')
    assert ruta is not None
    assert 3 in ruta['nodos']


def test_preparar_grafo_a_pie_inversas():
    G = preparar_grafo(_grafo_sintetico(), 'a_pie')
    assert G.has_edge(2, 1)
    assert G[2][1].get('reverso') is True
    assert G.has_edge(2, 4)


def test_autos_conserva_arista_mas_rapida():
    G = preparar_grafo(_grafo_sintetico(), 'autos')
    assert G[1][4].get('key') == 1


def test_cortar_accesos_digraph():
    G = preparar_grafo(_grafo_sintetico(), 'autos')
    cierre = cortar_accesos(G, ['1-2-0'], 10)
    assert cierre
    with pytest.raises(ValueError):
        cortar_accesos(G, ['2-1-0'], 10)


def test_simulacion_punta_a_punta():
    G = preparar_grafo(_grafo_sintetico(), 'autos')
    ruta = ruta_principal(G, 2, 1, modo='autos')
    assert ruta is not None
    sector = {'id': 's1'}
    destino = {'id': 'd1'}
    ruta_json = _ruta_json(ruta, sector, destino, 'principal', 'autos',
                          (-33.03, -71.49), (-33.03, -71.49))
    catalogo = {'rutas': [ruta_json], 'sectores': {'s1': {'poblacion': 100}}}
    res = simular(G, catalogo, [], {
        'pct_sale_antes': 0,
        'pct_no_sale': 0,
        'proporcion_auto_pie': 1.0,
        'duracion': 120,
    }, semilla=42)
    tramos = _tramos_de(G, ruta_json)
    assert tramos
    for t in tramos:
        u, v, _ = _parse_edge_id(t)
        assert G.has_edge(u, v), f'tramo {t} no existe en el grafo'
    evac = res['personas_evacuadas_por_sector']
    assert evac.get('s1', 0) > 0, 'debe haber gente evacuada'


if __name__ == '__main__':
    for nombre, f in list(globals().items()):
        if nombre.startswith('test_'):
            f()
    print('OK')
