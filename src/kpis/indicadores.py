"""KPIs de valor agregado: qué aporta el gemelo frente a no tenerlo.

Todo se calcula sobre salidas que el motor ya produce:

- `sistema`: simulación con las rutas repartidas por el sistema (con `serie`, de
  `simular_registrado`).
- `base`: la misma simulación con todos por su ruta más rápida (`pct_obedece = 0`),
  que es la línea base de `producto.md` («sin el sistema»).
- `barrido_sistema` / `barrido_base`: [(minutos_del_dia, personas_en_riesgo)] del
  reloj de decisión, una fila por hora de alerta.

Las cifras son «personas en riesgo» bajo supuestos declarados, nunca «vidas salvadas»
(ver `producto.md`, «Comunicación del resultado»).
"""


def _hora_a_min(hora):
    hh, mm = str(hora).split(':')
    return int(hh) * 60 + int(mm)


def _min_a_hora(m):
    m = int(round(m))
    return f"{m // 60:02d}:{m % 60:02d}"


def riesgo_total(resultado):
    return sum((resultado.get('personas_en_riesgo_por_sector') or {}).values())


def poblacion_total(resultado):
    return sum((resultado.get('balance_por_sector') or {}).values())


def peor_cola(resultado):
    return max((resultado.get('colas_por_tramo') or {}).values(), default=0.0)


def tiempo_a_pct(serie, objetivo):
    """Primer minuto (desde la alerta) en que el % evacuado llega a `objetivo` (0–100); None si no llega."""
    for p in serie or []:
        if p['pct_evacuado'] >= objetivo - 1e-9:
            return p['t']
    return None


def exposicion(serie):
    """Personas·minuto en la calle (área bajo `en_camino`): cuánta gente estuvo expuesta y cuánto rato."""
    serie = serie or []
    total = 0.0
    for a, b in zip(serie, serie[1:]):
        total += (b['t'] - a['t']) * (a['en_camino'] + b['en_camino']) / 2.0
    return total


def punto_activacion(barrido, poblacion, pct_objetivo=0.90):
    """Hora más tardía de alerta con la que al menos `pct_objetivo` de la población queda fuera de riesgo.

    Es el «punto de activación» de CR2 sobre el total. Devuelve minutos del día o None si ninguna hora lo logra.
    """
    limite = (1.0 - pct_objetivo) * poblacion
    ok = [h for h, r in barrido or [] if r <= limite + 1e-9]
    return max(ok) if ok else None


def costo_demora(barrido, desde, hasta):
    """Personas en riesgo que suma cada minuto de demora de la alerta entre dos horas del barrido."""
    por_hora = dict(barrido or [])
    a, b = _hora_a_min(desde), _hora_a_min(hasta)
    a = min(por_hora, key=lambda h: abs(h - a)) if por_hora else None
    b = min(por_hora, key=lambda h: abs(h - b)) if por_hora else None
    if a is None or b is None or a == b:
        return None
    return (por_hora[b] - por_hora[a]) / (b - a)


def area_barrido(barrido):
    """Riesgo acumulado sobre toda la ventana de horas de alerta (trapecios, personas·minuto)."""
    b = sorted(barrido or [])
    return sum((h2 - h1) * (r1 + r2) / 2.0 for (h1, r1), (h2, r2) in zip(b, b[1:]))


def _kpi(id_, dimension, nombre, valor, unidad, lectura, base=None, sistema=None, mejor='mayor'):
    return {'id': id_, 'dimension': dimension, 'nombre': nombre, 'valor': valor, 'unidad': unidad,
            'base': base, 'sistema': sistema, 'mejor': mejor, 'lectura': lectura}


def _reduccion(antes, despues):
    return (antes - despues) / antes if antes else 0.0


def kpis_caso(sistema, base, barrido_sistema, barrido_base, hora_alerta, pct_objetivo=0.90,
              hora_deteccion=None, segundos_corrida=None, sectores_sin_ruta=None, n_sectores=None,
              largo_sae=None):
    """Lista de KPIs del caso. Cada KPI trae su valor, la línea base y la lectura en una frase."""
    pob = poblacion_total(sistema) or 1.0
    r_sis, r_base = riesgo_total(sistema), riesgo_total(base)
    serie_sis, serie_base = sistema.get('serie') or [], base.get('serie') or []
    obj = 100.0 * pct_objetivo
    k = []

    # --- 1. Impacto: menos personas en riesgo ---
    evitadas = r_base - r_sis
    k.append(_kpi('K1', 'Impacto', 'Personas fuera de riesgo gracias a las rutas', evitadas, 'personas',
                  f"Con la alerta de las {hora_alerta}, repartir rutas deja {evitadas:,.0f} personas menos en "
                  f"riesgo que si cada uno sale por la más rápida.", base=r_base, sistema=r_sis))
    k.append(_kpi('K2', 'Impacto', 'Reducción del riesgo por las rutas', _reduccion(r_base, r_sis), '%',
                  "Fracción del riesgo de la línea base que eliminan las rutas del sistema.",
                  base=r_base / pob, sistema=r_sis / pob))

    dominadas = [h for h, r in barrido_sistema if h in dict(barrido_base) and r <= dict(barrido_base)[h] + 0.5]
    n_horas = len([h for h, _ in barrido_sistema if h in dict(barrido_base)])
    k.append(_kpi('K3', 'Impacto', 'Horas de alerta en que las rutas no empeoran el riesgo',
                  len(dominadas) / n_horas if n_horas else None, '%',
                  f"En {len(dominadas)} de {n_horas} horas de alerta posibles, las rutas del sistema dejan igual "
                  "o menos personas en riesgo: el aporte no depende de acertar la hora.",
                  mejor='mayor'))
    a_sis, a_base = area_barrido(barrido_sistema), area_barrido(barrido_base)
    k.append(_kpi('K4', 'Impacto', 'Reducción del riesgo acumulado en toda la ventana de alerta',
                  _reduccion(a_base, a_sis), '%',
                  "Área bajo el reloj de decisión: resume todas las horas de alerta en un número.",
                  base=a_base, sistema=a_sis))

    # --- 2. Decisión: cuándo alertar ---
    pa_sis = punto_activacion(barrido_sistema, pob, pct_objetivo)
    pa_base = punto_activacion(barrido_base, pob, pct_objetivo)
    k.append(_kpi('K5', 'Decisión', f'Punto de activación ({obj:.0f} % fuera de riesgo)',
                  _min_a_hora(pa_sis) if pa_sis is not None else None, 'hora',
                  ("Hora más tardía de alerta que todavía deja al "
                   f"{obj:.0f} % fuera de riesgo con las rutas del sistema"
                   + (f" ({_min_a_hora(pa_base)} sin ellas)." if pa_base is not None else "; sin ellas ninguna hora lo logra.")
                   if pa_sis is not None else
                   f"Ninguna hora de la ventana deja al {obj:.0f} % fuera de riesgo: hay que alertar antes de la ventana."),
                  base=_min_a_hora(pa_base) if pa_base is not None else None,
                  sistema=_min_a_hora(pa_sis) if pa_sis is not None else None))
    margen = (pa_sis - pa_base) if (pa_sis is not None and pa_base is not None) else None
    k.append(_kpi('K6', 'Decisión', 'Minutos de margen para decidir que ganan las rutas', margen, 'min',
                  "Cuánto más tarde se puede alertar con las rutas y cumplir la misma meta.",
                  mejor='mayor'))
    if barrido_sistema:
        h_min, r_min = min(barrido_sistema, key=lambda x: (x[1], x[0]))
        r_real = dict(barrido_sistema).get(_hora_a_min(hora_alerta), r_sis)
        k.append(_kpi('K7', 'Decisión', 'Personas en riesgo evitables alertando a tiempo', r_real - r_min,
                      'personas',
                      f"Diferencia entre alertar a las {hora_alerta} y a las {_min_a_hora(h_min)} (la hora de menor "
                      "riesgo de la ventana), ambas con rutas.", base=r_real, sistema=r_min))
    if hora_deteccion:
        cd = costo_demora(barrido_sistema, hora_deteccion, hora_alerta)
        k.append(_kpi('K8', 'Decisión', 'Costo de cada minuto de demora', cd, 'personas/min',
                      f"Entre la detección ({hora_deteccion}) y la alerta ({hora_alerta}), cada minuto sin "
                      "decidir suma esta cantidad de personas en riesgo.", mejor='menor'))

    # --- 3. Eficiencia de la evacuación ---
    for pct_, id_ in ((50.0, 'K9'), (obj, 'K10')):
        t_sis, t_base = tiempo_a_pct(serie_sis, pct_), tiempo_a_pct(serie_base, pct_)
        ganado = (t_base - t_sis) if (t_sis is not None and t_base is not None) else None
        k.append(_kpi(id_, 'Eficiencia', f'Minutos ganados para evacuar al {pct_:.0f} %', ganado, 'min',
                      f"Tiempo desde la alerta hasta que el {pct_:.0f} % llega a un destino seguro "
                      f"(línea base {t_base if t_base is not None else 'no llega'}, "
                      f"sistema {t_sis if t_sis is not None else 'no llega'}).",
                      base=t_base, sistema=t_sis))
    c_sis, c_base = peor_cola(sistema), peor_cola(base)
    k.append(_kpi('K11', 'Eficiencia', 'Reducción de la peor cola en una calle', _reduccion(c_base, c_sis), '%',
                  "Personas acumuladas en el tramo más saturado: menos cola, menos calles colapsadas como en 2024.",
                  base=c_base, sistema=c_sis))
    d_sis, d_base = len(sistema.get('desbordes_por_tramo') or []), len(base.get('desbordes_por_tramo') or [])
    k.append(_kpi('K12', 'Eficiencia', 'Tramos desbordados evitados', d_base - d_sis, 'tramos',
                  "Calles donde la cola no cabe en la calle (riesgo de autos abandonados que bloquean la vía).",
                  base=d_base, sistema=d_sis))
    e_sis, e_base = exposicion(serie_sis), exposicion(serie_base)
    k.append(_kpi('K13', 'Eficiencia', 'Reducción de la exposición en la calle', _reduccion(e_base, e_sis), '%',
                  "Personas·minuto en tránsito: cuánto rato pasa la gente en la calle mientras avanza la amenaza.",
                  base=e_base, sistema=e_sis))

    # --- 4. Operación: que sirva en una sala de crisis ---
    if segundos_corrida is not None:
        k.append(_kpi('K14', 'Operación', 'Tiempo de cómputo del reloj de decisión', segundos_corrida, 's',
                      f"Barrido completo de horas de alerta (con y sin rutas). La meta de `producto.md` es «pocos "
                      "segundos» por corrida.", mejor='menor'))
    if n_sectores:
        con_ruta = n_sectores - (sectores_sin_ruta or 0)
        k.append(_kpi('K15', 'Operación', 'Sectores con ruta y margen seguro', con_ruta / n_sectores, '%',
                      f"{con_ruta} de {n_sectores} sectores tienen una ruta asignada con margen; el resto se marca "
                      "para decisión humana."))
    if largo_sae:
        ok = sum(1 for n in largo_sae.values() if n <= 90)
        k.append(_kpi('K16', 'Operación', 'Mensajes SAE listos para enviar', ok / len(largo_sae), '%',
                      f"{ok} de {len(largo_sae)} sectores con mensaje de hasta 90 caracteres y ruta concreta."))
    return k


def kpi_robustez(pares_por_comportamiento):
    """{nombre: (sistema, base)} → KPI con el rango de personas fuera de riesgo según el comportamiento."""
    evitadas = {n: riesgo_total(b) - riesgo_total(s) for n, (s, b) in pares_por_comportamiento.items()}
    if not evitadas:
        return None
    lo, hi = min(evitadas.values()), max(evitadas.values())
    return _kpi('K17', 'Robustez', 'Personas fuera de riesgo gracias a las rutas, según comportamiento',
                [lo, hi], 'personas',
                "Rango entre los perfiles " + ", ".join(f"{n} {v:,.0f}" for n, v in evitadas.items())
                + ". Si el rango no cruza cero, el aporte no depende de los supuestos de comportamiento.",
                base=None, sistema=evitadas)
