"""Tests de los cierres del aluvión (src/amenaza/aluvion.py)."""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import networkx as nx
import pytest
from pyproj import Transformer
from shapely.geometry import LineString

from src.amenaza.aluvion import (cierres_aluvion, es_calle_de_prensa, normalizar_calle)

A_LL = Transformer.from_crs('EPSG:32719', 'EPSG:4326', always_xy=True)
HORA_BOCA = '2026-10-08T16:50:00-03:00'
# boca en metros (UTM 19S), cerca de San Carlos de Apoquindo
X0, Y0 = 360000.0, 6305000.0


def ll(x, y):
    return A_LL.transform(x, y)


def trayectoria():
    """Recta de 2 km hacia el este desde la boca."""
    return LineString([ll(X0, Y0), ll(X0 + 2000, Y0)])


def grafo(multi=True):
    G = nx.MultiDiGraph() if multi else nx.Graph()
    nodos = {
        # calle de prensa que cruza la trayectoria a 1 km de la boca
        1: (X0 + 1000, Y0 - 100), 2: (X0 + 1000, Y0 + 100),
        # tramo sin nombre paralelo al cauce a 30 m
        3: (X0 + 500, Y0 + 30), 4: (X0 + 600, Y0 + 30),
        # tramo sin nombre a 200 m
        5: (X0 + 500, Y0 + 200), 6: (X0 + 600, Y0 + 200),
        # «Av. La Plaza» lejos del cauce (500 m), a la altura de 1,5 km
        7: (X0 + 1450, Y0 + 500), 8: (X0 + 1550, Y0 + 500),
    }
    for n, (x, y) in nodos.items():
        lon, lat = ll(x, y)
        G.add_node(n, x=lon, y=lat)
    G.add_edge(1, 2, name='General Blanche')
    G.add_edge(3, 4)
    G.add_edge(5, 6, name='Pasaje Los Robles')
    G.add_edge(7, 8, name='Av. La Plaza')
    return G


def por_edge(cierres):
    return {c['edge']: c for c in cierres}


def test_calle_de_prensa_a_1km_se_cierra_a_las_165533():
    c = por_edge(cierres_aluvion(grafo(), trayectoria(), HORA_BOCA))['1-2-0']
    esperado = datetime.fromisoformat('2026-10-08T16:55:33-03:00')
    assert abs((datetime.fromisoformat(c['closes_at']) - esperado).total_seconds()) <= 5
    assert c['confidence'] == pytest.approx(0.6)


def test_closes_at_redondeado_a_segundos():
    for c in cierres_aluvion(grafo(), trayectoria(), HORA_BOCA):
        assert datetime.fromisoformat(c['closes_at']).microsecond == 0
        assert '.' not in c['closes_at']


def test_tramo_sin_nombre_a_30m_del_cauce_se_cierra_con_confianza_04():
    c = por_edge(cierres_aluvion(grafo(), trayectoria(), HORA_BOCA))
    assert '3-4-0' in c
    assert c['3-4-0']['confidence'] == pytest.approx(0.4)


def test_tramo_a_200m_sin_nombre_de_prensa_no_se_cierra():
    assert '5-6-0' not in por_edge(cierres_aluvion(grafo(), trayectoria(), HORA_BOCA))


def test_av_la_plaza_coincide_con_avenida_la_plaza():
    assert normalizar_calle('Av. La Plaza') == normalizar_calle('Avenida La Plaza')
    assert es_calle_de_prensa('Av. La Plaza')
    c = por_edge(cierres_aluvion(grafo(), trayectoria(), HORA_BOCA,
                                 max_dist_prensa_m=None))['7-8-0']
    assert c['confidence'] == pytest.approx(0.6)
    # se proyecta a 1,5 km de la boca: 16:50 + 500 s
    hora = datetime.fromisoformat(c['closes_at'])
    assert abs((hora - datetime.fromisoformat('2026-10-08T16:58:20-03:00')).total_seconds()) <= 5


def test_nombres_sin_tildes_mayusculas_y_listas_de_osm():
    assert es_calle_de_prensa('MONSENOR ALVARO DEL PORTILLO')
    assert es_calle_de_prensa('Avenida Monseñor Álvaro del Portillo')
    assert es_calle_de_prensa(['Calle Sin Nombre', 'Camino Otoñal'])
    assert not es_calle_de_prensa('General Blanche Norte')
    assert not es_calle_de_prensa(None)


def test_cauce_explicito_se_suma_a_la_trayectoria():
    # cauce desplazado 170 m al norte: el tramo a 200 m queda a 30 m del cauce,
    # y el tramo a 30 m de la trayectoria sigue cerrado
    cauce = LineString([ll(X0, Y0 + 170), ll(X0 + 2000, Y0 + 170)])
    c = por_edge(cierres_aluvion(grafo(), trayectoria(), HORA_BOCA, cauce=cauce))
    assert '5-6-0' in c and c['5-6-0']['confidence'] == pytest.approx(0.4)
    assert '3-4-0' in c


def test_calle_de_prensa_lejos_de_la_trayectoria_no_se_cierra():
    # «Av. La Plaza» está a 500 m: con límite de 300 m queda fuera
    c = por_edge(cierres_aluvion(grafo(), trayectoria(), HORA_BOCA, max_dist_prensa_m=300))
    assert '7-8-0' not in c
    assert '1-2-0' in c


def test_calle_de_prensa_lejos_pero_junto_al_cauce_se_cierra_por_buffer():
    cauce = LineString([ll(X0 + 1400, Y0 + 520), ll(X0 + 1600, Y0 + 520)])
    c = por_edge(cierres_aluvion(grafo(), trayectoria(), HORA_BOCA, cauce=cauce))
    assert c['7-8-0']['confidence'] == pytest.approx(0.4)


def test_grafo_simple_y_orden_por_hora():
    cierres = cierres_aluvion(grafo(multi=False), trayectoria(), HORA_BOCA,
                              max_dist_prensa_m=None)
    assert {'1-2-0', '3-4-0', '7-8-0'} <= set(por_edge(cierres))
    horas = [c['closes_at'] for c in cierres]
    assert horas == sorted(horas)


def test_velocidad_cambia_la_hora():
    c = por_edge(cierres_aluvion(grafo(), trayectoria(), HORA_BOCA, velocidad_ms=1.0))['1-2-0']
    assert c['closes_at'].startswith('2026-10-08T17:06:40')


def test_script_escribe_el_contrato(tmp_path):
    import osmnx as ox
    G = grafo()
    for _, _, d in G.edges(data=True):
        d['length'] = 100.0
    G.graph['crs'] = 'epsg:4326'
    path_grafo = tmp_path / 'grafo_autos.graphml'
    ox.save_graphml(G, path_grafo)
    path_tray = tmp_path / 'trayectoria.geojson'
    path_tray.write_text(json.dumps({'type': 'FeatureCollection', 'features': [{
        'type': 'Feature', 'properties': {'hora': HORA_BOCA},
        'geometry': {'type': 'LineString', 'coordinates': list(trayectoria().coords)}}]}))
    salida = tmp_path / 'cierres.json'
    subprocess.run([sys.executable, str(ROOT / 'scripts/cierres_aluvion.py'),
                    '--trayectoria', str(path_tray), '--grafo', str(path_grafo),
                    '--cauce', str(tmp_path / 'no_existe.geojson'),
                    '--salida', str(salida)], check=True, capture_output=True)
    contrato = json.loads(salida.read_text())
    assert contrato['case'] == 'aluvion_2026'
    assert contrato['hazard'] == 'debris_flow'
    assert contrato['velocidad_ms'] == 3.0
    assert '1-2-0' in {c['edge'] for c in contrato['closures']}
