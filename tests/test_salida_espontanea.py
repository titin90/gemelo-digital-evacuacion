"""Tests de la salida espontánea por distancia al fuego (T07)."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.test_simulacion import _grafo_pequeno, _catalogo_pequeno, _parametros
from src.simulacion.simulador import simular
from src.gemelo.adapter import llegada_por_sector, ruta_llegada, minutos_desde_alerta


def _parametros_salida():
    p = _parametros()
    p['pct_sale_antes'] = 0.2
    p['pct_no_sale'] = 0.0
    return p


def test_salida_previa_por_distancia():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    p = _parametros_salida()
    p['llegada_fuego_sector'] = {'s1': -20}
    res = simular(G, catalogo, [], p, semilla=42)
    pre = [g for g in res['grupos'] if g['tiempo_salida'] < 0]
    assert pre, 'debe haber grupos que salen antes de la alerta'
    assert all(g['tiempo_salida'] == -20 for g in pre)
    assert res['salida_previa'] == 'distancia_al_fuego'


def test_sin_pre_si_fuego_no_llega_antes():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    p = _parametros_salida()
    p['llegada_fuego_sector'] = {'s1': None}
    res = simular(G, catalogo, [], p, semilla=42)
    assert all(g['tiempo_salida'] >= 0 for g in res['grupos'])
    assert sum(g['tamano'] for g in res['grupos']) == pytest.approx(100)


def test_sin_pre_si_fuego_llega_despues():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    p = _parametros_salida()
    p['llegada_fuego_sector'] = {'s1': 15}
    res = simular(G, catalogo, [], p, semilla=42)
    assert all(g['tiempo_salida'] >= 0 for g in res['grupos'])
    assert sum(g['tamano'] for g in res['grupos']) == pytest.approx(100)


def test_salida_previa_aleatoria():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    p = _parametros_salida()
    res = simular(G, catalogo, [], p, semilla=42)
    pre = [g for g in res['grupos'] if g['tiempo_salida'] < 0]
    assert pre, 'debe haber grupos que salen antes de la alerta'
    assert all(-30 <= g['tiempo_salida'] <= -5 for g in pre)
    assert res['salida_previa'] == 'aleatoria'


def test_pre_repartida_por_obediencia():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    p = _parametros_salida()
    p['pct_obedece'] = 0.7
    p['llegada_fuego_sector'] = {'s1': None}
    res = simular(G, catalogo, [], p, semilla=42)
    obedece = sum(g['tamano'] for g in res['grupos'] if g['obedece_ruta'])
    no_obedece = sum(g['tamano'] for g in res['grupos'] if not g['obedece_ruta'])
    assert obedece == pytest.approx(70)
    assert no_obedece == pytest.approx(30)


def test_minutos_desde_alerta():
    hora = datetime(2024, 2, 2, 18, 17, tzinfo=timezone(timedelta(hours=-3)))
    res = minutos_desde_alerta({'s1': hora, 's2': None}, '18:37')
    assert res == {'s1': -20.0, 's2': None}


def test_llegada_por_sector(tmp_path):
    from tests.test_llegada import _standard, _metric_to_lonlat, C
    from src.amenaza.llegada import LlegadaFuego

    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    lon, lat = _metric_to_lonlat(C[0], C[1])
    lon2, lat2 = _metric_to_lonlat(C[0] + 3000, C[1])
    gemelo = {'sectores': [
        {'id': 's1', 'centro': [lat, lon]},
        {'id': 's2', 'centro': [lat2, lon2]},
    ]}
    horas = llegada_por_sector(gemelo, llegada, 1000)
    assert horas['s1'] == datetime(2024, 2, 2, 18, 0, tzinfo=timezone(timedelta(hours=-3)))
    assert horas['s2'] is None


def test_ruta_llegada():
    assert ruta_llegada('vina_2024', 'data').name == 'llegada_vina_2024.npz'
    assert ruta_llegada('aluvion_2026') is None


def test_pre_sale_en_el_minuto_del_fuego():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    p = _parametros_salida()
    p['llegada_fuego_sector'] = {'s1': None}
    res_none = simular(G, catalogo, [], p, semilla=42)
    p2 = _parametros_salida()
    p2['llegada_fuego_sector'] = {'s1': 15}
    res_15 = simular(G, catalogo, [], p2, semilla=42)

    def pop_despues_de(res, t):
        return sum(g['tamano'] for g in res['grupos'] if g['tiempo_salida'] > t)

    assert pop_despues_de(res_15, 15) == pytest.approx(0.8 * pop_despues_de(res_none, 15))
    assert sum(g['tamano'] for g in res_15['grupos']) == pytest.approx(100)
    assert all(g['tiempo_salida'] >= 0 for g in res_15['grupos'])
