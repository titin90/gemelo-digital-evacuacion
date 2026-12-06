"""Tests de la optimización: árbol inverso en caché y barrido en varios núcleos."""
import random
import sys
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.simulacion.simulador import Simulador, Grupo, simular
from src.simulacion.tramos import parse_edge_id, tramo_id
from tests.test_alcance import _grafo, CATALOGO, PARAMS
from tests.test_simulacion import _grafo_pequeno, _catalogo_pequeno, _parametros


def _grupo(sim, sector='s1', modo='pie', sector_rutas='s1'):
    """Grupo en la lista de grupos del simulador, listo para _reruta."""
    g = Grupo(sector, modo, 100.0, 0.0, True, 'r', sector_rutas=sector_rutas)
    sim._grupos = [g]
    return 0


def _sim_alcance(cierres, parametros=None):
    params = {**PARAMS, **(parametros or {})}
    return Simulador(_grafo(), CATALOGO, cierres, params)


def test_mismo_camino_alcance():
    sim = _sim_alcance([{'edge': 'm-d-0', 'closes_at': 1000, 'reaches_at': 5}])
    idx = _grupo(sim)
    assert sim._reruta(idx, 'm', 10, regla='alcanzado') == ['m-x-0', 'x-d-0']


def test_mismo_camino_sin_bloqueos():
    sim = _sim_alcance([])
    idx = _grupo(sim)
    assert sim._reruta(idx, 'm', 10) == ['m-d-0']


def test_mismo_camino_sin_camino():
    sim = _sim_alcance([{'edge': 'm-d-0', 'closes_at': 1000, 'reaches_at': 5},
                        {'edge': 'm-x-0', 'closes_at': 1000, 'reaches_at': 5}])
    idx = _grupo(sim)
    assert sim._reruta(idx, 'm', 10, regla='alcanzado') is None


def test_mismo_costo_que_dijkstra():
    rng = random.Random(7)
    G = nx.MultiDiGraph()
    for i in range(30):
        G.add_node(f'n{i}')
    for i in range(30):
        for j in range(30):
            if i == j:
                continue
            if rng.random() < 0.12:
                G.add_edge(f'n{i}', f'n{j}', key=0, time=rng.uniform(1.0, 100.0))
    # algunas aristas paralelas
    for _ in range(10):
        i, j = rng.randrange(30), rng.randrange(30)
        if i != j:
            G.add_edge(f'n{i}', f'n{j}', key=1, time=rng.uniform(1.0, 100.0))
    # tramos bloqueados fijos (pares que existen en el grafo)
    bloqueados = [('n3', 'n4'), ('n6', 'n7'), ('n8', 'n9'), ('n10', 'n11'), ('n12', 'n13')]
    for u, v in bloqueados:
        if G.get_edge_data(u, v) is None:
            G.add_edge(u, v, key=0, time=10.0)

    destinos = ['n0', 'n1', 'n2']
    rutas = [{'id': f'r{i}', 'sector': 's1', 'destino': d, 'modo': 'pie',
              'tramos': [f'n25-{d}-0'], 'tiempo_libre': 1.0}
             for i, d in enumerate(destinos)]
    catalogo = {'sectores': {'s1': {'poblacion': 100}}, 'rutas': rutas}
    cierres = [{'edge': f'{u}-{v}-0', 'closes_at': 0} for u, v in bloqueados]
    params = {'proporcion_auto_pie': 0.0, 'pct_sale_antes': 0.0, 'pct_no_sale': 0.0,
              'pct_obedece': 1.0, 'distribucion_salida': 'uniforme',
              'tiempo_salida': (10, 10), 'cohortes_salida': 1,
              'convergencia': {'activa': False}, 'duracion': 60}
    sim = Simulador(G, catalogo, cierres, params)
    idx = _grupo(sim)

    def peso(uu, vv, data):
        if sim._cerrado(tramo_id(uu, vv, 0), 1):
            return None
        return min(d.get('time', float('inf')) for d in data.values())

    for i in range(3, 23):
        u = f'n{i}'
        tramos = sim._reruta(idx, u, 1, regla='cerrado')
        if tramos is None:
            costo_arbol = None
        else:
            costo_arbol = sum(min(d.get('time', float('inf'))
                                  for d in G.get_edge_data(*parse_edge_id(t)[:2]).values())
                              for t in tramos)
        dist, _ = nx.single_source_dijkstra(G, u, weight=peso)
        alcanzables = [d for d in destinos if d in dist]
        costo_hoy = dist[min(alcanzables, key=lambda d: dist[d])] if alcanzables else None
        assert (costo_arbol is None) == (costo_hoy is None), f'{u}: {costo_arbol} vs {costo_hoy}'
        if costo_arbol is not None:
            assert abs(costo_arbol - costo_hoy) < 1e-9, f'{u}: {costo_arbol} vs {costo_hoy}'


def test_cache_arbol_por_version(monkeypatch):
    cierres = [{'edge': 'm-d-0', 'closes_at': 1000, 'reaches_at': 5},
               {'edge': 'm-x-0', 'closes_at': 1000, 'reaches_at': 8}]
    sim = _sim_alcance(cierres)
    idx = _grupo(sim)
    contador = {'n': 0}
    original = sim._calcular_arbol

    def cuenta(*args, **kwargs):
        contador['n'] += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(sim, '_calcular_arbol', cuenta)
    sim._reruta(idx, 'm', 6, regla='alcanzado')
    sim._reruta(idx, 'm', 6, regla='alcanzado')
    assert contador['n'] == 1
    # entre los dos, un tramo más está bloqueado: el árbol se recalcula
    sim._reruta(idx, 'm', 10, regla='alcanzado')
    assert contador['n'] == 2


def test_barrido_paralelo_igual_secuencial(monkeypatch):
    import src.simulacion.barrido as barrido_mod

    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    horas = ['18:00', '18:05', '18:10']
    res_par = barrido_mod.barrido({'auto': G, 'pie': G}, catalogo, [], _parametros(), horas,
                                  simular_fn=simular)

    class _SinPool:
        def __init__(self, *args, **kwargs):
            raise RuntimeError('sin pool')

    monkeypatch.setattr(barrido_mod, 'ProcessPoolExecutor', _SinPool)
    res_seq = barrido_mod.barrido({'auto': G, 'pie': G}, catalogo, [], _parametros(), horas,
                                  simular_fn=simular)
    assert res_par == res_seq
    assert [h for h, _ in res_par] == [18 * 60, 18 * 60 + 5, 18 * 60 + 10]


def test_barrido_usa_el_pool(monkeypatch):
    import src.simulacion.barrido as barrido_mod

    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    horas = ['18:00', '18:05', '18:10']
    uso = {'n': 0}
    real = barrido_mod.ProcessPoolExecutor

    class _Contador(real):
        def __init__(self, *args, **kwargs):
            uso['n'] += 1
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(barrido_mod, 'ProcessPoolExecutor', _Contador)
    res = barrido_mod.barrido({'auto': G, 'pie': G}, catalogo, [], _parametros(), horas,
                              simular_fn=simular)
    assert uso['n'] == 1
    assert len(res) == 3
