"""Barrido de horas de alerta en varios núcleos.

Cada hora corre una simulación completa. Los grafos y el catálogo no se serializan
en cada tarea: se guardan en un global del módulo que los procesos hijos heredan
al hacer fork; cada tarea recibe solo la hora y devuelve (minutos_del_dia, total_en_riesgo).
"""
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor

from src.gemelo.adapter import minutos_desde_alerta
from src.simulacion.simulador import simular

# Estado heredado por los procesos hijos (fork)
_ESTADO = {}



def _procesos():
    """En un contenedor os.cpu_count() ve los núcleos del host, no la cuota: SIMULACION_PROCESOS la fija."""
    return int(os.environ.get('SIMULACION_PROCESOS') or os.cpu_count() or 1)

def _hora_a_min(hora):
    """'HH:MM' → minutos desde medianoche."""
    hh, mm = str(hora).split(':')
    return int(hh) * 60 + int(mm)


def _simular_hora(hora):
    """Corre una simulación con la alerta emitida a 'hora'. Lo corre cada proceso hijo."""
    estado = _ESTADO
    p = dict(estado['parametros'])
    p.pop('llegada_fuego_sector', None)
    p['hora_alerta'] = hora
    horas_llegada = estado.get('horas_llegada')
    if horas_llegada is not None:
        p['llegada_fuego_sector'] = minutos_desde_alerta(horas_llegada, hora)
    res = estado.get('simular_fn', simular)(estado['grafos'], estado['catalogo'], estado['cierres'],
                                           p, semilla=p.get('semilla', 42))
    return _hora_a_min(hora), sum(res.get('personas_en_riesgo_por_sector', {}).values())


def barrido(grafos, catalogo, cierres, parametros, horas_alerta, horas_llegada=None, simular_fn=simular):
    """Corre una simulación por cada hora de alerta.

    'horas_alerta' es una lista de horas 'HH:MM'. Devuelve [(minutos_del_dia, total_en_riesgo)]
    ordenada por hora. Si no hay fork o el pool falla, corre secuencial como antes.
    """
    horas = list(horas_alerta)
    if not horas:
        return []
    _ESTADO['grafos'] = grafos
    _ESTADO['catalogo'] = catalogo
    _ESTADO['cierres'] = cierres
    _ESTADO['parametros'] = parametros
    _ESTADO['horas_llegada'] = horas_llegada
    _ESTADO['simular_fn'] = simular_fn
    if len(horas) == 1:
        resultados = [_simular_hora(h) for h in horas]
    else:
        try:
            ctx = multiprocessing.get_context('fork')
            with ProcessPoolExecutor(max_workers=min(len(horas), _procesos()),
                                     mp_context=ctx) as pool:
                resultados = list(pool.map(_simular_hora, horas))
        except Exception:
            resultados = [_simular_hora(h) for h in horas]
    resultados.sort(key=lambda r: r[0])
    return resultados
