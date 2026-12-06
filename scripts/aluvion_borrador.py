#!/usr/bin/env python3
"""Borrador de los insumos del aluvión de Las Condes (punto 6, pasos A y B).

No reemplaza la revisión en el mapa: es un punto de partida para geojson.io.

- Trayectoria: desde la boca de Quebrada Honda (donde el cauce sale del cerro hacia
  la zona urbana) sigue el cauce de OSM hasta Av. La Plaza, donde entra canalizado y
  la prensa ubica el box culvert obstruido, y después el eje Av. Monseñor Álvaro del
  Portillo → General Blanche, hasta `--pasado-m` metros más allá del cruce con
  Camino Otoñal (la última perpendicular que nombra la prensa).
- Zona de evacuación: buffer de `--ancho-m` alrededor de la trayectoria y del cauce
  canalizado, para incluir las manzanas a ambos lados.
- Cauce: Quebrada Honda en OSM, natural (stream) y canalizado (ditch); cierres_aluvion.py
  cierra los tramos a menos de 50 m de él o de la trayectoria (P6-M3).

Uso:
    .venv/bin/python scripts/aluvion_borrador.py [--boca LON,LAT] [--ancho-m 350]

Salidas: insumos/trayectoria_aluvion.geojson, insumos/zona_evacuacion_aluvion.geojson,
insumos/cauce_aluvion.geojson
"""
import argparse
import json
from pathlib import Path

import networkx as nx
import numpy as np
import osmium
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, Point, mapping
from shapely.ops import linemerge, substring, unary_union

ROOT = Path(__file__).resolve().parents[1]
PBF = ROOT / 'data/chile-latest.osm.pbf'
BBOX = (-70.56, -33.43, -70.46, -33.37)          # San Carlos de Apoquindo
BOCA = (-70.5019, -33.4003)                      # fin del loteo, extremo este de Monseñor
HORA_BOCA = '2026-10-08T16:50:00-03:00'
EJE = ('Avenida Monseñor Álvaro del Portillo', 'General Blanche')

A_M = Transformer.from_crs(4326, 32719, always_xy=True)
A_LL = Transformer.from_crs(32719, 4326, always_xy=True)


def proyectar(g, tr):
    return shapely.transform(g, lambda xy: np.column_stack(tr.transform(xy[:, 0], xy[:, 1])))


def leer_osm():
    """{'cauce': [LineString], 'canal': [...], 'eje': [...], 'otonal': [...]} en metros."""
    out = {'cauce': [], 'canal': [], 'eje': [], 'otonal': []}

    class H(osmium.SimpleHandler):
        def way(self, w):
            name = w.tags.get('name', '')
            ww, hw = w.tags.get('waterway'), w.tags.get('highway')
            if ww and name == 'Quebrada Honda':
                clave = 'cauce' if ww == 'stream' else 'canal'
            elif hw and name in EJE and hw in ('secondary', 'tertiary', 'primary'):
                clave = 'eje'
            elif hw and name == 'Camino Otoñal':
                clave = 'otonal'
            else:
                return
            try:
                c = [(n.lon, n.lat) for n in w.nodes]
            except osmium.InvalidLocationError:
                return
            if any(BBOX[0] <= x <= BBOX[2] and BBOX[1] <= y <= BBOX[3] for x, y in c):
                out[clave].append(proyectar(LineString(c), A_M))

    H().apply_file(str(PBF), locations=True, idx='flex_mem')
    return out


def camino(lineas, desde, hasta):
    """Camino más corto sobre los vértices de las líneas entre los vértices más cercanos."""
    G = nx.Graph()
    for ln in lineas:
        cs = [tuple(round(v, 1) for v in c) for c in ln.coords]
        for a, b in zip(cs, cs[1:]):
            G.add_edge(a, b, w=Point(a).distance(Point(b)))
    nodos = list(G.nodes)
    cerca = lambda p: min(nodos, key=lambda n: Point(n).distance(p))
    return LineString(nx.shortest_path(G, cerca(desde), cerca(hasta), weight='w'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--boca', default=f'{BOCA[0]},{BOCA[1]}')
    ap.add_argument('--pasado-m', type=float, default=300.0)
    ap.add_argument('--ancho-m', type=float, default=350.0)
    ap.add_argument('--dir', default=str(ROOT / 'insumos'))
    args = ap.parse_args()

    osm = leer_osm()
    boca = Point(A_M.transform(*map(float, args.boca.split(','))))
    cauce = linemerge(unary_union(osm['cauce']))
    canal = unary_union(osm['canal'])
    # 1. cauce natural desde la boca hasta donde empieza el canal (Av. La Plaza)
    inicio_canal = min((Point(c) for ln in getattr(canal, 'geoms', [canal]) for c in ln.coords),
                       key=lambda p: p.distance(boca))
    tramo_cauce = camino(list(getattr(cauce, 'geoms', [cauce])), boca, inicio_canal)
    # 2. eje Monseñor → General Blanche hasta pasado el cruce con Camino Otoñal
    eje = unary_union(osm['eje'])
    cruce = eje.intersection(unary_union(osm['otonal']))
    if cruce.is_empty:
        raise SystemExit('Camino Otoñal no cruza el eje en OSM')
    cruce = min(getattr(cruce, 'geoms', [cruce]), key=lambda p: p.distance(boca))
    tramo_eje = camino(list(eje.geoms), Point(tramo_cauce.coords[-1]), cruce)
    # seguir hacia el oeste (alejándose de la boca) `pasado_m` metros
    resto = camino(list(eje.geoms), cruce,
                   Point(cruce.x - 3000, cruce.y - 1500))   # dirección aguas abajo (oeste)
    tramo_extra = substring(resto, 0, min(args.pasado_m, resto.length))
    coords = list(tramo_cauce.coords) + list(tramo_eje.coords)[1:] + list(tramo_extra.coords)[1:]
    tray = LineString(coords).simplify(2)
    print(f'trayectoria: {tray.length:,.0f} m (cauce {tramo_cauce.length:,.0f} m, '
          f'eje {tramo_eje.length + tramo_extra.length:,.0f} m)')

    zona = unary_union([tray, canal]).buffer(args.ancho_m).simplify(10)
    print(f'zona de evacuación: {zona.area / 1e4:,.0f} ha (buffer {args.ancho_m:.0f} m)')

    nota = ('borrador automático (scripts/aluvion_borrador.py) desde el cauce y las calles de '
            'OSM; revisar la boca y el alcance en el mapa')
    salida = Path(args.dir)
    salida.joinpath('trayectoria_aluvion.geojson').write_text(json.dumps({
        'type': 'FeatureCollection', 'features': [{
            'type': 'Feature',
            'properties': {'hora': HORA_BOCA, 'inicio': 'boca', 'fuente': 'osm+prensa',
                           'nota': nota, 'largo_m': round(tray.length)},
            'geometry': mapping(proyectar(tray, A_LL))}]}, ensure_ascii=False),
        encoding='utf-8')
    salida.joinpath('zona_evacuacion_aluvion.geojson').write_text(json.dumps({
        'type': 'FeatureCollection', 'features': [{
            'type': 'Feature',
            'properties': {'fuente': 'buffer de la trayectoria y el cauce canalizado',
                           'ancho_m': args.ancho_m, 'nota': nota},
            'geometry': mapping(proyectar(zona, A_LL))}]}, ensure_ascii=False),
        encoding='utf-8')
    salida.joinpath('cauce_aluvion.geojson').write_text(json.dumps({
        'type': 'FeatureCollection', 'features': [{
            'type': 'Feature',
            'properties': {'tipo': tipo, 'fuente': 'osm', 'largo_m': round(geom.length),
                           'nota': 'Quebrada Honda en OSM (waterway=stream natural, '
                                   'ditch canalizado)'},
            'geometry': mapping(proyectar(geom, A_LL))}
            for tipo, geom in (('natural', cauce), ('canalizado', canal))]}, ensure_ascii=False),
        encoding='utf-8')
    print(f'cauce: natural {cauce.length:,.0f} m, canalizado {canal.length:,.0f} m')
    print('guardado', salida / 'trayectoria_aluvion.geojson',
          ', zona_evacuacion_aluvion.geojson y cauce_aluvion.geojson')


if __name__ == '__main__':
    main()
