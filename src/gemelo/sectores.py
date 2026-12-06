"""Sectores automáticos por salida del cerro, destinos físicos y sumideros (B2).

P4-M2: un sector es el conjunto de nodos con población cuya ruta más rápida a pie hacia
un destino o sumidero sale del cerro por la misma salida.
P4-M3: sumideros en las vías principales que salen del área del grafo.
P4-S2: capacidad de un destino físico = área / m² por persona (2 m²).
P4-S3: 4 sectores por defecto.
"""
import json
import math
from pathlib import Path

import networkx as nx
import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import MultiPoint, Point, shape
from shapely.ops import unary_union

CRS_METROS = 32719  # UTM 19S
_A_METROS = Transformer.from_crs(4326, CRS_METROS, always_xy=True)

N_SECTORES = 4
VIAS_SUMIDERO = ('trunk', 'primary', 'secondary', 'tertiary')  # en orden de jerarquía
DIST_BORDE_SUMIDERO_M = 100
AGRUPAR_SUMIDEROS_M = 200
N_SUMIDEROS_POR_SECTOR = 2

RUMBOS = ['N', 'NE', 'E', 'SE', 'S', 'SO', 'O', 'NO']
NOMBRE_RUMBO = {'N': 'Norte', 'NE': 'Nordeste', 'E': 'Este', 'SE': 'Sudeste',
                'S': 'Sur', 'SO': 'Sudoeste', 'O': 'Oeste', 'NO': 'Noroeste'}


# --- utilidades -------------------------------------------------------------

def _xy(lon, lat):
    return _A_METROS.transform(lon, lat)


def _a_metros(geom):
    def f(c):
        x, y = _A_METROS.transform(c[:, 0], c[:, 1])
        return np.column_stack([x, y])
    return shapely.transform(geom, f)


def _lonlat(G, n):
    d = G.nodes[n]
    return d['x'], d['y']


def _datos_aristas(G, u, v):
    """Atributos de las aristas u→v (lista), para DiGraph o MultiDiGraph."""
    data = G.get_edge_data(u, v)
    if not data:
        return []
    return list(data.values()) if G.is_multigraph() else [data]


def _primero(valor):
    if isinstance(valor, list):
        return valor[0] if valor else ''
    return valor or ''


def _calle(G, u, v):
    for d in _datos_aristas(G, u, v) + _datos_aristas(G, v, u):
        nombre = _primero(d.get('name'))
        if nombre:
            return nombre
    return ''


def _rumbo(desde_lonlat, hasta_lonlat):
    """Rumbo (N, NE, ...) y ángulo en grados, medido en metros."""
    x0, y0 = _xy(*desde_lonlat)
    x1, y1 = _xy(*hasta_lonlat)
    ang = (math.degrees(math.atan2(x1 - x0, y1 - y0)) + 360) % 360
    return RUMBOS[round(ang / 45) % 8], ang


def leer_geojson(path):
    """Unión de las geometrías de un GeoJSON, o None si el archivo no existe."""
    if path is None or not Path(path).exists():
        return None
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    feats = data['features'] if data.get('type') == 'FeatureCollection' else [data]
    return unary_union([shape(f.get('geometry', f)) for f in feats])


def nodo_mas_cercano(G, lon, lat, nodos=None):
    nodos = list(G.nodes if nodos is None else nodos)
    x0, y0 = _xy(lon, lat)
    xs, ys = _xy(np.array([G.nodes[n]['x'] for n in nodos]), np.array([G.nodes[n]['y'] for n in nodos]))
    return nodos[int(np.argmin((xs - x0) ** 2 + (ys - y0) ** 2))]


# --- destinos físicos y sumideros ------------------------------------------

def leer_destinos(path, m2_por_persona):
    """Destinos de `insumos/destinos.geojson` con capacidad = area_m2 / m2_por_persona.

    Devuelve None si el archivo no existe.
    """
    if path is None or not Path(path).exists():
        return None
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    destinos = []
    for f in data.get('features', []):
        g = shape(f['geometry'])
        pt = g if g.geom_type == 'Point' else g.representative_point()
        p = f.get('properties') or {}
        area = p.get('area_m2')
        destinos.append({
            'id': p['id'],
            'nombre': p.get('nombre') or p['id'],
            'tipo': p.get('tipo', 'punto'),
            'lat': pt.y,
            'lon': pt.x,
            'direccion': p.get('direccion'),
            'area_m2': area,
            'capacidad': int(area // m2_por_persona) if area else None,
        })
    return destinos


def calcular_sumideros(G_autos, area, zona, dist_borde_m=DIST_BORDE_SUMIDERO_M,
                       agrupar_m=AGRUPAR_SUMIDEROS_M):
    """Sumideros (P4-M3): aristas de autos en vías principales que cruzan el borde del área
    del grafo **hacia afuera y en el sentido del tránsito** (u adentro → v afuera, con v más
    lejos de la zona). El sumidero es el extremo más cercano al borde, si está a menos de
    `dist_borde_m`. Así no cuentan las calles que bordean el área ni la pista de entrada de
    una vía doble. Los que quedan a menos de `agrupar_m` entre sí se agrupan: queda uno por
    grupo, el de la vía de mayor jerarquía y, a igualdad, el más cercano al borde.
    """
    area_m = _a_metros(area)
    borde = area_m.boundary
    zona_m = _a_metros(zona)
    centro = zona.centroid
    rango = {v: i for i, v in enumerate(VIAS_SUMIDERO)}
    pt = {n: Point(_xy(*_lonlat(G_autos, n))) for n in G_autos.nodes}
    shapely.prepare(area_m)
    adentro = {n: area_m.contains(p) for n, p in pt.items()}

    candidatos = []
    for u, v in G_autos.edges():
        if not adentro[u] or adentro[v]:
            continue
        vias = [h for h in {_primero(d.get('highway')) for d in _datos_aristas(G_autos, u, v)} if h in rango]
        if not vias or zona_m.distance(pt[v]) <= zona_m.distance(pt[u]):
            continue
        n = min((u, v), key=lambda x: borde.distance(pt[x]))
        d_borde = borde.distance(pt[n])
        if d_borde > dist_borde_m:
            continue
        hw = min(vias, key=rango.get)
        candidatos.append((rango[hw], d_borde, n, hw, _calle(G_autos, u, v), pt[n]))

    candidatos.sort(key=lambda c: (c[0], c[1]))
    elegidos = []
    for c in candidatos:
        if all(c[5].distance(e[5]) >= agrupar_m for e in elegidos):
            elegidos.append(c)

    sumideros = []
    for _, d_borde, n, hw, calle, _p in elegidos:
        lon, lat = _lonlat(G_autos, n)
        rumbo, ang = _rumbo((centro.x, centro.y), (lon, lat))
        sumideros.append({
            'nombre': f'Sumidero {NOMBRE_RUMBO[rumbo].lower()}' + (f' ({calle})' if calle else ''),
            'tipo': 'sumidero', 'lat': lat, 'lon': lon, 'capacidad': None,
            'nodo': n, 'via': hw, 'rumbo': rumbo, '_ang': ang,
        })
    sumideros.sort(key=lambda s: (s['_ang'] + 22.5) % 360)  # desde -22,5°: todo el rumbo N primero
    for i, s in enumerate(sumideros, start=1):
        s['id'] = f'sumidero_{i}'
        del s['_ang']
    return sumideros


# --- salidas del cerro y sectores -------------------------------------------

def nodos_dentro(G, zona):
    nodos = list(G.nodes)
    lon = np.array([G.nodes[n]['x'] for n in nodos])
    lat = np.array([G.nodes[n]['y'] for n in nodos])
    shapely.prepare(zona)
    dentro = shapely.contains_xy(zona, lon, lat)
    return {n: bool(d) for n, d in zip(nodos, dentro)}


def salidas_del_cerro(G, dentro):
    """{nodo interior: calle} de las aristas que cruzan el borde de la zona hacia afuera."""
    salidas = {}
    for u, v in G.edges():
        if dentro[u] and not dentro[v]:
            salidas.setdefault(u, _calle(G, u, v))
    return salidas


def asignar_salidas(G_pie, pesos, nodos_destino, dentro, salidas):
    """{nodo: salida}: primera salida del cerro en la ruta más rápida (por `time`) del nodo
    al destino o sumidero más cercano. Dijkstra multi-origen sobre el grafo invertido.
    Si la ruta no cruza el borde (nodo ya afuera o sin ruta), la salida más cercana.
    """
    if not salidas:
        raise ValueError('ninguna arista cruza el borde de la zona: no hay salidas del cerro')
    fuentes = {n for n in nodos_destino if n in G_pie}
    _, caminos = nx.multi_source_dijkstra(G_pie.reverse(copy=False), fuentes, weight='time')
    lista_salidas = list(salidas)
    asignacion = {}
    for n in pesos:
        salida = None
        camino = caminos.get(n)
        if camino:
            ruta = camino[::-1]  # n → destino
            for a, b in zip(ruta, ruta[1:]):
                if dentro.get(a) and not dentro.get(b):
                    salida = a
                    break
        if salida is None:
            salida = nodo_mas_cercano(G_pie, *_lonlat(G_pie, n), nodos=lista_salidas)
        asignacion[n] = salida
    return asignacion


def _xy_nodo(G, n):
    return np.array(_xy(*_lonlat(G, n)))


def agrupar_sectores(G, asignacion, pesos, n_sectores=N_SECTORES):
    """Grupos de nodos por salida, fusionados o divididos hasta `n_sectores`.

    Fusión: la salida con menos población se junta con el grupo de la salida más cercana
    a alguna de las suyas. División: el grupo más poblado se parte en dos por la mediana
    ponderada de su eje principal. Devuelve una lista de dicts {'nodos', 'salidas'}.
    """
    grupos = {}
    for n, s in asignacion.items():
        g = grupos.setdefault(s, {'nodos': set(), 'salidas': {s}})
        g['nodos'].add(n)
    grupos = list(grupos.values())
    pob = lambda g: sum(pesos[n] for n in g['nodos'])  # noqa: E731

    while len(grupos) > n_sectores:
        chico = min(grupos, key=pob)
        otros = [g for g in grupos if g is not chico]
        cerca = min(otros, key=lambda g: min(np.linalg.norm(_xy_nodo(G, a) - _xy_nodo(G, b))
                                             for a in chico['salidas'] for b in g['salidas']))
        cerca['nodos'] |= chico['nodos']
        cerca['salidas'] |= chico['salidas']
        grupos.remove(chico)

    while len(grupos) < n_sectores:
        divisibles = [g for g in grupos if len(g['nodos']) >= 2]
        if not divisibles:
            break
        grande = max(divisibles, key=pob)
        nodos = sorted(grande['nodos'], key=str)
        pts = np.array([_xy_nodo(G, n) for n in nodos])
        w = np.array([pesos[n] for n in nodos], dtype=float)
        w = w if w.sum() > 0 else np.ones_like(w)
        c = (pts * w[:, None]).sum(0) / w.sum()
        cov = np.cov((pts - c).T, aweights=w) if len(nodos) > 2 else np.outer(pts[1] - pts[0], pts[1] - pts[0])
        eje = np.linalg.eigh(np.atleast_2d(cov))[1][:, -1]
        proy = (pts - c) @ eje
        orden = np.argsort(proy, kind='stable')
        acum = np.cumsum(w[orden])
        corte = int(np.searchsorted(acum, acum[-1] / 2))
        corte = min(max(corte, 0), len(nodos) - 2)
        a = {nodos[i] for i in orden[:corte + 1]}
        b = set(nodos) - a
        grupos.remove(grande)
        grupos += [{'nodos': a, 'salidas': set(grande['salidas'])},
                   {'nodos': b, 'salidas': set(grande['salidas'])}]
    return grupos


def _poligono(G, nodos):
    pts = MultiPoint([_lonlat(G, n) for n in nodos])
    hull = pts.convex_hull
    return hull if hull.geom_type == 'Polygon' else hull.buffer(0.0002)


def _sector(G, nodos, pesos, poligono=None):
    nodos = sorted(nodos, key=str)
    w = np.array([pesos.get(n, 0) for n in nodos], dtype=float)
    lonlat = np.array([_lonlat(G, n) for n in nodos])
    c = (lonlat * w[:, None]).sum(0) / w.sum() if w.sum() > 0 else lonlat.mean(0)
    centro_nodo = nodo_mas_cercano(G, c[0], c[1], nodos=nodos)
    lon, lat = _lonlat(G, centro_nodo)
    poly = poligono if poligono is not None else _poligono(G, nodos)
    lon_min, lat_min, lon_max, lat_max = poly.bounds
    return {
        'centro': [lat, lon],
        'poblacion_exacta': float(w.sum()),
        'polygon': poly.wkt,
        'bbox': [lat_min, lat_max, lon_min, lon_max],
        'nodos': [int(n) if isinstance(n, (int, np.integer)) else n for n in nodos],
    }


def sectorizar(G_pie, zona, pesos, destinos, n_sectores=N_SECTORES):
    """Sectores automáticos (P4-M2). `pesos`: {nodo: personas}; `destinos`: dicts con lat/lon
    (destinos físicos y sumideros). Devuelve (sectores, salidas usadas)."""
    dentro = nodos_dentro(G_pie, zona)
    salidas = salidas_del_cerro(G_pie, dentro)
    nodos_destino = {nodo_mas_cercano(G_pie, d['lon'], d['lat']) for d in destinos}
    asignacion = asignar_salidas(G_pie, pesos, nodos_destino, dentro, salidas)
    grupos = agrupar_sectores(G_pie, asignacion, pesos, n_sectores)

    centro = zona.centroid
    sectores = []
    for g in grupos:
        s = _sector(G_pie, g['nodos'], pesos)
        uso = {}
        for n in g['nodos']:
            uso[asignacion[n]] = uso.get(asignacion[n], 0) + pesos[n]
        principal = max(sorted(uso, key=str), key=uso.get) if uso else next(iter(g['salidas']))
        s_lonlat = _lonlat(G_pie, principal)
        rumbo, ang = _rumbo((centro.x, centro.y), s_lonlat)  # el sector se nombra por su salida
        calle = salidas.get(principal, '')
        s.update({'_rumbo': rumbo, '_ang': ang, 'salida': {
            'nodo': int(principal) if isinstance(principal, (int, np.integer)) else principal,
            'lat': s_lonlat[1], 'lon': s_lonlat[0], 'calle': calle}})
        sectores.append(s)

    sectores.sort(key=lambda s: (s['_ang'] + 22.5) % 360)
    usados = {}
    for s in sectores:
        r = s.pop('_rumbo')
        s.pop('_ang')
        usados[r] = usados.get(r, 0) + 1
        s['id'] = r if usados[r] == 1 else f'{r}{usados[r]}'
        calle = s['salida']['calle']
        s['nombre'] = NOMBRE_RUMBO[r] + (f' · salida por {calle}' if calle else '')
    salidas_usadas = [{'nodo': s['salida']['nodo'], 'lat': s['salida']['lat'], 'lon': s['salida']['lon'],
                       'calle': s['salida']['calle'], 'sector': s['id']} for s in sectores]
    return [_ordenar(s) for s in sectores], salidas_usadas


def sectores_manuales(path, G_pie, pesos):
    """Sectores de `insumos/sectores.geojson` (ajuste manual, manda sobre el cálculo).
    Cada feature: polígono con `id` y `nombre`. Cada nodo con población va al primero que lo contiene.
    Devuelve None si el archivo no existe."""
    if path is None or not Path(path).exists():
        return None
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    libres = set(pesos)
    sectores = []
    for f in data.get('features', []):
        poly = shape(f['geometry'])
        p = f.get('properties') or {}
        nodos = {n for n in libres if poly.covers(Point(_lonlat(G_pie, n)))}
        libres -= nodos
        if not nodos:
            continue
        s = _sector(G_pie, nodos, pesos, poligono=poly)
        s.update({'id': p['id'], 'nombre': p.get('nombre') or p['id'], 'salida': None})
        sectores.append(_ordenar(s))
    return sectores


def _ordenar(s):
    claves = ['id', 'nombre', 'centro', 'poblacion_exacta', 'bbox', 'polygon', 'salida', 'nodos']
    return {k: s[k] for k in claves if k in s} | {k: v for k, v in s.items() if k not in claves}


def destinos_para_sector(sector, destinos, n_sumideros=N_SUMIDEROS_POR_SECTOR):
    """Destinos físicos (todos) + los `n_sumideros` sumideros más cercanos al centro del sector."""
    puntos = [d for d in destinos if d.get('tipo', 'punto') != 'sumidero']
    sums = [d for d in destinos if d.get('tipo') == 'sumidero']
    lat, lon = sector['centro']
    x0, y0 = _xy(lon, lat)

    def dist(d):
        x, y = _xy(d['lon'], d['lat'])
        return (x - x0) ** 2 + (y - y0) ** 2
    return puntos + sorted(sums, key=dist)[:n_sumideros]
