"""Tests de B4: pendiente por sentido, Tobler a pie, escaleras, factor en autos y cuadros del DEM."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

import networkx as nx
import pytest

from src.gemelo.grafo import preparar_grafo, tobler_kmh


def _grafo(elevacion=True):
    """Tramos de 100 m (30 m la escalera) con desniveles puestos a mano."""
    G = nx.MultiDiGraph()
    z = {1: 0.0, 2: 10.0, 3: 5.0, 4: 0.0, 5: 6.0, 6: 12.0, 7: 8.0}
    for n, h in z.items():
        attrs = {'x': -71.49 + n * 0.001, 'y': -33.03}
        if elevacion:
            attrs['elevation'] = h
        G.add_node(n, **attrs)
    G.add_edge(1, 2, length=100.0, highway='residential')   # sube 10 %
    G.add_edge(2, 1, length=100.0, highway='residential')   # baja 10 %
    G.add_edge(1, 3, length=100.0, highway='footway')       # solo en este sentido: sube 5 %
    G.add_edge(4, 5, length=30.0, highway='steps')          # escalera
    G.add_edge(1, 6, length=100.0, highway='residential')   # 12 %
    G.add_edge(1, 7, length=100.0, highway='residential')   # 8 %
    return G


def _t_kmh(largo, kmh):
    return largo / (kmh / 3.6)


def test_tobler_valores_de_referencia():
    assert tobler_kmh(0) == pytest.approx(5.04, abs=0.01)
    assert tobler_kmh(-0.05) == pytest.approx(6.0)  # máximo en bajada suave
    assert tobler_kmh(0.10) == pytest.approx(3.55, abs=0.01)


def test_a_pie_subir_y_bajar_dan_tiempos_distintos():
    H = preparar_grafo(_grafo(), 'a_pie')
    sube, baja = H[1][2], H[2][1]
    assert sube['pendiente'] == pytest.approx(0.10) and baja['pendiente'] == pytest.approx(-0.10)
    assert sube['time'] == pytest.approx(_t_kmh(100, tobler_kmh(0.10)))
    assert baja['time'] == pytest.approx(_t_kmh(100, tobler_kmh(-0.10)))
    assert sube['time'] > baja['time']
    assert H.graph['pendiente'] is True


def test_inversa_a_pie_tiene_la_pendiente_de_su_sentido():
    H = preparar_grafo(_grafo(), 'a_pie')
    assert H[3][1].get('reverso') is True
    assert H[1][3]['pendiente'] == pytest.approx(0.05)
    assert H[3][1]['pendiente'] == pytest.approx(-0.05)
    assert H[3][1]['time'] < H[1][3]['time']


def test_escalera_a_velocidad_fija():
    H = preparar_grafo(_grafo(), 'a_pie')
    assert H[4][5]['time'] == pytest.approx(30 / 0.5)
    assert H[5][4]['time'] == pytest.approx(30 / 0.5)  # igual en ambos sentidos


def test_autos_factor_sobre_el_umbral():
    H = preparar_grafo(_grafo(), 'autos')
    assert H[1][6]['speed_kmh'] == pytest.approx(15)  # 12 %: la mitad de 30 km/h
    assert H[1][7]['speed_kmh'] == pytest.approx(30)  # 8 %: sin cambio
    assert H[1][6]['time'] == pytest.approx(_t_kmh(100, 15))


def test_umbral_y_factor_editables():
    H = preparar_grafo(_grafo(), 'autos', red_vial={'umbral_pendiente_autos': 0.05, 'factor_pendiente_autos': 0.8})
    assert H[1][7]['speed_kmh'] == pytest.approx(24)


def test_efecto_pendiente_falso_deja_tiempos_planos():
    H = preparar_grafo(_grafo(), 'a_pie', red_vial={'efecto_pendiente': False})
    assert H[1][2]['time'] == pytest.approx(H[2][1]['time']) == pytest.approx(_t_kmh(100, 5.0))
    assert H[4][5]['time'] == pytest.approx(_t_kmh(30, 5.0))
    assert H.graph['pendiente'] is False


def test_sin_elevacion_tiempos_planos():
    H = preparar_grafo(_grafo(elevacion=False), 'a_pie')
    assert H[1][2]['time'] == pytest.approx(_t_kmh(100, 5.0))
    assert 'pendiente' not in H[1][2]
    assert H.graph['pendiente'] is False


def test_cuadros_dem_por_esquina_sudoeste():
    import dem
    assert dem.cuadros((-71.52, -33.05, -71.47, -33.004)) == [(-34, -72)]
    assert dem.cuadros((-70.6, -33.4, -70.4, -32.9)) == [(-34, -71), (-33, -71)]
    url = dem.urls_copernicus((-71.52, -33.05, -71.47, -33.004))[0]
    assert url.endswith('Copernicus_DSM_COG_10_S34_00_W072_00_DEM/Copernicus_DSM_COG_10_S34_00_W072_00_DEM.tif')
    assert dem.urls_srtm((-71.52, -33.05, -71.47, -33.004))[0].endswith('skadi/S34/S34W072.hgt.gz')


def test_tramo_corto_pendiente_sobre_resolucion_del_dem():
    G = nx.MultiDiGraph()
    G.add_node(1, x=-71.49, y=-33.03, elevation=0.0)
    G.add_node(2, x=-71.4899, y=-33.03, elevation=3.0)
    G.add_edge(1, 2, length=10.0, highway='residential')
    H = preparar_grafo(G, 'a_pie')
    assert H[1][2]['pendiente'] == pytest.approx(3 / 30)  # no 30 %: el DEM tiene celdas de 30 m
    assert H[1][2]['time'] == pytest.approx(_t_kmh(10, tobler_kmh(0.1)))  # el tiempo usa el largo real


def test_tipo_highway_determinista_con_listas():
    from src.gemelo.grafo import tipo_highway
    assert tipo_highway(['residential', 'footway']) == tipo_highway(['footway', 'residential']) == 'footway'
    assert tipo_highway(['steps', 'footway']) == 'footway'
    assert tipo_highway(['steps']) == 'steps'
    assert tipo_highway(['tertiary', 'residential']) == 'residential'  # el más lento
    assert tipo_highway([]) == '?' and tipo_highway(None) == '?'
