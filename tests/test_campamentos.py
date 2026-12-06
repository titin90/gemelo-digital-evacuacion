"""Tests de campamentos por sector (src/campamentos/campamentos.py, interfaz I5)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import networkx as nx
import pytest
from pyproj import Transformer
from shapely.geometry import Polygon, box, mapping

from src.campamentos.campamentos import (campamentos_por_sector, leer_campamentos,
                                         nodos_en_campamentos, poligono_sector)

A_LL = Transformer.from_crs('EPSG:32719', 'EPSG:4326', always_xy=True)
X0, Y0 = 260000.0, 6343000.0     # cerca de El Olivar, en UTM 19S


def ll(x, y):
    return A_LL.transform(X0 + x, Y0 + y)


def caja(x0, y0, x1, y1):
    """Rectángulo en metros relativos a (X0, Y0), devuelto en lon/lat."""
    return Polygon([ll(x0, y0), ll(x1, y0), ll(x1, y1), ll(x0, y1)])


def gemelo():
    """Dos sectores de 1 km × 1 km lado a lado: O (oeste) y E (este)."""
    return {'sectores': [
        {'id': 'O', 'polygon': caja(0, 0, 1000, 1000).wkt},
        {'id': 'E', 'polygon': caja(1000, 0, 2000, 1000).wkt},
    ]}


def fc(*features):
    return {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': props, 'geometry': mapping(geom)}
        for geom, props in features]}


def test_campamento_mitad_en_cada_sector_reparte_50_50():
    camp = fc((caja(900, 400, 1100, 600), {'nombre': 'A', 'familias': 100}))
    r = campamentos_por_sector(gemelo(), leer_campamentos(camp))
    assert r['O'] == pytest.approx(155, rel=1e-3)
    assert r['E'] == pytest.approx(155, rel=1e-3)


def test_parte_fuera_de_los_sectores_no_se_cuenta():
    camp = fc((caja(1900, 400, 2100, 600), {'familias': 10}))
    r = campamentos_por_sector(gemelo(), leer_campamentos(camp))
    assert set(r) == {'E'}
    assert r['E'] == pytest.approx(15.5, rel=1e-3)


def test_sin_familias_usa_las_huellas():
    camp = fc((caja(100, 100, 300, 300), {'nombre': 'sin catastro'}))
    huellas = [caja(120 + 40 * i, 150, 135 + 40 * i, 165) for i in range(4)]
    huellas.append(caja(500, 500, 515, 515))           # fuera del campamento
    c = leer_campamentos(camp, huellas=huellas)[0]
    assert c['fuente_personas'] == 'huellas'
    assert c['personas'] == pytest.approx(4 * 3.1)


def test_sin_familias_ni_huellas_queda_en_cero():
    c = leer_campamentos(fc((caja(100, 100, 300, 300), {})))[0]
    assert c['personas'] == 0 and c['fuente_personas'] == 'sin_dato'
    assert campamentos_por_sector(gemelo(), [c]) == {}


def test_familias_mandan_sobre_las_huellas():
    camp = fc((caja(100, 100, 300, 300), {'familias': 2}))
    c = leer_campamentos(camp, huellas=[caja(150, 150, 160, 160)])[0]
    assert c['fuente_personas'] == 'familias' and c['personas'] == pytest.approx(6.2)


def test_nodos_en_campamentos():
    G = nx.MultiDiGraph()
    for n, (x, y) in {1: (150, 150), 2: (250, 250), 3: (600, 600), 4: (310, 200)}.items():
        lon, lat = ll(x, y)
        G.add_node(n, x=lon, y=lat)
    camp = leer_campamentos(fc((caja(100, 100, 300, 300), {'familias': 5})))
    assert nodos_en_campamentos(G, camp) == {1, 2}      # 4 queda a 10 m, fuera
    assert nodos_en_campamentos(nx.MultiDiGraph(), camp) == set()


def test_sector_sin_polygon_usa_el_bbox_lat_lon():
    lon0, lat0 = ll(0, 0)
    lon1, lat1 = ll(1000, 1000)
    pol = poligono_sector({'id': 'X', 'bbox': [lat0, lat1, lon0, lon1]})
    assert pol.equals(box(lon0, lat0, lon1, lat1))


def test_interfaz_i5_con_rutas(tmp_path):
    pg, pc = tmp_path / 'gemelo.json', tmp_path / 'campamentos.geojson'
    pg.write_text(json.dumps(gemelo()))
    pc.write_text(json.dumps(fc((caja(200, 200, 400, 400), {'familias': 10}))))
    assert campamentos_por_sector(pg, pc) == {'O': pytest.approx(31)}
    G = nx.Graph()
    G.add_node('a', x=ll(300, 300)[0], y=ll(300, 300)[1])
    assert nodos_en_campamentos(G, pc) == {'a'}


def test_script_escribe_personas_por_sector(tmp_path):
    pg, pc = tmp_path / 'gemelo.json', tmp_path / 'campamentos.geojson'
    pg.write_text(json.dumps(gemelo()))
    pc.write_text(json.dumps(fc((caja(900, 400, 1100, 600), {'nombre': 'A', 'familias': 100}),
                                (caja(100, 100, 200, 200), {'nombre': 'B'}))))
    salida = tmp_path / 'cps.json'
    r = subprocess.run([sys.executable, '-m', 'src.campamentos.campamentos',
                        '--gemelo', str(pg), '--campamentos', str(pc),
                        '--huellas', str(tmp_path / 'no_existe.geojson'),
                        '--salida', str(salida)],
                       cwd=ROOT, check=True, capture_output=True, text=True)
    out = json.loads(salida.read_text())
    assert out['personas_por_sector'] == {'E': 155.0, 'O': 155.0}
    assert out['total'] == 310.0
    assert out['sin_dato'] == ['B']
    assert 'sin familias ni huellas' in r.stderr
