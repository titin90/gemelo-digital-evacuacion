"""Raster de llegada del fuego y cierres por tramo (paso E, punto 2).

Convierte isócronas dibujadas a mano en un raster de hora de llegada (10 m,
EPSG:32719) y cierra los tramos del grafo a la hora más temprana dentro de
un margen de distancia (P2-M2, P2-M3).
"""
import json
import math
from datetime import datetime, timedelta

import numpy as np
import pyproj
import shapely
from shapely.geometry import LineString, Polygon, shape

CRS_METRICO = 'EPSG:32719'   # UTM 19S, metros (P2-M2)
CELDA_M = 10                 # P2-M2
CONFIANZA = {'alta': 0.8, 'media': 0.6, 'baja': 0.4}   # P2-S4

_TRANSFORM_IN = pyproj.Transformer.from_crs('EPSG:4326', CRS_METRICO, always_xy=True)
_TRANSFORM_OUT = pyproj.Transformer.from_crs(CRS_METRICO, 'EPSG:4326', always_xy=True)


def _to_metric(geom):
    """Transforma una geometría en lon/lat a CRS_METRICO."""
    return shapely.transform(geom, lambda x, y: _TRANSFORM_IN.transform(x, y),
                             interleaved=False)


def _geometry_from_feature(feature, i):
    """Devuelve la geometría de la feature en CRS_METRICO (Polygon o MultiPolygon)."""
    geom = feature.get('geometry')
    if not geom:
        raise ValueError(f'feature {i}: falta la geometría')
    gtype = geom.get('type')
    if gtype in ('Polygon', 'MultiPolygon'):
        return _to_metric(shape(geom))
    if gtype == 'LineString':
        coords = geom.get('coordinates') or []
        if len(coords) < 4 or coords[0] != coords[-1]:
            raise ValueError(f'feature {i}: la isócrona debe ser un frente cerrado')
        xs = np.array([c[0] for c in coords])
        ys = np.array([c[1] for c in coords])
        tx, ty = _TRANSFORM_IN.transform(xs, ys)
        return Polygon(list(zip(tx, ty)))
    raise ValueError(f'feature {i}: geometría no soportada: {gtype}')


def leer_isocronas(path):
    """Lee un GeoJSON de isócronas y devuelve una lista ordenada por hora.

    Cada elemento es {'hora': datetime, 'confianza': float, 'poligono': shapely
    Polygon/MultiPolygon en CRS_METRICO}.
    """
    with open(path) as f:
        data = json.load(f)
    isocronas = []
    for i, feature in enumerate(data.get('features', [])):
        props = feature.get('properties') or {}
        hora_raw = props.get('hora')
        if hora_raw is None:
            raise ValueError(f'feature {i}: falta la propiedad "hora"')
        hora = datetime.fromisoformat(str(hora_raw))
        conf = props.get('confianza')
        if isinstance(conf, str):
            if conf not in CONFIANZA:
                raise ValueError(f'feature {i}: confianza desconocida "{conf}"')
            conf = CONFIANZA[conf]
        elif conf is None:
            raise ValueError(f'feature {i}: falta la propiedad "confianza"')
        else:
            conf = float(conf)
            if not (0.0 <= conf <= 1.0):
                raise ValueError(f'feature {i}: confianza fuera de [0, 1]: {conf}')
        isocronas.append({'hora': hora, 'confianza': conf,
                          'poligono': _geometry_from_feature(feature, i)})
    isocronas.sort(key=lambda iso: iso['hora'])
    for k in range(1, len(isocronas)):
        anterior = isocronas[k - 1]['poligono']
        actual = isocronas[k]['poligono']
        if not actual.buffer(1).contains(anterior):
            raise ValueError('las isócronas no se cruzan y cada una queda dentro de la siguiente')
    return isocronas


def leer_perimetro(path):
    """Lee el GeoJSON del perímetro y devuelve la unión de todas las features en CRS_METRICO."""
    with open(path) as f:
        data = json.load(f)
    geoms = []
    for i, feature in enumerate(data.get('features', [])):
        geom = feature.get('geometry')
        if not geom:
            raise ValueError(f'feature {i}: falta la geometría del perímetro')
        geoms.append(_to_metric(shape(geom)))
    if not geoms:
        raise ValueError('el perímetro no tiene features')
    return shapely.union_all(geoms)


class LlegadaFuego:
    """Raster de hora de llegada del fuego sobre los límites del perímetro.

    La fila 0 corresponde a y0 (esquina inferior izquierda).
    """

    def __init__(self, x0, y0, celda, t_ref, minutos, confianza, celdas_fuera_de_isocronas=0):
        self.x0 = x0
        self.y0 = y0
        self.celda = celda
        self.t_ref = t_ref
        self.minutos = minutos
        self.confianza = confianza
        self.celdas_fuera_de_isocronas = celdas_fuera_de_isocronas
        self.ny, self.nx = minutos.shape

    @classmethod
    def desde_isocronas(cls, isocronas, perimetro, celda=CELDA_M):
        if not isocronas:
            raise ValueError('hay que pasar al menos una isócrona')
        t_ref = isocronas[0]['hora']
        minx, miny, maxx, maxy = perimetro.bounds
        x0 = math.floor(minx / celda) * celda
        y0 = math.floor(miny / celda) * celda
        nx = int(math.ceil((maxx - x0) / celda))
        ny = int(math.ceil((maxy - y0) / celda))
        xs = x0 + (np.arange(nx) + 0.5) * celda
        ys = y0 + (np.arange(ny) + 0.5) * celda
        X, Y = np.meshgrid(xs, ys)
        n = X.size
        xf = X.ravel()
        yf = Y.ravel()
        points = shapely.points(xf, yf)
        t_vals = np.array([(iso['hora'] - t_ref).total_seconds() / 60.0 for iso in isocronas],
                          dtype=np.float64)
        conf_vals = np.array([iso['confianza'] for iso in isocronas], dtype=np.float64)
        dentro_perimetro = shapely.contains_xy(perimetro, xf, yf)
        first_k = np.full(n, -1, dtype=np.int32)
        for k, iso in enumerate(isocronas):
            mask = shapely.contains_xy(iso['poligono'], xf, yf) & (first_k == -1)
            first_k[mask] = k
        minutos = np.full(n, np.nan, dtype=np.float32)
        confianza = np.full(n, np.nan, dtype=np.float32)
        k0 = first_k == 0
        minutos[k0] = t_vals[0]
        confianza[k0] = conf_vals[0]
        for k in range(1, len(isocronas)):
            sel = first_k == k
            if not sel.any():
                continue
            pts = points[sel]
            d1 = shapely.distance(pts, isocronas[k - 1]['poligono'].boundary)
            d2 = shapely.distance(pts, isocronas[k]['poligono'].boundary)
            denom = d1 + d2
            t = t_vals[k - 1] + (t_vals[k] - t_vals[k - 1]) * (d1 / denom)
            minutos[sel] = t
            confianza[sel] = np.where(d1 < d2, conf_vals[k - 1], conf_vals[k])
        fuera = dentro_perimetro & (first_k == -1)
        celdas_fuera = int(fuera.sum())
        minutos[fuera] = t_vals[-1]
        confianza[fuera] = conf_vals[-1]
        minutos = minutos.reshape(ny, nx)
        confianza = confianza.reshape(ny, nx)
        return cls(x0, y0, celda, t_ref, minutos, confianza,
                   celdas_fuera_de_isocronas=celdas_fuera)

    def guardar(self, path):
        np.savez(path, x0=self.x0, y0=self.y0, celda=self.celda,
                 t_ref=self.t_ref.isoformat(), minutos=self.minutos,
                 confianza=self.confianza,
                 celdas_fuera_de_isocronas=self.celdas_fuera_de_isocronas)

    @classmethod
    def cargar(cls, path):
        with np.load(path, allow_pickle=False) as d:
            t_ref = datetime.fromisoformat(d['t_ref'].item())
            minutos = d['minutos'].astype(np.float32)
            confianza = d['confianza'].astype(np.float32)
            celdas_fuera = int(d['celdas_fuera_de_isocronas']) if 'celdas_fuera_de_isocronas' in d else 0
            return cls(x0=float(d['x0']), y0=float(d['y0']), celda=float(d['celda']),
                       t_ref=t_ref, minutos=minutos, confianza=confianza,
                       celdas_fuera_de_isocronas=celdas_fuera)

    def minima_cerca(self, geom_lonlat, radio_m):
        """Hora mínima de llegada entre los centros de celda a <= radio_m de la geometría.

        Devuelve (hora, confianza de esa celda) o (None, None) si no hay fuego.
        """
        geom = _to_metric(geom_lonlat)
        minx, miny, maxx, maxy = geom.buffer(radio_m).bounds
        i0 = max(0, int(math.floor((minx - self.x0) / self.celda)))
        i1 = min(self.nx - 1, int(math.floor((maxx - self.x0) / self.celda)))
        j0 = max(0, int(math.floor((miny - self.y0) / self.celda)))
        j1 = min(self.ny - 1, int(math.floor((maxy - self.y0) / self.celda)))
        if i0 > i1 or j0 > j1:
            return None, None
        xs = self.x0 + (np.arange(i0, i1 + 1) + 0.5) * self.celda
        ys = self.y0 + (np.arange(j0, j1 + 1) + 0.5) * self.celda
        X, Y = np.meshgrid(xs, ys)
        pts = shapely.points(X.ravel(), Y.ravel())
        dist = shapely.distance(pts, geom)
        win_min = self.minutos[j0:j1 + 1, i0:i1 + 1].ravel()
        win_conf = self.confianza[j0:j1 + 1, i0:i1 + 1].ravel()
        mask = (dist <= radio_m) & np.isfinite(win_min)
        if not mask.any():
            return None, None
        idx = int(np.argmin(np.where(mask, win_min, np.inf)))
        hora = self.t_ref + timedelta(minutes=float(win_min[idx]))
        return hora, float(win_conf[idx])


def _tramo_geometry(grafo, u, v, data):
    geom = data.get('geometry')
    if geom is not None:
        return geom
    xu, yu = grafo.nodes[u]['x'], grafo.nodes[u]['y']
    xv, yv = grafo.nodes[v]['x'], grafo.nodes[v]['y']
    return LineString([(xu, yu), (xv, yv)])


def cierres_desde_llegada(grafo, llegada, margen_m=100):
    """Cierra cada tramo a la hora de llegada más temprana en su buffer de margen."""
    cierres = []
    if grafo.is_multigraph():
        iterador = ((u, v, k, data) for u, v, k, data in grafo.edges(keys=True, data=True))
    else:
        iterador = ((u, v, data.get('key', 0), data) for u, v, data in grafo.edges(data=True))
    for u, v, k, data in iterador:
        geom = _tramo_geometry(grafo, u, v, data)
        hora, conf = llegada.minima_cerca(geom, margen_m)
        if hora is None:
            continue
        # alcance: el fuego llega al tramo mismo (radio de una celda)
        hora_alcance, _ = llegada.minima_cerca(geom, llegada.celda)
        cierres.append({'edge': f'{u}-{v}-{k}',
                        'closes_at': hora.replace(microsecond=0).isoformat(),
                        'reaches_at': hora_alcance.replace(microsecond=0).isoformat()
                        if hora_alcance is not None else None,
                        'confidence': round(float(conf), 2)})
    return cierres


def unir_cierres(*listas):
    """Une listas de cierres (una por grafo); el edge más temprano gana."""
    todas = {}
    for lista in listas:
        for c in lista:
            todas.setdefault(c['edge'], []).append(c)
    resultado = []
    for edge in sorted(todas):
        cs = todas[edge]
        mejor = min(cs, key=lambda c: datetime.fromisoformat(c['closes_at']))
        if any('reaches_at' in c for c in cs):
            # el alcance es el más temprano de los cierres (None = nunca)
            validos = [c.get('reaches_at') for c in cs if c.get('reaches_at') is not None]
            if validos:
                merged = min(validos,
                             key=lambda r: datetime.fromisoformat(str(r).replace('Z', '+00:00')))
            else:
                merged = None
            nuevo = dict(mejor)
            nuevo['reaches_at'] = merged
            resultado.append(nuevo)
        else:
            resultado.append(mejor)
    return resultado
