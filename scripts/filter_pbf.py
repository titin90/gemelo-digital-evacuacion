#!/usr/bin/env python3
"""Filtra un extract .pbf de Geofabrik al área del grafo y lo guarda como .osm XML.

Estrategia de vías completas: se conserva toda vía con al menos un nodo dentro del
área, con todos sus nodos, aunque algunos queden fuera. Así no se cortan las calles
que cruzan el borde. Dos pasadas con pyosmium: la primera junta los nodos dentro
del área y las vías que los usan; la segunda escribe esas vías y todos sus nodos.

    python scripts/filter_pbf.py
    python scripts/filter_pbf.py --area insumos/area_grafo_aluvion.geojson --salida data/aluvion_2026/cerro.osm
"""
import argparse
import sys
from pathlib import Path

import osmium
import shapely
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parent))
from area_grafo import leer_geometria  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
# Respaldo si no hay área: bbox Nominatim de El Olivar con ~1 km de margen
BBOX = (-71.5027405, -33.0400006, -71.4827405, -33.0200006)
MARGIN = 0.01


class _Seleccion(osmium.SimpleHandler):
    """Pasada 1: nodos dentro del área → vías que los usan → todos los nodos de esas vías."""

    def __init__(self, area):
        super().__init__()
        self.poligono = area  # no usar self.area: pyosmium lo toma como callback de áreas
        shapely.prepare(self.poligono)
        self.bounds = area.bounds
        self.dentro = set()
        self.vias = set()
        self.nodos = set()

    def node(self, n):
        if not n.location.valid():
            return
        lon, lat = n.location.lon, n.location.lat
        x0, y0, x1, y1 = self.bounds
        if x0 <= lon <= x1 and y0 <= lat <= y1 and shapely.contains_xy(self.poligono, lon, lat):
            self.dentro.add(n.id)

    def way(self, w):
        refs = [r.ref for r in w.nodes]
        if any(r in self.dentro for r in refs):
            self.vias.add(w.id)
            self.nodos.update(refs)


class _Escritura(osmium.SimpleHandler):
    """Pasada 2: escribe los nodos y vías seleccionados (nodos primero, como en el .pbf)."""

    def __init__(self, writer, nodos, vias):
        super().__init__()
        self.writer, self.nodos, self.vias = writer, nodos, vias
        self.n_nodos = self.n_vias = 0

    def node(self, n):
        if n.id in self.nodos:
            self.writer.add_node(n)
            self.n_nodos += 1

    def way(self, w):
        if w.id in self.vias:
            self.writer.add_way(w)
            self.n_vias += 1


def filtrar(src, out, area):
    """Filtra `src` (.pbf u .osm) al polígono `area` (lon/lat) y escribe `out`.

    Devuelve (nodos escritos, vías escritas, nodos dentro del área).
    """
    sel = _Seleccion(area)
    sel.apply_file(str(src))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    writer = osmium.SimpleWriter(str(out))
    try:
        esc = _Escritura(writer, sel.nodos, sel.vias)
        esc.apply_file(str(src))
    finally:
        writer.close()
    return esc.n_nodos, esc.n_vias, len(sel.dentro)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--pbf', default=ROOT / 'data/chile-latest.osm.pbf', type=Path)
    ap.add_argument('--area', default=ROOT / 'insumos/area_grafo.geojson', type=Path,
                    help='polígono del área del grafo (scripts/area_grafo.py)')
    ap.add_argument('--salida', default=ROOT / 'data/cerro.osm', type=Path)
    a = ap.parse_args(argv)

    if a.area.exists():
        area = leer_geometria(a.area)
        origen = a.area.name
    else:
        print(f'AVISO: no existe {a.area}; se usa el bbox fijo de El Olivar con margen de {MARGIN}°. '
              'Genera el área con scripts/area_grafo.py.', file=sys.stderr)
        area = box(BBOX[0] - MARGIN, BBOX[1] - MARGIN, BBOX[2] + MARGIN, BBOX[3] + MARGIN)
        origen = 'bbox'

    n_nodos, n_vias, n_dentro = filtrar(a.pbf, a.salida, area)
    print(f'OK ({origen}): {n_dentro} nodos dentro del área; escritos {n_nodos} nodos y {n_vias} vías en {a.salida}')


if __name__ == '__main__':
    main()
