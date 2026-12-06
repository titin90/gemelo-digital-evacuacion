"""Ids de tramo y par (sin sentido) para la convergencia y el simulador."""
from functools import lru_cache


def parse_edge_id(edge_id):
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


def tramo_id(desde, hasta, key=0) -> str:
    """Id de un tramo: '{desde}-{hasta}-{key}'."""
    return f'{desde}-{hasta}-{key}'


@lru_cache(maxsize=None)
def par(edge_id) -> frozenset:
    """Par de nodos del tramo, sin sentido (ambos sentidos iguales)."""
    u, v, _ = parse_edge_id(edge_id)
    return frozenset((str(u), str(v)))
