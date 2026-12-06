"""Intervenciones del analista: autos abandonados y cortar accesos."""
from __future__ import annotations

import networkx as nx

WALK_ONLY = {'footway', 'path', 'steps', 'pedestrian'}


def autos_abandonados(grafo, tramos_saturados, margen_fuego):
    """Si un tramo de auto sigue saturado cuando el fuego queda a menos del margen,
    su capacidad cae a cero y no se recupera.

    grafo: networkx MultiDiGraph
    tramos_saturados: lista de dicts {'edge': id, 'min_hasta_fuego': minutos}
                      (o strings de edge_id, tratados como fuego ya presente)
    margen_fuego: minutos — si el fuego queda a menos de este umbral, se bloquea

    Devuelve (grafo_nuevo, tramos_bloqueados): copia del grafo con la capacidad
    del tramo en cero y los edge_ids bloqueados.
    """
    grafo_nuevo = grafo.copy()
    bloqueados = []
    for item in tramos_saturados or []:
        if isinstance(item, dict):
            edge = item.get('edge')
            min_hasta_fuego = item.get('min_hasta_fuego', 0.0)
        else:
            edge = item
            min_hasta_fuego = 0.0
        if edge is None:
            continue
        try:
            min_hasta_fuego = float(min_hasta_fuego)
        except (TypeError, ValueError):
            min_hasta_fuego = 0.0
        if min_hasta_fuego <= margen_fuego:
            u, v, key = _parse_edge_id(edge)
            if u is None or v is None:
                continue
            data = _edge_data(grafo_nuevo, u, v, key)
            if data is None:
                continue
            hw = data.get('highway', 'residential')
            if isinstance(hw, list):
                hw = hw[0]
            if hw in WALK_ONLY:
                continue
            data['capacidad'] = 0.0
            data['autos_abandonados'] = True
            bloqueados.append(edge)
    return grafo_nuevo, bloqueados


def cortar_accesos(grafo, tramos_cortados, minuto_cierre):
    """El analista cierra un tramo o entrada al cerro desde un minuto dado.

    Devuelve la lista de cierres (dicts con 'edge' y 'closes_at' en minutos
    desde la alerta) que el sistema fusiona con los cierres de la amenaza y
    recalcula la simulación.
    """
    cierres = []
    for edge in tramos_cortados or []:
        if edge is None:
            continue
        u, v, key = _parse_edge_id(edge)
        if u is None or v is None:
            raise ValueError(f'edge_id inválido: {edge}')
        data = _edge_data(grafo, u, v, key)
        if data is None:
            raise ValueError(f'tramo no existe en el grafo: {edge}')
        cierres.append({'edge': edge, 'closes_at': float(minuto_cierre)})
    return cierres


def _parse_edge_id(edge_id):
    if isinstance(edge_id, tuple):
        return edge_id[0], edge_id[1], edge_id[2] if len(edge_id) > 2 else 0
    parts = str(edge_id).split('-')
    if len(parts) == 3:
        u, v, k = parts
        try:
            return int(u), int(v), int(k)
        except ValueError:
            try:
                return u, v, int(k)
            except ValueError:
                return u, v, k
    return parts[0] if parts else None, parts[1] if len(parts) > 1 else None, 0


def _edge_data(grafo, u, v, key):
    if not grafo.is_multigraph():
        # en un DiGraph la clave no aplica: se ignora
        return grafo.get_edge_data(u, v)
    if key is not None:
        return grafo.get_edge_data(u, v, key)
    all_data = grafo.get_edge_data(u, v)
    if isinstance(all_data, dict) and all_data:
        if all(isinstance(k, int) for k in all_data):
            return next(iter(all_data.values()))
        return all_data
    return None
