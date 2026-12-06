"""Simulación de evacuación por pasos de 1 minuto.

Los grupos se mueven como un flujo continuo por la ruta asignada: cada tramo
despacha por minuto solo lo que admite su capacidad y el resto hace cola.
La amenaza entra como cierres de tramos con su hora; los grupos que llegan a
un tramo cerrado toman la ruta abierta más cercana.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import networkx as nx

DEFAULT_PARAMS = {
    'hora_alerta': '18:37',
    'pct_sale_antes': 0.2,
    'pct_no_sale': 0.05,
    'pct_obedece': 0.7,
    # 'weibull': tiempo_salida = (t5, t95), minutos en que salió el 5 % y el 95 %
    # 'uniforme': tiempo_salida = (mínimo, máximo)
    'distribucion_salida': 'weibull',
    'tiempo_salida': (15, 50),
    'cohortes_salida': 10,
    'proporcion_auto_pie': 0.3,
    'pct_presentes': 1.0,
    'control_mediana_max': 75,
    'margen_distancia': 100,
    'umbral_margen': 10,
    'duracion': 180,
    'paso': 1,
}

# Capacidad estándar por tramo (personas/min) según tipo de vía y modo
CAPACIDAD_AUTO = {
    'motorway': 300, 'trunk': 250, 'primary': 200, 'secondary': 150,
    'tertiary': 120, 'unclassified': 100, 'residential': 80,
    'living_street': 60, 'service': 40, 'track': 50,
    'motorway_link': 200, 'trunk_link': 180, 'primary_link': 150,
    'secondary_link': 120, 'tertiary_link': 100,
}
CAPACIDAD_PIE = {
    'footway': 60, 'path': 50, 'steps': 30, 'pedestrian': 120,
    'living_street': 80, 'residential': 80, 'unclassified': 80,
    'service': 60, 'track': 60,
}
VELOCIDAD_AUTO = {
    'motorway': 80, 'trunk': 70, 'primary': 60, 'secondary': 50,
    'tertiary': 40, 'unclassified': 35, 'residential': 25,
    'living_street': 15, 'service': 15, 'track': 20,
    'motorway_link': 70, 'trunk_link': 60, 'primary_link': 50,
    'secondary_link': 40, 'tertiary_link': 35,
}
VELOCIDAD_PIE = {
    'footway': 4.5, 'path': 4.5, 'steps': 3.0, 'pedestrian': 4.5,
    'living_street': 4.5, 'residential': 4.5, 'unclassified': 4.5,
    'service': 4.0, 'track': 4.0,
}


def weibull_desde_percentiles(t5, t95):
    """k y λ de F(t) = 1 − exp(−(t/λ)^k) tales que F(t5) = 0,05 y F(t95) = 0,95."""
    if not 0 < t5 < t95:
        raise ValueError(f'se necesita 0 < t5 < t95 (t5={t5}, t95={t95})')
    k = math.log(math.log(0.05) / math.log(0.95)) / math.log(t95 / t5)
    lam = t5 / (-math.log(0.95)) ** (1.0 / k)
    return k, lam


def weibull_inversa(u, k, lam):
    """Minuto t en que F(t) = u."""
    return lam * (-math.log(1.0 - u)) ** (1.0 / k)


def control_salida(parametros=None):
    """Control del punto 5: la mitad de quienes salen con la alerta debe haber
    salido antes de 75 min (dato de Elejalde et al.). No bloquea la corrida.

    Devuelve {'mediana_min', 'limite_min', 'cumple'}.
    """
    p = {**DEFAULT_PARAMS, **(parametros or {})}
    a, b = _rango_salida(p['tiempo_salida'])
    if p.get('distribucion_salida', 'weibull') == 'weibull':
        k, lam = weibull_desde_percentiles(a, b)
        mediana = weibull_inversa(0.5, k, lam)
    else:
        mediana = (a + b) / 2.0
    limite = float(p.get('control_mediana_max', 75))
    return {'mediana_min': mediana, 'limite_min': limite, 'cumple': mediana < limite}


def _rango_salida(dist):
    if isinstance(dist, dict):
        return float(dist.get('t5', dist.get('min', 15))), float(dist.get('t95', dist.get('max', 50)))
    return float(dist[0]), float(dist[1])


def _tiempos_salida(rng, p):
    """Minutos de salida (desde la alerta) de cada cohorte del grupo «sale con la
    alerta». Muestreo estratificado: una muestra por franja de igual probabilidad,
    así la curva queda representada con pocas cohortes y la semilla fija la repite."""
    a, b = _rango_salida(p['tiempo_salida'])
    n = max(1, int(p.get('cohortes_salida', 10)))
    us = [(i + rng.random()) / n for i in range(n)]
    if p.get('distribucion_salida', 'weibull') == 'weibull':
        k, lam = weibull_desde_percentiles(a, b)
        return [weibull_inversa(u, k, lam) for u in us]
    return [a + u * (b - a) for u in us]


@dataclass
class Grupo:
    sector: str
    modo: str
    tamano: float
    tiempo_salida: float
    obedece_ruta: bool
    ruta_id: str = ''
    people_in_edge: dict = field(default_factory=dict)
    segments: list = field(default_factory=list)
    at_destino: float = 0.0
    at_risk: float = 0.0
    departed: bool = False
    fin_t: Optional[float] = None


def _normalizar_modo(modo):
    m = str(modo or '').lower()
    if m in ('autos', 'auto', 'car', 'car_vehicle'):
        return 'auto'
    if m in ('a_pie', 'pie', 'walk', 'pedestrian'):
        return 'pie'
    return m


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


def _edge_data(grafo, edge_id):
    u, v, key = _parse_edge_id(edge_id)
    if u is None or v is None:
        return None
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


def _highway_of(grafo, edge_id):
    data = _edge_data(grafo, edge_id)
    if data is None:
        return 'residential', 1, 0.0
    hw = data.get('highway', 'residential')
    if isinstance(hw, list):
        hw = hw[0]
    lanes = data.get('lanes', 1)
    try:
        lanes = int(lanes)
    except (TypeError, ValueError):
        lanes = 1
    length = data.get('length', 0.0)
    try:
        length = float(length)
    except (TypeError, ValueError):
        length = 0.0
    return hw or 'residential', lanes, length


def _tiempo_libre_ruta(ruta):
    if 'tiempo_libre' in ruta:
        return float(ruta['tiempo_libre'])
    if 'tiempo_libre_s' in ruta:
        return float(ruta['tiempo_libre_s']) / 60.0
    return float('inf')


def _tramos_de(grafo, ruta):
    tramos = []
    for t in ruta.get('tramos', []):
        if isinstance(t, str):
            tramos.append(t)
            continue
        if isinstance(t, dict):
            desde = t.get('desde')
            hasta = t.get('hasta')
            if desde is None or hasta is None:
                continue
            data = grafo.get_edge_data(desde, hasta)
            if data is None:
                continue
            if not grafo.is_multigraph():
                key = t.get('key', data.get('key', 0))
                tramos.append(f'{desde}-{hasta}-{key}')
                continue
            if isinstance(data, dict) and data and all(isinstance(k, int) for k in data):
                best = min(data.items(), key=lambda kv: kv[1].get('time', float('inf')))
                tramos.append(f'{desde}-{hasta}-{best[0]}')
            else:
                tramos.append(f'{desde}-{hasta}-0')
    return tramos


def _iso_to_minutes(iso_str, hora_alerta):
    """Convierte una marca temporal ISO a minutos desde la alerta."""
    iso_str = iso_str.replace('Z', '+00:00')
    dt = datetime.fromisoformat(iso_str)
    if isinstance(hora_alerta, str):
        if len(hora_alerta) == 5 and ':' in hora_alerta:
            # HH:MM — asumimos la misma fecha que el cierre
            hh, mm = hora_alerta.split(':')
            alert = dt.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
        else:
            alert = datetime.fromisoformat(hora_alerta.replace('Z', '+00:00'))
    elif isinstance(hora_alerta, datetime):
        alert = hora_alerta
    else:
        alert = None
    if alert is None:
        return None
    if dt.tzinfo and alert.tzinfo is None:
        alert = alert.replace(tzinfo=dt.tzinfo)
    if alert.tzinfo is None and dt.tzinfo is not None:
        dt = dt.replace(tzinfo=None)
    return (dt - alert).total_seconds() / 60.0


class Simulador:
    def __init__(self, grafo, catalogo, cierres, parametros):
        # grafo puede ser un único grafo o un dict {modo: grafo}
        if isinstance(grafo, dict):
            self.grafos = grafo
            self.grafo = grafo.get('auto') or grafo.get('autos') or next(iter(grafo.values()))
        else:
            self.grafos = {'auto': grafo, 'pie': grafo}
            self.grafo = grafo
        self.catalogo = catalogo or {}
        self.parametros = {**DEFAULT_PARAMS, **(parametros or {})}
        self.cierres = self._parse_cierres(cierres or [])

    def _grafo_para(self, modo):
        modo = _normalizar_modo(modo)
        return self.grafos.get(modo) or self.grafo

    def _parse_cierres(self, cierres):
        hora_alerta = self.parametros.get('hora_alerta')
        parsed = []
        for c in cierres:
            if isinstance(c, dict):
                edge = c.get('edge')
                closes_at = c.get('closes_at')
            else:
                continue
            if edge is None or closes_at is None:
                continue
            if isinstance(closes_at, (int, float)):
                minutes = float(closes_at)
            elif isinstance(closes_at, str):
                minutes = _iso_to_minutes(closes_at, hora_alerta)
                if minutes is None:
                    continue
            else:
                continue
            parsed.append((edge, minutes))
        return parsed

    # ---- rutas ----
    def _rutas_para(self, sector, modo, obedece=None):
        modo = _normalizar_modo(modo)
        rutas = [r for r in self.catalogo.get('rutas', [])
                 if r.get('sector') == sector and _normalizar_modo(r.get('modo')) == modo]
        return rutas

    def _ruta_asignada(self, sector, modo, obedece):
        rutas = self._rutas_para(sector, modo)
        if not rutas:
            return None
        if obedece:
            # La ruta asignada por el sistema es la primera del catálogo
            return rutas[0]
        # Sin obedecer: la ruta más rápida
        return min(rutas, key=lambda r: _tiempo_libre_ruta(r))

    def _ruta_abierta_mas_cercana(self, sector, modo, cerrados):
        rutas = self._rutas_para(sector, modo)
        abiertas = []
        for r in rutas:
            tramos = _tramos_de(self._grafo_para(r.get('modo', 'auto')), r)
            if not any(e in cerrados for e in tramos):
                abiertas.append(r)
        if not abiertas:
            return None
        return min(abiertas, key=lambda r: _tiempo_libre_ruta(r))

    # ---- tramos ----
    def _capacidad(self, edge_id, modo):
        modo = _normalizar_modo(modo)
        grafo = self._grafo_para(modo)
        data = _edge_data(grafo, edge_id)
        # el gemelo guarda 'capacity' en pistas (2-3); el simulador necesita personas/min
        if isinstance(data, dict) and 'capacity' in data:
            try:
                cap = float(data['capacity'])
                if cap >= 10:  # ya es personas/min
                    return cap
                # es pistas — convertir con la tabla de capacidad
                hw, lanes, _ = _highway_of(grafo, edge_id)
                base = (CAPACIDAD_AUTO if modo == 'auto' else CAPACIDAD_PIE).get(hw, 80)
                return base * max(1, int(cap)) if modo == 'auto' else base
            except (TypeError, ValueError):
                pass
        if isinstance(data, dict) and 'capacidad' in data:
            try:
                return float(data['capacidad'])
            except (TypeError, ValueError):
                pass
        hw, lanes, _ = _highway_of(grafo, edge_id)
        base = (CAPACIDAD_AUTO if modo == 'auto' else CAPACIDAD_PIE).get(hw, 80)
        return base * max(1, lanes) if modo == 'auto' else base

    def _tiempo_tramo(self, edge_id, modo):
        modo = _normalizar_modo(modo)
        grafo = self._grafo_para(modo)
        data = _edge_data(grafo, edge_id)
        if isinstance(data, dict) and 'time' in data:
            try:
                return max(0.1, float(data['time']) / 60.0)
            except (TypeError, ValueError):
                pass
        hw, lanes, length = _highway_of(grafo, edge_id)
        speed = (VELOCIDAD_AUTO if modo == 'auto' else VELOCIDAD_PIE).get(hw, 30)
        if speed <= 0:
            return 1.0
        # minutos: metros / (km/h / 3.6) / 60
        return max(0.1, length / (speed * 1000.0 / 3600.0) / 60.0)

    # ---- inicialización ----
    def _inicializar_grupos(self, rng):
        p = self.parametros
        pct_obedece = p['pct_obedece']
        pct_antes = p['pct_sale_antes']
        pct_no_sale = p['pct_no_sale']
        auto_frac = p['proporcion_auto_pie']
        if isinstance(auto_frac, dict):
            auto_frac = auto_frac.get('auto', 0.3)
        pct_presentes = float(p.get('pct_presentes', 1.0))

        grupos = []
        sectores = self.catalogo.get('sectores', {})
        for sector_id, sector in sectores.items():
            poblacion = sector.get('poblacion', 0) if isinstance(sector, dict) else 0
            poblacion *= pct_presentes
            if poblacion <= 0:
                continue
            for modo, frac in (('auto', auto_frac), ('pie', 1.0 - auto_frac)):
                if frac <= 0:
                    continue
                pop_modo = poblacion * frac
                if pop_modo <= 0:
                    continue
                for obedece, frac_obedece in ((True, pct_obedece), (False, 1.0 - pct_obedece)):
                    pop_grupo = pop_modo * frac_obedece
                    if pop_grupo <= 0:
                        continue
                    ruta = self._ruta_asignada(sector_id, modo, obedece)
                    ruta_id = ruta.get('id', '') if ruta else ''
                    # sale antes de la alerta
                    pre = pop_grupo * pct_antes
                    if pre > 0:
                        tiempo_salida = -rng.uniform(5, 30)
                        g = Grupo(sector_id, modo, pre, tiempo_salida, obedece, ruta_id)
                        self._colocar_pre_alerta(g, rng)
                        grupos.append(g)
                    # sale con la alerta: cohortes según la curva de salida
                    post = pop_grupo * (1.0 - pct_antes - pct_no_sale)
                    if post > 0:
                        tiempos = _tiempos_salida(rng, p)
                        for tiempo_salida in tiempos:
                            g = Grupo(sector_id, modo, post / len(tiempos), tiempo_salida,
                                      obedece, ruta_id)
                            grupos.append(g)
                    # no sale
                    no_sale = pop_grupo * pct_no_sale
                    if no_sale > 0:
                        g = Grupo(sector_id, modo, no_sale, float('inf'), obedece, ruta_id)
                        grupos.append(g)
        return grupos

    def _ruta_de(self, ruta_id):
        for r in self.catalogo.get('rutas', []):
            if r.get('id') == ruta_id:
                return r
        return None

    def _colocar_pre_alerta(self, g, rng):
        """Coloca al grupo pre-alerta en el tramo donde estaría al llegar la alerta."""
        ruta = self._ruta_de(g.ruta_id)
        if ruta is None:
            return
        elapsed = -g.tiempo_salida
        cum = 0.0
        tramos = _tramos_de(self._grafo_para(ruta.get('modo', 'auto')), ruta)
        for edge in tramos:
            t_edge = self._tiempo_tramo(edge, g.modo)
            if cum + t_edge >= elapsed:
                g.people_in_edge = {edge: g.tamano}
                g.segments = [{'tramos': list(tramos), 'route_id': ruta.get('id', '')}]
                g.departed = True
                return
            cum += t_edge
        # Ya llegó al destino
        g.at_destino = g.tamano
        g.departed = True
        g.people_in_edge = {}
        g.segments = []

    # ---- movimiento ----
    def _mover_grupo(self, g, cerrados, t, dt):
        if not g.departed:
            ruta = self._ruta_de(g.ruta_id)
            if ruta is None:
                return
            tramos = _tramos_de(self._grafo_para(ruta.get('modo', 'auto')), ruta)
            if t >= g.tiempo_salida:
                if tramos:
                    g.people_in_edge = {tramos[0]: g.tamano}
                    g.segments = [{'tramos': list(tramos), 'route_id': ruta.get('id', '')}]
                    g.departed = True
                else:
                    return
            else:
                return

        # Personas en tramos cerrados quedan en riesgo
        for edge in list(g.people_in_edge):
            if edge in cerrados:
                g.at_risk += g.people_in_edge[edge]
                g.people_in_edge[edge] = 0.0

        # Recalcular: gente aguas arriba del primer tramo cerrado toma otra ruta
        nuevos_segmentos = []
        for seg in g.segments:
            tramos = seg['tramos']
            closed_indices = [i for i, e in enumerate(tramos) if e in cerrados]
            if not closed_indices:
                nuevos_segmentos.append(seg)
                continue
            first_closed = min(closed_indices)
            upstream = 0.0
            for i in range(first_closed):
                upstream += g.people_in_edge.get(tramos[i], 0.0)
            for i in range(first_closed):
                g.people_in_edge[tramos[i]] = 0.0
            if upstream > 0:
                nueva = self._ruta_abierta_mas_cercana(g.sector, g.modo, cerrados)
                if nueva is None:
                    g.at_risk += upstream
                else:
                    tramos_new = _tramos_de(self._grafo_para(nueva.get('modo', 'auto')), nueva)
                    first_new = tramos_new[0] if tramos_new else None
                    if first_new is not None:
                        g.people_in_edge[first_new] = g.people_in_edge.get(first_new, 0.0) + upstream
                        nuevos_segmentos.append({'tramos': list(tramos_new), 'route_id': nueva.get('id', '')})
            # gente aguas abajo del tramo cerrado sigue por su ruta
            down_has_people = any(g.people_in_edge.get(tramos[i], 0.0) > 0 for i in range(first_closed + 1, len(tramos)))
            if down_has_people:
                nuevos_segmentos.append(seg)
        g.segments = nuevos_segmentos

        # Despacho por tramo
        for seg in g.segments:
            tramos = seg['tramos']
            if not tramos:
                continue
            released = {}
            for edge in tramos:
                people = g.people_in_edge.get(edge, 0.0)
                if people <= 0:
                    released[edge] = 0.0
                    continue
                cap = self._capacidad(edge, g.modo)
                release = min(cap * dt, people)
                g.people_in_edge[edge] = people - release
                released[edge] = release
            for i in range(len(tramos) - 1):
                g.people_in_edge[tramos[i + 1]] = g.people_in_edge.get(tramos[i + 1], 0.0) + released[tramos[i]]
            g.at_destino += released[tramos[-1]]

        # Marca fin cuando el grupo ya no tiene gente en el grafo
        if g.at_destino + g.at_risk >= g.tamano - 1e-6 and g.fin_t is None:
            g.fin_t = t

    def simular(self, semilla=None):
        p = self.parametros
        rng = random.Random(semilla if semilla is not None else p.get('semilla'))
        duracion = p['duracion']
        paso = p['paso']
        grupos = self._inicializar_grupos(rng)
        colas_max = {}
        colas_fin = {}
        t = 0.0
        while t < duracion:
            cerrados = {edge for edge, closes_at in self.cierres if closes_at <= t}
            for g in grupos:
                self._mover_grupo(g, cerrados, t, paso)
                for edge, people in g.people_in_edge.items():
                    if people > 0:
                        colas_max[edge] = max(colas_max.get(edge, 0.0), people)
            t += paso

        # Marca fin para grupos que ya terminaron
        for g in grupos:
            if g.fin_t is None and g.at_destino + g.at_risk >= g.tamano - 1e-6 and g.departed:
                g.fin_t = duracion

        # Resultados
        en_riesgo = {}
        evacuados = {}
        pendientes = {}
        no_salieron = {}
        fin_ts = []
        for g in grupos:
            en_riesgo[g.sector] = en_riesgo.get(g.sector, 0.0) + g.at_risk
            evacuados[g.sector] = evacuados.get(g.sector, 0.0) + g.at_destino
            pend = sum(g.people_in_edge.values())
            if not g.departed and g.tiempo_salida == float('inf'):
                no_salieron[g.sector] = no_salieron.get(g.sector, 0.0) + g.tamano
            elif not g.departed:
                # gente que no salió todavía al final de la simulación
                pend += g.tamano
            pendientes[g.sector] = pendientes.get(g.sector, 0.0) + pend
            if g.fin_t is not None:
                fin_ts.append(g.fin_t)

        for g in grupos:
            for edge, people in g.people_in_edge.items():
                if people > 0:
                    colas_fin[edge] = colas_fin.get(edge, 0.0) + people

        tiempo_evacuacion = max(fin_ts) if fin_ts else float(duracion)

        return {
            'personas_en_riesgo_por_sector': en_riesgo,
            'personas_evacuadas_por_sector': evacuados,
            'personas_pendientes_por_sector': pendientes,
            'personas_no_salieron_por_sector': no_salieron,
            'tiempo_evacuacion': tiempo_evacuacion,
            'colas_por_tramo': colas_max,
            'colas_finales_por_tramo': colas_fin,
            'control_salida': control_salida(p),
            'grupos': [
                {
                    'sector': g.sector, 'modo': g.modo, 'tamano': g.tamano,
                    'tiempo_salida': g.tiempo_salida, 'obedece_ruta': g.obedece_ruta,
                    'ruta_id': g.ruta_id, 'at_destino': g.at_destino,
                    'at_risk': g.at_risk, 'fin_t': g.fin_t,
                }
                for g in grupos
            ],
        }


def simular(grafo, catalogo, cierres, parametros, semilla=None):
    sim = Simulador(grafo, catalogo, cierres, parametros)
    return sim.simular(semilla)
