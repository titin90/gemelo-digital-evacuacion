#!/usr/bin/env python3
"""Borrador automático de isócronas del incendio 2024 (punto 2, paso D).

No reemplaza el juicio del paso D: es un punto de partida para refinar a mano en
geojson.io. El método:

1. Grilla de 30 m dentro del perímetro (insumos/perimetro_2024.geojson, en UTM 19S).
2. Distancia geodésica *dentro de la zona quemada* desde el foco (por defecto, el
   extremo sur de la mancha principal, sector Las Tablas / Lago Peñuelas). El fuego
   solo puede llegar a una celda pasando por celdas quemadas, así que los frentes
   siguen la forma real de la mancha (por ejemplo, el corredor hacia El Olivar).
3. Calibración con GOES-16: para cada píxel con fuego confirmado (dos pasadas
   seguidas, sin códigos 12/32) y al menos 18 ha quemadas en su huella (~2 × 2,6 km),
   la distancia de entrada es el percentil 10 de la distancia geodésica de esas celdas.
   Una detección a la hora t dice que el fuego llegó a esa distancia *a más tardar*
   en t. La curva distancia → hora es la envolvente inferior: la hora más tardía
   compatible con todas las detecciones (incluidas las de 17:00, que son cotas).
   Es la opción conservadora para evacuar: los tramos se cierran antes, no después.
   Con --ajuste isotonica se usa en cambio la regresión isotónica (promedio).
4. Cada isócrona es el conjunto {hora de llegada <= H}: por construcción quedan
   anidadas y no se cruzan. La última es el perímetro completo.

Uso:
    .venv/bin/python scripts/isocronas_borrador.py [--horas 18:00,18:20,18:40,19:00]
        [--foco LON,LAT] [--hora-final 19:30]

Salidas:
    insumos/isocronas_2024.geojson
    data/cache/llegada_borrador_2024.tif   (minutos desde 17:00, para revisar)
"""
import argparse
import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import rasterio
import shapely
from pyproj import Transformer
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import box, mapping, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[1]
CRS_M = 'EPSG:32719'
CELDA = 30.0
DIA = '2024-02-02'
T0 = datetime.fromisoformat(f'{DIA}T17:00:00-03:00')   # primera pasada GOES disponible
MASK_NUBE = {'12', '32'}
# media huella del píxel GOES en Viña (espaciado de la grilla del CSV)
MEDIO_DLAT, MEDIO_DLON = 0.0119, 0.0111

A_M = Transformer.from_crs(4326, CRS_M, always_xy=True)
A_LL = Transformer.from_crs(CRS_M, 4326, always_xy=True)


def proyectar(geom, tr):
    return shapely.transform(geom, lambda xy: np.column_stack(tr.transform(xy[:, 0], xy[:, 1])))


def hhmm(s):
    return datetime.fromisoformat(f'{DIA}T{s}:00-03:00')


def minutos(t):
    return (t - T0).total_seconds() / 60.0


def detecciones_confirmadas(path):
    """{(lon, lat): primera hora con fuego en dos pasadas seguidas}."""
    filas = list(csv.DictReader(open(path, encoding='utf-8')))
    pasadas = sorted({f['hora_local'] for f in filas})
    fuego = {}
    for f in filas:
        if f['mask'] in MASK_NUBE:
            continue
        fuego.setdefault((float(f['lon']), float(f['lat'])), set()).add(f['hora_local'])
    out = {}
    for k, hs in fuego.items():
        conf = [h for i, h in enumerate(pasadas[:-1]) if h in hs and pasadas[i + 1] in hs]
        if conf:
            out[k] = conf[0]
    return out, pasadas[0]


def envolvente(x, y):
    """Envolvente inferior: t(d) = min de las horas detectadas a distancia >= d.

    Devuelve los nodos (d_k, t_k): la distancia más lejana alcanzada a cada hora.
    """
    orden = np.argsort(x)
    x, y = np.asarray(x, dtype=float)[orden], np.asarray(y, dtype=float)[orden]
    t_env = np.minimum.accumulate(y[::-1])[::-1]
    nodos = {}
    for d, t in zip(x, t_env):
        nodos[t] = max(nodos.get(t, d), d)
    ts = sorted(nodos)
    return np.array([nodos[t] for t in ts]), np.array(ts)


def isotonica(x, y):
    """Regresión isotónica creciente (PAVA). Devuelve (x_bloque, y_bloque)."""
    orden = np.argsort(x)
    x, y = np.asarray(x)[orden], np.asarray(y, dtype=float)[orden]
    bloques = [[y[i], 1.0, [x[i]]] for i in range(len(x))]
    i = 0
    while i < len(bloques) - 1:
        if bloques[i][0] > bloques[i + 1][0]:
            a, b = bloques[i], bloques[i + 1]
            n = a[1] + b[1]
            bloques[i] = [(a[0] * a[1] + b[0] * b[1]) / n, n, a[2] + b[2]]
            del bloques[i + 1]
            i = max(i - 1, 0)
        else:
            i += 1
    return np.array([np.mean(b[2]) for b in bloques]), np.array([b[0] for b in bloques])


def distancia_geodesica(mascara, semillas):
    """Dijkstra 8-conexo sobre las celdas True de la máscara, en metros."""
    filas, cols = mascara.shape
    idx = -np.ones(mascara.shape, dtype=np.int64)
    idx[mascara] = np.arange(mascara.sum())
    origen, destino, peso = [], [], []
    # vecinos hacia abajo y a la derecha (dr >= 0); el grafo es no dirigido
    for dr, dc, w in [(0, 1, 1.0), (1, 0, 1.0), (1, 1, 2 ** 0.5), (1, -1, 2 ** 0.5)]:
        c0, c1 = max(0, -dc), cols - max(0, dc)
        a = idx[0:filas - dr, c0:c1]
        b = idx[dr:filas, c0 + dc:c1 + dc]
        ok = (a >= 0) & (b >= 0)
        origen.append(a[ok]); destino.append(b[ok]); peso.append(np.full(ok.sum(), w * CELDA))
    n = int(mascara.sum())
    g = coo_matrix((np.concatenate(peso), (np.concatenate(origen), np.concatenate(destino))),
                   shape=(n, n)).tocsr()
    d = dijkstra(g, directed=False, indices=idx[semillas & mascara], min_only=True)
    out = np.full(mascara.shape, np.inf)
    out[mascara] = d
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--perimetro', default=str(ROOT / 'insumos/perimetro_2024.geojson'))
    ap.add_argument('--goes', default=str(ROOT / 'data/goes_fdc_vina_2024.csv'))
    ap.add_argument('--horas', default='18:00,18:20,18:40,19:00')
    ap.add_argument('--hora-final', default=None,
                    help='hora del último frente (= perímetro). Por defecto, la última '
                         'detección confirmada dentro del perímetro')
    ap.add_argument('--foco', default=None,
                    help='LON,LAT del foco. Por defecto, el extremo sur de la mancha principal')
    ap.add_argument('--ajuste', choices=['envolvente', 'isotonica'], default='envolvente')
    ap.add_argument('--min-ha-huella', type=float, default=18.0,
                    help='hectáreas quemadas mínimas en la huella de un píxel GOES para usarlo')
    ap.add_argument('--salida', default=str(ROOT / 'insumos/isocronas_2024.geojson'))
    args = ap.parse_args()

    per_ll = unary_union([shape(f['geometry']) for f in
                          json.load(open(args.perimetro, encoding='utf-8'))['features']])
    per = proyectar(per_ll, A_M)
    partes = list(getattr(per, 'geoms', [per]))
    principal = max(partes, key=lambda p: p.area)

    # grilla
    x0, y0, x1, y1 = per.bounds
    x0, y1 = np.floor(x0 / CELDA) * CELDA - CELDA, np.ceil(y1 / CELDA) * CELDA + CELDA
    cols = int(np.ceil((x1 - x0) / CELDA)) + 2
    filas = int(np.ceil((y1 - y0) / CELDA)) + 2
    tr = from_origin(x0, y1, CELDA, CELDA)
    dentro = rasterize([(per, 1)], out_shape=(filas, cols), transform=tr).astype(bool)
    en_principal = rasterize([(principal, 1)], out_shape=(filas, cols), transform=tr).astype(bool)
    xs = x0 + (np.arange(cols) + 0.5) * CELDA
    ys = y1 - (np.arange(filas) + 0.5) * CELDA
    X, Y = np.meshgrid(xs, ys)

    # foco
    if args.foco:
        lon, lat = map(float, args.foco.split(','))
        fx, fy = A_M.transform(lon, lat)
        semillas = en_principal & (np.hypot(X - fx, Y - fy) <= 300)
        desc_foco = f'punto {lon:.4f},{lat:.4f}'
    else:
        ymin = Y[en_principal].min()
        semillas = en_principal & (Y <= ymin + 500)
        desc_foco = 'extremo sur de la mancha principal (500 m)'
    if not semillas.any():
        raise SystemExit('el foco no cae dentro de la zona quemada')
    dist = distancia_geodesica(dentro, semillas)
    alcanzable = np.isfinite(dist)
    print(f'celdas quemadas {dentro.sum():,} · alcanzables desde el foco {alcanzable.sum():,}')

    # calibración con GOES
    conf, primera = detecciones_confirmadas(args.goes)
    puntos, censurados = [], []
    for (lon, lat), h in conf.items():
        huella = box(lon - MEDIO_DLON, lat - MEDIO_DLAT, lon + MEDIO_DLON, lat + MEDIO_DLAT)
        hx0, hy0, hx1, hy1 = proyectar(huella, A_M).bounds
        sel = alcanzable & (X >= hx0) & (X <= hx1) & (Y >= hy0) & (Y <= hy1)
        if sel.sum() * CELDA ** 2 / 10000 < args.min_ha_huella:
            continue
        d = float(np.percentile(dist[sel], 10))
        (censurados if h == primera else puntos).append((d, minutos(hhmm(h)), lon, lat, h))
    if len(puntos) < 3:
        raise SystemExit('muy pocas detecciones GOES confirmadas dentro del perímetro')
    if args.ajuste == 'envolvente':
        todos = puntos + censurados
        xd, yt = envolvente([p[0] for p in todos], [p[1] for p in todos])
    else:
        xd, yt = isotonica([p[0] for p in puntos], [p[1] for p in puntos])
    print('calibración (distancia desde el foco → hora):')
    for d, t in zip(xd, yt):
        print(f'   {d / 1000:5.1f} km → {(T0 + timedelta(minutes=float(t))):%H:%M}')
    # extrapolación con la velocidad del primer y último tramo
    def a_minutos(d):
        if len(xd) == 1:
            return np.full_like(d, yt[0])
        v0 = (yt[1] - yt[0]) / max(xd[1] - xd[0], 1)
        v1 = (yt[-1] - yt[-2]) / max(xd[-1] - xd[-2], 1)
        t = np.interp(d, xd, yt)
        t = np.where(d < xd[0], yt[0] - (xd[0] - d) * v0, t)
        return np.where(d > xd[-1], yt[-1] + (d - xd[-1]) * v1, t)
    llegada = np.where(alcanzable, a_minutos(np.where(alcanzable, dist, 0)), np.nan)
    vel = (xd[-1] - xd[0]) / max(yt[-1] - yt[0], 1) * 60 / 1000
    print(f'velocidad media de avance implícita: {vel:.1f} km/h')
    for d, t, *_ in censurados:
        if a_minutos(np.array([d]))[0] > 15:
            print(f'  ojo: una detección de las {primera} queda a {d / 1000:.1f} km '
                  f'y el ajuste la pone después de las {primera}')

    cache = ROOT / 'data/cache'
    cache.mkdir(parents=True, exist_ok=True)
    with rasterio.open(cache / 'llegada_borrador_2024.tif', 'w', driver='GTiff', height=filas,
                       width=cols, count=1, dtype='float32', crs=CRS_M, transform=tr,
                       nodata=np.nan) as dst:
        dst.write(llegada.astype('float32'), 1)

    # frentes
    horas = [hhmm(h) for h in args.horas.split(',')]
    if args.hora_final:
        hora_final = hhmm(args.hora_final)
    else:   # cuando el campo de llegada termina de cubrir la mancha, redondeado a 10 min
        fin = T0 + timedelta(minutes=float(np.nanmax(llegada)))
        fin = fin.replace(second=0, microsecond=0) + timedelta(minutes=1)
        hora_final = fin + timedelta(minutes=(-fin.minute) % 10)
        hora_final = max(hora_final, horas[-1] + timedelta(minutes=10))
    if hora_final <= horas[-1]:
        raise SystemExit(f'--hora-final ({hora_final:%H:%M}) debe ser posterior a {horas[-1]:%H:%M}')

    features, anterior = [], None
    for h in horas:
        m = alcanzable & (llegada <= minutos(h))
        polis = [shape(g) for g, v in shapes(m.astype('uint8'), mask=m, transform=tr) if v]
        frente = unary_union(polis).buffer(CELDA).buffer(-CELDA).simplify(30)
        frente = frente.intersection(per)
        if anterior is not None:
            frente = unary_union([frente, anterior])
        frente = shapely.make_valid(frente)
        # GOES que respaldan este frente: detecciones confirmadas hasta esta hora
        n_goes = sum(1 for p in puntos if p[1] <= minutos(h))
        features.append((h, frente, n_goes))
        anterior = frente
    features.append((hora_final, per, None))

    fc = {'type': 'FeatureCollection', 'features': []}
    for i, (h, g, n_goes) in enumerate(features):
        final = i == len(features) - 1
        area_ha = g.area / 10000
        props = {
            'hora': h.isoformat(),
            'fuente': 'perimetro dNBR' if final else 'goes+perimetro',
            'confianza': 'baja' if final else 'media',
            'nota': 'aproximación; borrador automático (scripts/isocronas_borrador.py), '
                    'refinar a mano en geojson.io',
            'area_ha': round(area_ha),
        }
        if final:
            props['nota'] += '; hora = fin del campo de llegada; manchas separadas sin hora propia'
        else:
            props['goes_confirmados_hasta_esta_hora'] = n_goes
        geom = proyectar(g, A_LL)
        fc['features'].append({'type': 'Feature', 'properties': props, 'geometry': mapping(geom)})
        print(f'{h:%H:%M}  {area_ha:7,.0f} ha  {props["confianza"]}')

    # verificación del contrato de T06: cada frente contiene al anterior (tolerancia 1 m)
    for a, b in zip(features, features[1:]):
        if not b[1].buffer(1).contains(a[1]):
            raise SystemExit(f'el frente {b[0]:%H:%M} no contiene al {a[0]:%H:%M}')
    fc['metodo'] = {
        'foco': desc_foco,
        'ajuste': args.ajuste,
        'calibracion': [{'distancia_km': round(float(d) / 1000, 2),
                         'hora': f'{T0 + timedelta(minutes=float(t)):%H:%M}'}
                        for d, t in zip(xd, yt)],
        'velocidad_media_kmh': round(vel, 2),
        'celda_m': CELDA,
    }
    Path(args.salida).write_text(json.dumps(fc, ensure_ascii=False), encoding='utf-8')
    print('guardado', args.salida)


if __name__ == '__main__':
    main()
