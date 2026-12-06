#!/usr/bin/env python3
"""Crea el contrato de cierres para el caso 2024."""
import csv
import json
import math
from datetime import datetime, timedelta

MARGEN_M = 100

def haversine(lat1, lon1, lat2, lon2):
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(a))

def parse_time(acq_date, acq_time):
    t = acq_time.zfill(4)
    h, m = int(t[:2]), int(t[2:])
    dt = datetime.strptime(acq_date, '%Y-%m-%d').replace(hour=h, minute=m)
    return dt

def main():
    with open('data/firms_2024_02_02_03.csv') as f:
        rows = list(csv.DictReader(f))

    from collections import defaultdict
    por_hora = defaultdict(list)
    for r in rows:
        dt = parse_time(r['acq_date'], r['acq_time'])
        por_hora[dt].append((float(r['latitude']), float(r['longitude'])))

    cierres = []
    for dt, puntos in sorted(por_hora.items()):
        lats = [p[0] for p in puntos]
        lons = [p[1] for p in puntos]
        centro_lat = sum(lats) / len(lats)
        centro_lon = sum(lons) / len(lons)
        radio = max(haversine(centro_lat, centro_lon, p[0], p[1]) for p in puntos)
        radio += MARGEN_M

        cierres.append({
            'closes_at': dt.isoformat() + '-03:00',
            'confidence': 0.7,
            'radio_m': radio,
            'centro': [centro_lat, centro_lon],
            'puntos': len(puntos),
        })

    with open('data/isocromas.json', 'w') as f:
        json.dump(cierres, f, indent=2)

    print(f'isócronas creadas: {len(cierres)}')
    for c in cierres:
        print(f'  {c["closes_at"]}: {c["puntos"]} puntos, radio={c["radio_m"]:.0f}m')

if __name__ == '__main__':
    main()
