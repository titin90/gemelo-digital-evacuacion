"""Tests del raster de llegada y los cierres por tramo (T06)."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pyproj
import pytest
from shapely.geometry import Point, box

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.amenaza.llegada import (
    LlegadaFuego, leer_isocronas, leer_perimetro, cierres_desde_llegada,
    unir_cierres, CRS_METRICO,
)

C = (266000.0, 6343000.0)   # centro sintético, en CRS_METRICO
HORA_BASE = '2024-02-02T18:00:00-03:00'
HORA_MEDIO = '2024-02-02T18:20:00-03:00'
HORA_FIN = '2024-02-02T18:40:00-03:00'

_TRANS_OUT = pyproj.Transformer.from_crs(CRS_METRICO, 'EPSG:4326', always_xy=True)
_TZ_CHILE = timezone(timedelta(hours=-3))


def _metric_to_lonlat(x, y):
    lon, lat = _TRANS_OUT.transform(np.array([x]), np.array([y]))
    return float(lon[0]), float(lat[0])


def _square_feature(center, half, hora=None, confianza=None, open_line=False):
    """Cuadrado de medio lado `half` centrado en `center` (metros), como Feature."""
    cx, cy = center
    g = box(cx - half, cy - half, cx + half, cy + half)
    xs, ys = g.exterior.xy
    lon, lat = _TRANS_OUT.transform(np.array(xs), np.array(ys))
    coords = [[float(lon[i]), float(lat[i])] for i in range(len(xs))]
    props = {}
    if hora is not None:
        props['hora'] = hora
    if confianza is not None:
        props['confianza'] = confianza
    if open_line:
        return {'type': 'Feature', 'properties': props,
                'geometry': {'type': 'LineString', 'coordinates': coords[:-1]}}
    return {'type': 'Feature', 'properties': props,
            'geometry': {'type': 'Polygon', 'coordinates': [coords]}}


def _write_geojson(path, features):
    path.write_text(json.dumps({'type': 'FeatureCollection', 'features': features}))


def _standard(tmp_path):
    """Escenario base: 3 isócronas (200/600/1000 m) y perímetro de 1000 m."""
    iso_path = tmp_path / 'isocronas.geojson'
    per_path = tmp_path / 'perimetro.geojson'
    feats = [
        _square_feature(C, 200, HORA_BASE, 'alta'),
        _square_feature(C, 600, HORA_MEDIO, 'media'),
        _square_feature(C, 1000, HORA_FIN, 'baja'),
    ]
    _write_geojson(iso_path, feats)
    _write_geojson(per_path, [_square_feature(C, 1000)])
    isocronas = leer_isocronas(iso_path)
    perimetro = leer_perimetro(per_path)
    return isocronas, perimetro


def _hora(h, m):
    return datetime(2024, 2, 2, h, m, tzinfo=_TZ_CHILE)


def test_punto_en_c(tmp_path):
    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    lon, lat = _metric_to_lonlat(*C)
    hora, conf = llegada.minima_cerca(Point(lon, lat), radio_m=20)
    assert hora == _hora(18, 0)
    assert conf == pytest.approx(0.8)


def test_punto_a_400m(tmp_path):
    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    lon, lat = _metric_to_lonlat(C[0] + 400, C[1])
    hora, conf = llegada.minima_cerca(Point(lon, lat), radio_m=20)
    assert hora == pytest.approx(_hora(18, 10), abs=timedelta(minutes=1))
    assert conf == pytest.approx(0.8)


def test_punto_a_800m(tmp_path):
    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    lon, lat = _metric_to_lonlat(C[0] + 800, C[1])
    hora, conf = llegada.minima_cerca(Point(lon, lat), radio_m=20)
    assert hora == pytest.approx(_hora(18, 30), abs=timedelta(minutes=1))
    assert conf == pytest.approx(0.6)


def test_punto_fuera_del_perimetro(tmp_path):
    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    lon, lat = _metric_to_lonlat(C[0] + 1200, C[1])
    hora, conf = llegada.minima_cerca(Point(lon, lat), radio_m=20)
    assert hora is None
    assert conf is None


def test_minima_cerca_radio_150(tmp_path):
    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    lon, lat = _metric_to_lonlat(C[0] + 700, C[1])
    hora, conf = llegada.minima_cerca(Point(lon, lat), radio_m=150)
    assert hora == pytest.approx(_hora(18, 17) + timedelta(minutes=0.5),
                                 abs=timedelta(minutes=1))
    assert conf == pytest.approx(0.6)


def test_linestring_abierta_lanza_error(tmp_path):
    iso_path = tmp_path / 'isocronas.geojson'
    feats = [_square_feature(C, 200, HORA_BASE, 'alta', open_line=True)]
    _write_geojson(iso_path, feats)
    with pytest.raises(ValueError, match='la isócrona debe ser un frente cerrado'):
        leer_isocronas(iso_path)


def test_isocronas_desordenadas_se_ordenan(tmp_path):
    iso_path = tmp_path / 'isocronas.geojson'
    feats = [
        _square_feature(C, 1000, HORA_FIN, 'baja'),
        _square_feature(C, 200, HORA_BASE, 'alta'),
        _square_feature(C, 600, HORA_MEDIO, 'media'),
    ]
    _write_geojson(iso_path, feats)
    isocronas = leer_isocronas(iso_path)
    horas = [iso['hora'] for iso in isocronas]
    assert horas == sorted(horas)
    assert horas[0] == _hora(18, 0)
    assert horas[-1] == _hora(18, 40)


def test_isocronas_que_se_cruzan_lanzan_error(tmp_path):
    iso_path = tmp_path / 'isocronas.geojson'
    feats = [
        _square_feature(C, 200, HORA_BASE, 'alta'),
        _square_feature((C[0] + 500, C[1]), 600, HORA_MEDIO, 'media'),
    ]
    _write_geojson(iso_path, feats)
    with pytest.raises(ValueError, match='no se cruzan'):
        leer_isocronas(iso_path)


def test_guardar_y_cargar(tmp_path):
    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    path = tmp_path / 'llegada.npz'
    llegada.guardar(path)
    cargada = LlegadaFuego.cargar(path)
    assert cargada.t_ref == llegada.t_ref
    assert cargada.x0 == llegada.x0
    assert cargada.y0 == llegada.y0
    assert cargada.celda == llegada.celda
    assert cargada.minutos.shape == llegada.minutos.shape
    assert np.allclose(cargada.minutos, llegada.minutos, equal_nan=True)
    assert np.allclose(cargada.confianza, llegada.confianza, equal_nan=True)


def test_cierres_desde_llegada(tmp_path):
    import networkx as nx

    isocronas, perimetro = _standard(tmp_path)
    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)

    G = nx.MultiDiGraph()
    for node, half in (('n1', 400), ('n2', 500), ('n3', 1500), ('n4', 1600)):
        lon, lat = _metric_to_lonlat(C[0] + half, C[1])
        G.add_node(node, x=lon, y=lat)
    G.add_edge('n1', 'n2', key=0)
    G.add_edge('n3', 'n4', key=0)

    cierres = cierres_desde_llegada(G, llegada, margen_m=100)
    assert len(cierres) == 1
    assert cierres[0]['edge'] == 'n1-n2-0'
    closes_at = datetime.fromisoformat(cierres[0]['closes_at'])
    assert closes_at == pytest.approx(_hora(18, 5), abs=timedelta(minutes=1))
    assert cierres[0]['confidence'] == pytest.approx(0.8)


def test_unir_cierres():
    l1 = [{'edge': 'a-b-0', 'closes_at': '2024-02-02T18:20:00-03:00', 'confidence': 0.6}]
    l2 = [{'edge': 'a-b-0', 'closes_at': '2024-02-02T18:10:00-03:00', 'confidence': 0.4},
          {'edge': 'c-d-0', 'closes_at': '2024-02-02T18:30:00-03:00', 'confidence': 0.6}]
    res = unir_cierres(l1, l2)
    assert len(res) == 2
    assert [c['edge'] for c in res] == ['a-b-0', 'c-d-0']
    a_b = res[0]
    assert a_b['closes_at'] == '2024-02-02T18:10:00-03:00'
    assert a_b['confidence'] == pytest.approx(0.4)
