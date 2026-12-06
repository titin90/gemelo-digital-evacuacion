"""Simulación de evacuación por pasos de 1 minuto.

Los grupos salen en paquetes por la ruta asignada: cada tramo despacha por
minuto solo lo que admite su capacidad (compartida entre todos los grupos y
sectores que lo usan) y el resto hace cola. La amenaza entra como cierres de
tramos con su hora; quien llega a un tramo cerrado reruta.
"""
from __future__ import annotations

import heapq
import math
import random
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import datetime
from itertools import count
from typing import Optional

from src.simulacion.tramos import parse_edge_id, par, tramo_id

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
    # si un cierre no trae reaches_at: el fuego alcanza el tramo N min después del cierre preventivo (100 m a ~20 m/min); a calibrar
    'minutos_alcance_tras_cierre': 5,
    'duracion': 180,
    'paso': 1,
    # metros de tramo por persona en cola; a calibrar (auto: 7,5 m por vehículo / 2,5 personas; pie: 4 personas/m² en 1 m de ancho)
    'almacenamiento_m_por_persona': {'auto': 3.0, 'pie': 0.25},
    'convergencia': {'activa': True, 'umbral_margen': 10, 'rutas_plan': 3, 'histeresis': True, 'cada_min': 1},
    # {sector: minutos desde la alerta en que el fuego queda a la distancia de salida; None = sin datos}
    'llegada_fuego_sector': None,
    # {sector_id: {pct_sale_antes, pct_no_sale, pct_obedece, tiempo_salida, proporcion_auto_pie}}: sobrescribe los globales en ese sector
    'comportamiento_por_sector': {},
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
    at_destino: float = 0.0
    at_risk: float = 0.0
    departed: bool = False
    fin_t: Optional[float] = None
    reparto: dict = field(default_factory=dict)
    sector_rutas: str = ''


@dataclass
class Paquete:
    grupo: int          # índice del grupo en la lista de grupos
    personas: float
    camino: list        # ids de tramo que faltan, el primero es el tramo actual
    listo: float        # minuto en que puede salir del tramo actual (entrada + tiempo libre)
    seq: int            # orden de creación, para desempatar


def _normalizar_modo(modo):
    m = str(modo or '').lower()
    if m in ('autos', 'auto', 'car', 'car_vehicle'):
        return 'auto'
    if m in ('a_pie', 'pie', 'walk', 'pedestrian'):
        return 'pie'
    return m


_parse_edge_id = parse_edge_id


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
        ids = [r.get('id') for r in self.catalogo.get('rutas', []) if r.get('id')]
        repetidos = sorted({i for i in ids if ids.count(i) > 1})
        if repetidos:
            raise ValueError(f'ids de ruta repetidos: {repetidos}')
        self.parametros = {**DEFAULT_PARAMS, **(parametros or {})}
        self.parametros['convergencia'] = {**DEFAULT_PARAMS['convergencia'],
                                           **(parametros or {}).get('convergencia', {})}
        self.cierres = self._parse_cierres(cierres or [])
        self.cierre_min = {}
        for edge, minutes in self.cierres:
            p = par(edge)
            if p not in self.cierre_min or minutes < self.cierre_min[p]:
                self.cierre_min[p] = minutes
        # versiones del bloqueo: cuántos pares ya están bloqueados en t
        self._horas_cierre = sorted(self.cierre_min.values())
        self._horas_alcance = sorted(self.alcance_min.values())
        self._arbol_cache = {}
        self._adj_invertida_cache = {}
        self._tramos = {}
        for ruta in self.catalogo.get('rutas', []):
            rid = ruta.get('id')
            if not rid:
                continue
            modo = _normalizar_modo(ruta.get('modo'))
            self._tramos[rid] = _tramos_de(self._grafo_para(modo), ruta)
        self._T = {}
        self._C = {}
        self._destinos = {}
        for ruta in self.catalogo.get('rutas', []):
            rid = ruta.get('id')
            sector = ruta.get('sector')
            if not rid or sector is None:
                continue
            modo = _normalizar_modo(ruta.get('modo'))
            tramos = self._tramos.get(rid, [])
            if not tramos:
                continue
            v = parse_edge_id(tramos[-1])[1]
            self._destinos.setdefault((sector, modo), set()).add(v)
        # Precálculo de la convergencia (sin modificar el catálogo)
        self.rutas_conv = {}
        for ruta in self.catalogo.get('rutas', []):
            rid = ruta.get('id')
            if not rid:
                continue
            modo = _normalizar_modo(ruta.get('modo'))
            tramos = self._tramos.get(rid, [])
            tiempos = [self._t(e, modo) for e in tramos]
            capacidad = min((self._c(e, modo) for e in tramos), default=0.0)
            self.rutas_conv[rid] = {
                'id': rid,
                'sector': ruta.get('sector'),
                'modo': modo,
                'tramos_ids': list(tramos),
                'tiempos': tiempos,
                'capacidad': capacidad,
            }
        self.candidatas = {}
        for ruta in self.catalogo.get('rutas', []):
            rid = ruta.get('id')
            if not rid:
                continue
            modo = _normalizar_modo(ruta.get('modo'))
            sector = ruta.get('sector')
            self.candidatas.setdefault((sector, modo), []).append(self.rutas_conv[rid])
        self.asignacion = {}

    def _cerrado(self, edge, t):
        """Un tramo está cerrado en t si t >= su cierre (ambos sentidos)."""
        return t >= self.cierre_min.get(par(edge), float('inf'))

    def _alcanzado(self, edge, t):
        """Un tramo está alcanzado en t si t >= su alcance (ambos sentidos)."""
        return t >= self.alcance_min.get(par(edge), float('inf'))

    def _t(self, edge, modo):
        modo = _normalizar_modo(modo)
        key = (edge, modo)
        val = self._T.get(key)
        if val is None:
            val = self._tiempo_tramo(edge, modo)
            self._T[key] = val
        return val

    def _c(self, edge, modo):
        modo = _normalizar_modo(modo)
        key = (edge, modo)
        val = self._C.get(key)
        if val is None:
            val = self._capacidad(edge, modo)
            self._C[key] = val
        return val

    def _grafo_para(self, modo):
        modo = _normalizar_modo(modo)
        return self.grafos.get(modo) or self.grafo

    def _parse_cierres(self, cierres):
        hora_alerta = self.parametros.get('hora_alerta')
        minutos_extra = float(self.parametros.get('minutos_alcance_tras_cierre', 5))
        parsed = []
        alcance = {}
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
            if 'reaches_at' in c:
                ra = c.get('reaches_at')
                if ra is None:
                    # nunca alcanza: no se agrega
                    continue
                if isinstance(ra, (int, float)):
                    alcance_min = float(ra)
                elif isinstance(ra, str):
                    alcance_min = _iso_to_minutes(ra, hora_alerta)
                    if alcance_min is None:
                        continue
                else:
                    continue
            else:
                alcance_min = minutes + minutos_extra
            p = par(edge)
            if p not in alcance or alcance_min < alcance[p]:
                alcance[p] = alcance_min
        self.alcance_min = alcance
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
        pct_presentes = float(p.get('pct_presentes', 1.0))
        llegada = p.get('llegada_fuego_sector')
        comportamiento_por_sector = p.get('comportamiento_por_sector') or {}

        grupos = []
        sectores = self.catalogo.get('sectores', {})
        for sector_id, sector in sectores.items():
            if isinstance(sector, dict):
                sector_rutas = sector.get('rutas_de') or sector_id
            else:
                sector_rutas = sector_id
            if sector_rutas not in sectores:
                raise ValueError(
                    f'sector {sector_id} usa rutas de {sector_rutas}, que no está en el catálogo')
            ps = {**p, **comportamiento_por_sector.get(sector_id, {})}
            pct_obedece = ps['pct_obedece']
            pct_antes = ps['pct_sale_antes']
            pct_no_sale = ps['pct_no_sale']
            auto_frac = ps['proporcion_auto_pie']
            if isinstance(auto_frac, dict):
                auto_frac = auto_frac.get('auto', 0.3)
            poblacion = sector.get('poblacion', 0) if isinstance(sector, dict) else 0
            poblacion *= pct_presentes
            if poblacion <= 0:
                continue
            valor = None
            if llegada is not None:
                if sector_id in llegada:
                    valor = llegada[sector_id]
                else:
                    valor = llegada.get(sector_rutas)
            for modo, frac in (('auto', auto_frac), ('pie', 1.0 - auto_frac)):
                if frac <= 0:
                    continue
                pop_modo = poblacion * frac
                if pop_modo <= 0:
                    continue
                # sale antes de la alerta: un grupo, sin ruta asignada por obedecer
                pre = pop_modo * pct_antes
                pre_tiempo = None
                if pre > 0:
                    if llegada is None:
                        pre_tiempo = -rng.uniform(5, 30)
                    elif isinstance(valor, (int, float)) and valor < 0:
                        pre_tiempo = float(valor)
                if pre_tiempo is not None:
                    ruta = self._ruta_asignada(sector_rutas, modo, False)
                    ruta_id = ruta.get('id', '') if ruta else ''
                    grupos.append(Grupo(sector_id, modo, pre, pre_tiempo, False, ruta_id,
                                        sector_rutas=sector_rutas))
                    pre_no_usado = 0.0
                else:
                    # Sin fuego a la distancia antes de la alerta: la población
                    # sale con la alerta y se reparte por obediencia (D3).
                    pre_no_usado = pre
                # sale con la alerta: cohortes según la curva de salida
                al = pop_modo * (1.0 - pct_antes - pct_no_sale) + pre_no_usado
                if al > 0:
                    # Minuto en que el fuego queda a la distancia: nadie de la parte
                    # pre espera más allá de ese minuto (None si no hay dato).
                    valor_fuego = valor if isinstance(valor, (int, float)) and valor >= 0 else None
                    pop_base = pop_modo * (1.0 - pct_antes - pct_no_sale)
                    for obedece, frac_obedece in ((True, pct_obedece), (False, 1.0 - pct_obedece)):
                        pop_al = al * frac_obedece
                        if pop_al <= 0:
                            continue
                        ruta = self._ruta_asignada(sector_rutas, modo, obedece)
                        ruta_id = ruta.get('id', '') if ruta else ''
                        tiempos = _tiempos_salida(rng, ps)
                        n = len(tiempos)
                        for tiempo_salida in tiempos:
                            if valor_fuego is None or pre_no_usado <= 0 or tiempo_salida <= valor_fuego:
                                grupos.append(Grupo(sector_id, modo, pop_al / n, tiempo_salida,
                                                    obedece, ruta_id, sector_rutas=sector_rutas))
                            else:
                                grupos.append(Grupo(sector_id, modo, pop_base * frac_obedece / n,
                                                    tiempo_salida, obedece, ruta_id,
                                                    sector_rutas=sector_rutas))
                                grupos.append(Grupo(sector_id, modo, pre_no_usado * frac_obedece / n,
                                                    valor_fuego, obedece, ruta_id,
                                                    sector_rutas=sector_rutas))
                # no sale: un grupo, sin ruta
                no_sale = pop_modo * pct_no_sale
                if no_sale > 0:
                    grupos.append(Grupo(sector_id, modo, no_sale, float('inf'), False, '',
                                        sector_rutas=sector_rutas))
        return grupos

    def _ruta_de(self, ruta_id):
        for r in self.catalogo.get('rutas', []):
            if r.get('id') == ruta_id:
                return r
        return None

    # ---- paquetes ----
    def _entrar(self, grupo, camino, a, personas, t, en_ruta=False):
        """R2 y R3: crea un paquete para 'personas' que entran a camino[0].

        Salida desde el origen (en_ruta=False): si algún tramo del camino está
        cerrado (preventivamente), reruta desde el nodo donde está evitando cerrados;
        si no hay camino sin cerrados y ningún tramo del camino original está alcanzado,
        sale por su camino original; si algún tramo está alcanzado, reruta evitando
        alcanzados; si tampoco hay, las personas quedan en riesgo. En camino
        (en_ruta=True): solo reruta si algún tramo del camino que falta está alcanzado
        por el fuego; los tramos cerrados preventivamente se pueden usar.
        Devuelve el paquete (o None si quedaron en riesgo).
        """
        g = self._grupos[grupo]
        modo = g.modo
        if en_ruta:
            if any(self._alcanzado(e, t) for e in camino):
                u = parse_edge_id(camino[0])[0]
                nuevo = self._reruta(grupo, u, t, regla='alcanzado')
                if nuevo is None:
                    g.at_risk += personas
                    return None
                camino = nuevo
        else:
            if any(self._cerrado(e, t) for e in camino):
                u = parse_edge_id(camino[0])[0]
                nuevo = self._reruta(grupo, u, t)
                if nuevo is not None:
                    camino = nuevo
                elif not any(self._alcanzado(e, t) for e in camino):
                    # sin alternativa sin cerrados y ningún tramo alcanzado: se sigue el camino original
                    pass
                else:
                    nuevo = self._reruta(grupo, u, t, regla='alcanzado')
                    if nuevo is not None:
                        camino = nuevo
                    else:
                        g.at_risk += personas
                        return None
        if not camino:
            g.at_risk += personas
            return None
        pkg = Paquete(grupo, personas, camino, listo=a + self._t(camino[0], modo), seq=self._seq)
        self._seq += 1
        return pkg

    # ---- árbol inverso de caminos más cortos hacia los destinos ----
    def _adj_invertida(self, modo):
        """Predecesores con el mínimo de time por par (u, v), cacheado por modo.

        Devuelve {v: [(u, w, par), ...]} donde par = frozenset((str(u), str(v))).
        """
        adj = self._adj_invertida_cache.get(modo)
        if adj is not None:
            return adj
        grafo = self._grafo_para(modo)
        multi = grafo.is_multigraph()
        adj = {}
        for v in grafo.nodes:
            preds = grafo.pred.get(v)
            if not preds:
                continue
            lst = []
            for u, data in preds.items():
                if multi:
                    times = [d.get('time', float('inf')) for d in data.values()]
                    if not times:
                        continue
                    w = min(times)
                else:
                    w = data.get('time')
                if w is None:
                    continue
                lst.append((u, w, frozenset((str(u), str(v)))))
            if lst:
                adj[v] = lst
        self._adj_invertida_cache[modo] = adj
        return adj

    def _calcular_arbol(self, modo, destinos, regla, t):
        """Dijkstra multi-origen inverso desde los destinos.

        Devuelve {'dist': {x: tiempo al destino más cercano}, 'nxt': {x: siguiente nodo}}.
        """
        grafo = self._grafo_para(modo)
        cierre = self.cierre_min if regla == 'cerrado' else self.alcance_min
        blocked = frozenset(p for p, m in cierre.items() if m <= t)
        adj = self._adj_invertida(modo)
        dist = {}
        nxt = {}
        heap = []
        c = count()
        for d in destinos:
            if d in grafo:
                dist[d] = 0.0
                heapq.heappush(heap, (0.0, next(c), d))
        while heap:
            d_val, _, v = heapq.heappop(heap)
            if d_val > dist.get(v, float('inf')):
                continue
            for u, w, pair in adj.get(v, ()):
                if pair in blocked:
                    continue
                nuevo = d_val + w
                if u not in dist or nuevo < dist[u]:
                    dist[u] = nuevo
                    nxt[u] = v
                    heapq.heappush(heap, (nuevo, next(c), u))
        return {'dist': dist, 'nxt': nxt}

    def _arbol_destinos(self, modo, destinos, regla, t):
        """Árbol inverso cacheado por (modo, destinos, regla, versión del bloqueo)."""
        horas = self._horas_cierre if regla == 'cerrado' else self._horas_alcance
        version = bisect_right(horas, t)
        key = (modo, frozenset(destinos), regla, version)
        arbol = self._arbol_cache.get(key)
        if arbol is None:
            arbol = self._calcular_arbol(modo, destinos, regla, t)
            self._arbol_cache[key] = arbol
        return arbol

    def _reruta(self, grupo, u, t, regla='cerrado'):
        """Resto de ruta del catálogo desde u, o el camino más rápido en el grafo.

        'regla' decide si un tramo no se puede usar: 'cerrado' (preventivo, por defecto)
        o 'alcanzado' (por el fuego).
        """
        g = self._grupos[grupo]
        modo = g.modo
        sector = g.sector_rutas
        bloqueado = self._cerrado if regla == 'cerrado' else self._alcanzado
        mejor_total = None
        mejor_resto = None
        for ruta in self.catalogo.get('rutas', []):
            if ruta.get('sector') != sector:
                continue
            if _normalizar_modo(ruta.get('modo')) != modo:
                continue
            tramos = self._tramos.get(ruta.get('id'), [])
            for i, e in enumerate(tramos):
                eu, _, _ = parse_edge_id(e)
                if eu == u:
                    resto = tramos[i:]
                    if not any(bloqueado(e2, t) for e2 in resto):
                        total = sum(self._t(e2, modo) for e2 in resto)
                        if mejor_total is None or total < mejor_total:
                            mejor_total = total
                            mejor_resto = list(resto)
                    break
        if mejor_resto is not None:
            return mejor_resto
        # camino más rápido en el grafo del modo, sin tramos bloqueados
        grafo = self._grafo_para(modo)
        destinos = self._destinos.get((sector, modo), set())
        if not destinos:
            return None
        if u not in grafo:
            return None
        arbol = self._arbol_destinos(modo, destinos, regla, t)
        if u not in arbol['dist']:
            return None
        path = [u]
        visto = {u}
        cur = u
        while True:
            nxt = arbol['nxt'].get(cur)
            if nxt is None:
                break
            if nxt in visto:
                return None
            path.append(nxt)
            visto.add(nxt)
            cur = nxt
        tramos = []
        multi = grafo.is_multigraph()
        for i in range(len(path) - 1):
            uu, vv = path[i], path[i + 1]
            if multi:
                data = grafo.get_edge_data(uu, vv)
                if isinstance(data, dict) and data:
                    best = min(data.items(), key=lambda kv: kv[1].get('time', float('inf')))
                    k = best[0]
                else:
                    k = 0
            else:
                k = 0
            tramos.append(tramo_id(uu, vv, k))
        return tramos

    def simular(self, semilla=None):
        p = self.parametros
        rng = random.Random(semilla if semilla is not None else p.get('semilla'))
        duracion = p['duracion']
        paso = p['paso']
        grupos = self._inicializar_grupos(rng)
        fin_tiempos = [g.tiempo_salida for g in grupos if math.isfinite(g.tiempo_salida)]
        t0 = min(0.0, math.floor(min(fin_tiempos))) if fin_tiempos else 0.0
        self._grupos = grupos
        self._paquetes = []
        self._seq = 0
        colas_max = {}
        colas_fin = {}
        max_occ = {}
        n_fin = {}
        historial = []
        ocupacion_anterior = {}
        self._proxima = 0.0
        t = t0
        while t < duracion:
            # 1. cierres: quien está en un tramo alcanzado queda en riesgo
            paquetes = []
            for pkg in self._paquetes:
                if self._alcanzado(pkg.camino[0], t):
                    grupos[pkg.grupo].at_risk += pkg.personas
                else:
                    paquetes.append(pkg)
            self._paquetes = paquetes
            # 1b. convergencia: recalcular el plan antes de las salidas
            conv = self.parametros.get('convergencia', {})
            conv_activa = conv.get('activa', True)
            if conv_activa and t >= 0 and t >= self._proxima:
                demanda = {}
                ultimo = {}
                for g in grupos:
                    if g.departed or not math.isfinite(g.tiempo_salida):
                        continue
                    k = (g.sector_rutas, g.modo)
                    demanda[k] = demanda.get(k, 0.0) + g.tamano
                    ultimo[k] = max(ultimo.get(k, float('-inf')), g.tiempo_salida)
                ctx_demanda = {}
                ctx_ultimo = {}
                for k in self.candidatas:
                    ctx_demanda[k] = demanda.get(k, 0.0)
                    ctx_ultimo[k] = ultimo.get(k, t)
                ctx = {'cierre_min': self.cierre_min, 'demanda': ctx_demanda,
                       't_salida_ultimo': ctx_ultimo, 'ocupacion': ocupacion_anterior}
                previo = {k: list(v) for k, v in self.asignacion.items() if v}
                # import diferido: convergencia importa src.simulacion.tramos (ciclo)
                from src.convergencia.convergencia import plan_del_cerro
                plan = plan_del_cerro(self.candidatas, ctx,
                                      conv.get('umbral_margen', 10),
                                      conv.get('rutas_plan', 3),
                                      previo, conv.get('histeresis', True))
                self.asignacion = plan['asignacion']
                margenes = {}
                for rid, m in plan['margenes'].items():
                    if m == float('inf'):
                        margenes[rid] = None
                    elif m == float('-inf'):
                        margenes[rid] = -9999.0
                    else:
                        margenes[rid] = round(m, 1)
                historial.append({
                    't': t,
                    'asignacion': {f'{s}|{m}': ({rid: round(f, 3) for rid, f in v.items()} if v else None)
                                   for (s, m), v in plan['asignacion'].items()},
                    'descartadas': list(plan['descartadas']),
                    'decision_humana': [f'{s}|{m}' for s, m in plan['decision_humana']],
                    'margenes': margenes,
                })
                self._proxima = t + conv.get('cada_min', 1)
            # 2. salidas
            for i, g in enumerate(grupos):
                if not g.departed and math.isfinite(g.tiempo_salida) and g.tiempo_salida < t + paso:
                    g.departed = True
                    asignacion = None
                    if g.obedece_ruta and conv_activa and g.tiempo_salida >= 0:
                        asignacion = self.asignacion.get((g.sector_rutas, g.modo))
                    if asignacion:
                        mejor_rid = None
                        mejor_f = -1.0
                        for rid, f in asignacion.items():
                            if f > mejor_f:
                                mejor_f = f
                                mejor_rid = rid
                        g.ruta_id = mejor_rid
                        g.reparto = dict(asignacion)
                        for rid, f in asignacion.items():
                            tramos = self._tramos.get(rid, [])
                            new_pkg = self._entrar(i, tramos, max(g.tiempo_salida, t0), g.tamano * f, t)
                            if new_pkg is not None:
                                self._paquetes.append(new_pkg)
                        continue
                    ruta = self._ruta_de(g.ruta_id)
                    if ruta is None:
                        g.at_risk += g.tamano
                    else:
                        tramos = self._tramos.get(g.ruta_id, [])
                        new_pkg = self._entrar(i, tramos, max(g.tiempo_salida, t0), g.tamano, t)
                        if new_pkg is not None:
                            self._paquetes.append(new_pkg)
            # 3. presupuesto
            B = {}
            for pkg in self._paquetes:
                e = pkg.camino[0]
                modo = grupos[pkg.grupo].modo
                B.setdefault((e, modo), self._c(e, modo) * paso)
            # 4. movimiento
            heap = [(pkg.listo, pkg.seq, pkg) for pkg in self._paquetes if pkg.listo < t + paso]
            heapq.heapify(heap)
            restantes = [pkg for pkg in self._paquetes if pkg.listo >= t + paso]
            while heap:
                listo, seq, pkg = heapq.heappop(heap)
                g = grupos[pkg.grupo]
                modo = g.modo
                e = pkg.camino[0]
                b = B.get((e, modo))
                if b is None:
                    b = self._c(e, modo) * paso
                    B[(e, modo)] = b
                if b <= 0:
                    restantes.append(pkg)
                    continue
                q = min(pkg.personas, b)
                B[(e, modo)] = b - q
                if q < pkg.personas:
                    restantes.append(Paquete(pkg.grupo, pkg.personas - q, pkg.camino, pkg.listo, pkg.seq))
                x = max(pkg.listo, t)
                if len(pkg.camino) == 1:
                    g.at_destino += q
                    if g.at_destino + g.at_risk >= g.tamano - 1e-6 and g.fin_t is None:
                        g.fin_t = x
                else:
                    new_pkg = self._entrar(pkg.grupo, pkg.camino[1:], x, q, t, en_ruta=True)
                    if new_pkg is not None:
                        if new_pkg.listo < t + paso:
                            heapq.heappush(heap, (new_pkg.listo, new_pkg.seq, new_pkg))
                        else:
                            restantes.append(new_pkg)
            self._paquetes = restantes
            # 5. ocupación: colas_por_tramo es la ocupación total; max_occ solo cuenta
            # la cola (paquetes que ya recorrieron el tramo pero no salieron por falta de capacidad)
            n = {}
            n_edge = {}
            max_occ_paso = {}
            for pkg in self._paquetes:
                e = pkg.camino[0]
                modo = grupos[pkg.grupo].modo
                key = (e, modo)
                n[key] = n.get(key, 0.0) + pkg.personas
                n_edge[e] = n_edge.get(e, 0.0) + pkg.personas
                if pkg.listo < t + paso:
                    max_occ_paso[key] = max_occ_paso.get(key, 0.0) + pkg.personas
            for e, m in n_edge.items():
                colas_max[e] = max(colas_max.get(e, 0.0), m)
            for key, m in max_occ_paso.items():
                max_occ[key] = max(max_occ.get(key, 0.0), m)
            n_fin = n_edge
            ocupacion_anterior = n
            t += paso

        # Marca fin para grupos que ya terminaron
        for g in grupos:
            if g.fin_t is None and g.departed and g.at_destino + g.at_risk >= g.tamano - 1e-6:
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
            if not math.isfinite(g.tiempo_salida):
                no_salieron[g.sector] = no_salieron.get(g.sector, 0.0) + g.tamano
            elif not g.departed:
                # gente que no salió todavía al final de la simulación
                pendientes[g.sector] = pendientes.get(g.sector, 0.0) + g.tamano
            if g.fin_t is not None:
                fin_ts.append(g.fin_t)
        for pkg in self._paquetes:
            g = grupos[pkg.grupo]
            pendientes[g.sector] = pendientes.get(g.sector, 0.0) + pkg.personas

        colas_fin = dict(n_fin)

        sectores_catalogo = self.catalogo.get('sectores', {})
        personas_en_riesgo_campamentos = sum(
            en_riesgo.get(sid, 0.0)
            for sid, s in sectores_catalogo.items()
            if isinstance(s, dict) and s.get('campamento')
        )

        no_terminaron = any(g.departed and g.fin_t is None for g in grupos)
        tiempo_evacuacion = duracion if no_terminaron else (max(fin_ts) if fin_ts else float(duracion))

        desbordes = self._desbordes(max_occ)

        balance = {}
        for g in grupos:
            s = g.sector
            balance[s] = balance.get(s, 0.0) + g.at_destino + g.at_risk
        for s, m in pendientes.items():
            balance[s] = balance.get(s, 0.0) + m
        for s, m in no_salieron.items():
            balance[s] = balance.get(s, 0.0) + m

        return {
            'personas_en_riesgo_por_sector': en_riesgo,
            'personas_evacuadas_por_sector': evacuados,
            'personas_en_riesgo_campamentos': personas_en_riesgo_campamentos,
            'personas_pendientes_por_sector': pendientes,
            'personas_no_salieron_por_sector': no_salieron,
            'tiempo_evacuacion': tiempo_evacuacion,
            'colas_por_tramo': colas_max,
            'colas_finales_por_tramo': colas_fin,
            'balance_por_sector': balance,
            'desbordes_por_tramo': desbordes,
            'control_salida': control_salida(p),
            'salida_previa': 'distancia_al_fuego' if p.get('llegada_fuego_sector') is not None else 'aleatoria',
            'convergencia': historial,
            'alcance_por_tramo_min': len(self.alcance_min),
            'rutas_tramos': {rid: {'modo': r['modo'], 'tramos': r['tramos_ids']}
                             for rid, r in self.rutas_conv.items()},
            'grupos': [
                {
                    'sector': g.sector, 'modo': g.modo, 'tamano': g.tamano,
                    'tiempo_salida': g.tiempo_salida, 'obedece_ruta': g.obedece_ruta,
                    'ruta_id': g.ruta_id, 'at_destino': g.at_destino,
                    'at_risk': g.at_risk, 'fin_t': g.fin_t,
                    'reparto': g.reparto,
                }
                for g in grupos
            ],
        }

    def _desbordes(self, max_occ):
        """Marca los tramos donde la cola supera el almacenamiento del tramo (F8)."""
        desbordes = []
        p = self.parametros
        almacenamiento = p.get('almacenamiento_m_por_persona', {})
        for (edge, modo), max_n in max_occ.items():
            grafo = self._grafo_para(modo)
            hw, lanes, length = _highway_of(grafo, edge)
            if modo == 'pie':
                lanes = 1
            m_por_persona = almacenamiento.get(modo, 3.0 if modo == 'auto' else 0.25)
            S = length * lanes / m_por_persona
            if S <= 0:
                continue
            if max_n > S:
                desbordes.append({
                    'tramo': edge, 'modo': modo,
                    'max_personas': round(max_n, 1),
                    'almacenamiento': round(S, 1),
                    'razon': round(max_n / S, 2),
                })
        desbordes.sort(key=lambda d: -d['razon'])
        return desbordes


def simular(grafo, catalogo, cierres, parametros, semilla=None):
    sim = Simulador(grafo, catalogo, cierres, parametros)
    return sim.simular(semilla)
