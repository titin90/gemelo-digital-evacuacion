"""Mensaje SAE por sector."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.sae.mensaje import calles_principales, mensaje_sae, mensajes_por_sector


def _tramo(nombre, largo):
    return {'nombre': nombre, 'largo_m': largo}


SECTOR = {'id': 'NE', 'nombre': 'Nordeste · salida por Millaray'}
DESTINO = {'id': 'liceo', 'nombre': 'Liceo Industrial A-35', 'tipo': 'punto'}


def test_sin_tildes_mayusculas_y_corto():
    ruta = {'tramos': [_tramo('Pasaje Ñuñoa', 50), _tramo('Avenida Gabriela Mistral', 900)]}
    m = mensaje_sae(SECTOR, ruta, DESTINO)
    assert m == 'EVACUAR SECTOR NORDESTE POR PJE NUNOA Y AV GABRIELA MISTRAL HACIA LICEO INDUSTRIAL A-35'
    assert len(m) <= 90
    assert m.isascii() and m == m.upper()


def test_calles_principales_por_metros_en_orden_de_recorrido():
    ruta = {'tramos': [_tramo('A', 10), _tramo('B', 500), _tramo(None, 999),
                       _tramo('C', 300), _tramo('A', 5)]}
    assert calles_principales(ruta) == ['B', 'C']


def test_nombre_en_lista_de_osmnx():
    ruta = {'tramos': [{'nombre': ['Millaray', 'Otra'], 'largo_m': 100}]}
    assert calles_principales(ruta) == ['MILLARAY']


def test_se_acorta_hasta_90():
    ruta = {'tramos': [_tramo('Avenida Presidente Eduardo Frei Montalva Norte', 900),
                       _tramo('Avenida General Carlos Ibanez del Campo Oriente', 800)]}
    destino = {'nombre': 'Estadio Municipal Sausalito de Vina del Mar', 'tipo': 'punto'}
    assert len(mensaje_sae(SECTOR, ruta, destino)) <= 90


def test_sumidero_se_nombra_por_la_via():
    ruta = {'tramos': [_tramo('Millaray', 100)]}
    destino = {'nombre': 'Sumidero norte (Las Azucenas)', 'tipo': 'sumidero'}
    assert mensaje_sae(SECTOR, ruta, destino).endswith('HACIA LAS AZUCENAS')


def test_por_sector_y_sin_ruta_queda_none():
    gemelo = {'sectores': [SECTOR, {'id': 'S', 'nombre': 'Sur'}], 'destinos': [DESTINO]}
    catalogo = {'modos': {'a_pie': [
        {'id': 'r1', 'sector': 'NE', 'destino': 'liceo', 'tramos': [_tramo('Millaray', 100)]},
    ]}}
    m = mensajes_por_sector(gemelo, catalogo)
    assert m['NE'] == 'EVACUAR SECTOR NORDESTE POR MILLARAY HACIA LICEO INDUSTRIAL A-35'
    assert m['S'] is None


def test_sectores_con_el_mismo_rumbo_se_distinguen():
    gemelo = {'sectores': [{'id': 'N', 'nombre': 'Norte · salida por Lautaro'},
                           {'id': 'N2', 'nombre': "Norte · salida por Augusto D'Halmar"}],
              'destinos': [DESTINO]}
    catalogo = {'modos': {'a_pie': [
        {'id': 'r1', 'sector': 'N', 'destino': 'liceo', 'tramos': [_tramo('Millaray', 100)]},
        {'id': 'r2', 'sector': 'N2', 'destino': 'liceo', 'tramos': [_tramo('Millaray', 100)]},
    ]}}
    m = mensajes_por_sector(gemelo, catalogo)
    assert m['N'].startswith('EVACUAR SECTOR NORTE LAUTARO POR')
    assert m['N2'].startswith('EVACUAR SECTOR NORTE AUGUSTO D HALMAR POR')


def test_asignacion_explicita_manda():
    gemelo = {'sectores': [SECTOR], 'destinos': [DESTINO]}
    catalogo = {'modos': {'a_pie': [
        {'id': 'r1', 'sector': 'NE', 'destino': 'liceo', 'tramos': [_tramo('Millaray', 100)]},
        {'id': 'r2', 'sector': 'NE', 'destino': 'liceo', 'tramos': [_tramo('Darwin', 100)]},
    ]}}
    assert 'DARWIN' in mensajes_por_sector(gemelo, catalogo, asignacion={'NE': 'r2'})['NE']
