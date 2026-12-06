"""Tests del módulo puro de convergencia (A0a)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from src.simulacion.tramos import parse_edge_id, par, tramo_id
from src.convergencia.convergencia import (
    INF, margen_ruta, reparto, margen_conjunto, plan_del_cerro,
)


def _r(id, sector, tramos=(), tiempos=None, capacidad=10.0, modo='auto'):
    return {'id': id, 'sector': sector, 'modo': modo, 'tramos_ids': list(tramos),
            'tiempos': list(tiempos) if tiempos else [1.0] * len(tramos), 'capacidad': capacidad}


def _ctx(cierres=None, demanda=None, ultimo=None, ocupacion=None):
    return {'cierre_min': {par(e): m for e, m in (cierres or {}).items()},
            'demanda': demanda or {}, 't_salida_ultimo': ultimo or {}, 'ocupacion': ocupacion or {}}


def test_margen():
    r = _r('r', 'S1', ['a-b-0', 'b-c-0'], [5, 3], capacidad=20)
    ctx = _ctx({'b-c-0': 30}, {('S1', 'auto'): 60}, {('S1', 'auto'): 10}, {'a-b-0': 40})
    assert margen_ruta(r, ctx) == 10
    assert margen_ruta(r, ctx, fraccion=0.5) == pytest.approx(11.5)
    assert margen_ruta(r, _ctx({}, {('S1', 'auto'): 60}, {('S1', 'auto'): 10}, {'a-b-0': 40})) == INF
    r_cero = _r('r', 'S1', ['a-b-0', 'b-c-0'], [5, 3], capacidad=0)
    assert margen_ruta(r_cero, ctx) == -INF


def test_reparto():
    r1 = _r('r1', 'S1', ['a-b-0'], capacidad=30)
    r2 = _r('r2', 'S1', ['a-c-0'], capacidad=10)
    fr = reparto([r1, r2])
    assert fr['r1'] == pytest.approx(0.75)
    assert fr['r2'] == pytest.approx(0.25)
    r3 = _r('r3', 'S1', ['a-b-0'], capacidad=0)
    r4 = _r('r4', 'S1', ['a-c-0'], capacidad=0)
    fr2 = reparto([r3, r4])
    assert fr2['r3'] == pytest.approx(0.5)
    assert fr2['r4'] == pytest.approx(0.5)


def test_reparto_mejora_margen():
    r1 = _r('r1', 'S1', ['a-x-0'], tiempos=[2], capacidad=10)
    r2 = _r('r2', 'S1', ['a-y-0'], tiempos=[2], capacidad=10)
    ctx = _ctx({'a-x-0': 40, 'a-y-0': 40}, {('S1', 'auto'): 200}, {('S1', 'auto'): 0})
    assert margen_ruta(r1, ctx, 1.0) == pytest.approx(20)
    fr = reparto([r1, r2])
    assert margen_ruta(r1, ctx, fr['r1']) == pytest.approx(30)
    plan = plan_del_cerro({('S1', 'auto'): [r1, r2]}, ctx, 10)
    assert plan['asignacion'][('S1', 'auto')] == {'r1': pytest.approx(0.5), 'r2': pytest.approx(0.5)}


def test_descarte():
    r1 = _r('r1', 'S1', ['a-x-0'], tiempos=[1], capacidad=10)
    r2 = _r('r2', 'S1', ['a-y-0'], tiempos=[1], capacidad=10)
    ctx = _ctx({'a-x-0': 5})
    plan = plan_del_cerro({('S1', 'auto'): [r1, r2]}, ctx, 10)
    assert plan['descartadas'] == ['r1']
    assert plan['asignacion'][('S1', 'auto')] == {'r2': 1.0}


def test_no_factible_decision_humana():
    r1 = _r('r1', 'S1', ['a-x-0'], tiempos=[1], capacidad=1)
    ctx = _ctx({'a-x-0': 40}, {('S1', 'auto'): 100}, {('S1', 'auto'): 0})
    plan = plan_del_cerro({('S1', 'auto'): [r1]}, ctx, 10)
    assert plan['asignacion'][('S1', 'auto')] is None
    assert plan['decision_humana'] == [('S1', 'auto')]
    assert plan['descartadas'] == []


def test_margen_antes_que_cruces():
    r1a = _r('r1a', 'S1', ['x-y-0'], tiempos=[1], capacidad=10)
    r2a = _r('r2a', 'S2', ['y-x-0'], tiempos=[1], capacidad=10)
    r2b = _r('r2b', 'S2', ['r-s-0'], tiempos=[1], capacidad=10)
    ctx = _ctx({'x-y-0': 51, 'r-s-0': 41})
    plan = plan_del_cerro({('S1', 'auto'): [r1a], ('S2', 'auto'): [r2a, r2b]}, ctx, 10, rutas_plan=3)
    assert plan['asignacion'][('S2', 'auto')] == {'r2a': 1.0}
    assert plan['tramos_compartidos'] == 1


def test_cruces_antes_que_capacidad():
    r1a = _r('r1a', 'S1', ['x-y-0'], tiempos=[1], capacidad=10)
    r2a = _r('r2a', 'S2', ['y-x-0'], tiempos=[1], capacidad=10)
    r2b = _r('r2b', 'S2', ['r-s-0'], tiempos=[1], capacidad=10)
    ctx = _ctx()
    plan = plan_del_cerro({('S1', 'auto'): [r1a], ('S2', 'auto'): [r2a, r2b]}, ctx, 10, rutas_plan=3)
    assert plan['asignacion'][('S2', 'auto')] == {'r2b': 1.0}
    assert plan['tramos_compartidos'] == 0


def test_capacidad_usa_mas_rutas():
    r1a = _r('r1a', 'S1', ['a-b-0'], tiempos=[1], capacidad=10)
    r1b = _r('r1b', 'S1', ['c-d-0'], tiempos=[1], capacidad=5)
    ctx = _ctx()
    plan = plan_del_cerro({('S1', 'auto'): [r1a, r1b]}, ctx, 10, rutas_plan=2)
    assert plan['asignacion'][('S1', 'auto')]['r1a'] == pytest.approx(2 / 3)
    assert plan['asignacion'][('S1', 'auto')]['r1b'] == pytest.approx(1 / 3)


def test_histeresis():
    r1a = _r('r1a', 'S1', ['a-x-0'], tiempos=[1], capacidad=10)
    r1b = _r('r1b', 'S1', ['a-y-0'], tiempos=[1], capacidad=10)
    ctx = _ctx({'a-y-0': 30})
    previo = {('S1', 'auto'): ['r1b']}
    plan = plan_del_cerro({('S1', 'auto'): [r1a, r1b]}, ctx, 10, rutas_plan=1,
                          previo=previo, histeresis=True)
    assert plan['asignacion'][('S1', 'auto')] == {'r1b': 1.0}
    plan2 = plan_del_cerro({('S1', 'auto'): [r1a, r1b]}, ctx, 10, rutas_plan=1,
                           previo=previo, histeresis=False)
    assert plan2['asignacion'][('S1', 'auto')] == {'r1a': 1.0}
    ctx_cierre5 = _ctx({'a-y-0': 5})
    plan3 = plan_del_cerro({('S1', 'auto'): [r1a, r1b]}, ctx_cierre5, 10, rutas_plan=1,
                           previo=previo, histeresis=True)
    assert plan3['asignacion'][('S1', 'auto')] == {'r1a': 1.0}


def test_modos_por_separado():
    r1a = _r('r1a', 'S1', ['x-y-0'], tiempos=[1], capacidad=10, modo='auto')
    r2p = _r('r2p', 'S2', ['x-y-0'], tiempos=[1], capacidad=10, modo='pie')
    ctx = _ctx()
    plan = plan_del_cerro({('S1', 'auto'): [r1a], ('S2', 'pie'): [r2p]}, ctx, 10)
    assert plan['asignacion'][('S1', 'auto')] == {'r1a': 1.0}
    assert plan['asignacion'][('S2', 'pie')] == {'r2p': 1.0}
    assert plan['tramos_compartidos'] == 0


def test_ids():
    assert par('1-2-0') == par('2-1-0')
    assert tramo_id(1, 2, 0) == '1-2-0'
    assert parse_edge_id('1-2-0') == (1, 2, 0)


if __name__ == '__main__':
    for nombre, f in list(globals().items()):
        if nombre.startswith('test_'):
            f()
    print('OK')
