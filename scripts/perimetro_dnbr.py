#!/usr/bin/env python3
"""Perímetro de la zona quemada (incendio 2 feb 2024) por dNBR de Sentinel-2 L2A.

dNBR = NBR(antes) - NBR(después), con NBR = (B8A - B12) / (B8A + B12) a 20 m.
Fuente: Planetary Computer (STAC + COG firmados con token SAS anónimo, sin clave).

Uso:
    .venv/bin/python scripts/perimetro_dnbr.py [--umbral 0.10] [--min-ha 5]

Salidas:
    insumos/perimetro_2024.geojson     perímetro (EPSG:4326)
    data/cache/dnbr_2024.tif           raster dNBR (no versionado)
    data/cache/perimetro_2024_check.png  vista rápida para revisar
"""
import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
import requests
from pyproj import Transformer
from rasterio.features import shapes
from rasterio.windows import from_bounds
from scipy import ndimage
import shapely
from shapely.geometry import box, mapping, shape
from shapely.ops import unary_union

STAC = 'https://planetarycomputer.microsoft.com/api/stac/v1/search'
SAS = 'https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel-2-l2a'

ANTES = 'S2A_MSIL2A_20240202T143741_R096_T19HBD'
DESPUES = 'S2A_MSIL2A_20240212T143741_R096_T19HBD'
# lon_min, lat_min, lon_max, lat_max: Viña del Mar, Quilpué, Lago Peñuelas y Las Tablas.
# Si el perímetro toca este borde, el fuego sigue afuera: ampliar.
AOI = (-71.62, -33.28, -71.34, -32.90)
# SCL: 3 sombra de nube, 6 agua, 8-10 nubes/cirros
SCL_INVALIDO = {0, 1, 3, 6, 8, 9, 10}


def buscar_item(prefijo):
    fecha = prefijo.split('_')[2][:8]
    dia = f'{fecha[:4]}-{fecha[4:6]}-{fecha[6:]}'
    r = requests.post(STAC, json={
        'collections': ['sentinel-2-l2a'],
        'bbox': list(AOI),
        'datetime': f'{dia}T00:00:00Z/{dia}T23:59:59Z',
        'limit': 10,
    }, timeout=60)
    r.raise_for_status()
    for f in r.json()['features']:
        if f['id'].startswith(prefijo):
            return f
    raise SystemExit(f'no se encontró la escena {prefijo}')


def leer(item, banda, token, ref=None):
    """Lee la banda recortada al AOI. Si ref=(transform, shape), remuestrea a esa grilla."""
    href = f"{item['assets'][banda]['href']}?{token}"
    with rasterio.open(href) as src:
        tr = Transformer.from_crs(4326, src.crs, always_xy=True)
        x0, y0 = tr.transform(AOI[0], AOI[1])
        x1, y1 = tr.transform(AOI[2], AOI[3])
        if ref is None:
            win = from_bounds(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1),
                              src.transform).round_offsets().round_lengths()
            data = src.read(1, window=win)
            return data, src.window_transform(win), src.crs
        transform_ref, shape_ref = ref
        left, top = transform_ref.c, transform_ref.f
        right = left + shape_ref[1] * transform_ref.a
        bottom = top + shape_ref[0] * transform_ref.e
        win = from_bounds(left, bottom, right, top, src.transform)
        data = src.read(1, window=win, out_shape=shape_ref,
                        resampling=rasterio.enums.Resampling.nearest)
        return data, transform_ref, src.crs


def reflectancia(dn, item):
    # desde el baseline 04.00 (ene 2022) L2A trae BOA_ADD_OFFSET = -1000
    baseline = float(item['properties'].get('s2:processing_baseline', '05.10'))
    off = -1000 if baseline >= 4.0 else 0
    return (dn.astype('float32') + off) / 10000.0


def nbr(item, token, ref=None):
    b8a, t, crs = leer(item, 'B8A', token, ref)
    ref = ref or (t, b8a.shape)
    b12, _, _ = leer(item, 'B12', token, ref)
    scl, _, _ = leer(item, 'SCL', token, ref)
    nir, swir = reflectancia(b8a, item), reflectancia(b12, item)
    with np.errstate(invalid='ignore', divide='ignore'):
        v = (nir - swir) / (nir + swir)
    valido = (b8a > 0) & ~np.isin(scl, list(SCL_INVALIDO))
    return np.where(valido, v, np.nan), ref, crs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--umbral', type=float, default=0.10,
                    help='dNBR mínimo para considerar quemado (USGS: 0.10 severidad baja)')
    ap.add_argument('--min-ha', type=float, default=5.0,
                    help='descartar manchas menores a esta área (ha)')
    ap.add_argument('--max-dist-m', type=float, default=1500.0,
                    help='descartar manchas a más de esta distancia de la mancha principal')
    ap.add_argument('--salida', default='insumos/perimetro_2024.geojson')
    args = ap.parse_args()

    token = requests.get(SAS, timeout=30).json()['token']
    antes, despues = buscar_item(ANTES), buscar_item(DESPUES)
    print('antes  ', antes['id'], antes['properties']['eo:cloud_cover'], '% nubes')
    print('después', despues['id'], despues['properties']['eo:cloud_cover'], '% nubes')

    nbr_a, ref, crs = nbr(antes, token)
    nbr_d, _, _ = nbr(despues, token, ref)
    dnbr = nbr_a - nbr_d
    transform_ref, shape_ref = ref

    cache = Path('data/cache')
    cache.mkdir(parents=True, exist_ok=True)
    with rasterio.open(cache / 'dnbr_2024.tif', 'w', driver='GTiff', height=shape_ref[0],
                       width=shape_ref[1], count=1, dtype='float32', crs=crs,
                       transform=transform_ref, nodata=np.nan) as dst:
        dst.write(dnbr.astype('float32'), 1)

    # máscara: umbral, limpieza morfológica, descartar manchas chicas, rellenar huecos chicos
    quemado = np.nan_to_num(dnbr, nan=0) >= args.umbral
    quemado = ndimage.binary_opening(quemado, iterations=1)
    quemado = ndimage.binary_closing(quemado, iterations=2)
    px_ha = abs(transform_ref.a * transform_ref.e) / 10000.0
    etiquetas, n = ndimage.label(quemado)
    tam = ndimage.sum(quemado, etiquetas, range(1, n + 1)) * px_ha
    grandes = np.isin(etiquetas, np.nonzero(tam >= args.min_ha)[0] + 1)
    huecos = ndimage.binary_fill_holes(grandes) & ~grandes
    eh, nh = ndimage.label(huecos)
    tam_h = ndimage.sum(huecos, eh, range(1, nh + 1)) * px_ha
    mascara = grandes | np.isin(eh, np.nonzero(tam_h < args.min_ha)[0] + 1)

    polis = [shape(g) for g, v in shapes(mascara.astype('uint8'), mask=mascara,
                                         transform=transform_ref) if v == 1]
    partes = list(getattr(unary_union(polis), 'geoms', [unary_union(polis)]))
    principal = max(partes, key=lambda p: p.area)
    # otros incendios del mismo día o ruido urbano: lejos de la mancha principal
    for p in partes:
        if p.distance(principal) > args.max_dist_m:
            print(f'descartada mancha de {p.area / 10000:,.0f} ha a '
                  f'{p.distance(principal) / 1000:.1f} km de la principal')
    partes = [p for p in partes if p.distance(principal) <= args.max_dist_m]
    geom_utm = unary_union(partes).simplify(20, preserve_topology=True)
    area_ha = geom_utm.area / 10000.0
    a_wgs = Transformer.from_crs(crs, 4326, always_xy=True)
    geom = shapely.transform(geom_utm, lambda xy: np.column_stack(a_wgs.transform(xy[:, 0], xy[:, 1])))
    if not box(*AOI).buffer(-0.002).contains(geom):
        print('AVISO: el perímetro toca el borde del AOI; el fuego sigue afuera')
    n_partes = len(getattr(geom, 'geoms', [geom]))
    print(f'umbral {args.umbral} · {n_partes} polígonos · {area_ha:,.0f} ha')

    fc = {'type': 'FeatureCollection', 'features': [{
        'type': 'Feature',
        'properties': {
            'fuente': 'sentinel-2 dNBR',
            'metodo': f'dNBR(B8A,B12) >= {args.umbral}; manchas >= {args.min_ha} ha; '
                      'apertura/cierre morfológico; simplificado 20 m',
            'confianza': 'media',
            'nota': 'aproximación; revisar bordes urbanos a mano',
            'imagen_antes': antes['id'],
            'imagen_despues': despues['id'],
            'area_ha': round(area_ha),
        },
        'geometry': mapping(geom),
    }]}
    Path(args.salida).write_text(json.dumps(fc, ensure_ascii=False), encoding='utf-8')
    print('guardado', args.salida)

    # vista rápida: dNBR en gris, perímetro en rojo
    try:
        from PIL import Image
        g = np.clip((np.nan_to_num(dnbr) + 0.1) / 0.8, 0, 1)
        rgb = np.stack([g, g, g], -1)
        borde = mascara ^ ndimage.binary_erosion(mascara, iterations=2)
        rgb[borde] = [1, 0.1, 0.1]
        Image.fromarray((rgb * 255).astype('uint8')).save(cache / 'perimetro_2024_check.png')
        print('vista', cache / 'perimetro_2024_check.png')
    except ImportError:
        pass


if __name__ == '__main__':
    main()
