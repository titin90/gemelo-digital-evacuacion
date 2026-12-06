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


def _n(x):
    """Entero con punto de miles, como en la app."""
    return f"{x:,.0f}".replace(',', '.')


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


def a_salvo_en(serie, t):
    """Personas en un destino seguro `t` minutos después de la alerta (último paso con t' <= t)."""
    previos = [p for p in serie or [] if p['t'] <= t]
    return previos[-1]['evacuados'] if previos else None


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


def _kpi(id_, dimension, nombre, valor, unidad, lectura, base=None, sistema=None, mejor='mayor', unidad_ref=None):
    """`unidad_ref` es la unidad de `base` y `sistema` cuando no es la del valor (p. ej. % de reducción entre personas)."""
    if unidad_ref is None:
        unidad_ref = unidad if unidad != '%' else 'personas'
    return {'id': id_, 'dimension': dimension, 'nombre': nombre, 'valor': valor, 'unidad': unidad,
            'unidad_ref': unidad_ref,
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
                  f"Con la alerta de las {hora_alerta}, repartir rutas deja {_n(evitadas)} personas menos en "
                  f"riesgo que si cada uno sale por la más rápida.", base=r_base, sistema=r_sis))
    k.append(_kpi('K2', 'Impacto', 'Reducción del riesgo por las rutas', _reduccion(r_base, r_sis), '%',
                  "Fracción del riesgo de la línea base que eliminan las rutas del sistema.",
                  base=r_base / pob, sistema=r_sis / pob, unidad_ref='%'))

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
                  base=a_base, sistema=a_sis, unidad_ref='personas·min'))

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
    if margen is not None:
        lectura_k6 = "Cuánto más tarde se puede alertar con las rutas y cumplir la misma meta."
    elif pa_sis is not None:
        lectura_k6 = ("Sin rutas ninguna hora de la ventana cumple la meta; con rutas sí: el margen es al menos "
                      "el que queda hasta el punto de activación.")
    else:
        lectura_k6 = "Ni con rutas ni sin ellas se cumple la meta dentro de la ventana."
    k.append(_kpi('K6', 'Decisión', 'Minutos de margen para decidir que ganan las rutas', margen, 'min',
                  lectura_k6, mejor='mayor'))
    if barrido_sistema:
        h_min, r_min = min(barrido_sistema, key=lambda x: (x[1], x[0]))
        r_real = dict(barrido_sistema).get(_hora_a_min(hora_alerta), r_sis)
        k.append(_kpi('K7', 'Decisión', 'Personas en riesgo evitables alertando a tiempo', r_real - r_min,
                      'personas',
                      f"Diferencia entre alertar a las {hora_alerta} y a las {_min_a_hora(h_min)} (la hora de menor "
                      "riesgo de la ventana), ambas con rutas.", base=r_real, sistema=r_min))
    if barrido_sistema and barrido_base:
        r_real_base = dict(barrido_base).get(_hora_a_min(hora_alerta), r_base)
        k.insert(0, _kpi('K0', 'Impacto', 'Reducción del riesgo con el gemelo completo (alerta + rutas)',
                         _reduccion(r_real_base, r_min), '%',
                         f"Lo que pasó (alerta a las {hora_alerta}, cada uno por su cuenta: {_n(r_real_base)} "
                         f"personas en riesgo) frente a lo que propone el gemelo (alerta a las {_min_a_hora(h_min)} "
                         f"con rutas: {_n(r_min)}).", base=r_real_base, sistema=r_min))
    if hora_deteccion:
        cd = costo_demora(barrido_sistema, hora_deteccion, hora_alerta)
        k.append(_kpi('K8', 'Decisión', 'Costo de cada minuto de demora', cd, 'personas/min',
                      f"Entre la detección ({hora_deteccion}) y la alerta ({hora_alerta}), cada minuto sin "
                      "decidir suma esta cantidad de personas en riesgo.", mejor='menor'))

        r_det = dict(barrido_sistema).get(_hora_a_min(hora_deteccion))
        r_real_base = dict(barrido_base).get(_hora_a_min(hora_alerta), r_base)
        if r_det is not None:
            k.append(_kpi('K8b', 'Decisión', 'Personas fuera de riesgo alertando al detectar, con rutas',
                          r_real_base - r_det, 'personas',
                          f"Alertar a las {hora_deteccion} (cuando ya había detección) con las rutas del sistema, "
                          f"frente a lo que pasó: {_n(r_real_base)} → {_n(r_det)} personas en riesgo.",
                          base=r_real_base, sistema=r_det))
    # --- 3. Eficiencia de la evacuación ---
    for t_h, id_ in ((30, 'K9'), (60, 'K10')):
        s_sis, s_base = a_salvo_en(serie_sis, t_h), a_salvo_en(serie_base, t_h)
        k.append(_kpi(id_, 'Eficiencia', f'Personas más a salvo a los {t_h} min de la alerta',
                      (s_sis - s_base) if None not in (s_sis, s_base) else None, 'personas',
                      f"Personas que ya llegaron a un destino seguro {t_h} min después de la alerta: mide la "
                      "velocidad de la evacuación, no solo el resultado final.", base=s_base, sistema=s_sis))
    c_sis, c_base = peor_cola(sistema), peor_cola(base)
    k.append(_kpi('K11', 'Eficiencia', 'Reducción de la peor cola en una calle', _reduccion(c_base, c_sis), '%',
                  "Personas acumuladas en el tramo más saturado: menos cola, menos calles colapsadas como en 2024.",
                  base=c_base, sistema=c_sis, unidad_ref='personas'))
    d_sis, d_base = len(sistema.get('desbordes_por_tramo') or []), len(base.get('desbordes_por_tramo') or [])
    k.append(_kpi('K12', 'Eficiencia', 'Tramos desbordados evitados', d_base - d_sis, 'tramos',
                  "Calles donde la cola no cabe en la calle (riesgo de autos abandonados que bloquean la vía).",
                  base=d_base, sistema=d_sis))
    e_sis, e_base = exposicion(serie_sis), exposicion(serie_base)
    k.append(_kpi('K13', 'Eficiencia', 'Reducción de la exposición en la calle', _reduccion(e_base, e_sis), '%',
                  "Personas·minuto en tránsito: cuánto rato pasa la gente en la calle mientras avanza la amenaza.",
                  base=e_base, sistema=e_sis, unidad_ref='personas·min'))

    # --- 4. Operación: que sirva en una sala de crisis ---
    if segundos_corrida is not None:
        n_sim = len(barrido_sistema) + len(barrido_base)
        k.append(_kpi('K14', 'Operación', 'Tiempo de cómputo del reloj de decisión', segundos_corrida, 's',
                      f"Barrido completo con y sin rutas: {n_sim} simulaciones, "
                      f"{segundos_corrida / max(n_sim, 1):.1f}".replace('.', ',') + " s por simulación en paralelo. La meta de "
                      "`producto.md` es «pocos segundos» por corrida.", mejor='menor'))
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
                "Rango entre los perfiles " + ", ".join(f"{n} {_n(v)}" for n, v in evitadas.items())
                + ". Si el rango no cruza cero, el aporte no depende de los supuestos de comportamiento.",
                base=None, sistema=evitadas)


def formatear(valor, unidad):
    """Texto del valor en su unidad, con punto de miles y coma decimal."""
    if valor is None:
        return '—'
    if isinstance(valor, list):
        return ' a '.join(formatear(x, unidad) for x in valor)
    if isinstance(valor, dict):
        return ', '.join(f"{k}: {formatear(x, unidad)}" for k, x in valor.items())
    if isinstance(valor, str):
        return valor
    if unidad == '%':
        return f"{100 * valor:.0f} %"
    if unidad in ('s', 'personas/min'):
        return f"{valor:.1f}".replace('.', ',')
    return f"{valor:,.0f}".replace(',', '.')


def unidad_visible(unidad):
    """Unidad a mostrar junto al valor: '' para '%' y 'hora' (ya van en el texto)."""
    return '' if unidad in ('%', 'hora') else unidad


def favorable(kpi):
    """True si el KPI muestra aporte del sistema, False si muestra lo contrario, None si no se puede decir."""
    valor = kpi['valor']
    if valor is None or isinstance(valor, str):
        return None
    if isinstance(valor, list):
        if min(valor) > 0:
            return True
        if max(valor) < 0:
            return False
        return None
    if kpi['mejor'] == 'menor':
        return None
    if kpi['mejor'] == 'mayor':
        return True if valor > 0 else False if valor < 0 else None
    return None
