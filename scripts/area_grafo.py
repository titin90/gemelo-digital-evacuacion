#!/usr/bin/env python3
"""Área del grafo: zona de evacuación más un buffer (P4-M1, 1,5 km por defecto).

El buffer se calcula en metros (EPSG:32719, UTM 19S) y el resultado se guarda en lon/lat.

    python scripts/area_grafo.py
    python scripts/area_grafo.py --zona insumos/zona_evacuacion_aluvion.geojson --salida insumos/area_grafo_aluvion.geojson
"""
import argparse
import json
from pathlib import Path

import shapely
from pyproj import Transformer
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
CRS_METROS = 32719
QUAD_SEGS = 64  # con 64 segmentos por cuarto de círculo, la cuerda se aleja < 0,2 m del arco de 1,5 km

_A_METROS = Transformer.from_crs(4326, CRS_METROS, always_xy=True)
_A_LONLAT = Transformer.from_crs(CRS_METROS, 4326, always_xy=True)


def a_metros(geom):
    return shapely.transform(geom, lambda c: _xy(_A_METROS, c))


def a_lonlat(geom):
    return shapely.transform(geom, lambda c: _xy(_A_LONLAT, c))


def _xy(transformer, coords):
    import numpy as np
    x, y = transformer.transform(coords[:, 0], coords[:, 1])
    return np.column_stack([x, y])


def leer_geometria(path):
    """Unión de las geometrías de un GeoJSON (FeatureCollection, Feature o geometría)."""
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    if data.get('type') == 'FeatureCollection':
        geoms = [shape(f['geometry']) for f in data['features'] if f.get('geometry')]
    elif data.get('type') == 'Feature':
        geoms = [shape(data['geometry'])]
    else:
        geoms = [shape(data)]
    if not geoms:
        raise ValueError(f'{path} no tiene geometrías')
    return unary_union([g if g.is_valid else g.buffer(0) for g in geoms])


def area_grafo(zona, buffer_m=1500):
    """Zona (lon/lat) + buffer en metros → polígono en lon/lat."""
    return a_lonlat(a_metros(zona).buffer(buffer_m, quad_segs=QUAD_SEGS))


def _relativa(path):
    """Ruta relativa al repo si se puede, para no guardar rutas de la máquina de nadie."""
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return Path(path).name


def guardar_area(area, path, zona_path, buffer_m):
    fc = {'type': 'FeatureCollection', 'features': [{
        'type': 'Feature',
        'properties': {'zona': _relativa(zona_path), 'buffer_m': buffer_m, 'crs_buffer': f'EPSG:{CRS_METROS}'},
        'geometry': mapping(area),
    }]}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(fc, ensure_ascii=False), encoding='utf-8')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--zona', default=ROOT / 'insumos/zona_evacuacion.geojson', type=Path)
    ap.add_argument('--buffer', default=1500, type=float, help='metros (por defecto 1500)')
    ap.add_argument('--salida', default=ROOT / 'insumos/area_grafo.geojson', type=Path)
    a = ap.parse_args(argv)
    zona = leer_geometria(a.zona)
    area = area_grafo(zona, a.buffer)
    guardar_area(area, a.salida, a.zona, a.buffer)
    km2 = a_metros(area).area / 1e6
    print(f'OK: {a.salida} ({km2:.2f} km², bbox {[round(v, 5) for v in area.bounds]})')


if __name__ == '__main__':
    main()
