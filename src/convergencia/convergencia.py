"""Convergencia de rutas: margen, reparto y plan del cerro.

Módulo puro: solo math e itertools, y par de src.simulacion.tramos.
"""
import math
from itertools import combinations, product

from src.simulacion.tramos import par

INF = float('inf')

_PAR_CACHE = {}


def _par(edge_id):
    p = _PAR_CACHE.get(edge_id)
    if p is None:
        p = par(edge_id)
        _PAR_CACHE[edge_id] = p
    return p


def margen_ruta(ruta, ctx, fraccion=1.0) -> float:
    """Margen de una ruta con una fracción de la demanda (ecuación M1)."""
    k = (ruta['sector'], ruta['modo'])
    C = ruta['capacidad']
    tramos_ids = ruta['tramos_ids']
    if not tramos_ids:
        return INF
    Q = max((ctx['ocupacion'].get((e, ruta['modo']), 0) for e in tramos_ids), default=0)
    if C <= 0:
        espera = INF
    else:
        espera = (fraccion * ctx['demanda'].get(k, 0) + Q) / C
    margenes = []
    tiempos = ruta['tiempos']
    paso_base = ctx['t_salida_ultimo'].get(k, 0) + espera
    acumulado = 0.0
    for i, e in enumerate(tramos_ids):
        paso_i = paso_base + acumulado
        cierre = ctx['cierre_min'].get(_par(e))
        if cierre is None:
            margenes.append(INF)
        else:
            margenes.append(cierre - paso_i)
        if i < len(tiempos):
            acumulado += tiempos[i]
    if espera == INF and any(m != INF for m in margenes):
        return -INF
    return min(margenes)


def reparto(rutas) -> dict:
    """Fracción de cada ruta proporcional a su capacidad (ecuación M3)."""
    if not rutas:
        return {}
    total = sum(r['capacidad'] for r in rutas)
    if total <= 0:
        n = len(rutas)
        return {r['id']: 1.0 / n for r in rutas}
    return {r['id']: r['capacidad'] / total for r in rutas}


def margen_conjunto(rutas, ctx) -> float:
    """Mínimo de márgenes del conjunto con el reparto de capacidad."""
    if not rutas:
        return INF
    fr = reparto(rutas)
    return min(margen_ruta(r, ctx, fr[r['id']]) for r in rutas)


def tiempo_conjunto(rutas, ctx) -> float:
    """Tiempo estimado de evacuación del conjunto (M3b)."""
    if not rutas:
        return INF
    if any(r['capacidad'] <= 0 for r in rutas):
        return INF
    fr = reparto(rutas)
    total = 0.0
    for r in rutas:
        k = (r['sector'], r['modo'])
        Q = max((ctx['ocupacion'].get((e, r['modo']), 0) for e in r['tramos_ids']), default=0)
        espera = (fr[r['id']] * ctx['demanda'].get(k, 0) + Q) / r['capacidad']
        total = max(total, sum(r['tiempos']) + espera)
    return total


def _floor_margen(m):
    if m == INF:
        return INF
    if m == -INF:
        return -INF
    return math.floor(m)


def plan_del_cerro(candidatas, ctx, umbral, rutas_plan=3, previo=None, histeresis=True) -> dict:
    """Plan del cerro: descarte, conjuntos factibles y plan por modo."""
    cache_margen = {}  # (id, fracción) -> margen

    def _margen_con_cache(r, fraccion):
        key = (r['id'], fraccion)
        m = cache_margen.get(key)
        if m is None:
            m = margen_ruta(r, ctx, fraccion)
            cache_margen[key] = m
        return m

    # Precálculo: pares de nodos por ruta (sin sentido), una vez
    pares_ruta = {}
    for clave, rutas in candidatas.items():
        for r in rutas:
            pares_ruta[r['id']] = frozenset(_par(e) for e in r['tramos_ids'])

    # Margen con fracción 0.0, una sola vez por ruta
    m0 = {}
    for clave, rutas in candidatas.items():
        for r in rutas:
            m0[r['id']] = _margen_con_cache(r, 0.0)

    # Descarte (paso 2): sale la ruta con margen(0) < umbral
    descartadas = []
    sobrevivientes = {}
    for clave, rutas in candidatas.items():
        sup = []
        for r in rutas:
            if m0[r['id']] < umbral:
                descartadas.append(r['id'])
            else:
                sup.append(r)
        sobrevivientes[clave] = sup

    # Top rutas_plan sobrevivientes de mayor margen(0); empate: orden del catálogo
    top = {}
    for clave, sup in sobrevivientes.items():
        orden = {r['id']: i for i, r in enumerate(sup)}
        sup_ordenado = sorted(sup, key=lambda r: (-m0[r['id']], orden[r['id']]))
        top[clave] = sup_ordenado[:rutas_plan]

    # Conjuntos factibles por clave (paso 3 y 4)
    def _opcion(combo, m, tc):
        pares = frozenset(p for r in combo for p in pares_ruta[r['id']])
        return (combo, m, tc, pares)

    opciones = {}
    for clave, rutas_top in top.items():
        previo_ids = previo.get(clave) if previo else None
        if histeresis and previo_ids:
            previo_set = set(previo_ids)
            rutas_previo = [r for r in candidatas[clave] if r['id'] in previo_set]
            ids_sobrevivientes = {r['id'] for r in sobrevivientes[clave]}
            if (len(rutas_previo) == len(previo_set)
                    and all(r['id'] in ids_sobrevivientes for r in rutas_previo)):
                fr = reparto(rutas_previo)
                margenes_previo = {}
                for r in rutas_previo:
                    margenes_previo[r['id']] = _margen_con_cache(r, fr[r['id']])
                m = min(margenes_previo.values())
                if m >= umbral:
                    opciones[clave] = [_opcion(rutas_previo, m, tiempo_conjunto(rutas_previo, ctx))]
                    continue
        factibles = []
        gen = 0
        for size in range(1, len(rutas_top) + 1):
            for combo in combinations(rutas_top, size):
                fr = reparto(combo)
                margenes_combo = {}
                for r in combo:
                    margenes_combo[r['id']] = _margen_con_cache(r, fr[r['id']])
                m = min(margenes_combo.values())
                if m >= umbral:
                    tc = tiempo_conjunto(combo, ctx)
                    factibles.append((combo, m, tc, gen))
                gen += 1
        factibles.sort(key=lambda item: (-_floor_margen(item[1]), item[2], len(item[0]), item[3]))
        opciones[clave] = [_opcion(combo, m, tc) for combo, m, tc, gen in factibles[:rutas_plan]]

    # Plan por modo (pasos 3 y 4)
    asignacion = {}
    decision_humana = [clave for clave in candidatas if not opciones[clave]]
    tramos_compartidos = 0
    modos = []
    for clave in candidatas:
        if clave[1] not in modos:
            modos.append(clave[1])
    for modo in modos:
        claves_modo = [clave for clave in candidatas if clave[1] == modo]
        claves_opciones = [clave for clave in claves_modo if opciones[clave]]
        if not claves_opciones:
            continue
        mejor = None
        mejor_key = None
        mejor_tramos = 0
        gen = 0
        for combo in product(*[opciones[clave] for clave in claves_opciones]):
            floor_m = _floor_margen(min(opcion[1] for opcion in combo))
            par_count = {}
            for opcion in combo:
                for p in opcion[3]:
                    par_count[p] = par_count.get(p, 0) + 1
            tramos_modo = 0
            for v in par_count.values():
                if v >= 2:
                    tramos_modo += 1
            tiempo_total = sum(opcion[2] for opcion in combo)
            key = (-floor_m, tramos_modo, tiempo_total, gen)
            if mejor_key is None or key < mejor_key:
                mejor_key = key
                mejor = combo
                mejor_tramos = tramos_modo
            gen += 1
        if mejor is not None:
            tramos_compartidos += mejor_tramos
            for clave, opcion in zip(claves_opciones, mejor):
                asignacion[clave] = reparto(opcion[0])

    # Sin conjunto factible: igual se recomienda la ruta de mayor margen (la menos mala),
    # porque el sector sigue marcado para decisión humana y dejarlo sin ruta es peor (M7).
    for clave in decision_humana:
        viables = [r for r in candidatas[clave] if m0[r['id']] > -INF]
        if viables:
            mejor = max(viables, key=lambda r: m0[r['id']])
            asignacion[clave] = {mejor['id']: 1.0}

    for clave in candidatas:
        if clave not in asignacion:
            asignacion[clave] = None

    margenes = {}
    for clave, rutas in candidatas.items():
        asignacion_clave = asignacion.get(clave)
        for r in rutas:
            if asignacion_clave and r['id'] in asignacion_clave:
                frac = asignacion_clave[r['id']]
                key = (r['id'], frac)
                if key in cache_margen:
                    margenes[r['id']] = cache_margen[key]
                else:
                    margenes[r['id']] = _margen_con_cache(r, frac)
            else:
                margenes[r['id']] = 0.0

    return {
        'asignacion': asignacion,
        'margenes': margenes,
        'descartadas': descartadas,
        'decision_humana': decision_humana,
        'tramos_compartidos': tramos_compartidos,
    }
