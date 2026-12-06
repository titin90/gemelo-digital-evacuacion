#!/usr/bin/env python3
"""Extrae las detecciones de fuego de GOES-16 (ABI-L2-FDCF, cada 10 min)
sobre Viña del Mar el 2 de febrero de 2024, de 17:00 a 20:00 hora local.

Uso:  uv run scripts/goes_fdc.py [carpeta_descargas] [salida.csv]
Por defecto escribe data/goes_fdc_vina_2024.csv.
"""
import csv
import re
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import xarray as xr
from pyproj import Proj

ROOT = Path(__file__).resolve().parents[1]

BUCKET = "https://noaa-goes16.s3.amazonaws.com"
DAY = "2024/033"                    # 2 feb 2024 = día 033 del año
HOURS_UTC = ["20", "21", "22"]      # 17:00 a 20:00 en Chile (UTC-3 en verano)
LON0, LON1, LAT0, LAT1 = -71.60, -71.40, -33.15, -32.90
# Códigos de Mask que indican fuego (10-15) y sus versiones con filtro temporal (30-35)
FIRE = {10: "procesado", 11: "saturado", 12: "nube", 13: "prob alta",
        14: "prob media", 15: "prob baja"}
FIRE.update({k + 20: v + " (filtrado)" for k, v in list(FIRE.items())})

dl = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "goes_fdc"
out_csv = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "data" / "goes_fdc_vina_2024.csv"
dl.mkdir(exist_ok=True)
out_csv.parent.mkdir(parents=True, exist_ok=True)


def keys(hour):
    url = f"{BUCKET}/?list-type=2&prefix=ABI-L2-FDCF/{DAY}/{hour}/"
    xml = urllib.request.urlopen(url, timeout=60).read().decode()
    return re.findall(r"<Key>([^<]+\.nc)</Key>", xml)


def local_time(name):
    s = re.search(r"_s(\d{4})(\d{3})(\d{2})(\d{2})(\d{2})", name).groups()
    t = datetime(int(s[0]), 1, 1) + timedelta(days=int(s[1]) - 1, hours=int(s[2]),
                                              minutes=int(s[3]), seconds=int(s[4]))
    return t - timedelta(hours=3)


rows = []
for hour in HOURS_UTC:
    for key in keys(hour):
        f = dl / Path(key).name
        if not f.exists():
            print(f"descargando {Path(key).name}...")
            urllib.request.urlretrieve(f"{BUCKET}/{key}", f)
        ds = xr.open_dataset(f)
        p = ds.goes_imager_projection
        H = float(p.perspective_point_height)
        proj = Proj(proj="geos", h=H, lon_0=float(p.longitude_of_projection_origin),
                    sweep=str(p.sweep_angle_axis), a=float(p.semi_major_axis),
                    b=float(p.semi_minor_axis))
        # Recorta la grilla de disco completo al bbox antes de proyectar
        xs, ys = proj([LON0, LON1, LON0, LON1], [LAT0, LAT0, LAT1, LAT1])
        sub = ds.sel(x=slice(min(xs) / H, max(xs) / H), y=slice(max(ys) / H, min(ys) / H))
        X, Y = np.meshgrid(sub.x.values * H, sub.y.values * H)
        lon, lat = proj(X, Y, inverse=True)
        mask = sub.Mask.values
        power = sub.Power.values
        t = local_time(f.name)
        n = 0
        for i, j in zip(*np.where(np.isin(mask, list(FIRE)))):
            n += 1
            rows.append({"hora_local": t.strftime("%H:%M"), "lat": round(float(lat[i, j]), 4),
                         "lon": round(float(lon[i, j]), 4), "mask": int(mask[i, j]),
                         "tipo": FIRE[int(mask[i, j])],
                         "potencia_MW": None if np.isnan(power[i, j]) else round(float(power[i, j]), 1)})
        print(f"{t:%H:%M}  {n:3d} pixeles con fuego")
        ds.close()

with out_csv.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["hora_local", "lat", "lon", "mask", "tipo", "potencia_MW"])
    w.writeheader()
    w.writerows(rows)
print(f"\n{len(rows)} detecciones guardadas en {out_csv}")
