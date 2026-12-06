# A0 · Convergencia de rutas

**Flujo:** A (A0, primera del flujo) · **Depende de:** nada · **Tamaño:** grande

## Contexto

Es el componente 4 de `docs/producto.md` («Convergencia de rutas») y el núcleo del «mapa de convergencia». Hoy no existe: `src/convergencia/` está vacío. El simulador asigna a cada grupo que obedece la **primera ruta del catálogo** de su sector, una sola vez, al iniciar (`src/simulacion/simulador.py::_ruta_asignada`), y no la revisa cuando la amenaza avanza.

Lo que se pide: a cada minuto simulado, calcular el margen de cada ruta frente a los cierres pronosticados, descartar las que quedan bajo el umbral, elegir una ruta por sector y modo sin que se crucen, mantener la asignación con histéresis y marcar los sectores sin rutas para decisión humana. Los grupos que obedecen salen por la ruta asignada en el minuto en que salen.

### Interpretación de los pasos 3 y 4 de la especificación

El catálogo guarda las rutas por par (sector, destino): la ruta de un sector no sirve para otro. Por eso, para la hackatón, el «plan del cerro» es **una ruta por sector y modo**, elegida entre las candidatas de ese sector que sobreviven, con este orden de prioridad:

1. **Menos tramos compartidos** entre las rutas de sectores distintos. Lo ideal es cero: «sin cruzar la ruta de otro sector».
2. **Mayor margen mínimo** entre los sectores del plan.
3. En empate, **mayor capacidad** total (suma de las capacidades de cuello).

`convergencia.rutas_plan` (3) limita cuántas candidatas por sector entran a la búsqueda: las 3 de mayor margen. Con 4 sectores son a lo sumo 3⁴ = 81 combinaciones por modo y por minuto. No se reparte un sector entre varias rutas. Si el equipo define otra interpretación, se cambia en `plan_del_cerro`.

## Archivos

- Crear: `src/simulacion/tramos.py`, `src/convergencia/convergencia.py`, `tests/test_convergencia.py`
- Modificar: `src/simulacion/simulador.py`, `src/config/escenario.py` (solo `_defaults_convergencia` y `parametros_simulacion`), `app/main.py` (solo la pestaña «Mapa de convergencia»)

## Qué hacer

### 1. `src/simulacion/tramos.py` (ids de tramo, compartidos)

Mueve aquí `_parse_edge_id` del simulador como `parse_edge_id` (misma lógica) y agrega:

```python
def tramo_id(desde, hasta, key=0) -> str          # 'desde-hasta-key'
def par(edge_id) -> frozenset                     # frozenset((str(u), str(v))): ambos sentidos
```

En `simulador.py`, `_parse_edge_id` queda como alias (`_parse_edge_id = parse_edge_id`) para no romper los tests existentes. A1 (T03) usará `par` de este módulo.

### 2. `src/convergencia/convergencia.py`

Módulo puro: sin `streamlit` ni `osmnx`. Recibe funciones para capacidad y tiempo, así no depende del simulador.

```python
INF = float('inf')

def margen_ruta(tramos, tiempo_min, cierre_min, t_salida_ultimo, demanda, capacidad_cuello) -> float
```

- `tramos`: lista de ids `u-v-k` en orden.
- `tiempo_min[e]`: minutos a flujo libre de cada tramo.
- `cierre_min`: `{par: minuto de cierre desde la alerta}` (por pares, ambos sentidos).
- `capacidad_cuello` en personas/min.
- Para cada tramo `i`: `hora_paso_i = t_salida_ultimo + T_i + cola`, donde `T_i` es la suma de los tiempos de los tramos `0 .. i-1` (el momento de **entrar** al tramo `i`) y `cola = demanda / capacidad_cuello` (`INF` si la capacidad es 0).
- `margen_i = cierre_min[par(tramo_i)] − hora_paso_i`; un tramo sin cierre tiene margen `INF`.
- Devuelve el mínimo sobre los tramos (paso 1 de la especificación).

```python
def evaluar(rutas, ctx) -> dict        # {ruta_id: margen}
```

- `ctx` es un dict con: `t` (minuto actual), `tiempo_fn(edge, modo)`, `capacidad_fn(edge, modo)`, `cierre_min`, `demanda` (`{(sector, modo): personas pendientes}`), `t_salida_ultimo` (`{(sector, modo): minuto}`) y `colas` (`{edge: personas en cola ahora}`).
- La demanda de cada ruta es la de su `(sector, modo)` más la mayor cola actual entre sus tramos.
- La capacidad del cuello es el mínimo de `capacidad_fn` sobre sus tramos.
- Cada ruta trae `'tramos_ids'` (lista de ids `u-v-k`), `'sector'` y `'modo'`.

```python
def plan_del_cerro(candidatas, margenes, umbral, rutas_plan=3, capacidad_ruta=None,
                   previo=None, histeresis=True) -> dict
```

- `candidatas`: `{(sector, modo): [ruta, ...]}`.
- **Descarte** (paso 2): sale toda ruta con `margen < umbral`.
- **Histéresis** (paso 5): si `histeresis` es verdadero y la ruta de `previo[(sector, modo)]` sigue con `margen ≥ umbral`, se mantiene fija y el resto de los sectores se optimiza alrededor de ella.
- **Búsqueda** (pasos 3 y 4): producto de las `rutas_plan` mejores candidatas de cada `(sector, modo)` libre, con el orden de prioridad de la interpretación de arriba. Los tramos compartidos se cuentan por `par` y solo entre sectores distintos del mismo modo.
- **Sin rutas** (paso 6): una clave sin candidatas queda con `None`.
- Devuelve `{'asignacion': {(sector, modo): ruta_id | None}, 'descartadas': [ids], 'decision_humana': [(sector, modo)], 'tramos_compartidos': int}`.

### 3. `src/simulacion/simulador.py`

- `DEFAULT_PARAMS` gana `'convergencia': {'activa': True, 'umbral_margen': 10, 'rutas_plan': 3, 'histeresis': True, 'cada_min': 1}`. Si `parametros['convergencia']` viene incompleto, se mezcla con estos valores por defecto.
- En `Simulador.__init__`: un dict `self.cierre_min = {par(edge): minutos}` a partir de `self.cierres`. Si un par tiene varios cierres, gana el más temprano. Son los cierres **pronosticados**: el contrato completo, conocido desde el inicio.
- Prepara una vez, para cada ruta del catálogo, `ruta['tramos_ids'] = _tramos_de(grafo_del_modo, ruta)`.
- En `simular`, antes de mover los grupos en cada paso (cada `cada_min` minutos), si la convergencia está activa:
  - `demanda[(sector, modo)]`: suma de `tamano` de los grupos que todavía no salen, más las personas en tramos de los grupos en ruta. No cuentan los que no salen nunca (`tiempo_salida == inf`).
  - `t_salida_ultimo[(sector, modo)]`: el mayor `tiempo_salida` finito entre los grupos de esa clave que no han salido; si todos salieron, `t`.
  - `colas`: suma de `people_in_edge` por tramo entre todos los grupos.
  - Llama a `evaluar` y a `plan_del_cerro`, pasando como `previo` la asignación anterior. Guarda la asignación vigente en `self.asignacion`.
  - Registra en `historial` un dict por paso: `{'t', 'asignacion': {'sector|modo': ruta_id | None}, 'descartadas', 'decision_humana': ['sector|modo'], 'margenes': {ruta_id: margen redondeado a 0,1, o None si es inf}}`.
- Al salir un grupo que obedece (`_mover_grupo`, rama `not g.departed`), si la convergencia está activa y `self.asignacion[(g.sector, g.modo)]` existe, `g.ruta_id` pasa a esa ruta **antes** de armar sus tramos. Si la asignación es `None`, el grupo conserva su ruta (el sector queda marcado para decisión humana).
- Los grupos que no obedecen, los que ya van en ruta y la lógica de reruteo por tramo cerrado no cambian.
- El resultado de `simular` agrega `'convergencia': historial` (lista vacía si está desactivada).
- Con `'convergencia': {'activa': False}`, el comportamiento es **idéntico** al actual.

### 4. `src/config/escenario.py`

- `_defaults_convergencia` agrega `"activa": True` y `"cada_min": 1`.
- `parametros_simulacion` agrega `"convergencia": {"activa", "umbral_margen" (de umbral_margen_min), "rutas_plan", "histeresis", "cada_min"}`.
- Como la convergencia ahora usa `umbral_margen` desde ese dict, quita la clave suelta `"umbral_margen"` de `parametros_simulacion` y de `DEFAULT_PARAMS`. Antes, búscala con `grep -rn umbral_margen src app tests` y ajusta los usos.

### 5. `app/main.py`, pestaña «Mapa de convergencia»

- Si hay resultado, toma del `historial` el paso más cercano a la hora del slider. El slider se mide desde las 17:40: conviértelo a minutos desde la alerta con `escenario.hora_alerta`.
- Dibuja en el mapa folium, con las coordenadas `y`/`x` de los nodos del grafo de cada modo:
  - las rutas asignadas, en verde, con un tooltip que diga sector, modo y margen;
  - las descartadas, en gris punteado.
- Debajo del mapa, una tabla (`st.dataframe`) con sector, modo, ruta asignada y margen. Los sectores en `decision_humana` llevan la marca «Decisión humana: refugio o destino alternativo».
- Sin resultado, el mapa queda como hoy.

## Tests (`tests/test_convergencia.py`)

Calculados a mano: úsalos tal cual.

1. **Margen.** Tramos `a` (5 min) y `b` (3 min); `b` cierra en el minuto 30; `t_salida_ultimo = 10`; `demanda = 100`; `capacidad_cuello = 20` → `cola = 5`, `hora_paso_b = 10 + 5 + 5 = 20`, margen **10**. Sin cierres, el margen es `inf`.
2. **Descarte.** Con `umbral = 10`, una ruta de margen 10 se conserva y una de 9,9 se descarta.
3. **Sin cruces antes que margen.** S1 tiene `r1a` (margen 50, usa el tramo X) y `r1b` (margen 30, sin X); S2 tiene `r2a` (margen 40, usa X) y `r2b` (margen 20). El plan elige `(r1b, r2a)`: cero tramos compartidos y margen mínimo 30.
4. **Empate.** Dos combinaciones sin cruces con el mismo margen mínimo: gana la de mayor capacidad total.
5. **Histéresis.** `previo` asigna `r1b` a S1, que sigue con margen ≥ umbral, y aparece una mejor. Con `histeresis=True` se mantiene `r1b`; con `False`, cambia.
6. **Sin rutas.** Un sector con todas sus rutas bajo el umbral queda con `None` y aparece en `decision_humana`.
7. **Integración.** Con `_grafo_pequeno`, `_catalogo_pequeno` y `_parametros` de `tests/test_simulacion.py`, y el cierre `{'edge': 'sector-destino-0', 'closes_at': 15}`: los grupos de auto que obedecen terminan con `ruta_id == 'r_auto_alt'` y `resultado['convergencia']` no está vacío. Con `'convergencia': {'activa': False}` vuelven a `r_auto` y `resultado['convergencia'] == []`.
8. `par('1-2-0') == par('2-1-0')` y `tramo_id(1, 2, 0) == '1-2-0'`.

## Criterios de aceptación

- [ ] `src/convergencia/convergencia.py` no importa `streamlit`, `osmnx` ni el simulador.
- [ ] Los 17 tests existentes pasan sin modificarlos (la convergencia queda activa por defecto).
- [ ] Con `'convergencia': {'activa': False}`, las rutas asignadas son las mismas de antes (test 7).
- [ ] El historial por minuto trae asignación, descartadas, decisión humana y márgenes.
- [ ] El mapa de convergencia dibuja las rutas asignadas y descartadas en el minuto del slider.
- [ ] Todos los tests pasan; `python3 -m py_compile app/main.py` no da error.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q
```
