#!/usr/bin/env python3
"""Población por manzana del Censo 2017 (INE) para el área del grafo (P3-M1).

Fuente: servicio ArcGIS público del INE «Manzana_2017_2» (manzanas urbanas 2017,
campo TOTAL_PERSONAS), el mismo que usa el visor «CENSO 2017 · Manzanas y Entidades».
Sale un GeoJSON en lon/lat con un polígono por manzana y `personas`.

    python scripts/poblacion_censo2017.py
    python scripts/poblacion_censo2017.py --area insumos/area_grafo_aluvion.geojson --salida data/aluvion_2026/poblacion_2017.geojson
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from shapely.geometry import mapping, shape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from area_grafo import leer_geometria  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SERVICIO = ('https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services/'
            'Manzana_2017_2/FeatureServer/0/query')
CAMPOS = {  # campo INE → propiedad de salida
    'MANZENT': 'manzent',
    'COMUNA': 'comuna',
    'TOTAL_PERSONAS': 'personas',
    'TOTAL_VIVIENDAS': 'viviendas',
    'VIV_TIPO_MEDIAGUA': 'mediaguas',
}
POR_PAGINA = 2000  # maxRecordCount del servicio
USER_AGENT = 'gemelo-evacuacion/0.1'


def _solo_xy(coords):
    """El servicio entrega [lon, lat, z, m] con z = 0 y m = null: deja solo lon/lat."""
    if coords and isinstance(coords[0], (int, float)):
        return coords[:2]
    return [_solo_xy(c) for c in coords]


def descargar(bbox, servicio=SERVICIO, pausa=0.5):
    """Manzanas que tocan el bbox (lon_min, lat_min, lon_max, lat_max), paginando."""
    feats, offset = [], 0
    while True:
        q = urllib.parse.urlencode({
            'where': '1=1', 'geometry': ','.join(f'{v:.6f}' for v in bbox),
            'geometryType': 'esriGeometryEnvelope', 'inSR': 4326, 'outSR': 4326,
            'spatialRel': 'esriSpatialRelIntersects', 'outFields': ','.join(CAMPOS),
            'returnGeometry': 'true', 'f': 'geojson',
            'resultOffset': offset, 'resultRecordCount': POR_PAGINA,
        })
        req = urllib.request.Request(f'{servicio}?{q}', headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
        if 'error' in data:
            raise RuntimeError(f'el servicio del INE respondió con error: {data["error"]}')
        pagina = data.get('features', [])
        feats += pagina
        if len(pagina) < POR_PAGINA and not data.get('properties', {}).get('exceededTransferLimit'):
            return feats
        offset += POR_PAGINA
        time.sleep(pausa)


def a_unidades(features, area):
    """Normaliza las manzanas y deja las que intersectan el área."""
    salida = []
    for f in features:
        if not f.get('geometry'):
            continue
        f['geometry']['coordinates'] = _solo_xy(f['geometry']['coordinates'])
        g = shape(f['geometry'])
        if not g.is_valid:
            g = g.buffer(0)
        if g.is_empty or not g.intersects(area):
            continue
        p = f.get('properties') or {}
        props = {dst: p.get(src) for src, dst in CAMPOS.items()}
        props['personas'] = props['personas'] or 0
        salida.append({'type': 'Feature', 'properties': props, 'geometry': mapping(g)})
    return salida


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--area', default=ROOT / 'insumos/area_grafo.geojson', type=Path)
    ap.add_argument('--salida', default=ROOT / 'data/poblacion_2017.geojson', type=Path)
    a = ap.parse_args(argv)

    area = leer_geometria(a.area)
    unidades = a_unidades(descargar(area.bounds), area)
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps({'type': 'FeatureCollection', 'fuente': 'censo_2017',
                                    'features': unidades}, ensure_ascii=False), encoding='utf-8')
    total = sum(u['properties']['personas'] for u in unidades)
    comunas = sorted({u['properties']['comuna'] for u in unidades if u['properties']['comuna']})
    print(f'OK: {len(unidades)} manzanas, {total} personas ({", ".join(comunas)}) en {a.salida}')


if __name__ == '__main__':
    main()
