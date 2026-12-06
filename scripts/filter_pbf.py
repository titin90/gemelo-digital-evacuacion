#!/usr/bin/env python3
"""Filtra un extract .pbf de Geofabrik al bbox del cerro y lo guarda como .osm XML."""
import sys
import osmium

BBOX = (-71.5027405, -33.0400006, -71.4827405, -33.0200006)  # bbox Nominatim El Olivar
MARGIN = 0.01  # ~1 km de margen para no cortar vías en el borde
SRC = "data/chile-latest.osm.pbf"
OUT = "data/cerro.osm"

class Filter(osmium.SimpleHandler):
    def __init__(self, out_file, bbox, margin):
        super().__init__()
        self.bbox = (bbox[0] - margin, bbox[1] - margin, bbox[2] + margin, bbox[3] + margin)
        self.writer = osmium.SimpleWriter(out_file)
        self.nodes = set()

    def node(self, n):
        lon, lat = n.location.lon, n.location.lat
        if self.bbox[0] <= lon <= self.bbox[2] and self.bbox[1] <= lat <= self.bbox[3]:
            self.writer.add_node(n)
            self.nodes.add(n.id)

    def way(self, w):
        refs = [ref.ref for ref in w.nodes]
        # escribir solo la via si TODOS sus nodos están en el bbox
        if refs and all(r in self.nodes for r in refs):
            self.writer.add_way(w)

h = Filter(OUT, BBOX, MARGIN)
h.apply_file(SRC)
h.writer.close()
print(f"OK: {len(h.nodes)} nodos en bbox, escrito {OUT}")
