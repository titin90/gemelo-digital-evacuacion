#!/usr/bin/env python3
"""Construye los grafos de autos y a pie desde el XML filtrado."""
import osmnx as ox
import networkx as nx

DRIVE_TYPES = {
    'motorway', 'trunk', 'primary', 'secondary', 'tertiary',
    'unclassified', 'residential', 'living_street', 'service', 'track',
    'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link',
}
WALK_TYPES = {
    'footway', 'path', 'steps', 'pedestrian', 'living_street',
    'residential', 'unclassified', 'service', 'track',
}

G = ox.graph_from_xml('data/cerro.osm', simplify=True, retain_all=False)

def filter_by_highway(G, types):
    keep = set()
    for u, v, data in G.edges(data=True):
        hw = data.get('highway', '?')
        if isinstance(hw, list):
            hw = hw[0]
        if hw in types:
            keep.add((u, v))
    return G.subgraph([n for n in G.nodes() if any((n, v) in keep or (u, n) in keep for u, v in keep)]).copy()

G_drive = filter_by_highway(G, DRIVE_TYPES)
G_walk = filter_by_highway(G, WALK_TYPES)

print('drive: nodes', G_drive.number_of_nodes(), 'edges', G_drive.number_of_edges())
print('walk:  nodes', G_walk.number_of_nodes(), 'edges', G_walk.number_of_edges())

ox.save_graphml(G_drive, 'data/grafo_autos.graphml')
ox.save_graphml(G_walk, 'data/grafo_a_pie.graphml')
print('guardado data/grafo_autos.graphml y data/grafo_a_pie.graphml')
