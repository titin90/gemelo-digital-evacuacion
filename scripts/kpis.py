"""Calcula los KPIs de valor agregado de cada caso, sin Streamlit.

Corre lo mismo que la app (rutas del sistema frente a «cada uno por la más rápida», reloj de
decisión con y sin rutas, y los tres perfiles de comportamiento) y escribe:

- data/kpis/<escenario>.json  — KPIs con su línea base, para graficar o versionar
- docs/kpis.md                — reporte legible

Uso: uv run --no-project --python 3.12 --with osmnx --with osmium --with plotly python scripts/kpis.py [escenario ...]
"""
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.amenaza.cierres import cargar_cierres, preparar_cierres, ruta_cierres  # noqa: E402
from src.amenaza.llegada import LlegadaFuego  # noqa: E402
from src.config.escenario import ConfigEscenario, _minutos  # noqa: E402
from src.gemelo.adapter import (DATA_DIR_CASO, agregar_campamentos, cargar_catalogo, cargar_gemelo,  # noqa: E402
                                construir_catalogo_simulador, llegada_por_sector, minutos_desde_alerta,
                                ruta_campamentos, ruta_llegada)
from src.kpis import kpi_robustez, kpis_caso  # noqa: E402
from src.kpis.indicadores import formatear, unidad_visible  # noqa: E402
from src.sae import mensajes_por_sector  # noqa: E402
from src.simulacion.barrido import barrido  # noqa: E402
from src.visor.registro import simular_registrado  # noqa: E402

# Hora en que la amenaza ya era observable: desde ahí se mide el costo de demorar la alerta
DETECCION = {'ejemplo_vina_2024': '18:20'}  # GOES-16 detecta fuego en El Olivar (producto.md)
COMPORTAMIENTOS = ('pesimista', 'base', 'optimista')


def _min_a_hora(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def _hora_a_min(h):
    hh, mm = h.split(':')
    return int(hh) * 60 + int(mm)


def preparar(nombre, comportamiento='base'):
    """Todo lo que la app arma antes de simular, para un escenario y un perfil de comportamiento."""
    esc = ConfigEscenario().load(nombre)
    esc.aplicar_comportamiento(comportamiento)
    data_dir = REPO / DATA_DIR_CASO.get(esc.caso, 'data')
    path = ruta_cierres(esc.caso, data_dir)
    cierres = (preparar_cierres(cargar_cierres(path), esc.amenaza['adelantar_minutos'],
                                esc.amenaza['confianza_minima']) if path and path.exists() else [])
    gemelo, g_autos, g_pie = cargar_gemelo(data_dir)
    catalogo = cargar_catalogo(data_dir)
    catalogo_sim = construir_catalogo_simulador(gemelo, catalogo)
    parametros = esc.parametros_simulacion(semilla=42)

    p_camp = ruta_campamentos(esc.caso, data_dir)
    if p_camp is not None and p_camp.exists():
        datos = json.loads(p_camp.read_text(encoding='utf-8'))
        catalogo_sim, _ = agregar_campamentos(catalogo_sim, datos.get('personas_por_sector') or {},
                                              gemelo.get('poblacion', {}).get('fuente'))
        ids = [sid for sid, s in catalogo_sim['sectores'].items() if isinstance(s, dict) and s.get('campamento')]
        parametros = esc.parametros_simulacion(semilla=42, subsectores_campamento=ids)

    horas = None
    raster = ruta_llegada(esc.caso, data_dir)
    if raster is not None and raster.exists():
        horas = llegada_por_sector(gemelo, LlegadaFuego.cargar(raster),
                                   esc.comportamiento['distancia_salida_espontanea_m'])
        parametros['llegada_fuego_sector'] = minutos_desde_alerta(horas, esc.hora_alerta)
    return dict(esc=esc, cierres=cierres, gemelo=gemelo, catalogo=catalogo, catalogo_sim=catalogo_sim,
                grafos={'auto': g_autos, 'pie': g_pie}, parametros=parametros, horas=horas)


def par(c):
    """(sistema, base) con la alerta del escenario."""
    g, cat, ci, p = c['grafos'], c['catalogo_sim'], c['cierres'], c['parametros']
    return (simular_registrado(g, cat, ci, p, semilla=42),
            simular_registrado(g, cat, ci, {**p, 'pct_obedece': 0.0}, semilla=42))


def reloj(c, base=False):
    esc = c['esc']
    p = {k: v for k, v in c['parametros'].items() if k != 'llegada_fuego_sector'}
    if base:
        p['pct_obedece'] = 0.0
    horas = [_min_a_hora(m) for m in range(_hora_a_min(esc.inicio), _hora_a_min(esc.fin) + 1, _minutos(esc.paso))]
    if esc.hora_alerta not in horas:
        horas.append(esc.hora_alerta)
    return barrido(c['grafos'], c['catalogo_sim'], c['cierres'], p, horas, horas_llegada=c['horas'])


def asignacion_pie(resultado):
    """{sector: ruta} del primer plan tras la alerta, y los sectores que quedan para decisión humana."""
    plan = next((h for h in resultado.get('convergencia', []) if h['t'] >= 0), None) or {}
    asig = {}
    for clave, reparto in plan.get('asignacion', {}).items():
        sector, modo = clave.split('|', 1)
        if modo == 'pie' and reparto:
            asig[sector] = max(reparto, key=reparto.get).split('@')[0]
    return asig, set(plan.get('decision_humana', []))


def kpis_de(nombre):
    c = preparar(nombre)
    esc = c['esc']
    sistema, base = par(c)
    t0 = time.time()
    b_sis, b_base = reloj(c), reloj(c, base=True)
    segundos = time.time() - t0

    asig, decision = asignacion_pie(sistema)
    sectores = c['gemelo']['sectores']
    sin_ruta = sum(1 for s in sectores if f"{s['id']}|pie" in decision or s['id'] not in asig)
    mensajes = mensajes_por_sector(c['gemelo'], c['catalogo'], asig)
    largo_sae = {sid: (len(m) if m else 999) for sid, m in mensajes.items()}

    kpis = kpis_caso(sistema, base, b_sis, b_base, esc.hora_alerta, pct_objetivo=esc.pct_objetivo,
                     hora_deteccion=DETECCION.get(nombre), segundos_corrida=segundos,
                     sectores_sin_ruta=sin_ruta, n_sectores=len(sectores), largo_sae=largo_sae)

    pares = {'base': (sistema, base)}
    for comp in COMPORTAMIENTOS:
        if comp != 'base':
            pares[comp] = par(preparar(nombre, comp))
    kpis.append(kpi_robustez(pares))
    return {
        'escenario': nombre, 'caso': esc.caso, 'hora_alerta': esc.hora_alerta,
        'ventana': [esc.inicio, esc.fin], 'poblacion': sum(sistema['balance_por_sector'].values()),
        'kpis': kpis,
        'reloj': {'sistema': b_sis, 'base': b_base},
    }


def reporte(salidas):
    lineas = ['# KPIs de valor agregado', '',
              'Generado por `scripts/kpis.py`. Línea base: cada persona sale por su ruta más rápida, sin plan '
              '(`pct_obedece = 0`); sistema: rutas repartidas por el gemelo. Mismos cierres, población, semilla y '
              'supuestos de comportamiento (perfil base salvo en K17). Las cifras son personas en riesgo bajo '
              'supuestos declarados, no vidas salvadas.', '']
    for s in salidas:
        lineas += [f"## {s['escenario']} · alerta {s['hora_alerta']} · ventana {s['ventana'][0]}–{s['ventana'][1]}",
                   '', f"Población modelada: {formatear(s['poblacion'], 'personas')} personas.", '',
                   '| KPI | Dimensión | Indicador | Valor | Línea base | Sistema |',
                   '| --- | --- | --- | --- | --- | --- |']
        for k in s['kpis']:
            if k is None:
                continue
            u, ref = k['unidad'], k['unidad_ref']
            valor = formatear(k['valor'], u) if k['valor'] is None else f"{formatear(k['valor'], u)} {unidad_visible(u)}".strip()
            refs = ('—', '—') if isinstance(k['sistema'], dict) else (formatear(k['base'], ref), formatear(k['sistema'], ref))
            lineas.append(f"| {k['id']} | {k['dimension']} | {k['nombre']} | **{valor}** "
                          f"| {refs[0]} | {refs[1]} |")
        lineas += ['', '**Lectura**', '']
        lineas += [f"- **{k['id']}** {k['lectura']}" for k in s['kpis'] if k]
        lineas.append('')
    return '\n'.join(lineas)


def main(nombres):
    salidas = []
    out = REPO / 'data' / 'kpis'
    out.mkdir(parents=True, exist_ok=True)
    for n in nombres:
        print(f"→ {n}", flush=True)
        s = kpis_de(n)
        (out / f"{n}.json").write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding='utf-8')
        salidas.append(s)
    (REPO / 'docs' / 'kpis.md').write_text(reporte(salidas), encoding='utf-8')
    print(reporte(salidas))


if __name__ == '__main__':
    main(sys.argv[1:] or ['ejemplo_vina_2024', 'aluvion_2026'])
