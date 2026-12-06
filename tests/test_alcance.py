"""Tests del alcance del fuego (A7): cierre preventivo vs alcance."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import networkx as nx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.simulacion.simulador import Simulador
from src.amenaza.cierres import preparar_cierres
from src.amenaza.llegada import cierres_desde_llegada, unir_cierres, LlegadaFuego
from tests.test_llegada import _standard, _metric_to_lonlat, C

C_METRICO = C
_TZ_CHILE = timezone(timedelta(hours=-3))


def _grafo():
    G = nx.MultiDiGraph()
    for n in ('o', 'm', 'd', 'x'):
        G.add_node(n)
    G.add_edge('o', 'm', key=0, length=3000.0, highway='footway', lanes=1)
    G.add_edge('m', 'd', key=0, length=1000.0, highway='footway', lanes=1)
    G.add_edge('m', 'x', key=0, length=500.0, highway='footway', lanes=1)
    G.add_edge('x', 'd', key=0, length=500.0, highway='footway', lanes=1)
    return G


CATALOGO = {'sectores': {'s1': {'poblacion': 100}},
            'rutas': [{'id': 'r', 'sector': 's1', 'destino': 'd', 'modo': 'pie',
                       'tramos': ['o-m-0', 'm-d-0'], 'tiempo_libre': 60.0}]}

PARAMS = {'proporcion_auto_pie': 0.0, 'pct_sale_antes': 0.0, 'pct_no_sale': 0.0, 'pct_obedece': 1.0,
          'distribucion_salida': 'uniforme', 'tiempo_salida': (10, 10), 'cohortes_salida': 1,
          'convergencia': {'activa': False}, 'duracion': 300}


def _sim(cierres, parametros=None):
    params = {**PARAMS, **(parametros or {})}
    return Simulador(_grafo(), CATALOGO, cierres, params)


def _evacuados(res):
    return res['personas_evacuadas_por_sector'].get('s1', 0.0)


def _riesgo(res):
    return res['personas_en_riesgo_por_sector'].get('s1', 0.0)


def _hora(h, m):
    return datetime(2024, 2, 2, h, m, tzinfo=_TZ_CHILE)


def test_1_ruta_definida_se_sigue():
    sim = _sim([{'edge': 'o-m-0', 'closes_at': 12, 'reaches_at': None}])
    res = sim.simular(semilla=1)
    assert _evacuados(res) == pytest.approx(100.0)
    assert _riesgo(res) == pytest.approx(0.0)
    assert res['alcance_por_tramo_min'] == 0


def test_2_alcance_cuenta():
    sim = _sim([{'edge': 'o-m-0', 'closes_at': 12, 'reaches_at': 20}])
    T = sim._t('o-m-0', 'pie')
    assert 10 + T > 20  # los 100 siguen en o-m-0 en el minuto 20
    res = sim.simular(semilla=1)
    assert _riesgo(res) == pytest.approx(100.0)
    assert _evacuados(res) == pytest.approx(0.0)
    assert res['alcance_por_tramo_min'] == 1


def test_3_sin_reaches_at_alcance_cierre_mas_n():
    sim = _sim([{'edge': 'o-m-0', 'closes_at': 12}])
    res = sim.simular(semilla=1)
    assert _riesgo(res) == pytest.approx(100.0)
    assert _evacuados(res) == pytest.approx(0.0)
    assert res['alcance_por_tramo_min'] == 1
    sim2 = _sim([{'edge': 'o-m-0', 'closes_at': 12}],
                {'minutos_alcance_tras_cierre': 400})
    res2 = sim2.simular(semilla=1)
    assert _evacuados(res2) == pytest.approx(100.0)
    assert _riesgo(res2) == pytest.approx(0.0)


def test_4_reruteo_en_camino_por_alcance():
    sim = _sim([{'edge': 'm-d-0', 'closes_at': 1000, 'reaches_at': 5}])
    res = sim.simular(semilla=1)
    assert _evacuados(res) == pytest.approx(100.0)
    assert _riesgo(res) == pytest.approx(0.0)
    assert 'm-x-0' in res['colas_por_tramo']


def test_5_sin_alternativa_en_camino():
    sim = _sim([{'edge': 'm-d-0', 'closes_at': 1000, 'reaches_at': 5},
                {'edge': 'm-x-0', 'closes_at': 1000, 'reaches_at': 5}])
    res = sim.simular(semilla=1)
    assert _riesgo(res) == pytest.approx(100.0)
    assert _evacuados(res) == pytest.approx(0.0)


def test_6_cierre_preventivo_rige_salida():
    sim = _sim([{'edge': 'm-d-0', 'closes_at': 0, 'reaches_at': None}])
    res = sim.simular(semilla=1)
    assert _evacuados(res) == pytest.approx(100.0)
    assert 'm-d-0' not in res['colas_por_tramo']


def test_7_cerrado_no_alcanzado_se_puede_usar_en_camino():
    sim = _sim([{'edge': 'm-d-0', 'closes_at': 15, 'reaches_at': None}])
    res = sim.simular(semilla=1)
    assert _evacuados(res) == pytest.approx(100.0)
    assert 'm-x-0' not in res['colas_por_tramo']


def test_11_cerrado_sin_alternativa_sin_alcance_sigue_su_ruta():
    sim = _sim([{'edge': 'm-d-0', 'closes_at': 0, 'reaches_at': None},
                {'edge': 'm-x-0', 'closes_at': 0, 'reaches_at': None}])
    res = sim.simular(semilla=1)
    assert _evacuados(res) == pytest.approx(100.0)
    assert _riesgo(res) == pytest.approx(0.0)


def test_12_ruta_alcanzada_evita_solo_alcanzados():
    sim = _sim([{'edge': 'm-d-0', 'closes_at': 0, 'reaches_at': 5},
                {'edge': 'm-x-0', 'closes_at': 0, 'reaches_at': None}])
    res = sim.simular(semilla=1)
    assert _evacuados(res) == pytest.approx(100.0)
    assert 'm-x-0' in res['colas_por_tramo']


def test_13_todo_alcanzado_en_riesgo():
    sim = _sim([{'edge': 'm-d-0', 'closes_at': 0, 'reaches_at': 5},
                {'edge': 'm-x-0', 'closes_at': 0, 'reaches_at': 5}])
    res = sim.simular(semilla=1)
    assert _riesgo(res) == pytest.approx(100.0)
    assert _evacuados(res) == pytest.approx(0.0)


def test_8_preparar_cierres_reaches_at():
    contrato = {'closures': [
        {'edge': 'a-b-0', 'closes_at': '2024-02-02T18:30:00-03:00',
         'reaches_at': '2024-02-02T18:30:00-03:00', 'confidence': 0.8},
        {'edge': 'c-d-0', 'closes_at': '2024-02-02T18:30:00-03:00',
         'reaches_at': None, 'confidence': 0.8},
        {'edge': 'e-f-0', 'closes_at': '2024-02-02T18:30:00-03:00', 'confidence': 0.8},
    ]}
    res = preparar_cierres(contrato, adelantar_minutos=10)
    assert res[0]['reaches_at'] == '2024-02-02T18:20:00-03:00'
    assert res[1]['reaches_at'] is None
    assert 'reaches_at' not in res[2]


def test_9_cierres_desde_llegada_reaches_at(tmp_path):
    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    G = nx.MultiDiGraph()
    for name, half in (('n1', 400), ('n2', 500), ('n3', 1050), ('n4', 1080)):
        lon, lat = _metric_to_lonlat(C_METRICO[0] + half, C_METRICO[1])
        G.add_node(name, x=lon, y=lat)
    G.add_edge('n1', 'n2', key=0)
    G.add_edge('n3', 'n4', key=0)

    cierres = cierres_desde_llegada(G, llegada, margen_m=100)
    by_edge = {c['edge']: c for c in cierres}

    c1 = by_edge['n1-n2-0']
    closes_at = datetime.fromisoformat(c1['closes_at'])
    reaches_at = datetime.fromisoformat(c1['reaches_at'])
    assert closes_at == pytest.approx(_hora(18, 5), abs=timedelta(minutes=1))
    assert reaches_at == pytest.approx(_hora(18, 10), abs=timedelta(minutes=1))

    c2 = by_edge['n3-n4-0']
    closes_at2 = datetime.fromisoformat(c2['closes_at'])
    assert closes_at2 == pytest.approx(_hora(18, 38), abs=timedelta(minutes=1))
    assert c2['reaches_at'] is None


def test_10_unir_cierres_reaches_at():
    l1 = [{'edge': 'a-b-0', 'closes_at': '2024-02-02T18:20:00-03:00',
           'reaches_at': '2024-02-02T18:30:00-03:00', 'confidence': 0.6}]
    l2 = [{'edge': 'a-b-0', 'closes_at': '2024-02-02T18:10:00-03:00',
           'reaches_at': None, 'confidence': 0.4}]
    res = unir_cierres(l1, l2)
    assert res[0]['reaches_at'] == '2024-02-02T18:30:00-03:00'

    l2b = [{'edge': 'a-b-0', 'closes_at': '2024-02-02T18:10:00-03:00',
            'reaches_at': '2024-02-02T18:20:00-03:00', 'confidence': 0.4}]
    res2 = unir_cierres(l1, l2b)
    assert res2[0]['reaches_at'] == '2024-02-02T18:20:00-03:00'


if __name__ == '__main__':
    for nombre, f in list(globals().items()):
        if nombre.startswith('test_'):
            f()
    print('OK')
