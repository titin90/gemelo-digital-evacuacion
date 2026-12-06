#!/usr/bin/env python3
"""Crea el contrato de cierres para el caso 2024 desde GOES-16.

Provisional: el método definitivo es scripts/cierres_desde_isocronas.py (tarea T06).
"""
import csv
import json
import math
from datetime import datetime, timedelta
from pathlib import Path

import osmnx as ox
import networkx as nx

ROOT = Path(__file__).resolve().parents[1]

MARGEN_M = 100

def haversine(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(a))

def main():
    # Leer GOES-16
    with open(ROOT / 'data' / 'goes_fdc_vina_2024.csv') as f:
        rows = list(csv.DictReader(f))

    # Agrupar por hora
    from collections import defaultdict
    por_hora = defaultdict(list)
    for r in rows:
        por_hora[r['hora_local']].append((float(r['lat']), float(r['lon'])))

    # Cargar el grafo
    G = ox.load_graphml(ROOT / 'data' / 'grafo_autos.graphml')

    # Crear cierres
    cierres = []
    for hora, puntos in sorted(por_hora.items()):
        # Centro del grupo de puntos
        lats = [p[0] for p in puntos]
        lons = [p[1] for p in puntos]
        centro_lat = sum(lats) / len(lats)
        centro_lon = sum(lons) / len(lons)
        # Radio del grupo
        radio = max(haversine(centro_lat, centro_lon, p[0], p[1]) for p in puntos)
        radio += MARGEN_M

        # Buscar edges dentro del círculo
        for u, v, data in G.edges(data=True):
            # Centro del edge
            lat_u, lon_u = G.nodes[u]['y'], G.nodes[u]['x']
            lat_v, lon_v = G.nodes[v]['y'], G.nodes[v]['x']
            mid_lat = (lat_u + lat_v) / 2
            mid_lon = (lon_u + lon_v) / 2
            dist = haversine(centro_lat, centro_lon, mid_lat, mid_lon)
            if dist <= radio:
                # Crear cierre
                cierres.append({
                    'edge': f'{u}-{v}-0',
                    'closes_at': f'2024-02-02T{hora}:00-03:00',
                    'confidence': 0.8,
                })

    # Deduplicar por edge (el primer cierre gana)
    seen = {}
    for c in cierres:
        if c['edge'] not in seen:
            seen[c['edge']] = c

    cierres = list(seen.values())

    # Escribir contrato de cierres
    contrato = {
        'case': 'vina_2024',
        'hazard': 'fire',
        'closures': cierres,
    }

    with open(ROOT / 'data' / 'cierres_vina_2024.json', 'w') as f:
        json.dump(contrato, f, indent=2)

    print(f'cierres creados: {len(cierres)}')
    for c in cierres[:10]:
        print(f'  {c["edge"]}: {c["closes_at"]}')

if __name__ == '__main__':
    main()
