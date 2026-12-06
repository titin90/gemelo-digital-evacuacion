#!/usr/bin/env python3
"""Campamentos del catastro de Minvu alrededor del incendio de 2024 (punto 8, paso A).

Descarga los polígonos del Catastro Nacional de Campamentos desde el servicio GeoIDE de
Minvu (ArcGIS REST, público) y deja los que tocan la zona: el perímetro quemado de 2024
más `--margen-m` y el bbox de `data/gemelo.json` si existe. Los polígonos se guardan
enteros: `campamentos_por_sector` reparte su población según el área que cae en cada
sector, así que la parte fuera de la zona no se cuenta.

`familias` = hogares del catastro (`N_HOG`) cuando es mayor que 0. Sin ese dato (los
campamentos nuevos del catastro 2024 que identificó el INE vienen con 0), la propiedad
no se escribe y `leer_campamentos` cuenta huellas de edificios (P8-M1).

Uso:
    python scripts/campamentos_minvu.py [--capa 2024|2022] [--margen-m 500]
        [--comunas "Viña del Mar,Quilpué"] [--salida insumos/campamentos.geojson]
"""
import argparse
import json
import sys
import unicodedata
from datetime import date
from pathlib import Path

import requests
from shapely.geometry import box, mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.amenaza.aluvion import a_metros  # noqa: E402

SERVICIO = ('https://geoide.minvu.cl/server/rest/services/Catastros/'
            'Catastros_campamentos/MapServer')
CAPAS = {2024: 2, 2022: 3}          # id de la capa en el servicio
CAMPOS = {                          # nombre de los campos en cada capa
    2024: {'nombre': 'NOMBRE', 'folio': 'FOLIO', 'comuna': 'COMUNA', 'hogares': 'N_HOG',
           'fuente': 'FUENTE', 'obs': 'OBS'},
    2022: {'nombre': 'NOMBRE', 'folio': 'FOLIO', 'comuna': 'COMUNA', 'hogares': 'N_HOG'},
}


def _sin_tildes(s):
    s = unicodedata.normalize('NFKD', str(s))
    return ''.join(c for c in s if not unicodedata.combining(c)).lower().strip()


def descargar(capa, comunas):
    """FeatureCollection (lon/lat) de los campamentos de las comunas, desde GeoIDE."""
    r = requests.get(f'{SERVICIO}/{CAPAS[capa]}/query', timeout=120, params={
        'where': '1=1' if not comunas else ' OR '.join(
            f"COMUNA LIKE '%{c.split()[-1]}%'" for c in comunas),
        'outFields': '*', 'outSR': 4326, 'f': 'geojson'})
    r.raise_for_status()
    fc = r.json()
    if 'error' in fc:
        raise SystemExit(f'GeoIDE respondió con error: {fc["error"]}')
    objetivo = {_sin_tildes(c) for c in comunas}
    campo = CAMPOS[capa]['comuna']
    fc['features'] = [f for f in fc['features']
                      if not objetivo or _sin_tildes(f['properties'].get(campo)) in objetivo]
    return fc


def zona_de_interes(margen_m):
    """Perímetro 2024 + margen, unido al bbox del gemelo si existe (en metros)."""
    partes = []
    per = ROOT / 'insumos/perimetro_2024.geojson'
    if per.exists():
        fc = json.loads(per.read_text(encoding='utf-8'))
        partes.append(a_metros(unary_union([shape(f['geometry']) for f in fc['features']]))
                      .buffer(margen_m))
    gem = ROOT / 'data/gemelo.json'
    if gem.exists():
        b = json.loads(gem.read_text(encoding='utf-8'))['bbox']
        partes.append(a_metros(box(b['lon_min'], b['lat_min'], b['lon_max'], b['lat_max'])))
    if not partes:
        raise SystemExit('falta insumos/perimetro_2024.geojson y data/gemelo.json: no hay zona')
    return unary_union(partes)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--capa', type=int, choices=sorted(CAPAS), default=2024,
                    help='año del catastro (2022 es el último anterior al incendio)')
    ap.add_argument('--comunas', default='Viña del Mar,Quilpué')
    ap.add_argument('--margen-m', type=float, default=500.0,
                    help='m alrededor del perímetro quemado')
    ap.add_argument('--salida', default=str(ROOT / 'insumos/campamentos.geojson'))
    args = ap.parse_args()

    comunas = [c.strip() for c in args.comunas.split(',') if c.strip()]
    fc = descargar(args.capa, comunas)
    zona = zona_de_interes(args.margen_m)
    campos = CAMPOS[args.capa]

    salida = []
    for f in fc['features']:
        if not f.get('geometry'):
            continue
        geom = shape(f['geometry'])
        geom_m = a_metros(geom)
        if not geom_m.intersects(zona):
            continue
        p = f['properties']
        props = {
            'nombre': p.get(campos['nombre']),
            'folio': p.get(campos['folio']),
            'comuna': p.get(campos['comuna']),
            'catastro': f'Minvu {args.capa}',
            'hectareas': round(geom_m.area / 1e4, 2),
        }
        hogares = p.get(campos['hogares'])
        if hogares and int(hogares) > 0:
            props['familias'] = int(hogares)
        for clave in ('fuente', 'obs'):
            if clave in campos and p.get(campos[clave]):
                props[f'{clave}_minvu'] = p[campos[clave]]
        salida.append({'type': 'Feature', 'properties': props, 'geometry': mapping(geom)})

    salida.sort(key=lambda f: -f['properties']['hectareas'])
    Path(args.salida).write_text(json.dumps({
        'type': 'FeatureCollection',
        'fuente': f'{SERVICIO}/{CAPAS[args.capa]} (Catastro Nacional de Campamentos '
                  f'{args.capa}, Minvu), descargado el {date.today().isoformat()}',
        'features': salida}, ensure_ascii=False, indent=1), encoding='utf-8')

    con = [f for f in salida if 'familias' in f['properties']]
    sin = [f['properties']['nombre'] for f in salida if 'familias' not in f['properties']]
    print(f'{len(salida)} campamentos en la zona (de {len(fc["features"])} en '
          f'{", ".join(comunas)}); {sum(f["properties"]["familias"] for f in con):,} familias '
          f'en {len(con)} → {args.salida}')
    if sin:
        print(f'sin familias (se cuentan con huellas): {", ".join(sin)}')


if __name__ == '__main__':
    main()
