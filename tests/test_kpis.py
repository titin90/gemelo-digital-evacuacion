"""KPIs de valor agregado: cálculo sobre salidas sintéticas del simulador."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.kpis import kpi_robustez, kpis_caso
from src.kpis.indicadores import (a_salvo_en, area_barrido, costo_demora, exposicion, punto_activacion,
                                  tiempo_a_pct)
from src.kpis.indicadores import favorable, formatear, unidad_visible


def _serie(evac, en_camino):
    return [{'t': t, 'evacuados': e, 'en_camino': c, 'pct_evacuado': e, 'pct_en_riesgo': 0.0}
            for t, (e, c) in enumerate(zip(evac, en_camino))]


def _res(riesgo, evac, cola, desbordes=0, serie=None):
    return {'personas_en_riesgo_por_sector': {'s1': riesgo},
            'personas_evacuadas_por_sector': {'s1': evac},
            'balance_por_sector': {'s1': 100.0},
            'colas_por_tramo': {'e1': cola},
            'desbordes_por_tramo': [{}] * desbordes,
            'serie': serie or []}


def test_funciones_basicas():
    serie = _serie([0, 20, 50, 90], [10, 10, 0, 0])
    assert tiempo_a_pct(serie, 50) == 2
    assert tiempo_a_pct(serie, 95) is None
    assert a_salvo_en(serie, 1) == 20
    assert exposicion(serie) == 10 + 5
    barrido = [(600, 5.0), (610, 10.0), (620, 30.0)]
    assert punto_activacion(barrido, 100, 0.90) == 610
    assert punto_activacion(barrido, 100, 0.99) is None
    assert costo_demora(barrido, '10:00', '10:20') == 25 / 20
    assert area_barrido(barrido) == 10 * 7.5 + 10 * 20


def test_kpis_caso_compara_con_la_linea_base():
    sistema = _res(10, 90, 40, desbordes=1, serie=_serie([0, 40, 90], [50, 10, 0]))
    base = _res(30, 70, 80, desbordes=3, serie=_serie([0, 20, 70], [50, 30, 0]))
    b_sis = [(600, 5.0), (610, 10.0)]
    b_base = [(600, 20.0), (610, 30.0)]
    k = {x['id']: x for x in kpis_caso(sistema, base, b_sis, b_base, '10:10', hora_deteccion='10:00',
                                         segundos_corrida=4.0, sectores_sin_ruta=0, n_sectores=1,
                                         largo_sae={'s1': 80})}
    assert k['K1']['valor'] == 20
    assert abs(k['K2']['valor'] - 2 / 3) < 1e-9
    assert k['K3']['valor'] == 1.0
    assert k['K5']['valor'] == '10:10' and k['K5']['base'] is None
    assert abs(k['K0']['valor'] - (30 - 5) / 30) < 1e-9
    assert k['K8b']['valor'] == 30 - 5
    assert k['K11']['valor'] == 0.5
    assert k['K12']['valor'] == 2
    assert k['K16']['valor'] == 1.0


def test_robustez_da_rango():
    pares = {'base': (_res(10, 0, 0), _res(30, 0, 0)), 'pesimista': (_res(40, 0, 0), _res(35, 0, 0))}
    assert kpi_robustez(pares)['valor'] == [-5, 20]


def test_formatear():
    assert formatear(None, 'personas') == '—'
    assert formatear(0.934, '%') == '93 %'
    assert formatear(11235.4, 'personas') == '11.235'
    assert formatear(142.63, 'personas/min') == '142,6'
    assert formatear([436, 648], 'personas') == '436 a 648'
    assert formatear('17:40', 'hora') == '17:40'
    assert unidad_visible('%') == '' and unidad_visible('min') == 'min'


def test_favorable():
    assert favorable({'valor': 3, 'mejor': 'mayor'}) is True
    assert favorable({'valor': -0.05, 'mejor': 'mayor'}) is False
    assert favorable({'valor': 0, 'mejor': 'mayor'}) is None
    assert favorable({'valor': 142.6, 'mejor': 'menor'}) is None
    assert favorable({'valor': '17:40', 'mejor': 'mayor'}) is None
    assert favorable({'valor': [-159, 388], 'mejor': 'mayor'}) is None
    assert favorable({'valor': [436, 648], 'mejor': 'mayor'}) is True
