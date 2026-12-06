"""Generador de rutas candidatas: Dijkstra, penalización y Yen."""
import json
import math
import sys
from datetime import date
from pathlib import Path

import networkx as nx
import osmnx as ox

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.gemelo.grafo import cargar_grafo, construir_gemelo
from src.gemelo.sectores import destinos_para_sector

VERSIÓN = '1.0.0'
FUENTE = 'data/grafo_autos.graphml y data/grafo_a_pie.graphml (osmnx)'


def _aristas_de_path(G, path):
    # un path solo usa una arista por par consecutivo; con paralelas, la más rápida
    aristas = []
    for u, v in zip(path, path[1:]):
        edges = G[u][v]
        if isinstance(edges, dict):
            # grafo simple: edges ES el dict de atributos
            aristas.append((u, v, edges))
            continue
        if not edges:
            continue
        best = min(edges.values(), key=lambda d: d.get('time', float('inf')))
        aristas.append((u, v, best))
    return aristas


def _largo_ruta(aristas):
    return sum(d.get('length', 0.0) for _, _, d in aristas)


def _tiempo_ruta(aristas):
    return sum(d.get('time', 0.0) for _, _, d in aristas)


def _capacidad_cuello(aristas):
    return min((d.get('capacity', 0) for _, _, d in aristas), default=0)


def _nombre_arista(valor):
    if isinstance(valor, list):
        return valor[0] if valor else ''
    return valor or ''


def _direccion(lat1, lon1, lat2, lon2):
    lat1r, lon1r, lat2r, lon2r = map(math.radians, [lat1, lon1, lat2, lon2])
    dlon = lon2r - lon1r
    y = math.sin(dlon) * math.cos(lat2r)
    x = math.cos(lat1r) * math.sin(lat2r) - math.sin(lat1r) * math.cos(lat2r) * math.cos(dlon)
    bearing = (math.degrees(math.atan2(y, x)) + 360) % 360
    direcciones = ['N', 'NE', 'E', 'SE', 'S', 'SO', 'O', 'NO']
    return direcciones[round(bearing / 45) % 8]


def _ruta_desde_path(G, path):
    aristas = _aristas_de_path(G, path)
    if not aristas:
        return None
    return {
        'nodos': list(path),
        'aristas': aristas,
        'largo': _largo_ruta(aristas),
        'tiempo': _tiempo_ruta(aristas),
        'capacidad_cuello': _capacidad_cuello(aristas),
    }


def _filtrar_solo_pie(G):
    # las vías solo peatonales no son transitables por autos
    H = G.__class__()
    for n, d in G.nodes(data=True):
        H.add_node(n, **d)
    for u, v, d in G.edges(data=True):
        if d.get('pedestrian_only'):
            continue
        H.add_edge(u, v, **d)
    return H


def _snap(G, lat, lon):
    # nearest_nodes requiere scikit-learn; distancia great-circle directa es suficiente
    best = None
    best_d = float('inf')
    for n, d in G.nodes(data=True):
        dist = ox.distance.great_circle(lat, lon, d['lat'], d['lon'])
        if dist < best_d:
            best_d = dist
            best = n
    return best


def ruta_principal(G, origen, destino, modo='autos'):
    """Ruta más rápida por tiempo (Dijkstra). origen/destino: nodos del grafo."""
    if G.number_of_nodes() == 0:
        return None
    H = _filtrar_solo_pie(G) if modo == 'autos' else G
    if origen not in H or destino not in H:
        return None
    try:
        path = nx.shortest_path(H, origen, destino, weight='time')
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None
    return _ruta_desde_path(H, path)


def rutas_penalizacion(G, origen, destino, k=3, factor_penalizacion=2.0, max_lento=1.5, modo='autos'):
    """Principal + alternativas: duplica el peso de los tramos ya usados."""
    H = _filtrar_solo_pie(G) if modo == 'autos' else G
    try:
        path0 = nx.shortest_path(H, origen, destino, weight='time')
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return []
    principal = _ruta_desde_path(H, path0)
    if principal is None:
        return []
    rutas = [principal]
    penalizaciones = {}
    for u, v, _ in principal['aristas']:
        key = frozenset((u, v))
        penalizaciones[key] = penalizaciones.get(key, 1.0) * factor_penalizacion
    for _ in range(1, k):
        H2 = H.copy()
        for u, v, d in H2.edges(data=True):
            mult = penalizaciones.get(frozenset((u, v)), 1.0)
            if mult != 1.0:
                d['time'] = d['time'] * mult
        try:
            path = nx.shortest_path(H2, origen, destino, weight='time')
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            break
        ruta = _ruta_desde_path(H, path)
        if ruta is None:
            break
        if ruta['tiempo'] > max_lento * principal['tiempo']:
            break
        if any(ruta['nodos'] == r['nodos'] for r in rutas):
            break
        rutas.append(ruta)
        for u, v, _ in ruta['aristas']:
            key = frozenset((u, v))
            penalizaciones[key] = penalizaciones.get(key, 1.0) * factor_penalizacion
    return rutas


def _parecido_largo(ruta, otra):
    edges_otra = set(frozenset((u, v)) for u, v, _ in otra['aristas'])
    compartido = sum(d.get('length', 0.0) for u, v, d in ruta['aristas']
                     if frozenset((u, v)) in edges_otra)
    if ruta['largo'] <= 0:
        return 1.0
    return compartido / ruta['largo']


def rutas_yen(G, origen, destino, k=3, parecido_max=0.4, modo='autos'):
    """De las 20 rutas más rápidas, conserva las que comparten <40% de su largo."""
    H = _filtrar_solo_pie(G) if modo == 'autos' else G
    rutas = []
    try:
        it = nx.shortest_simple_paths(H, origen, destino, weight='time')
        for i, path in enumerate(it):
            if i >= 20:
                break
            ruta = _ruta_desde_path(H, path)
            if ruta is None:
                continue
            if any(_parecido_largo(ruta, r) >= parecido_max for r in rutas):
                continue
            rutas.append(ruta)
            if len(rutas) >= k:
                break
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return []
    return rutas


def _ruta_json(ruta, sector, destino, tipo, modo, origen_pt, destino_pt):
    tramos = []
    for u, v, d in ruta['aristas']:
        tramos.append({
            'desde': int(u) if not isinstance(u, str) else u,
            'hasta': int(v) if not isinstance(v, str) else v,
            'highway': d.get('highway', '?'),
            'nombre': _nombre_arista(d.get('name', '')),
            'largo_m': round(d.get('length', 0.0), 2),
            'tiempo_s': round(d.get('time', 0.0), 2),
            'capacidad': d.get('capacity', 0),
            'key': d.get('key', 0),
        })
    lat_o, lon_o = origen_pt
    lat_d, lon_d = destino_pt
    return {
        'id': f'{modo}-{sector["id"]}-{destino["id"]}-{tipo}',
        'modo': modo,
        'sector': sector['id'],
        'destino': destino['id'],
        'tipo': tipo,
        'tramos': tramos,
        'largo_m': round(ruta['largo'], 2),
        'tiempo_libre_s': round(ruta['tiempo'], 2),
        'capacidad_cuello': ruta['capacidad_cuello'],
        'direccion': _direccion(lat_o, lon_o, lat_d, lon_d),
        'error': None,
    }


def _error_ruta(sector, destino, modo, origen_pt, destino_pt, msg):
    return {
        'id': f'{modo}-{sector["id"]}-{destino["id"]}-principal',
        'modo': modo,
        'sector': sector['id'],
        'destino': destino['id'],
        'tipo': 'principal',
        'tramos': [],
        'largo_m': 0,
        'tiempo_libre_s': 0,
        'capacidad_cuello': 0,
        'direccion': _direccion(origen_pt[0], origen_pt[1], destino_pt[0], destino_pt[1]),
        'error': msg,
    }


def generar_catalogo(G, sectores, destinos, modo='autos', k_alternativas=1, n_sumideros=2):
    """Para cada par (sector, destino): 1 principal + alternativas.

    Destinos de cada sector: todos los físicos y los `n_sumideros` sumideros más cercanos.
    """
    rutas = []
    todos = destinos
    for sector in sectores:
        destinos = destinos_para_sector(sector, todos, n_sumideros)
        origen_pt = (sector['centro'][0], sector['centro'][1])
        try:
            origen = _snap(G, origen_pt[0], origen_pt[1])
        except Exception as e:
            for destino in destinos:
                rutas.append(_error_ruta(sector, destino, modo, origen_pt,
                                         (destino['lat'], destino['lon']), f'snap origen: {e}'))
            continue
        for destino in destinos:
            destino_pt = (destino['lat'], destino['lon'])
            try:
                destino_node = _snap(G, destino_pt[0], destino_pt[1])
            except Exception as e:
                rutas.append(_error_ruta(sector, destino, modo, origen_pt, destino_pt, f'snap destino: {e}'))
                continue
            principal = ruta_principal(G, origen, destino_node, modo=modo)
            if principal is None:
                rutas.append(_error_ruta(sector, destino, modo, origen_pt, destino_pt, 'sin ruta'))
                continue
            rutas.append(_ruta_json(principal, sector, destino, 'principal', modo, origen_pt, destino_pt))
            # alternativa: penalización (rápida); Yen queda como fallback
            alternativas = rutas_penalizacion(G, origen, destino_node, k=1 + k_alternativas, modo=modo)
            if len(alternativas) < 2:
                alternativas = rutas_yen(G, origen, destino_node, k=1 + k_alternativas, modo=modo)
            for i, alt in enumerate(alternativas[1:], start=2):
                rutas.append(_ruta_json(alt, sector, destino, f'alternativa{i - 1}', modo, origen_pt, destino_pt))
    return rutas


def guardar_catalogo(catalogo, path='data/catalogo_rutas.json'):
    out = Path(path)
    out.write_text(json.dumps(catalogo, indent=2, ensure_ascii=False), encoding='utf-8')
    return out


def construir_catalogo(data_dir='data', **kwargs_gemelo):
    """`kwargs_gemelo` va a `construir_gemelo` (zona, area, destinos, sectores_manual) para
    otros casos; sin ellos, Viña."""
    data_dir = Path(data_dir)
    gemelo, G_autos, G_pie = construir_gemelo(data_dir, **kwargs_gemelo)
    sectores = gemelo['sectores']
    destinos = gemelo['destinos']
    catalogo = {
        'version': VERSIÓN,
        'fecha': str(date.today()),
        'fuente': FUENTE,
        'modos': {
            'autos': generar_catalogo(G_autos, sectores, destinos, modo='autos'),
            'a_pie': generar_catalogo(G_pie, sectores, destinos, modo='a_pie'),
        },
    }
    return catalogo


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='Gemelo y catálogo de rutas de un caso')
    ap.add_argument('--data-dir', default='data')
    ap.add_argument('--zona')
    ap.add_argument('--area')
    ap.add_argument('--destinos')
    ap.add_argument('--sectores')
    ap.add_argument('--amenaza', help="GeoJSON: descarta los sumideros dentro; 'ninguna' no descarta")
    args = ap.parse_args()
    kwargs = {k: v for k, v in {'zona': args.zona, 'area': args.area, 'destinos': args.destinos,
                                'sectores_manual': args.sectores}.items() if v}
    if args.amenaza:
        kwargs['amenaza'] = None if args.amenaza == 'ninguna' else args.amenaza
    catalogo = construir_catalogo(args.data_dir, **kwargs)
    out = guardar_catalogo(catalogo, Path(args.data_dir) / 'catalogo_rutas.json')
    for modo, rutas in catalogo['modos'].items():
        errores = sum(1 for r in rutas if r.get('error'))
        print(f'{modo}: {len(rutas)} rutas ({errores} con error)')
    print(f'guardado en {out}')
