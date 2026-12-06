#!/usr/bin/env python3
"""Contrato de cierres del aluvión de Las Condes (8 oct 2026), punto 6.

Uso:
    python scripts/cierres_aluvion.py [--trayectoria insumos/trayectoria_aluvion.geojson]
        [--grafo data/aluvion_2026/grafo_autos.graphml] [--velocidad 3.0] [--buffer 50]
        [--cauce insumos/cauce_aluvion.geojson] [--max-dist-prensa 300]
        [--salida data/aluvion_2026/cierres_aluvion_2026.json]

La trayectoria es una línea desde la boca de Quebrada Honda; su feature lleva la hora
en que el flujo llega a la boca en `properties.hora` (ISO con zona).
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shapely.geometry import shape  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from src.amenaza.aluvion import cierres_aluvion  # noqa: E402


def leer_trayectoria(path):
    """Devuelve (LineString en lon/lat, hora en la boca) desde el GeoJSON."""
    fc = json.loads(Path(path).read_text(encoding='utf-8'))
    feats = fc['features'] if fc.get('type') == 'FeatureCollection' else [fc]
    lineas = [f for f in feats if f['geometry']['type'] == 'LineString']
    if len(lineas) != 1:
        raise SystemExit(f'{path}: se espera una sola LineString (la trayectoria del flujo), '
                         f'hay {len(lineas)}')
    hora = (lineas[0].get('properties') or {}).get('hora')
    if not hora:
        raise SystemExit(f'{path}: falta properties.hora en la trayectoria '
                         '(por ejemplo "2026-10-08T16:50:00-03:00")')
    return shape(lineas[0]['geometry']), hora


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--trayectoria', default=str(ROOT / 'insumos/trayectoria_aluvion.geojson'))
    ap.add_argument('--grafo', default=str(ROOT / 'data/aluvion_2026/grafo_autos.graphml'))
    ap.add_argument('--velocidad', type=float, default=3.0, help='m/s (P6-S1)')
    ap.add_argument('--buffer', type=float, default=50.0, help='m alrededor del cauce (P6-M3)')
    ap.add_argument('--cauce', default=str(ROOT / 'insumos/cauce_aluvion.geojson'),
                    help='GeoJSON del cauce de OSM; si no existe, el buffer usa solo la trayectoria')
    ap.add_argument('--max-dist-prensa', type=float, default=300.0,
                    help='m: las calles de la prensa se cierran solo hasta esta distancia de '
                         'la trayectoria (negativo = sin límite)')
    ap.add_argument('--salida', default=str(ROOT / 'data/aluvion_2026/cierres_aluvion_2026.json'))
    args = ap.parse_args()

    for nombre, path in (('trayectoria', args.trayectoria), ('grafo', args.grafo)):
        if not Path(path).exists():
            pista = ('se dibuja a mano (punto 6, paso B; formato en insumos/README.md)'
                     if nombre == 'trayectoria' else
                     'se genera con los scripts del flujo B y la zona del aluvión (data/README.md)')
            raise SystemExit(f'falta {path}: {pista}')

    trayectoria, hora = leer_trayectoria(args.trayectoria)
    cauce = None
    if args.cauce and Path(args.cauce).exists():
        fc = json.loads(Path(args.cauce).read_text(encoding='utf-8'))
        cauce = unary_union([shape(f['geometry']) for f in fc['features']])
    else:
        print(f'aviso: no está {args.cauce}; el buffer de {args.buffer:.0f} m usa solo la trayectoria')

    import osmnx as ox
    grafo = ox.load_graphml(args.grafo)
    max_prensa = None if args.max_dist_prensa < 0 else args.max_dist_prensa
    cierres = cierres_aluvion(grafo, trayectoria, hora, velocidad_ms=args.velocidad,
                              buffer_cauce_m=args.buffer, cauce=cauce,
                              max_dist_prensa_m=max_prensa)

    contrato = {'case': 'aluvion_2026', 'hazard': 'debris_flow',
                'velocidad_ms': args.velocidad, 'closures': cierres}
    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(contrato, indent=2, ensure_ascii=False), encoding='utf-8')
    por_prensa = sum(1 for c in cierres if c['confidence'] >= 0.6)
    print(f'{len(cierres)} tramos cerrados ({por_prensa} por calles de prensa, '
          f'{len(cierres) - por_prensa} solo por el cauce) → {salida}')
    if cierres:
        print(f'primer cierre {cierres[0]["closes_at"]}, último {cierres[-1]["closes_at"]}')


if __name__ == '__main__':
    main()
