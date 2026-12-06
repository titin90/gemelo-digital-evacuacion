#!/usr/bin/env python3
"""Construye los grafos de autos y a pie desde el XML filtrado.

    python scripts/build_grafo.py
    python scripts/build_grafo.py --entrada data/aluvion_2026/cerro.osm --salida-dir data/aluvion_2026
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DRIVE_TYPES = {
    'motorway', 'trunk', 'primary', 'secondary', 'tertiary',
    'unclassified', 'residential', 'living_street', 'service', 'track',
    'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link',
}
# A pie también por las avenidas (por la vereda); sin autopistas ni troncales.
WALK_TYPES = {
    'footway', 'path', 'steps', 'pedestrian', 'living_street',
    'residential', 'unclassified', 'service', 'track',
    'primary', 'secondary', 'tertiary', 'primary_link', 'secondary_link', 'tertiary_link',
}


def _highway(data):
    hw = data.get('highway', '?')
    return hw[0] if isinstance(hw, list) else hw


def filter_by_highway(G, types):
    """Subgrafo con solo las aristas cuyo `highway` está en `types` (y sus nodos)."""
    aristas = [(u, v, k) for u, v, k, d in G.edges(keys=True, data=True) if _highway(d) in types]
    return G.edge_subgraph(aristas).copy()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--entrada', default=ROOT / 'data/cerro.osm', type=Path)
    ap.add_argument('--salida-dir', default=ROOT / 'data', type=Path)
    a = ap.parse_args(argv)

    import osmnx as ox

    G = ox.graph_from_xml(str(a.entrada), simplify=True, retain_all=False)
    G_drive = filter_by_highway(G, DRIVE_TYPES)
    G_walk = filter_by_highway(G, WALK_TYPES)

    print('drive: nodes', G_drive.number_of_nodes(), 'edges', G_drive.number_of_edges())
    print('walk:  nodes', G_walk.number_of_nodes(), 'edges', G_walk.number_of_edges())

    a.salida_dir.mkdir(parents=True, exist_ok=True)
    ox.save_graphml(G_drive, a.salida_dir / 'grafo_autos.graphml')
    ox.save_graphml(G_walk, a.salida_dir / 'grafo_a_pie.graphml')
    print(f'guardado {a.salida_dir / "grafo_autos.graphml"} y {a.salida_dir / "grafo_a_pie.graphml"}')


if __name__ == '__main__':
    main()
