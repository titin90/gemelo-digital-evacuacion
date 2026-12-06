# KPIs de valor agregado

Generado por `scripts/kpis.py`. Línea base: cada persona sale por su ruta más rápida, sin plan (`pct_obedece = 0`); sistema: rutas repartidas por el gemelo. Mismos cierres, población, semilla y supuestos de comportamiento (perfil base salvo en K17). Las cifras son personas en riesgo bajo supuestos declarados, no vidas salvadas.

## ejemplo_vina_2024 · alerta 18:37 · ventana 17:40–18:40

Población modelada: 15.011 personas.

| KPI | Dimensión | Indicador | Valor | Línea base | Sistema |
| --- | --- | --- | --- | --- | --- |
| K0 | Impacto | Reducción del riesgo con el gemelo completo (alerta + rutas) | **93 %** | 11.235 | 798 |
| K1 | Impacto | Personas fuera de riesgo gracias a las rutas | **436 personas** | 11.235 | 10.799 |
| K2 | Impacto | Reducción del riesgo por las rutas | **4 %** | 75 % | 72 % |
| K3 | Impacto | Horas de alerta en que las rutas no empeoran el riesgo | **100 %** | — | — |
| K4 | Impacto | Reducción del riesgo acumulado en toda la ventana de alerta | **21 %** | 468.624 | 372.060 |
| K5 | Decisión | Punto de activación (90 % fuera de riesgo) | **17:40** | — | 17:40 |
| K6 | Decisión | Minutos de margen para decidir que ganan las rutas | **—** | — | — |
| K7 | Decisión | Personas en riesgo evitables alertando a tiempo | **10.001 personas** | 10.799 | 798 |
| K8 | Decisión | Costo de cada minuto de demora | **142,6 personas/min** | — | — |
| K8b | Decisión | Personas fuera de riesgo alertando al detectar, con rutas | **2.861 personas** | 11.235 | 8.374 |
| K9 | Eficiencia | Personas más a salvo a los 30 min de la alerta | **20 personas** | 1.442 | 1.462 |
| K10 | Eficiencia | Personas más a salvo a los 60 min de la alerta | **192 personas** | 2.438 | 2.630 |
| K11 | Eficiencia | Reducción de la peor cola en una calle | **20 %** | 879 | 701 |
| K12 | Eficiencia | Tramos desbordados evitados | **3 tramos** | 11 | 8 |
| K13 | Eficiencia | Reducción de la exposición en la calle | **-5 %** | 123.984 | 129.794 |
| K14 | Operación | Tiempo de cómputo del reloj de decisión | **22,0 s** | — | — |
| K15 | Operación | Sectores con ruta y margen seguro | **0 %** | — | — |
| K16 | Operación | Mensajes SAE listos para enviar | **100 %** | — | — |
| K17 | Robustez | Personas fuera de riesgo gracias a las rutas, según comportamiento | **436 a 648 personas** | — | — |

**Lectura**

- **K0** Lo que pasó (alerta a las 18:37, cada uno por su cuenta: 11.235 personas en riesgo) frente a lo que propone el gemelo (alerta a las 17:40 con rutas: 798).
- **K1** Con la alerta de las 18:37, repartir rutas deja 436 personas menos en riesgo que si cada uno sale por la más rápida.
- **K2** Fracción del riesgo de la línea base que eliminan las rutas del sistema.
- **K3** En 14 de 14 horas de alerta posibles, las rutas del sistema dejan igual o menos personas en riesgo: el aporte no depende de acertar la hora.
- **K4** Área bajo el reloj de decisión: resume todas las horas de alerta en un número.
- **K5** Hora más tardía de alerta que todavía deja al 90 % fuera de riesgo con las rutas del sistema; sin ellas ninguna hora lo logra.
- **K6** Sin rutas ninguna hora de la ventana cumple la meta; con rutas sí: el margen es al menos el que queda hasta el punto de activación.
- **K7** Diferencia entre alertar a las 18:37 y a las 17:40 (la hora de menor riesgo de la ventana), ambas con rutas.
- **K8** Entre la detección (18:20) y la alerta (18:37), cada minuto sin decidir suma esta cantidad de personas en riesgo.
- **K8b** Alertar a las 18:20 (cuando ya había detección) con las rutas del sistema, frente a lo que pasó: 11.235 → 8.374 personas en riesgo.
- **K9** Personas que ya llegaron a un destino seguro 30 min después de la alerta: mide la velocidad de la evacuación, no solo el resultado final.
- **K10** Personas que ya llegaron a un destino seguro 60 min después de la alerta: mide la velocidad de la evacuación, no solo el resultado final.
- **K11** Personas acumuladas en el tramo más saturado: menos cola, menos calles colapsadas como en 2024.
- **K12** Calles donde la cola no cabe en la calle (riesgo de autos abandonados que bloquean la vía).
- **K13** Personas·minuto en tránsito: cuánto rato pasa la gente en la calle mientras avanza la amenaza.
- **K14** Barrido completo con y sin rutas: 28 simulaciones, 0,8 s por simulación en paralelo. La meta de `producto.md` es «pocos segundos» por corrida.
- **K15** 0 de 4 sectores tienen una ruta asignada con margen; el resto se marca para decisión humana.
- **K16** 4 de 4 sectores con mensaje de hasta 90 caracteres y ruta concreta.
- **K17** Rango entre los perfiles base 436, pesimista 527, optimista 648. Si el rango no cruza cero, el aporte no depende de los supuestos de comportamiento.

## aluvion_2026 · alerta 16:40 · ventana 16:00–17:00

Población modelada: 5.984 personas.

| KPI | Dimensión | Indicador | Valor | Línea base | Sistema |
| --- | --- | --- | --- | --- | --- |
| K0 | Impacto | Reducción del riesgo con el gemelo completo (alerta + rutas) | **100 %** | 2.579 | 0 |
| K1 | Impacto | Personas fuera de riesgo gracias a las rutas | **83 personas** | 2.579 | 2.496 |
| K2 | Impacto | Reducción del riesgo por las rutas | **3 %** | 43 % | 42 % |
| K3 | Impacto | Horas de alerta en que las rutas no empeoran el riesgo | **85 %** | — | — |
| K4 | Impacto | Reducción del riesgo acumulado en toda la ventana de alerta | **14 %** | 112.001 | 96.845 |
| K5 | Decisión | Punto de activación (90 % fuera de riesgo) | **16:15** | 16:05 | 16:15 |
| K6 | Decisión | Minutos de margen para decidir que ganan las rutas | **10 min** | — | — |
| K7 | Decisión | Personas en riesgo evitables alertando a tiempo | **2.496 personas** | 2.496 | 0 |
| K9 | Eficiencia | Personas más a salvo a los 30 min de la alerta | **-282 personas** | 1.872 | 1.589 |
| K10 | Eficiencia | Personas más a salvo a los 60 min de la alerta | **130 personas** | 2.419 | 2.549 |
| K11 | Eficiencia | Reducción de la peor cola en una calle | **0 %** | 553 | 553 |
| K12 | Eficiencia | Tramos desbordados evitados | **-2 tramos** | 10 | 12 |
| K13 | Eficiencia | Reducción de la exposición en la calle | **-14 %** | 46.988 | 53.687 |
| K14 | Operación | Tiempo de cómputo del reloj de decisión | **8,9 s** | — | — |
| K15 | Operación | Sectores con ruta y margen seguro | **50 %** | — | — |
| K16 | Operación | Mensajes SAE listos para enviar | **100 %** | — | — |
| K17 | Robustez | Personas fuera de riesgo gracias a las rutas, según comportamiento | **-159 a 388 personas** | — | — |

**Lectura**

- **K0** Lo que pasó (alerta a las 16:40, cada uno por su cuenta: 2.579 personas en riesgo) frente a lo que propone el gemelo (alerta a las 16:00 con rutas: 0).
- **K1** Con la alerta de las 16:40, repartir rutas deja 83 personas menos en riesgo que si cada uno sale por la más rápida.
- **K2** Fracción del riesgo de la línea base que eliminan las rutas del sistema.
- **K3** En 11 de 13 horas de alerta posibles, las rutas del sistema dejan igual o menos personas en riesgo: el aporte no depende de acertar la hora.
- **K4** Área bajo el reloj de decisión: resume todas las horas de alerta en un número.
- **K5** Hora más tardía de alerta que todavía deja al 90 % fuera de riesgo con las rutas del sistema (16:05 sin ellas).
- **K6** Cuánto más tarde se puede alertar con las rutas y cumplir la misma meta.
- **K7** Diferencia entre alertar a las 16:40 y a las 16:00 (la hora de menor riesgo de la ventana), ambas con rutas.
- **K9** Personas que ya llegaron a un destino seguro 30 min después de la alerta: mide la velocidad de la evacuación, no solo el resultado final.
- **K10** Personas que ya llegaron a un destino seguro 60 min después de la alerta: mide la velocidad de la evacuación, no solo el resultado final.
- **K11** Personas acumuladas en el tramo más saturado: menos cola, menos calles colapsadas como en 2024.
- **K12** Calles donde la cola no cabe en la calle (riesgo de autos abandonados que bloquean la vía).
- **K13** Personas·minuto en tránsito: cuánto rato pasa la gente en la calle mientras avanza la amenaza.
- **K14** Barrido completo con y sin rutas: 26 simulaciones, 0,3 s por simulación en paralelo. La meta de `producto.md` es «pocos segundos» por corrida.
- **K15** 1 de 2 sectores tienen una ruta asignada con margen; el resto se marca para decisión humana.
- **K16** 2 de 2 sectores con mensaje de hasta 90 caracteres y ruta concreta.
- **K17** Rango entre los perfiles base 83, pesimista -159, optimista 388. Si el rango no cruza cero, el aporte no depende de los supuestos de comportamiento.
