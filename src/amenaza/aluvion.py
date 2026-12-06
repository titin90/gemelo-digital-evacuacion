"""Cierres de tramos por el aluvión de Las Condes (8 oct 2026), punto 6.

Un tramo se cierra si su nombre es una de las calles que nombró la prensa y está a
`max_dist_prensa_m` o menos de la trayectoria, o si está a menos de `buffer_cauce_m`
del cauce de OSM o de la trayectoria (P6-M3). La hora de cierre es la hora en que
el flujo llega a la boca de Quebrada Honda más el tiempo que tarda en recorrer, a lo
largo de la trayectoria, la distancia hasta el punto más cercano al tramo (P6-M2).
Los cierres no se reabren (P6-S2).

Solo depende de shapely, pyproj y networkx: no importa osmnx.
"""
import re
import unicodedata
from datetime import datetime, timedelta

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import LineString

CRS_METRICO = 'EPSG:32719'   # UTM 19S, metros

CALLES_PRENSA = ['Monseñor Álvaro del Portillo', 'General Blanche', 'San Ramón',
                 'Antonio Valech', 'Francisco Bulnes Correa', 'Camino Otoñal',
                 'Avenida La Plaza']

CONFIANZA_PRENSA = 0.6   # P6-S5
CONFIANZA_BUFFER = 0.4

_A_METROS = Transformer.from_crs('EPSG:4326', CRS_METRICO, always_xy=True)


def a_metros(geom):
    """Geometría de shapely en lon/lat → EPSG:32719."""
    return shapely.transform(
        geom, lambda xy: np.column_stack(_A_METROS.transform(xy[:, 0], xy[:, 1])))


def normalizar_calle(nombre):
    """Minúsculas, sin tildes, sin el prefijo «Av.»/«Avenida» y sin espacios extra.

    Así «Av. La Plaza», «Avenida La Plaza» y «AVENIDA LA PLAZA» quedan iguales.
    """
    s = unicodedata.normalize('NFKD', str(nombre))
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r'[^\w\s]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return re.sub(r'^(avenida|av)\s+', '', s)


def es_calle_de_prensa(nombre, calles=CALLES_PRENSA):
    """True si el nombre del tramo (texto o lista, como en OSM) es una de las calles."""
    if not nombre:
        return False
    nombres = nombre if isinstance(nombre, (list, tuple, set)) else [nombre]
    objetivo = {normalizar_calle(c) for c in calles}
    return any(normalizar_calle(n) in objetivo for n in nombres if n)


def _hora(valor):
    return valor if isinstance(valor, datetime) else datetime.fromisoformat(str(valor))


def _aristas(grafo):
    """(u, v, k, data) para multigrafos y grafos simples."""
    if grafo.is_multigraph():
        yield from grafo.edges(keys=True, data=True)
    else:
        for u, v, data in grafo.edges(data=True):
            yield u, v, data.get('key', 0), data


def _geometria_tramo(grafo, u, v, data):
    geom = data.get('geometry')
    if geom is None:
        nu, nv = grafo.nodes[u], grafo.nodes[v]
        geom = LineString([(nu['x'], nu['y']), (nv['x'], nv['y'])])
    return geom


def cierres_aluvion(grafo, trayectoria, hora_boca, velocidad_ms=3.0, buffer_cauce_m=50,
                    calles=CALLES_PRENSA, cauce=None, max_dist_prensa_m=300) -> list[dict]:
    """Lista de cierres del contrato: {'edge', 'closes_at', 'confidence'}.

    grafo: grafo de networkx con nodos en lon/lat (`x`, `y`) y, opcionalmente,
        `geometry` (lon/lat) y `name` en las aristas.
    trayectoria: LineString en lon/lat; su primer punto es la boca de Quebrada Honda.
    hora_boca: datetime con zona (o texto ISO) en que el flujo llega a la boca.
    cauce: geometría del cauce de OSM en lon/lat (natural y canalizado). El buffer se
        aplica al cauce y a la trayectoria: la trayectoria cubre los tramos por donde el
        flujo salió del cauce mapeado.
    max_dist_prensa_m: una calle de la prensa solo se cierra a esta distancia o menos de
        la trayectoria; así no se cierra entera una avenida de varios kilómetros.
        None = sin límite.
    """
    if velocidad_ms <= 0:
        raise ValueError('la velocidad del flujo debe ser positiva')
    hora_boca = _hora(hora_boca)
    tray_m = a_metros(trayectoria)
    cauce_m = tray_m if cauce is None else shapely.union(a_metros(cauce), tray_m)

    cierres = []
    for u, v, k, data in _aristas(grafo):
        tramo_m = a_metros(_geometria_tramo(grafo, u, v, data))
        por_prensa = es_calle_de_prensa(data.get('name'), calles) and (
            max_dist_prensa_m is None or tramo_m.distance(tray_m) <= max_dist_prensa_m)
        por_cauce = tramo_m.distance(cauce_m) < buffer_cauce_m
        if not (por_prensa or por_cauce):
            continue
        d = tray_m.project(tramo_m.interpolate(0.5, normalized=True))
        segundos = round(d / velocidad_ms)
        cierres.append({
            'edge': f'{u}-{v}-{k}',
            'closes_at': (hora_boca + timedelta(seconds=segundos)).isoformat(),
            'confidence': CONFIANZA_PRENSA if por_prensa else CONFIANZA_BUFFER,
        })
    cierres.sort(key=lambda c: c['closes_at'])
    return cierres
