"""Tests del comportamiento (conclusiones-datos, punto 5) y de la población (punto 3)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config.escenario import COMPORTAMIENTOS, ConfigEscenario, Escenario, cargar_comportamiento
from src.simulacion.simulador import (
    _tiempos_salida, control_salida, simular, weibull_desde_percentiles, weibull_inversa,
)
from tests.test_simulacion import _catalogo_pequeno, _grafo_pequeno, _parametros

import random


def test_weibull_valores_base():
    # Punto 5, paso B: t5 = 15 y t95 = 50 -> k ≈ 3,38, λ ≈ 36,1, mediana ≈ 32
    k, lam = weibull_desde_percentiles(15, 50)
    assert abs(k - 3.38) < 0.01
    assert abs(lam - 36.1) < 0.1
    assert abs(weibull_inversa(0.05, k, lam) - 15) < 1e-9
    assert abs(weibull_inversa(0.95, k, lam) - 50) < 1e-9
    assert 31 < weibull_inversa(0.5, k, lam) < 33


def test_tiempos_salida_reproducibles_y_en_s():
    p = {'tiempo_salida': (15, 50), 'distribucion_salida': 'weibull', 'cohortes_salida': 20}
    a = _tiempos_salida(random.Random(42), p)
    b = _tiempos_salida(random.Random(42), p)
    assert a == b, 'misma semilla, mismos tiempos'
    assert len(a) == 20
    assert a == sorted(a), 'el muestreo estratificado sale ordenado'
    # la mitad de las cohortes sale cerca de la mediana teórica (~32 min)
    assert 28 < (a[9] + a[10]) / 2 < 36
    # 1 de 20 cohortes por franja: la primera cae antes del t5 aproximado + margen
    assert a[0] < 20 and a[-1] > 45


def test_control_75_min():
    assert control_salida({'tiempo_salida': (15, 50)})['cumple']
    malo = control_salida({'tiempo_salida': (60, 120)})
    assert not malo['cumple']
    assert malo['mediana_min'] > 75


def test_presets_de_comportamiento():
    tabla = {
        'pesimista': (0.10, 0.10, 0.50, 25, 60, 0.50),
        'base': (0.20, 0.05, 0.70, 15, 50, 0.30),
        'optimista': (0.30, 0.02, 0.85, 10, 40, 0.30),
    }
    assert set(COMPORTAMIENTOS) == set(tabla)
    for nombre, esperado in tabla.items():
        c = cargar_comportamiento(nombre)
        obtenido = (c['pct_sale_antes_alerta'], c['pct_no_sale'], c['pct_obedece'],
                    c['tiempo_salida_t5_min'], c['tiempo_salida_t95_min'],
                    c['proporcion_auto_pie'])
        assert obtenido == esperado, nombre
        assert c['distancia_salida_espontanea_m'] == 1000
        assert control_salida({'tiempo_salida': obtenido[3:5]})['cumple'], nombre


def test_escenario_por_defecto_es_base():
    e = Escenario()
    base = cargar_comportamiento('base')
    for k, v in base.items():
        assert e.comportamiento[k] == v, k
    assert e.poblacion['personas_por_vivienda'] == 3.1
    assert e.poblacion['pct_presentes'] == 1.0
    assert e.poblacion['fuente'] == 'censo_2017'


def test_parametros_simulacion():
    e = Escenario().aplicar_comportamiento('pesimista')
    e.poblacion['pct_presentes'] = 0.8
    p = e.parametros_simulacion()
    assert p['pct_sale_antes'] == 0.10
    assert p['tiempo_salida'] == (25, 60)
    assert p['proporcion_auto_pie'] == 0.50
    assert p['pct_presentes'] == 0.8
    assert p['duracion'] == 180 and p['paso'] == 1


def test_ejemplo_vina_carga():
    e = ConfigEscenario().load('ejemplo_vina_2024')
    assert e.comportamiento['escenario_comportamiento'] == 'base'
    assert 'tiempo_salida_min_min' not in e.comportamiento


def test_aviso_campamentos_por_defecto():
    e = Escenario()
    assert e.poblacion['campamentos_modelados'] is False
    assert '2.175' in e.poblacion['aviso_campamentos']
    assert '4.777' in e.poblacion['aviso_campamentos']
    e_vina = ConfigEscenario().load('ejemplo_vina_2024')
    assert e_vina.poblacion['campamentos_modelados'] is False
    assert '2.175' in e_vina.poblacion['aviso_campamentos']
    assert '4.777' in e_vina.poblacion['aviso_campamentos']


def test_pct_presentes_escala_la_poblacion():
    G, cat = _grafo_pequeno(), _catalogo_pequeno()
    total = lambda r: sum(g['tamano'] for g in r['grupos'])
    todos = simular(G, cat, [], {**_parametros(), 'pct_presentes': 1.0}, semilla=1)
    mitad = simular(G, cat, [], {**_parametros(), 'pct_presentes': 0.5}, semilla=1)
    assert abs(total(todos) - 100) < 1e-6
    assert abs(total(mitad) - 50) < 1e-6


if __name__ == '__main__':
    for nombre, f in list(globals().items()):
        if nombre.startswith('test_'):
            f()
    print('OK')
