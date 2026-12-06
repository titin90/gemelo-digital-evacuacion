#!/usr/bin/env python3
"""Crea el contrato de cierres desde isócronas dibujadas a mano (paso E)."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _nombre(path):
    try:
        return path.relative_to(ROOT)
    except ValueError:
        return path


def main():
    parser = argparse.ArgumentParser(description='Contrato de cierres desde isócronas del fuego.')
    parser.add_argument('--isocronas', default='insumos/isocronas_2024.geojson')
    parser.add_argument('--perimetro', default='insumos/perimetro_2024.geojson')
    parser.add_argument('--grafos', nargs='+',
                        default=['data/grafo_autos.graphml', 'data/grafo_a_pie.graphml'])
    parser.add_argument('--margen', type=float, default=100)
    parser.add_argument('--caso', default='vina_2024')
    parser.add_argument('--raster', default='data/llegada_vina_2024.npz')
    parser.add_argument('--salida', default='data/cierres_vina_2024.json')
    args = parser.parse_args()

    isocronas_path = ROOT / args.isocronas
    perimetro_path = ROOT / args.perimetro
    grafo_paths = [ROOT / g for g in args.grafos]

    for path in [isocronas_path, perimetro_path]:
        if not path.exists():
            print(f'falta el insumo {_nombre(path)}: se dibuja a mano (paso D del punto 2)')
            sys.exit(1)
    for path in grafo_paths:
        if not path.exists():
            print(f'falta el grafo {_nombre(path)}: se produce con scripts/build_grafo.py')
            sys.exit(1)

    import osmnx as ox
    from src.amenaza.llegada import (
        LlegadaFuego, leer_isocronas, leer_perimetro, cierres_desde_llegada, unir_cierres,
    )

    isocronas = leer_isocronas(isocronas_path)
    perimetro = leer_perimetro(perimetro_path)

    llegada = LlegadaFuego.desde_isocronas(isocronas, perimetro)
    raster_path = ROOT / args.raster
    raster_path.parent.mkdir(parents=True, exist_ok=True)
    llegada.guardar(raster_path)

    n_fuego = int(np.isfinite(llegada.minutos).sum())
    print(f'celdas con fuego: {n_fuego}')
    print(f'celdas fuera de las isócronas: {llegada.celdas_fuera_de_isocronas}')

    listas = []
    total = 0
    for path in grafo_paths:
        G = ox.load_graphml(path)
        cierres = cierres_desde_llegada(G, llegada, margen_m=args.margen)
        listas.append(cierres)
        total += len(cierres)
        print(f'tramos cerrados en {_nombre(path)}: {len(cierres)}')
    print(f'tramos cerrados en total: {total}')

    contrato = {
        'case': args.caso,
        'hazard': 'fire',
        'margen_m': args.margen,
        'closures': unir_cierres(*listas),
    }

    salida_path = ROOT / args.salida
    salida_path.parent.mkdir(parents=True, exist_ok=True)
    with open(salida_path, 'w') as f:
        json.dump(contrato, f, indent=2)
    print(f'contrato escrito en {_nombre(salida_path)}')


if __name__ == '__main__':
    main()
