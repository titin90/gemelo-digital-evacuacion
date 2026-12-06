#!/usr/bin/env python3
"""Modelo de elevación (DEM de 30 m) recortado al área del grafo (P7-M1).

Fuente: Copernicus GLO-30 (bucket público de AWS `copernicus-dem-30m`). Plan B: SRTM de
30 m (bucket público `elevation-tiles-prod`, cuadros «skadi»). Los cuadros se nombran por
su esquina sudoeste (S34 W072 cubre de -34° a -33° y de -72° a -71°). Se leen por HTTP solo
las ventanas necesarias (los archivos son COG), sin descargar los cuadros completos.

Necesita rasterio. Si ninguna fuente responde, el gemelo funciona igual sin pendiente
(tiempos planos) y lo declara en `gemelo.json`.

    python scripts/dem.py
    python scripts/dem.py --area insumos/area_grafo_aluvion.geojson --salida data/aluvion_2026/dem.tif
"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from area_grafo import leer_geometria  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
MARGEN_GRADOS = 0.005  # ~500 m extra para que ningún nodo del grafo quede sin elevación

COPERNICUS = 'https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif'
SRTM = 'https://s3.amazonaws.com/elevation-tiles-prod/skadi/{lat_dir}/{nombre}.hgt.gz'


def _lat(v):
    return f'{"S" if v < 0 else "N"}{abs(v):02d}'


def _lon(v):
    return f'{"W" if v < 0 else "E"}{abs(v):03d}'


def cuadros(bounds):
    """Esquinas sudoeste (lat, lon enteras) de los cuadros de 1° que cubren el bbox."""
    lon_min, lat_min, lon_max, lat_max = bounds
    return [(lat, lon)
            for lat in range(math.floor(lat_min), math.floor(lat_max) + 1)
            for lon in range(math.floor(lon_min), math.floor(lon_max) + 1)]


def urls_copernicus(bounds):
    out = []
    for lat, lon in cuadros(bounds):
        n = f'Copernicus_DSM_COG_10_{_lat(lat)}_00_{_lon(lon)}_00_DEM'
        out.append('/vsicurl/' + COPERNICUS.format(n=n))
    return out


def urls_srtm(bounds):
    out = []
    for lat, lon in cuadros(bounds):
        nombre = f'{_lat(lat)}{_lon(lon)}'
        out.append('/vsigzip//vsicurl/' + SRTM.format(lat_dir=_lat(lat), nombre=nombre))
    return out


def recortar(urls, bounds, salida):
    import rasterio
    from rasterio.merge import merge

    fuentes = [rasterio.open(u) for u in urls]
    try:
        datos, transform = merge(fuentes, bounds=bounds)
        perfil = fuentes[0].profile.copy()
    finally:
        for f in fuentes:
            f.close()
    perfil.update(driver='GTiff', height=datos.shape[1], width=datos.shape[2], transform=transform,
                  count=1, dtype='float32', compress='lzw', tiled=False)
    for k in ('blockxsize', 'blockysize', 'interleave'):
        perfil.pop(k, None)
    Path(salida).parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(salida, 'w', **perfil) as dst:
        dst.write(datos[0].astype('float32'), 1)
    return datos[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--area', default=ROOT / 'insumos/area_grafo.geojson', type=Path)
    ap.add_argument('--salida', default=ROOT / 'data/dem.tif', type=Path)
    a = ap.parse_args(argv)

    x0, y0, x1, y1 = leer_geometria(a.area).bounds
    bounds = (x0 - MARGEN_GRADOS, y0 - MARGEN_GRADOS, x1 + MARGEN_GRADOS, y1 + MARGEN_GRADOS)
    errores = []
    for nombre, urls in (('Copernicus GLO-30', urls_copernicus(bounds)), ('SRTM 30 m', urls_srtm(bounds))):
        try:
            z = recortar(urls, bounds, a.salida)
        except Exception as e:  # noqa: BLE001 — se prueba la siguiente fuente
            errores.append(f'{nombre}: {e}')
            print(f'AVISO: {nombre} no disponible ({e}); se prueba la siguiente fuente', file=sys.stderr)
            continue
        print(f'OK ({nombre}): {a.salida} {z.shape[1]}×{z.shape[0]} px, elevación {z.min():.0f}–{z.max():.0f} m')
        return
    sys.exit('ERROR: ninguna fuente de DEM respondió. La pendiente queda ignorada (declararlo).\n'
             + '\n'.join(errores))


if __name__ == '__main__':
    main()
