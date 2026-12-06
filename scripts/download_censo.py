#!/usr/bin/env python3
"""Descarga los datos de población de manzanas de Viña del Mar (CUT 5109)."""
import json
import time
import urllib.request

CUT = '5109'
BASE = f'https://visualizador.ine.gob.cl/Datos_Procesados/indicadores_finos'

# Cargar el índice
with urllib.request.urlopen(f'{BASE}/manzana_index/{CUT}.json') as r:
    idx = json.loads(r.read())

# Cargar el esquema
with urllib.request.urlopen(f'{BASE}/schemas.json') as r:
    schemas = json.loads(r.read())
manzana_fields = schemas['manzana']
n_per_idx = manzana_fields.index('n_per')
n_hog_idx = manzana_fields.index('n_hog')
n_vp_idx = manzana_fields.index('n_vp')
dens_idx = manzana_fields.index('dens_per')

print(f'manzanas: {len(idx)}')
print(f'n_per idx: {n_per_idx}, n_hog idx: {n_hog_idx}, n_vp idx: {n_vp_idx}, dens idx: {dens_idx}')

resultados = {}
for i, (key, values) in enumerate(idx.items()):
    natural_id = key.split(':')[-1]
    try:
        with urllib.request.urlopen(f'{BASE}/manzana/{CUT}/{natural_id}.json') as r:
            data = json.loads(r.read())
        if len(data) > max(n_per_idx, n_hog_idx, n_vp_idx):
            resultados[natural_id] = {
                'n_per': data[n_per_idx],
                'n_hog': data[n_hog_idx],
                'n_vp': data[n_vp_idx],
                'dens_per': data[dens_idx] if len(data) > dens_idx else None,
            }
        if (i + 1) % 500 == 0:
            print(f'  {i + 1}/{len(idx)} descargadas')
        time.sleep(0.1)
    except Exception as e:
        print(f'  error en {natural_id}: {e}')

with open('data/censo_2024_manzanas.json', 'w') as f:
    json.dump(resultados, f, indent=2)

total_per = sum(v['n_per'] for v in resultados.values() if isinstance(v.get('n_per'), (int, float)))
print(f'\nguardado: data/censo_2024_manzanas.json')
print(f'manzanas con datos: {len(resultados)}')
print(f'población total: {total_per:.0f}')
