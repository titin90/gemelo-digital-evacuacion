"""Tests de comportamiento por sector y campamentos como subsectores (A5)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.simulacion.simulador import simular
from src.config.escenario import Escenario, cargar_comportamiento, traducir_comportamiento
from src.gemelo.adapter import agregar_campamentos, ruta_campamentos
from tests.test_simulacion import _grafo_pequeno, _catalogo_pequeno, _parametros


def _catalogo_con_campamento(poblacion=100):
    catalogo = _catalogo_pequeno()
    catalogo['sectores']['s1-campamento'] = {
        'poblacion': poblacion, 'rutas_de': 's1', 'campamento': True,
    }
    return catalogo


def test_override_de_un_sector():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    catalogo['sectores']['s2'] = {'poblacion': 100, 'rutas_de': 's1'}
    p = {**_parametros(), 'pct_no_sale': 0.0,
         'comportamiento_por_sector': {'s2': {'pct_no_sale': 0.5}}}
    res = simular(G, catalogo, [], p, semilla=42)
    for sid, esperado in (('s1', 0.0), ('s2', 50.0)):
        inf = sum(g['tamano'] for g in res['grupos']
                  if g['sector'] == sid and g['tiempo_salida'] == float('inf'))
        assert inf == pytest.approx(esperado), sid


def test_subsector_con_las_rutas_del_padre():
    G = _grafo_pequeno()
    catalogo = _catalogo_con_campamento(100)
    p = {**_parametros(), 'convergencia': {'activa': False}}
    res = simular(G, catalogo, [], p, semilla=42)
    grupos = [g for g in res['grupos'] if g['sector'] == 's1-campamento']
    assert grupos
    assert all(g['ruta_id'] in {'r_auto', 'r_auto_alt', 'r_pie'} for g in grupos)
    assert res['personas_evacuadas_por_sector']['s1-campamento'] == pytest.approx(100)


def test_subsector_en_el_plan_del_padre():
    G = _grafo_pequeno()
    catalogo = _catalogo_con_campamento(100)
    p = {**_parametros(), 'convergencia': {'activa': True}}
    res = simular(G, catalogo, [], p, semilla=42)
    grupos = [g for g in res['grupos']
              if g['sector'] == 's1-campamento' and g['obedece_ruta'] and g['tiempo_salida'] >= 0]
    assert grupos
    rutas_s1 = {'r_auto', 'r_auto_alt', 'r_pie'}
    for g in grupos:
        assert g['reparto'], 'debe tener reparto del plan del padre'
        assert set(g['reparto']) <= rutas_s1
        if g['modo'] == 'auto':
            assert set(g['reparto']) <= {'r_auto', 'r_auto_alt'}
        else:
            assert set(g['reparto']) <= {'r_pie'}


def test_llegada_heredada():
    G = _grafo_pequeno()
    catalogo = _catalogo_con_campamento(100)
    p = {**_parametros(), 'pct_sale_antes': 0.2,
         'llegada_fuego_sector': {'s1': -20}}
    res = simular(G, catalogo, [], p, semilla=42)
    grupos = [g for g in res['grupos'] if g['sector'] == 's1-campamento']
    assert any(g['tiempo_salida'] == -20 for g in grupos)
    assert sum(g['tamano'] for g in grupos) == pytest.approx(100)


def test_riesgo_en_campamentos():
    G = _grafo_pequeno()
    catalogo = _catalogo_con_campamento(40)
    cierres = [
        {'edge': 'sector-destino-0', 'closes_at': 0.0},
        {'edge': 'sector-medio-0', 'closes_at': 0.0},
    ]
    res = simular(G, catalogo, cierres, _parametros(), semilla=42)
    assert res['personas_en_riesgo_campamentos'] == pytest.approx(40)
    assert sum(res['personas_en_riesgo_por_sector'].values()) == pytest.approx(140)

    # sin subsectores, el riesgo en campamentos es 0
    res_sin = simular(G, _catalogo_pequeno(), cierres, _parametros(), semilla=42)
    assert res_sin['personas_en_riesgo_campamentos'] == 0.0


def test_agregar_campamentos_censo():
    catalogo = {'sectores': {'N': {'poblacion': 1000, 'nombre': 'Norte'},
                             'S': {'poblacion': 500, 'nombre': 'Sur'}},
                'rutas': []}
    nuevo, ignorados = agregar_campamentos(catalogo, {'N': 300, 'X': 10}, 'censo_2017')
    assert ignorados == ['X']
    assert nuevo['sectores']['N']['poblacion'] == 1000
    camp = nuevo['sectores']['N-campamento']
    assert camp['poblacion'] == 300
    assert camp['rutas_de'] == 'N'
    assert camp['campamento'] is True
    total = sum(s['poblacion'] for s in nuevo['sectores'].values())
    assert total == 1800
    # el catálogo original no cambió
    assert catalogo['sectores']['N']['poblacion'] == 1000
    assert 'N-campamento' not in catalogo['sectores']


def test_agregar_campamentos_huellas():
    catalogo = {'sectores': {'N': {'poblacion': 1000, 'nombre': 'Norte'},
                             'S': {'poblacion': 500, 'nombre': 'Sur'}},
                'rutas': []}
    nuevo, ignorados = agregar_campamentos(catalogo, {'N': 300}, 'huellas')
    assert ignorados == []
    assert nuevo['sectores']['N']['poblacion'] == 700
    assert nuevo['sectores']['N-campamento']['poblacion'] == 300
    total = sum(s['poblacion'] for s in nuevo['sectores'].values())
    assert total == 1500


def test_agregar_campamentos_huellas_sobrepasa_al_padre():
    catalogo = {'sectores': {'N': {'poblacion': 1000, 'nombre': 'Norte'},
                             'S': {'poblacion': 500, 'nombre': 'Sur'}},
                'rutas': []}
    nuevo, ignorados = agregar_campamentos(catalogo, {'N': 1200}, 'huellas')
    assert nuevo['sectores']['N']['poblacion'] == 0
    assert nuevo['sectores']['N-campamento']['poblacion'] == 1000
    total = sum(s['poblacion'] for s in nuevo['sectores'].values())
    assert total == 1500


def test_traducir_comportamiento_pesimista():
    c = cargar_comportamiento('pesimista')
    assert traducir_comportamiento(c) == {
        'pct_sale_antes': 0.1,
        'pct_no_sale': 0.1,
        'pct_obedece': 0.5,
        'tiempo_salida': (25, 60),
        'proporcion_auto_pie': 0.5,
    }


def test_traducir_comportamiento_t5_solo():
    base = Escenario().comportamiento
    assert traducir_comportamiento({'tiempo_salida_t5_min': 30}, base=base) == {
        'tiempo_salida': (30, 50),
    }


def test_parametros_simulacion_sin_subsectores():
    e = Escenario()
    p = e.parametros_simulacion()
    assert p['pct_sale_antes'] == 0.20
    assert p['pct_no_sale'] == 0.05
    assert p['pct_obedece'] == 0.70
    assert p['tiempo_salida'] == (15, 50)
    assert p['proporcion_auto_pie'] == 0.30
    assert p['comportamiento_por_sector'] == {}


def test_parametros_simulacion_por_sector_y_campamentos():
    e = Escenario()
    e.comportamiento['por_sector'] = {'N': {'pct_no_sale': 0.3}}
    p = e.parametros_simulacion(subsectores_campamento=['N-campamento'])
    assert p['comportamiento_por_sector']['N'] == {'pct_no_sale': 0.3}
    assert p['comportamiento_por_sector']['N-campamento']['pct_obedece'] == 0.5


def test_parametros_simulacion_override_gana_sobre_campamentos():
    e = Escenario()
    e.comportamiento['por_sector'] = {'N-campamento': {'pct_obedece': 0.9}}
    p = e.parametros_simulacion(subsectores_campamento=['N-campamento'])
    assert p['comportamiento_por_sector']['N-campamento']['pct_obedece'] == 0.9


def test_rutas_de_invalido():
    G = _grafo_pequeno()
    catalogo = _catalogo_pequeno()
    catalogo['sectores']['s1-campamento'] = {'poblacion': 10, 'rutas_de': 'no_existe'}
    with pytest.raises(ValueError):
        simular(G, catalogo, [], _parametros(), semilla=42)


def test_ruta_campamentos():
    assert ruta_campamentos('vina_2024', 'data').name == 'campamentos_por_sector.json'
    assert ruta_campamentos('aluvion_2026') is None


if __name__ == '__main__':
    for nombre, f in list(globals().items()):
        if nombre.startswith('test_'):
            f()
    print('OK')
