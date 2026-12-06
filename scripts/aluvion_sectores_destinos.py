#!/usr/bin/env python3
"""Borrador de sectores y destinos del aluvión (punto 6, paso E; P6-S3).

No reemplaza la revisión en el mapa: es un punto de partida para geojson.io.

- Sectores: la zona de evacuación partida por la trayectoria, uno a cada lado del cauce.
- Aguas abajo: lo que queda más allá del fin de la trayectoria, en la dirección del flujo.
  El gemelo descarta los sumideros que caen ahí (`--amenaza` del generador; P6-S3).
- Destinos: espacios abiertos de OSM (canchas, parques, colegios) que quedan más altos
  que el cauce frente a ellos, lejos de la boca, a los lados y no aguas abajo. Se elige
  el de más área libre en cada lado, entre los que están a `--max-dist-m` o menos de la zona.
  Si una ribera no tiene nada alto (terreno plano), se elige el de más área
  entre los que no quedan bajo el cauce y están a `--min-lateral-m` o más.

Uso:
    .venv/bin/python scripts/aluvion_sectores_destinos.py

Salidas: insumos/sectores_aluvion.geojson, insumos/destinos_aluvion.geojson,
insumos/aguas_abajo_aluvion.geojson
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import osmium
import rasterio
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, Point, Polygon, mapping, shape
from shapely.ops import split, unary_union

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.amenaza.aluvion import a_metros  # noqa: E402

A_LL = Transformer.from_crs(32719, 4326, always_xy=True)
NOTA = 'borrador automático (scripts/aluvion_sectores_destinos.py); revisar en el mapa'

ABIERTOS = {
    'leisure': {'pitch', 'park', 'playground', 'sports_centre', 'recreation_ground'},
    'amenity': {'school', 'college', 'university'},
    'landuse': {'recreation_ground', 'grass'},
}


def a_lonlat(geom):
    return shapely.transform(geom, lambda xy: np.column_stack(A_LL.transform(xy[:, 0], xy[:, 1])))


def leer_geojson(path):
    fc = json.loads(Path(path).read_text(encoding='utf-8'))
    return [(shape(f['geometry']), f.get('properties') or {}) for f in fc['features']]


def escribir(path, features):
    fc = {'type': 'FeatureCollection', 'features': features}
    Path(path).write_text(json.dumps(fc, ensure_ascii=False, indent=1), encoding='utf-8')


def espacios_abiertos(osm_path):
    """[(geom en metros, tags)] de áreas abiertas, con los edificios descontados."""
    fab = osmium.geom.WKBFactory()
    areas, edificios = [], []

    class H(osmium.SimpleHandler):
        def area(self, a):
            try:
                g = shapely.from_wkb(fab.create_multipolygon(a))
            except Exception:
                return
            if a.tags.get('building'):
                edificios.append(g)
                return
            for clave, valores in ABIERTOS.items():
                if a.tags.get(clave) in valores:
                    areas.append((g, {'clave': clave, 'valor': a.tags.get(clave),
                                      'nombre': a.tags.get('name'),
                                      'osm_way': a.orig_id()}))
                    return

    H().apply_file(str(osm_path), locations=True)
    tree = shapely.STRtree([a_metros(e) for e in edificios]) if edificios else None
    out = []
    for g, tags in areas:
        gm = a_metros(g)
        libre = gm
        if tree is not None:
            cerca = tree.query(gm, predicate='intersects')
            if len(cerca):
                libre = gm.difference(unary_union(tree.geometries.take(cerca)))
        out.append((gm, libre.area, tags))
    return out


def elevacion(dem, pts_m):
    """Elevación en puntos dados en metros (EPSG:32719)."""
    lonlat = [A_LL.transform(p.x, p.y) for p in pts_m]
    return np.array([v[0] for v in dem.sample(lonlat)], dtype=float)


def extender(linea, metros):
    """Prolonga la línea por ambos extremos para que corte la zona de lado a lado."""
    c = list(linea.coords)

    def mas_alla(a, b):
        v = np.array(b) - np.array(a)
        return tuple(np.array(b) + v / (np.linalg.norm(v) or 1) * metros)

    return LineString([mas_alla(c[1], c[0])] + c + [mas_alla(c[-2], c[-1])])


def lado(linea, p):
    """+1 a la izquierda de la línea (mirando aguas abajo), −1 a la derecha."""
    d = linea.project(p)
    a = linea.interpolate(max(d - 5, 0))
    b = linea.interpolate(min(d + 5, linea.length))
    return 1 if (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x) > 0 else -1


def nombre_lado(linea, s):
    """Lado como punto cardinal: el del vector perpendicular a la trayectoria."""
    a, b = np.array(linea.coords[0]), np.array(linea.coords[-1])
    v = (b - a) / np.linalg.norm(b - a)
    normal = np.array([-v[1], v[0]]) * s
    ang = np.degrees(np.arctan2(normal[1], normal[0])) % 360
    return ['oriente', 'norte', 'poniente', 'sur'][int(((ang + 45) % 360) // 90)]


def aguas_abajo(tray, metros=20000):
    """Semiplano más allá del fin de la trayectoria, según la dirección boca → fin."""
    a, b = np.array(tray.coords[0]), np.array(tray.coords[-1])
    v = (b - a) / np.linalg.norm(b - a)
    n = np.array([-v[1], v[0]])
    return Polygon([b + n * metros, b + n * metros + v * metros,
                    b - n * metros + v * metros, b - n * metros])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--zona', default=str(ROOT / 'insumos/zona_evacuacion_aluvion.geojson'))
    ap.add_argument('--trayectoria', default=str(ROOT / 'insumos/trayectoria_aluvion.geojson'))
    ap.add_argument('--osm', default=str(ROOT / 'data/aluvion_2026/cerro.osm'))
    ap.add_argument('--dem', default=str(ROOT / 'data/aluvion_2026/dem.tif'))
    ap.add_argument('--max-dist-m', type=float, default=800,
                    help='distancia máxima de un destino a la zona')
    ap.add_argument('--area', default=str(ROOT / 'insumos/area_grafo_aluvion.geojson'))
    ap.add_argument('--min-dist-boca-m', type=float, default=500,
                    help='distancia mínima de un destino a la boca de la quebrada')
    ap.add_argument('--min-altura-m', type=float, default=20,
                    help='cuánto más alto que el cauce frente a él debe quedar un destino')
    ap.add_argument('--min-area-m2', type=float, default=1500)
    ap.add_argument('--min-lateral-m', type=float, default=400,
                    help='respaldo sin altura: distancia mínima del destino al flujo')
    ap.add_argument('--max-dist-respaldo-m', type=float, default=1500,
                    help='respaldo sin altura: distancia máxima a la zona')
    ap.add_argument('--margen-cauce-m', type=float, default=150,
                    help='distancia mínima de un destino a la trayectoria')
    ap.add_argument('--sectores', default=str(ROOT / 'insumos/sectores_aluvion.geojson'))
    ap.add_argument('--destinos', default=str(ROOT / 'insumos/destinos_aluvion.geojson'))
    ap.add_argument('--aguas-abajo', default=str(ROOT / 'insumos/aguas_abajo_aluvion.geojson'))
    args = ap.parse_args()

    zona = a_metros(unary_union([g for g, _ in leer_geojson(args.zona)]))
    tray = a_metros(leer_geojson(args.trayectoria)[0][0])

    # Sectores
    piezas = [p for p in split(zona, extender(tray, 2000)).geoms if p.area > 0.05 * zona.area]
    por_lado = {}
    for p in piezas:
        por_lado.setdefault(lado(tray, p.representative_point()), []).append(p)
    sectores = []
    for s, ps in sorted(por_lado.items(), reverse=True):
        nombre = nombre_lado(tray, s)
        sectores.append({'type': 'Feature', 'geometry': mapping(a_lonlat(unary_union(ps))),
                         'properties': {'id': nombre[:3].upper(), 'nombre': f'Ribera {nombre}',
                                        'lado': s, 'nota': NOTA}})
    escribir(args.sectores, sectores)

    area = a_metros(unary_union([g for g, _ in leer_geojson(args.area)]))
    abajo = aguas_abajo(tray).intersection(area.buffer(1000))
    escribir(args.aguas_abajo, [{'type': 'Feature', 'geometry': mapping(a_lonlat(abajo)),
                                 'properties': {'nota': NOTA + '; semiplano más allá del fin del flujo'}}])
    boca = Point(tray.coords[0])

    # Destinos
    with rasterio.open(args.dem) as dem:
        candidatos = []
        for gm, area_libre, tags in espacios_abiertos(args.osm):
            c = gm.representative_point()
            if area_libre < args.min_area_m2 or zona.distance(c) > max(args.max_dist_m, args.max_dist_respaldo_m):
                continue
            if tray.distance(c) < args.margen_cauce_m:
                continue
            if abajo.covers(c) or boca.distance(c) < args.min_dist_boca_m:
                continue
            d = tray.project(c)
            z_dest, z_cauce = elevacion(dem, [c, tray.interpolate(d)])
            if z_dest < z_cauce:
                continue
            candidatos.append({'centro': c, 'area_m2': area_libre, 'tags': tags,
                               'lado': lado(tray, c), 'sobre_cauce_m': z_dest - z_cauce,
                               'dist_zona_m': zona.distance(c), 'dist_boca_m': boca.distance(c),
                               'lateral_m': tray.distance(c)})

    destinos = []
    for s in sorted(por_lado, reverse=True):
        altos = [c for c in candidatos if c['lado'] == s and c['sobre_cauce_m'] >= args.min_altura_m
                 and c['dist_zona_m'] <= args.max_dist_m]
        lejanos = [c for c in candidatos if c['lado'] == s and c['lateral_m'] >= args.min_lateral_m
                   and c['dist_zona_m'] <= args.max_dist_respaldo_m]
        if altos:
            c, criterio = max(altos, key=lambda c: c['area_m2']), 'en altura'
        elif lejanos:
            c, criterio = max(lejanos, key=lambda c: c['area_m2']), 'sin altura en esta ribera: a --min-lateral-m o más del flujo'
        else:
            print(f'aviso: sin destino en la ribera {nombre_lado(tray, s)}')
            continue
        t = c['tags']
        nombre = t['nombre'] or {'pitch': 'Cancha', 'park': 'Plaza', 'school': 'Colegio'}.get(
            t['valor'], t['valor'].capitalize())
        lon, lat = A_LL.transform(c['centro'].x, c['centro'].y)
        destinos.append({'type': 'Feature', 'geometry': mapping(Point(lon, lat)), 'properties': {
            'id': f"{t['valor']}_{nombre_lado(tray, s)}",
            'tipo': 'punto', 'direccion': nombre_lado(tray, s),
            'area_m2': round(c['area_m2']), 'nombre': nombre, 'osm_way': t['osm_way'],
            'dist_zona_m': round(c['dist_zona_m']),
            'sobre_cauce_m': round(c['sobre_cauce_m']), 'dist_boca_m': round(c['dist_boca_m']),
            'lateral_m': round(c['lateral_m']), 'criterio': criterio, 'nota': NOTA,
        }})
    escribir(args.destinos, destinos)

    for f in sectores:
        print('sector', f['properties']['id'], f['properties']['nombre'])
    for f in destinos:
        p = f['properties']
        print('destino', p['id'], p['nombre'], p['criterio'], f"{p['area_m2']} m²", f"{p['lateral_m']} m del flujo",
              f"+{p['sobre_cauce_m']} m sobre el cauce", f"{p['dist_zona_m']} m de la zona")
    print(f'{len(candidatos)} candidatos; escritos {args.sectores} y {args.destinos}')


if __name__ == '__main__':
    main()
