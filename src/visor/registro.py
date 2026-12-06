"""Estado de la simulación minuto a minuto, sin tocar `simulador.py`.

El simulador entrega solo totales finales. Aquí una subclase observa `_paquetes`
(personas en las calles), que el bucle reasigna dos veces por paso: tras los cierres
y al final del movimiento. Se guarda el estado al final de cada paso.

Si el bucle cambia y la cuenta deja de calzar con los totales del simulador,
`simular_registrado` falla en vez de devolver una serie equivocada.
"""
import math

from src.simulacion.simulador import Simulador

ASIGNACIONES_POR_PASO = 2  # tras los cierres y tras el movimiento


class _SimuladorRegistrado(Simulador):
    @property
    def _paquetes(self):
        return self.__dict__.get('_paquetes_v', [])

    @_paquetes.setter
    def _paquetes(self, valor):
        self.__dict__['_paquetes_v'] = valor
        n = self.__dict__.get('_n_asignaciones', -1) + 1
        self.__dict__['_n_asignaciones'] = n
        if n == 0:
            self._iniciar_registro()
        elif n % ASIGNACIONES_POR_PASO == 0:
            self._registrar(self._t0 + (n // ASIGNACIONES_POR_PASO) * self.parametros['paso'])

    def _iniciar_registro(self):
        salidas = [g.tiempo_salida for g in self._grupos if math.isfinite(g.tiempo_salida)]
        self._t0 = min(0.0, math.floor(min(salidas))) if salidas else 0.0
        self._total = sum(g.tamano for g in self._grupos) or 1.0
        self.serie = []
        self.tiempos_tramo = {}

    def _registrar(self, t):
        ocupacion = {}
        flujo = {}
        for pkg in self._paquetes:
            e = pkg.camino[0]
            modo = self._grupos[pkg.grupo].modo
            ocupacion[e] = ocupacion.get(e, 0.0) + pkg.personas
            clave = (e, modo)
            transito = pkg.personas if pkg.listo > t else 0.0
            cola = pkg.personas if pkg.listo <= t else 0.0
            et, ec = flujo.get(clave, (0.0, 0.0))
            flujo[clave] = (et + transito, ec + cola)
            if clave not in self.tiempos_tramo:
                self.tiempos_tramo[clave] = self._t(e, modo)
        por_sector = {}
        for g in self._grupos:
            s = por_sector.setdefault(g.sector, [0.0, 0.0, 0.0])
            s[0] += g.at_destino
            s[1] += g.at_risk
        for pkg in self._paquetes:
            por_sector.setdefault(self._grupos[pkg.grupo].sector, [0.0, 0.0, 0.0])[2] += pkg.personas
        evacuados = sum(g.at_destino for g in self._grupos)
        en_riesgo = sum(g.at_risk for g in self._grupos)
        en_camino = sum(ocupacion.values())
        flujo_lista = []
        for (e, modo), (et, ec) in flujo.items():
            et_r, ec_r = round(et, 1), round(ec, 1)
            if et_r + ec_r < 0.5:
                continue
            flujo_lista.append([e, modo, et_r, ec_r])
        self.serie.append({
            't': t,
            'evacuados': evacuados,
            'en_riesgo': en_riesgo,
            'en_camino': en_camino,
            'pct_evacuado': 100.0 * evacuados / self._total,
            'pct_en_riesgo': 100.0 * en_riesgo / self._total,
            'ocupacion': {e: round(p, 1) for e, p in ocupacion.items() if p >= 0.5},
            'flujo': flujo_lista,
            # {sector: [a salvo, en riesgo, en la calle]}
            'sectores': {s: [round(v, 1) for v in vals] for s, vals in por_sector.items()},
        })


def simular_registrado(grafos, catalogo, cierres, parametros, semilla=None):
    """Igual que `simular`, más `serie`: una fila por paso con t en minutos desde la alerta."""
    sim = _SimuladorRegistrado(grafos, catalogo, cierres, parametros)
    resultado = sim.simular(semilla)
    serie = getattr(sim, 'serie', [])
    if serie:
        fin = serie[-1]
        evac = sum(resultado['personas_evacuadas_por_sector'].values())
        riesgo = sum(resultado['personas_en_riesgo_por_sector'].values())
        if abs(fin['evacuados'] - evac) > 1 or abs(fin['en_riesgo'] - riesgo) > 1:
            raise RuntimeError('la serie no calza con los totales del simulador: '
                               'revisar src/visor/registro.py contra el bucle de simular')
    resultado['serie'] = serie
    tiempos_tramo = {}
    for (edge_id, modo), minutos in getattr(sim, 'tiempos_tramo', {}).items():
        tiempos_tramo.setdefault(edge_id, {})[modo] = minutos
    resultado['tiempos_tramo'] = tiempos_tramo
    return resultado
