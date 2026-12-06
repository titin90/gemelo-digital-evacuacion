# Flujo A · Incendio y app

**Rama:** `flujo-a-incendio` · **Responsable:** por definir · **Plan:** [docs/plan-trabajo.md](../docs/plan-trabajo.md)

Implementa la convergencia de rutas y hace que la amenaza entre de verdad en la simulación: cierres en la app, reloj de decisión con barrido real, cierres desde isócronas, salida espontánea al ver el fuego, aviso de campamentos y comportamiento distinto por sector.

**Archivos propios:** `src/convergencia/`, `src/simulacion/simulador.py`, `src/simulacion/tramos.py`, `app/main.py`, `src/gemelo/adapter.py`, `src/amenaza/cierres.py`, `src/amenaza/llegada.py`, `scripts/cierres_desde_isocronas.py`, `scripts/contrato_cierres_goes.py`, `src/intervenciones/`. En `src/config/escenario.py` y `scenarios/ejemplo_vina_2024.json`, solo tus zonas (ver el plan).

**Recibe de otros flujos (solo datos, en la integración):** isócronas y perímetro de C1; `gemelo.json` con sectores y destinos reales de B; campamentos por sector de C4 (interfaz I5).

## Subtareas

| # | Tarea | Instrucciones | Depende de | Estado |
| --- | --- | --- | --- | --- |
| A0a | Módulos puros: ids de tramo (`tramos.py`), margen, reparto y plan del cerro (`convergencia.py`) | [A0, parte A0a](A0-convergencia.md) | — | Hecha |
| A0c | Modelo de flujo: paquetes con tiempo de viaje, capacidad compartida entre grupos, reruteo, obediencia solo con la alerta, marca de cola desbordada | [A0, parte A0c](A0-convergencia.md) | A0a | Hecha |
| A0b | Convergencia y reparto dentro del simulador; escenario; mapa de convergencia en la app | [A0, parte A0b](A0-convergencia.md) | A0a, A0c | Hecha |
| A0d *(mejora deseable)* | Espera con salidas repartidas y/o comparar con y sin convergencia. Se decide comparando con la población real | [A0d](#a0d--mejoras-deseables-de-la-convergencia) (abajo) | A0b, integración I-1 | Opcional |
| A1 | Cierres en la app, ambos sentidos, adelantar/atrasar, confianza mínima; barrido real del reloj de decisión | [T03](T03-cierres-y-reloj.md) + A1b (abajo) | A0 | Hecha |
| A2 | Isócronas → raster de llegada de 10 m → cierres por tramo | [T06](T06-isocronas-a-cierres.md) | A0 (orden) | Hecha |
| A3 | Salida antes de la alerta cuando el fuego queda a 1 km | [T07](T07-salida-espontanea.md) | A1, A2 | Hecha |
| A4 | Aviso fijo de campamentos junto al riesgo total | [T04](T04-aviso-campamentos.md) | A1 | Hecha |
| A5 | Comportamiento por sector y campamentos como subsectores (integración I-4) | [A5](A5-comportamiento-sector.md) | A3, A4, C4 | Pendiente |
| A3b *(idea)* | Salida espontánea probabilística: cada persona sale con probabilidad p(d_F), creciente al acercarse el frente del fuego (distancia d_F a su posición), en vez del umbral fijo de 1 km. Solo anotada, sin desarrollar | Por escribir | A3 | Idea |
| A6 *(opcional)* | Spillback: capacidad de almacenamiento por tramo, entrada condicionada a espacio, espera en el origen y regla anti-bloqueo (estilo MATSim). Se decide con la marca de cola desbordada y la población real | Por escribir | A0, integración I-1 | Opcional |

A0 va primero, en el orden A0a → A0c → A0b: es el núcleo del producto (modelo en [docs/modelo-matematico.md](../docs/modelo-matematico.md)) y A1 usa sus ids de tramo (`src/simulacion/tramos.py`). A6 es una mejora opcional, después de tener el modelo base funcionando. Después, A1 y A2 no comparten archivos y se pueden hacer en cualquier orden.

## A0d · Mejoras deseables de la convergencia

**Estado:** anotada, no se implementa todavía. Se decide comparando ambas opciones cuando B entregue la población real (integración I-1).

**Problema observado (2026-12-06, catálogo real, `tiempo_salida` 15–50):**

| Población por sector | Evacuación con convergencia | Sin convergencia | Simulación con / sin |
| --- | --- | --- | --- |
| 300 (provisoria) | 81 min | 81 min | 0,51 s / 0,17 s |
| 3.000 (×10) | 99 min | 90 min | 0,88 s / 0,32 s |

Con ×10, el plan reparte SW a pie 50/50 entre la principal y una alternativa más larga, y ese sector termina en 99 min en vez de 90. La causa: la espera de M1 y M3b es `d / ΣC`, como si toda la demanda pendiente llegara al cuello a la vez. En realidad la gente sale repartida en ~35 min y el cuello la va despachando, así que el modelo sobrevalora repartir por rutas más largas (y el margen M1 queda más conservador de lo necesario).

**Opción 1 · Espera con salidas repartidas.** Si el cuello empieza a despachar en `t` y el último sale en `τ̄`, la cola se vacía en `max(τ̄, t + d/ΣC)`; la espera adicional es

`espera = max(0, t + (f·d + Q)/C − τ̄)`

en M1 (`margen_ruta`) y M3b (`tiempo_conjunto`). Requiere agregar `t` al `ctx`, cambiar unas pocas líneas de `convergencia.py` y recalcular a mano los tests 1, 3, 5 y 8 de A0a. Costo de simulación: igual que hoy.

**Opción 2 · Calcular con y sin convergencia y reportar ambas.** Correr la simulación dos veces (plan del sistema y «todos por la ruta más rápida») y mostrar ambos resultados: riesgo, tiempo de evacuación y, si el plan sale peor, un aviso. Es la base de la pestaña «Escenarios lado a lado» (`docs/producto.md`, salida 4). Costo: +0,2 a 0,3 s por corrida; el barrido del reloj de decisión (~60 corridas) pasa de ~50 s a ~70 s con ×10.

Las dos no se excluyen: la 1 mejora el plan y la 2 lo audita.

## A1b · Datos por caso en la app (junto con A1)

Interfaz I3 del plan: cada caso tiene su carpeta de datos.

- En `app/main.py`, cambia `ESCENARIOS_DISPONIBLES` a `["ejemplo_vina_2024", "aluvion_2026"]`, los nombres de los archivos de `scenarios/`, sin tilde.
- Agrega `DATA_DIR_CASO = {'vina_2024': 'data', 'incendio_2024': 'data', 'aluvion_2026': 'data/aluvion_2026'}` en **`src/gemelo/adapter.py`** (no en la app: los tests no pueden importar `streamlit`). La app lo importa y carga el gemelo, el catálogo y los cierres desde `REPO_ROOT / DATA_DIR_CASO[escenario.caso]` (con `cargar_gemelo(data_dir)` y `cargar_catalogo(data_dir)`).
- `ruta_cierres(caso, data_dir)` (T03) recibe esa carpeta.
- Si la carpeta del caso no tiene `gemelo.json`, la app muestra `st.info("Faltan los datos del caso <caso> en <carpeta>: ver data/README.md")` y no se cae.
- El mapa se centra en el centro del bbox de `gemelo.json` y no en las coordenadas fijas de El Olivar.
- Test (número 7 de T03, en `tests/test_cierres.py`): `DATA_DIR_CASO` cubre los casos de todos los JSON de `scenarios/` (lee el campo `caso` de cada uno, excepto los de `scenarios/comportamiento/`).

## A5 · Comportamiento por sector y campamentos

La especificación completa está en [A5-comportamiento-sector.md](A5-comportamiento-sector.md). Reemplaza la versión anterior de esta sección: agrega `sector_rutas` en el simulador para que los subsectores usen las rutas, los destinos y el plan del padre, hereda la llegada del fuego (A3), lee la fuente de población del gemelo y comparte la traducción de comportamiento con `parametros_simulacion`.

## Al terminar el flujo

- [ ] Todos los tests en verde después de `git merge origin/main`.
- [ ] La app corre sin datos (avisos) y con los datos sintéticos de los tests.
- [ ] PR `flujo-a-incendio → main` revisado por otra persona.
- [ ] Integración I-2 e I-4 del plan.
