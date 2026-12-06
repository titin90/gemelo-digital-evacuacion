"""Tests del contrato de cierres y del mapeo de carpetas por caso."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

from src.amenaza.cierres import ruta_cierres, cargar_cierres, preparar_cierres


def test_preparar_cierres_adelantar_iso():
    contrato = {'closures': [{'edge': '123-456-0', 'closes_at': '2024-02-02T18:30:00-03:00', 'confidence': 0.7}]}
    res = preparar_cierres(contrato, adelantar_minutos=10)
    assert res == [{'edge': '123-456-0', 'closes_at': '2024-02-02T18:20:00-03:00', 'confidence': 0.7}]
    res = preparar_cierres(contrato, adelantar_minutos=-10)
    assert res[0]['closes_at'] == '2024-02-02T18:40:00-03:00'


def test_preparar_cierres_adelantar_numerico():
    contrato = {'closures': [{'edge': '123-456-0', 'closes_at': 30}]}
    res = preparar_cierres(contrato, adelantar_minutos=5)
    assert res[0]['closes_at'] == 25


def test_preparar_cierres_confianza_minima():
    contrato = {'closures': [
        {'edge': 'a-b-0', 'closes_at': 10, 'confidence': 0.4},
        {'edge': 'b-c-0', 'closes_at': 10},
    ]}
    res = preparar_cierres(contrato, confianza_minima=0.6)
    assert [c['edge'] for c in res] == ['b-c-0']
    assert res[0]['confidence'] == 1.0


def test_preparar_cierres_no_modifica_contrato():
    contrato = {'closures': [{'edge': '123-456-0', 'closes_at': '2024-02-02T18:30:00-03:00', 'confidence': 0.7}]}
    copia = json.loads(json.dumps(contrato))
    preparar_cierres(contrato, adelantar_minutos=10, confianza_minima=0.6)
    assert contrato == copia


def test_cargar_cierres_archivo_inexistente():
    with pytest.raises(FileNotFoundError):
        cargar_cierres(Path('no/existe.json'))


def test_cierre_sentido_inverso():
    from src.simulacion.simulador import simular
    from tests.test_simulacion import _grafo_pequeno, _catalogo_pequeno, _parametros
    G = _grafo_pequeno()
    cat = _catalogo_pequeno()
    res = simular(G, cat, [{'edge': 'destino-sector-0', 'closes_at': 0}],
                  {**_parametros(), 'convergencia': {'activa': False}}, semilla=42)
    assert res['personas_evacuadas_por_sector']['s1'] == pytest.approx(100.0)
    assert res['personas_en_riesgo_por_sector'].get('s1', 0.0) == pytest.approx(0.0)
    assert sorted(res['colas_por_tramo']) == ['medio-destino-0', 'sector-medio-0']


def test_ruta_cierres():
    assert ruta_cierres('incendio_2024', 'data') == Path('data') / 'cierres_vina_2024.json'
    assert ruta_cierres('otro') is None


def test_data_dir_caso_cubre_escenarios():
    from src.gemelo.adapter import DATA_DIR_CASO
    scenarios_dir = Path(__file__).resolve().parent.parent / 'scenarios'
    casos = set()
    for path in scenarios_dir.glob('*.json'):
        with open(path, encoding='utf-8') as f:
            casos.add(json.load(f)['caso'])
    assert casos, 'no se encontraron escenarios en scenarios/'
    for caso in casos:
        assert caso in DATA_DIR_CASO, f'caso {caso} sin DATA_DIR_CASO'


if __name__ == '__main__':
    for nombre, f in list(globals().items()):
        if nombre.startswith('test_'):
            f()
    print('OK')
