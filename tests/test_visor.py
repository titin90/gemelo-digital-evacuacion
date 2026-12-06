"""Visor: serie minuto a minuto y datos del mapa animado."""
import base64
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import networkx as nx
import numpy as np
import pytest

from src.amenaza.llegada import LlegadaFuego
from src.simulacion.simulador import Simulador, simular
from src.visor.mapa import _Tramos, datos_visor, fuego_para_visor, html_visor
from src.visor.registro import simular_registrado


def _grafo():
    G = nx.MultiDiGraph()
    for n, (x, y) in {'a': (-71.50, -33.03), 'b': (-71.49, -33.03), 'c': (-71.48, -33.03)}.items():
        G.add_node(n, x=x, y=y)
    G.add_edge('a', 'b', key=0, length=800.0, highway='residential', lanes=1)
    G.add_edge('b', 'c', key=0, length=800.0, highway='residential', lanes=1)
    return G


def _catalogo():
    return {
        'sectores': {'s1': {'poblacion': 500}},
        'rutas': [{'id': 'r1', 'sector': 's1', 'destino': 'd1', 'modo': 'pie',
                   'tramos': ['a-b-0', 'b-c-0'], 'tiempo_libre': 20.0}],
    }


PARAMS = {'hora_alerta': '18:00', 'pct_sale_antes': 0.0, 'pct_no_sale': 0.0, 'pct_obedece': 1.0,
          'proporcion_auto_pie': 0.0, 'duracion': 90, 'paso': 1}
CIERRES = [{'edge': 'b-c-0', 'closes_at': '2024-02-02T18:40:00-03:00'}]


def test_serie_calza_con_el_simulador():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    base = simular(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    con = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    assert con['personas_evacuadas_por_sector'] == base['personas_evacuadas_por_sector']
    assert con['personas_en_riesgo_por_sector'] == base['personas_en_riesgo_por_sector']
    serie = con['serie']
    assert serie[-1]['t'] == 90
    ts = [f['t'] for f in serie]
    assert ts == sorted(ts) and len(set(ts)) == len(ts)
    assert any(f['ocupacion'] for f in serie)
    ev = [f['evacuados'] for f in serie]
    assert ev == sorted(ev)


def test_datos_del_mapa():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    gemelo = {
        'bbox': {'lat_min': -33.04, 'lat_max': -33.02, 'lon_min': -71.51, 'lon_max': -71.47},
        'sectores': [{'id': 's1', 'nombre': 'Uno', 'poblacion': 500,
                      'polygon': 'POLYGON ((-71.51 -33.04, -71.47 -33.04, -71.47 -33.02, -71.51 -33.02, -71.51 -33.04))'}],
        'destinos': [{'id': 'd1', 'nombre': 'Plaza', 'lat': -33.03, 'lon': -71.48, 'capacidad': 1000}],
    }
    iso = {'features': [{'type': 'Feature', 'properties': {'hora': '2024-02-02T18:30:00-03:00'},
                         'geometry': {'type': 'Polygon', 'coordinates': [[[-71.49, -33.04], [-71.47, -33.04],
                                                                          [-71.47, -33.02], [-71.49, -33.04]]]}}]}
    d = datos_visor(gemelo, grafos, res, CIERRES, iso, '18:00')
    assert len(d['tramos']) == 2
    assert list(d['cierre'].values()) == [40.0]
    assert d['frentes'][0]['t'] == 30.0
    # la línea de tiempo termina poco después del resultado final: los cuadros de la serie son un prefijo de ella
    ts = [c['t'] for c in d['cuadros']]
    serie_ts = [f['t'] for f in res['serie']]
    serie_ts_set = set(serie_ts)
    serie_ts_cuadros = [c['t'] for c in d['cuadros'] if c['t'] in serie_ts_set]
    assert serie_ts_cuadros and serie_ts_cuadros == serie_ts[:len(serie_ts_cuadros)]
    assert ts[-1] >= max(e['t'] for e in d['eventos'])
    html = html_visor(d)
    assert '/*__DATOS__*/' not in html
    assert json.dumps(d['alerta']) in html


def _gemelo():
    return {
        'bbox': {'lat_min': -33.04, 'lat_max': -33.02, 'lon_min': -71.51, 'lon_max': -71.47},
        'sectores': [{'id': 's1', 'nombre': 'Uno', 'poblacion': 500,
                      'polygon': 'POLYGON ((-71.51 -33.04, -71.47 -33.04, -71.47 -33.02, -71.51 -33.02, -71.51 -33.04))'}],
        'destinos': [{'id': 'd1', 'nombre': 'Plaza', 'lat': -33.03, 'lon': -71.48, 'capacidad': 1000}],
    }


def _bbox_alrededor_de(lon_c, lat_c, margen=0.012):
    return {'lat_min': lat_c - margen, 'lat_max': lat_c + margen,
            'lon_min': lon_c - margen, 'lon_max': lon_c + margen}


def _llegada_standard(tmp_path):
    """LlegadaFuego desde las isócronas sintéticas de tests/test_llegada.py."""
    from tests.test_llegada import _standard, C, _metric_to_lonlat
    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    lon_c, lat_c = _metric_to_lonlat(*C)
    return llegada, lon_c, lat_c


def _celda_valor(res, bbox, lat, lon, paso_grados=0.0002, margen_grados=0.003):
    """Valor del raster codificado en la celda que contiene (lat, lon)."""
    paso_lat = paso_grados
    paso_lon = paso_grados * 1.2
    lat_max = bbox['lat_max'] + margen_grados
    lon_min = bbox['lon_min'] - margen_grados
    row = int((lat_max - lat) / paso_lat)
    col = int((lon - lon_min) / paso_lon)
    datos = np.frombuffer(base64.b64decode(res['datos']), dtype='<i2').reshape(res['h'], res['w'])
    return int(datos[row, col])


def test_fuego_grilla_y_valores(tmp_path):
    from tests.test_llegada import C, _metric_to_lonlat
    llegada, lon_c, lat_c = _llegada_standard(tmp_path)
    bbox = _bbox_alrededor_de(lon_c, lat_c)
    res = fuego_para_visor(llegada, bbox, '18:00')
    assert res is not None
    datos = np.frombuffer(base64.b64decode(res['datos']), dtype='<i2').reshape(res['h'], res['w'])
    assert datos.shape == (res['h'], res['w'])
    assert abs(_celda_valor(res, bbox, lat_c, lon_c)) <= 10
    lon_400, lat_400 = _metric_to_lonlat(C[0] + 400, C[1])
    assert abs(_celda_valor(res, bbox, lat_400, lon_400) - 100) <= 15
    assert _celda_valor(res, bbox, bbox['lat_max'], bbox['lon_max']) == 32767


def test_fuego_alerta_desplazada(tmp_path):
    llegada, lon_c, lat_c = _llegada_standard(tmp_path)
    bbox = _bbox_alrededor_de(lon_c, lat_c)
    res = fuego_para_visor(llegada, bbox, '18:20')
    assert res is not None
    assert abs(_celda_valor(res, bbox, lat_c, lon_c) + 200) <= 10


def test_fuego_sin_raster():
    assert fuego_para_visor(None, {'lat_min': 0, 'lat_max': 0.01,
                                  'lon_min': 0, 'lon_max': 0.01}, '18:00') is None
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    d = datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00')
    assert d['fuego'] is None


def test_fuego_cubre_lo_mismo_con_cualquier_hora_de_alerta(tmp_path):
    """Lado a lado: el raster del fuego no puede depender de la hora de alerta, o el mapa con
    la alerta más temprana deja isócronas fuera del raster (contorno sin relleno)."""
    llegada, lon_c, lat_c = _llegada_standard(tmp_path)
    gemelo = _gemelo()
    gemelo['bbox'] = _bbox_alrededor_de(lon_c, lat_c, margen=0.004)
    b = gemelo['bbox']
    # isócrona de las 18:30 que se sale del bbox del gemelo hacia el norte
    lejos = b['lat_max'] + 0.008
    iso = {'features': [{'type': 'Feature', 'properties': {'hora': '2024-02-02T18:30:00-03:00'},
                         'geometry': {'type': 'Polygon', 'coordinates': [[
                             [b['lon_min'], b['lat_min']], [b['lon_max'], b['lat_min']],
                             [b['lon_max'], lejos], [b['lon_min'], lejos], [b['lon_min'], b['lat_min']]]]}}]}
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    temprana = datos_visor(gemelo, grafos, res, CIERRES, iso, '18:00', llegada=llegada)['fuego']
    tardia = datos_visor(gemelo, grafos, res, CIERRES, iso, '18:40', llegada=llegada)['fuego']
    assert temprana['bounds'] == tardia['bounds']
    assert (temprana['w'], temprana['h']) == (tardia['w'], tardia['h'])
    assert temprana['bounds'][1][0] >= lejos


def test_javascript_valido_con_fuego(tmp_path):
    import os
    import re
    import shutil
    import subprocess
    import tempfile

    llegada, lon_c, lat_c = _llegada_standard(tmp_path)
    gemelo = _gemelo()
    gemelo['bbox'] = _bbox_alrededor_de(lon_c, lat_c)
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    d = datos_visor(gemelo, grafos, res, CIERRES, {}, '18:00', llegada=llegada)
    assert d['fuego'] is not None
    html = html_visor(d)
    m = re.search(r'<script>([\s\S]*?)</script>', html)
    assert m
    if shutil.which('node') is None:
        pytest.skip('node no disponible')
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
        f.write(m.group(1))
        path = f.name
    try:
        subprocess.run(['node', '--check', path], check=True, capture_output=True)
    finally:
        os.unlink(path)


def test_flujo_cuadra_con_la_ocupacion():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    for fila in res['serie']:
        flujo = fila.get('flujo', [])
        total = sum(et + ec for _, _, et, ec in flujo)
        assert abs(total - fila['en_camino']) <= 1
        for edge_id, modo, et, ec in flujo:
            assert modo == 'pie'
            assert edge_id in {'a-b-0', 'b-c-0'}


def test_tiempos_de_tramo():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    sim = Simulador(grafos, _catalogo(), CIERRES, PARAMS)
    assert res['tiempos_tramo']['a-b-0']['pie'] == sim._t('a-b-0', 'pie')
    assert res['tiempos_tramo']['a-b-0']['pie'] > 0


def test_sentido_de_los_tramos():
    G = nx.MultiDiGraph()
    for n, (x, y) in {'a': (-71.50, -33.03), 'b': (-71.49, -33.03), 'c': (-71.48, -33.03)}.items():
        G.add_node(n, x=x, y=y)
    G.add_edge('a', 'b', key=0, length=800.0, highway='residential', lanes=1)
    G.add_edge('b', 'a', key=0, length=800.0, highway='residential', lanes=1)
    tramos = _Tramos({'auto': G, 'pie': G})
    assert tramos.id('a-b-0') == tramos.id('b-a-0')
    assert tramos.sentido('a-b-0') == 1
    assert tramos.sentido('b-a-0') == -1


def test_datos_del_mapa_con_fl_y_tt():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    d = datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00')
    assert set(d['tt'].keys()) == {'0|pie', '1|pie'}
    assert all(v > 0 for v in d['tt'].values())
    for c in d['cuadros']:
        for i, sentido, modo, et, ec in c['fl']:
            assert sentido == 1
            assert modo == 'pie'


def test_javascript_valido():
    import os
    import re
    import shutil
    import subprocess
    import tempfile

    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    d = datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00')
    html = html_visor(d)
    m = re.search(r'<script>([\s\S]*?)</script>', html)
    assert m
    if shutil.which('node') is None:
        pytest.skip('node no disponible')
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
        f.write(m.group(1))
        path = f.name
    try:
        subprocess.run(['node', '--check', path], check=True, capture_output=True)
    finally:
        os.unlink(path)


def test_puntos_y_eventos_del_relato():
    from src.visor.mapa import _eventos
    gemelo = {'sectores': [{'id': 'S1', 'nombre': 'Sur · salida por A',
                            'polygon': 'POLYGON ((0 0, 1 0, 1 1, 0 1, 0 0))'}]}
    grupos = [{'id': 'S1', 'sector': 'S1', 'campamento': False, 'n': 10, 'total': 100}]
    cuadros = [{'t': float(t), 'ev': ev, 'ri': ri, 'ca': ca, 'sg': [[ev, ri, ca]]}
               for t, ev, ri, ca in ((-2, 0, 0, 0), (0, 0, 0, 10), (5, 30, 10, 40), (10, 60, 20, 0), (15, 60, 20, 0))]
    ev = _eventos(gemelo, cuadros, grupos, [], {}, 'el fuego', 100)
    tipos = [e['tipo'] for e in ev]
    assert tipos[0] == 'alerta' and tipos[-1] == 'final'
    assert [e['t'] for e in ev] == sorted(e['t'] for e in ev)
    final = ev[-1]
    assert final['t'] == 10.0  # cuando las cifras dejan de cambiar
    assert '60 personas en bajo riesgo' in final['texto'] and '20 en riesgo' in final['texto']


def test_margen_20_min():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), [], PARAMS, semilla=3)
    d = datos_visor(_gemelo(), grafos, res, [], {}, '18:00')
    assert d['cuadros'][0]['t'] <= -20


def test_ventana_natural():
    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    d = datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00')
    alert = 18 * 60
    assert d['ventana_natural'][0] == alert + d['cuadros'][0]['t']
    assert d['ventana_natural'][1] == alert + d['cuadros'][-1]['t']
    d2 = datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00', recortar=False)
    assert len(d2['cuadros']) >= len(d['cuadros'])


def test_aplicar_ventana():
    from src.visor.mapa import aplicar_ventana
    grupos = [{'id': 's1', 'sector': 's1', 'campamento': False, 'n': 10, 'total': 100}]
    cuadros = [{'t': float(t), 'ev': 100 + t, 'ri': 5, 'ca': 0, 'oc': {}, 'fl': [],
                'sg': [[100 + t, 5, 0]]} for t in range(-10, 36)]
    datos = {'alerta': '18:00', 'cuadros': cuadros,
             'eventos': [{'t': 0, 'tipo': 'alerta', 'titulo': 'x', 'texto': 'y'},
                         {'t': 50, 'tipo': 'final', 'titulo': 'z', 'texto': 'w'},
                         {'t': 70, 'tipo': 'amenaza', 'titulo': 'fuera', 'texto': 'fuera'}],
             'grupos': grupos}
    d = aplicar_ventana(datos, 1050, 1140)
    ts = [c['t'] for c in d['cuadros']]
    assert ts[0] == -30 and ts[-1] == 60
    assert ts == list(range(-30, 61))
    assert [e['t'] for e in d['eventos']] == [0, 50]
    # el relleno inicial es vacío
    assert all(c['ev'] == 0 and c['ri'] == 0 and c['ca'] == 0 and c['oc'] == {} and c['fl'] == []
               for c in d['cuadros'] if c['t'] < -10)
    # el relleno final copia ev y ri del último cuadro original
    ultimo = d['cuadros'][-1]
    assert ultimo['ev'] == 135 and ultimo['ri'] == 5
    assert ultimo['ca'] == 0 and ultimo['oc'] == {} and ultimo['fl'] == []


def test_javascript_valido_con_sync():
    import os
    import re
    import shutil
    import subprocess
    import tempfile

    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    d = datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00')
    d['sync'] = 'test-sync'
    html = html_visor(d)
    m = re.search(r'<script>([\s\S]*?)</script>', html)
    assert m
    if shutil.which('node') is None:
        pytest.skip('node no disponible')
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
        f.write(m.group(1))
        path = f.name
    try:
        subprocess.run(['node', '--check', path], check=True, capture_output=True)
    finally:
        os.unlink(path)


def test_aluvion_en_el_visor(tmp_path):
    from src.visor.mapa import aluvion_para_visor
    tray = tmp_path / 'trayectoria.geojson'
    tray.write_text(json.dumps({'type': 'FeatureCollection', 'features': [{
        'type': 'Feature', 'properties': {'hora': '2024-02-02T18:10:00-03:00'},
        'geometry': {'type': 'LineString', 'coordinates': [[-71.50, -33.03], [-71.48, -33.03]]}}]}))
    al = aluvion_para_visor(tray, 3.0, adelantar_min=5)
    assert al['linea'][0] == [-33.03, -71.5]          # [lat, lon] desde la boca
    assert al['hora'].startswith('2024-02-02T18:05')   # adelantada como los cierres
    assert aluvion_para_visor(tmp_path / 'no_existe.geojson', 3.0) is None

    grafos = {'auto': _grafo(), 'pie': _grafo()}
    res = simular_registrado(grafos, _catalogo(), CIERRES, PARAMS, semilla=3)
    d = datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00', amenaza='el aluvión', aluvion=al)
    assert d['aluvion']['t0'] == 5.0 and d['aluvion']['vel_m_min'] == 180.0
    assert any(e['titulo'] == 'El aluvión baja por la quebrada' and e['t'] == 5.0 for e in d['eventos'])
    assert datos_visor(_gemelo(), grafos, res, CIERRES, {}, '18:00')['aluvion'] is None


def _resultado_con_cambios():
    """Un sector que pasa de r1 a r2 en el minuto 5, con r1 descartada desde ahí."""
    asig_1 = {'s1|pie': {'r1': 1.0}}
    asig_2 = {'s1|pie': {'r2': 1.0}}
    return {
        'rutas_tramos': {'r1': {'modo': 'pie', 'tramos': ['a-b-0', 'b-c-0']},
                         'r2': {'modo': 'pie', 'tramos': ['a-b-0']}},
        'convergencia': [
            {'t': 0, 'asignacion': asig_1, 'descartadas': [], 'margenes': {'r1': 30}},
            {'t': 1, 'asignacion': asig_1, 'descartadas': [], 'margenes': {'r1': 25}},
            {'t': 5, 'asignacion': asig_2, 'descartadas': ['r1'], 'margenes': {'r2': 4},
             'decision_humana': ['s1|pie']},
        ],
        'desbordes_por_tramo': [],
    }


def test_visor_de_rutas_precalcula_todos_los_cambios():
    from src.visor.rutas import datos_rutas, html_rutas

    grafos = {'auto': _grafo(), 'pie': _grafo()}
    d = datos_rutas(_gemelo(), _resultado_con_cambios(), grafos, CIERRES, '18:00', str.upper, 10)
    assert [p['t'] for p in d['pasos']] == [0, 5]
    assert [p['hora'] for p in d['pasos']] == ['18:00', '18:05']
    inicial, cambio = d['pasos']
    assert inicial['cambios'] == [] and inicial['asignacion'][0]['ruta'] == 'r1'
    assert cambio['cambios'] == [{'sector': 'Uno', 'clave': 's1|pie', 'modo': 'A pie', 'de': 'R1', 'a': 'R2'}]
    assert cambio['descartadas'] == ['r1']
    assert cambio['filas'][0]['estado'] == 'confirmar' and cambio['filas'][0]['margen'] == '4 min'
    assert set(d['rutas']) == {'r1', 'r2'} and d['rutas']['r1']['nombre'] == 'R1'
    # el corte de b-c-0 (18:40) cae después del último cambio: no hace falta enviarlo
    assert d['cortadas'] == []
    assert '/*__DATOS__*/null' not in html_rutas(d)


def test_javascript_valido_rutas():
    import os
    import re
    import shutil
    import subprocess
    import tempfile

    from src.visor.rutas import datos_rutas, html_rutas

    grafos = {'auto': _grafo(), 'pie': _grafo()}
    html = html_rutas(datos_rutas(_gemelo(), _resultado_con_cambios(), grafos, CIERRES, '18:00', str, 10))
    m = re.search(r'<script>([\s\S]*?)</script>', html)
    assert m
    if shutil.which('node') is None:
        pytest.skip('node no disponible')
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as f:
        f.write(m.group(1))
        path = f.name
    try:
        subprocess.run(['node', '--check', path], check=True, capture_output=True)
    finally:
        os.unlink(path)
