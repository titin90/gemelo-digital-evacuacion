"""Población de campamentos por sector (punto 8, interfaz I5).

- `leer_campamentos`: polígonos con personas. Con `familias` (catastro de Minvu),
  personas = familias × 3,1; sin `familias`, huellas de edificios dentro × 3,1 (P8-M1).
- `campamentos_por_sector`: reparte las personas de cada campamento entre los sectores
  de `gemelo.json` según el área de intersección; la parte fuera de todo sector no se
  cuenta.
- `nodos_en_campamentos`: nodos del grafo dentro de algún campamento, para marcarlos
  con el escenario pesimista (P8-S1).

Si la población base es del Censo 2017, A5 suma estas personas; si es de huellas de
edificios, ya están contadas y solo se marcan los nodos (P8-M2).

Uso:
    python -m src.campamentos.campamentos [--gemelo data/gemelo.json]
        [--campamentos insumos/campamentos.geojson] [--huellas data/poblacion_edificios.geojson]
        [--salida data/campamentos_por_sector.json]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely import wkt
from shapely.geometry import box, shape
from shapely.strtree import STRtree

from src.amenaza.aluvion import a_metros

PERSONAS_POR_VIVIENDA = 3.1   # P3, editable



def _relativa_al_repo(ruta):
    """El JSON se versiona: la ruta no debe depender de la máquina."""
    ruta = Path(ruta).resolve()
    raiz = Path(__file__).resolve().parents[2]
    return str(ruta.relative_to(raiz)) if ruta.is_relative_to(raiz) else str(ruta)

def _leer_json(valor):
    return json.loads(Path(valor).read_text(encoding='utf-8')) if isinstance(
        valor, (str, Path)) else valor


def _geometrias_huellas(huellas):
    """Huellas como lista de geometrías lon/lat, desde un GeoJSON o una lista."""
    if huellas is None:
        return None
    if isinstance(huellas, (str, Path, dict)):
        fc = _leer_json(huellas)
        return [shape(f['geometry']) for f in fc.get('features', []) if f.get('geometry')]
    return list(huellas)


def leer_campamentos(path, personas_por_vivienda=PERSONAS_POR_VIVIENDA, huellas=None):
    """Lista de {'nombre', 'poligono' (lon/lat), 'personas', 'fuente_personas'}.

    path: GeoJSON de campamentos (o el dict ya leído).
    huellas: huellas de edificios (GeoJSON o lista de geometrías lon/lat); se usan para
        los campamentos sin `familias`. Cuenta las huellas cuyo punto interior cae en el
        polígono. Sin huellas, esos campamentos quedan con 0 personas y
        `fuente_personas = 'sin_dato'`.
    """
    fc = _leer_json(path)
    geoms_h = _geometrias_huellas(huellas)
    arbol = puntos = None
    if geoms_h:
        puntos = shapely.point_on_surface(np.array(geoms_h, dtype=object))
        arbol = STRtree(puntos)

    campamentos = []
    for f in fc.get('features', []):
        if not f.get('geometry'):
            continue
        poligono = shape(f['geometry'])
        if poligono.geom_type not in ('Polygon', 'MultiPolygon'):
            raise ValueError(f'campamento con geometría {poligono.geom_type}: '
                             'se esperan polígonos')
        props = f.get('properties') or {}
        familias = props.get('familias')
        if familias is not None and float(familias) > 0:
            personas, fuente = float(familias) * personas_por_vivienda, 'familias'
        elif arbol is not None:
            n = len(arbol.query(poligono, predicate='contains'))
            personas, fuente = n * personas_por_vivienda, 'huellas'
        else:
            personas, fuente = 0.0, 'sin_dato'
        campamentos.append({'nombre': props.get('nombre'), 'poligono': poligono,
                            'personas': personas, 'fuente_personas': fuente})
    return campamentos


def _como_campamentos(campamentos):
    if isinstance(campamentos, (str, Path, dict)):
        return leer_campamentos(campamentos)
    return campamentos


def poligono_sector(sector):
    """Polígono lon/lat del sector: `polygon` (WKT) o, si falta, su `bbox`.

    El `bbox` de los sectores de gemelo.json es [lat_min, lat_max, lon_min, lon_max].
    """
    if sector.get('polygon'):
        return wkt.loads(sector['polygon'])
    lat_min, lat_max, lon_min, lon_max = sector['bbox']
    return box(lon_min, lat_min, lon_max, lat_max)


def campamentos_por_sector(gemelo, campamentos) -> dict:
    """{sector_id: personas en campamentos}, repartidas por área de intersección.

    gemelo: dict de gemelo.json o su ruta. campamentos: lista de `leer_campamentos`
    o ruta del GeoJSON. Solo aparecen los sectores con personas > 0.
    """
    gemelo = _leer_json(gemelo)
    sectores = [(s['id'], a_metros(poligono_sector(s))) for s in gemelo['sectores']]
    resultado = {}
    for c in _como_campamentos(campamentos):
        if not c['personas']:
            continue
        pol = a_metros(c['poligono'])
        if pol.area <= 0:
            continue
        for sid, sec in sectores:
            parte = pol.intersection(sec).area / pol.area
            if parte > 0:
                resultado[sid] = resultado.get(sid, 0.0) + c['personas'] * parte
    return resultado


def nodos_en_campamentos(grafo, campamentos) -> set:
    """Nodos del grafo (con `x` = lon, `y` = lat) dentro o en el borde de un campamento."""
    polis = [c['poligono'] for c in _como_campamentos(campamentos)]
    if not polis or grafo.number_of_nodes() == 0:
        return set()
    ids = list(grafo.nodes)
    pts = shapely.points([grafo.nodes[n]['x'] for n in ids], [grafo.nodes[n]['y'] for n in ids])
    arbol = STRtree(pts)
    dentro = set()
    for pol in polis:
        dentro.update(ids[i] for i in arbol.query(pol, predicate='covers'))
    return dentro


def main(argv=None):
    root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description='Personas en campamentos por sector (I5)')
    ap.add_argument('--gemelo', default=str(root / 'data/gemelo.json'))
    ap.add_argument('--campamentos', default=str(root / 'insumos/campamentos.geojson'))
    ap.add_argument('--huellas', default=str(root / 'data/poblacion_edificios.geojson'),
                    help='huellas de edificios (B3); si no existe, los campamentos sin '
                         'familias quedan en 0')
    ap.add_argument('--personas-por-vivienda', type=float, default=PERSONAS_POR_VIVIENDA)
    ap.add_argument('--salida', default=str(root / 'data/campamentos_por_sector.json'))
    args = ap.parse_args(argv)

    for nombre, p in (('gemelo', args.gemelo), ('campamentos', args.campamentos)):
        if not Path(p).exists():
            raise SystemExit(f'falta {p} ({nombre})')
    huellas = args.huellas if args.huellas and Path(args.huellas).exists() else None
    campamentos = leer_campamentos(args.campamentos, args.personas_por_vivienda, huellas)
    por_sector = campamentos_por_sector(args.gemelo, campamentos)
    sin_dato = [c['nombre'] for c in campamentos if c['fuente_personas'] == 'sin_dato']

    salida = {
        'personas_por_sector': {k: round(v, 1) for k, v in sorted(por_sector.items())},
        'total': round(sum(por_sector.values()), 1),
        'personas_por_vivienda': args.personas_por_vivienda,
        'campamentos': _relativa_al_repo(args.campamentos),
        'huellas': huellas,
        'sin_dato': sin_dato,
    }
    Path(args.salida).parent.mkdir(parents=True, exist_ok=True)
    Path(args.salida).write_text(json.dumps(salida, indent=2, ensure_ascii=False),
                                 encoding='utf-8')
    print(f'{salida["total"]:,.0f} personas en campamentos dentro de los sectores: '
          f'{salida["personas_por_sector"]} → {args.salida}')
    if sin_dato:
        print(f'aviso: {len(sin_dato)} campamentos sin familias ni huellas quedan en 0: '
              f'{", ".join(map(str, sin_dato))}', file=sys.stderr)


if __name__ == '__main__':
    main()
