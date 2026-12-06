# A0 · Convergencia de rutas y modelo de flujo

**Flujo:** A (A0, primera del flujo) · **Depende de:** nada · **Tamaño:** grande, en tres partes que se lanzan y commitean por separado, en este orden:

| Parte | Qué | Archivos principales |
| --- | --- | --- |
| **A0a** | Módulos puros: ids de tramo y convergencia (margen, reparto, plan del cerro) | `src/simulacion/tramos.py`, `src/convergencia/convergencia.py` |
| **A0c** | Modelo de flujo del simulador: paquetes, tiempo de viaje y capacidad compartida | `src/simulacion/simulador.py` |
| **A0b** | Convergencia dentro del simulador, escenario y mapa de la app | `src/simulacion/simulador.py`, `src/config/escenario.py`, `app/main.py` |

```bash
tools/inkling/run_tarea.sh tareas/A0-convergencia.md "Haz solo la parte A0a."
tools/inkling/run_tarea.sh tareas/A0-convergencia.md "Haz solo la parte A0c. A0a ya está hecha."
tools/inkling/run_tarea.sh tareas/A0-convergencia.md "Haz solo la parte A0b. A0a y A0c ya están hechas."
```

El modelo completo, con variables y ecuaciones, está en [docs/modelo-matematico.md](../docs/modelo-matematico.md). Esta tarea lo implementa; si algo no calza, manda el documento.

## Contexto

Es el componente 4 de `docs/producto.md` («Convergencia de rutas»), el núcleo del producto. Hoy tiene tres problemas:

1. **No hay convergencia.** `src/convergencia/` está vacío. El simulador asigna a cada grupo que obedece la primera ruta del catálogo, una sola vez (`_ruta_asignada`), y no reacciona a la amenaza.
2. **La capacidad no se comparte.** En `_mover_grupo` cada grupo despacha `min(capacidad, personas)` por tramo como si estuviera solo en la calle. Las mismas 20.000 personas saliendo juntas tardan 125 min si van en 1 grupo, 13 min en 10 grupos y 4 min en 40. Los atascos se subestiman en un factor cercano al número de grupos.
3. **El tiempo de viaje no existe.** La gente avanza exactamente un tramo por minuto, sin importar su largo: una ruta de auto de 670 m y 12 tramos (80 s a flujo libre) toma 12 min.

`docs/producto.md` pide además **repartir la población de cada sector entre varias rutas según su capacidad** (paso 4 de la convergencia; fila 5 de supuestos: «damos rutas y además repartimos el flujo»). Esta tarea lo implementa.

## Supuestos que esta tarea declara

- **Modelo de cola puntual** (sección 3 del modelo): cada tramo tiene tiempo de viaje a flujo libre y capacidad de salida. La cola no ocupa espacio: no bloquea el tramo de atrás (sin *spillback*).
- **Margen conservador:** se calcula para el último grupo del sector que todavía no sale.
- **Cierres pronosticados = contrato completo**, conocido desde el minuto 0.
- **La demanda de una ruta es la de su propio sector y modo**, más la gente que ya está en sus tramos. Los cruces entre sectores se penalizan aparte.
- **Destino cerrado:** el contrato solo cierra tramos. Un destino queda cerrado cuando se cierran los tramos que llegan a él, y eso ya baja el margen de las rutas que terminan ahí. No hay cierres de destino aparte.
- **Capacidad de los destinos:** no se modela en A0.

---

# Parte A0a · Módulos puros

## Archivos (A0a)

- Crear: `src/simulacion/tramos.py`, `src/convergencia/convergencia.py`, `tests/test_convergencia.py`

No modifiques ningún otro archivo en esta parte.

## Qué hacer (A0a)

### 1. `src/simulacion/tramos.py`

Copia `_parse_edge_id` de `src/simulacion/simulador.py` como `parse_edge_id`, con la misma lógica, y agrega:

```python
def tramo_id(desde, hasta, key=0) -> str          # f'{desde}-{hasta}-{key}'
def par(edge_id) -> frozenset                     # frozenset((str(u), str(v))) con u, v de parse_edge_id: ambos sentidos
```

### 2. `src/convergencia/convergencia.py`

Módulo puro: solo `math` e `itertools`, y `par` de `src.simulacion.tramos`. Sin `streamlit`, `osmnx`, `networkx` ni el simulador.

Una **ruta de convergencia** es un dict:

| Clave | Tipo | Qué es |
| --- | --- | --- |
| `id` | str | id de la ruta en el catálogo |
| `sector` | str | sector de origen |
| `modo` | str | `'auto'` o `'pie'` |
| `tramos_ids` | list[str] | ids `u-v-k` en orden |
| `tiempos` | list[float] | minutos a flujo libre de cada tramo, en el mismo orden |
| `capacidad` | float | personas/min del cuello (mínimo sobre sus tramos) |

El **contexto** `ctx` es un dict con:

| Clave | Qué es |
| --- | --- |
| `cierre_min` | `{par: minuto de cierre desde la alerta}` |
| `demanda` | `{(sector, modo): personas que aún no salen}` |
| `t_salida_ultimo` | `{(sector, modo): minuto de salida del último que aún no sale}` |
| `ocupacion` | `{(edge_id, modo): personas en el tramo ahora}` (todos los sectores, solo ese modo) |

Funciones:

```python
INF = float('inf')

def margen_ruta(ruta, ctx, fraccion=1.0) -> float
```

Ecuación (M1) del modelo. Con `k = (ruta['sector'], ruta['modo'])`, `C = ruta['capacidad']` y `Q = max(ctx['ocupacion'].get((e, ruta['modo']), 0) for e in tramos_ids)` (0 si no hay tramos):

- `espera = (fraccion * ctx['demanda'].get(k, 0) + Q) / C`; si `C <= 0`, `espera = INF`.
- Para cada tramo `i`: `paso_i = ctx['t_salida_ultimo'].get(k, 0) + sum(tiempos[:i]) + espera`.
- `margen_i = ctx['cierre_min'][par(tramos_ids[i])] − paso_i`; si el par no tiene cierre, `margen_i = INF`.
- Devuelve `min(margen_i)`, o `INF` si la ruta no tiene tramos. Si `espera` es `INF` y algún tramo tiene cierre, devuelve `-INF`.

```python
def reparto(rutas) -> dict          # {ruta_id: fraccion}
```

Ecuación (M2): fracción proporcional a la capacidad, `C_r / sum(C)`. Si la suma es 0, partes iguales.

```python
def margen_conjunto(rutas, ctx) -> float
```

El mínimo de `margen_ruta(r, ctx, fraccion_r)` sobre las rutas del conjunto, con las fracciones de `reparto(rutas)`.

```python
def tiempo_conjunto(rutas, ctx) -> float
```

Ecuación (M3b): `max` sobre las rutas del conjunto de `sum(tiempos) + (fraccion × demanda + Q) / capacidad`, con las fracciones de `reparto(rutas)` y `Q` como en `margen_ruta`. `INF` si alguna capacidad es ≤ 0; `INF` si el conjunto está vacío.

```python
def plan_del_cerro(candidatas, ctx, umbral, rutas_plan=3, previo=None, histeresis=True) -> dict
```

- `candidatas`: `{(sector, modo): [ruta, ...]}` en el orden del catálogo.
- **Descarte** (paso 2): sale la ruta con `margen_ruta(r, ctx, 0.0) < umbral`. Con fracción 0 se mide si la ruta sirve aunque no se le mande nadie más.
- **Conjuntos por clave:** toma las `rutas_plan` sobrevivientes de mayor `margen_ruta(r, ctx, 0.0)` (en empate, la que va antes en el catálogo). Forma todos sus subconjuntos no vacíos, conservando el orden de catálogo dentro de cada uno. Un conjunto es **factible** si `margen_conjunto ≥ umbral`. Ordena los factibles por:
  1. `floor(margen_conjunto)` descendente (`INF` queda `INF`);
  2. `tiempo_conjunto` ascendente;
  3. menos rutas;
  4. orden de generación (`itertools.combinations` por tamaño creciente).
  
  Se queda con los primeros `rutas_plan` conjuntos. Una clave sin conjuntos factibles va a `decision_humana` (paso 6) y queda con `{ruta de mayor margen(0): 1.0}`; solo queda en `None` si todas sus rutas tienen margen −inf.
- **Histéresis** (paso 5): si `histeresis` es verdadero y el conjunto de `previo[clave]` (lista de ids) sigue siendo factible con las rutas actuales, ese conjunto queda **fijo**: es la única opción de la clave. Si alguna de sus rutas fue descartada o el conjunto dejó de ser factible, la clave se optimiza de nuevo.
- **Plan** (pasos 3 y 4): por cada modo por separado, recorre el producto (`itertools.product`) de las opciones de todas las claves del modo que tengan opciones. Gana la combinación mejor según:
  1. mayor `floor` del mínimo de `margen_conjunto` entre las claves (`INF` si todas son `INF`);
  2. menos **tramos compartidos**: cantidad de `par` distintos que aparecen en rutas de al menos dos sectores distintos;
  3. menor suma de `tiempo_conjunto` de las opciones elegidas;
  4. la que aparece primero en el producto.
- Devuelve:

```python
{'asignacion': {(sector, modo): {ruta_id: fraccion} | None},   # todas las claves de candidatas
 'margenes': {ruta_id: margen},          # margen_ruta con la fracción asignada; 0.0 para las no asignadas
 'descartadas': [ruta_id, ...],          # en orden de candidatas
 'decision_humana': [(sector, modo), ...],
 'tramos_compartidos': int}              # suma sobre los modos
```

## Tests (A0a, en `tests/test_convergencia.py`)

Ayudantes:

```python
def _r(id, sector, tramos=(), tiempos=None, capacidad=10.0, modo='auto'):
    return {'id': id, 'sector': sector, 'modo': modo, 'tramos_ids': list(tramos),
            'tiempos': list(tiempos) if tiempos else [1.0] * len(tramos), 'capacidad': capacidad}

def _ctx(cierres=None, demanda=None, ultimo=None, ocupacion=None):
    return {'cierre_min': {par(e): m for e, m in (cierres or {}).items()},
            'demanda': demanda or {}, 't_salida_ultimo': ultimo or {}, 'ocupacion': ocupacion or {}}
```

En los tests de `plan_del_cerro`, `umbral = 10`. Valores calculados a mano; úsalos tal cual.

1. **Margen.** `r = _r('r', 'S1', ['a-b-0', 'b-c-0'], [5, 3], capacidad=20)`, `ctx = _ctx({'b-c-0': 30}, {('S1','auto'): 60}, {('S1','auto'): 10}, {('a-b-0', 'auto'): 40})`. Espera `(60 + 40) / 20 = 5`; paso por `b-c-0` = `10 + 5 + 5 = 20`; `margen_ruta(r, ctx) == 10`. Con `fraccion=0.5`: espera `(30 + 40) / 20 = 3,5`, margen **11,5**. Sin cierres: `inf`. Con `capacidad=0`: `-inf`.
2. **Reparto.** Capacidades 30 y 10 → `{'r1': 0.75, 'r2': 0.25}`. Capacidades 0 y 0 → `0.5` cada una.
3. **Repartir mejora el margen.** S1 con dos rutas de un tramo, `tiempos=[2]`, `capacidad=10`: `r1` `['a-x-0']` y `r2` `['a-y-0']`, ambos tramos con cierre en 40; demanda 200, último sale en 0. Solo `r1`: espera 20, margen `40 − 20 = 20`. Con ambas: fracción 0,5, espera 10, margen **30**. `plan_del_cerro` asigna `{'r1': 0.5, 'r2': 0.5}`.
4. **Descarte.** S1 con `r1` (`['a-x-0']`, cierre 5) y `r2` (`['a-y-0']`, sin cierre), demanda 0: `r1` tiene margen 5 y se descarta; asignación `{'r2': 1.0}`, `descartadas == ['r1']`.
5. **No factible → decisión humana.** S1 con `r1` (`['a-x-0']`, `capacidad=1`, cierre 40), demanda 100, último en 0. Con fracción 0 el margen es 40 (sobrevive: en una ruta de un tramo, `T_0 = 0`); con fracción 1, espera 100 y margen −60 (no factible). Resultado: `asignacion[('S1','auto')] == {'r1': 1.0}`, `decision_humana == [('S1','auto')]`, `descartadas == []`.
6. **Margen antes que cruces.** Sin demanda, `capacidad=10`, `rutas_plan=3`. `cierres = {'x-y-0': 51, 'r-s-0': 41}`. S1: `r1a` (`['x-y-0']`). S2: `r2a` (`['y-x-0']`: mismo par que `x-y-0`, cierre 51) y `r2b` (`['r-s-0']`). Márgenes: 51, 51 y 41. Opciones de S2: `{r2a}` (51), `{r2a, r2b}` (41, cap 20), `{r2b}` (41, cap 10). Combinaciones con `{r1a}`: con `{r2a}`, mínimo 51 y 1 cruce; con las otras, 41. Gana `{'r2a': 1.0}` aunque cruce: `tramos_compartidos == 1`.
7. **Cruces antes que tiempo.** Igual que el 6 pero sin cierres (todo `inf`) y sin demanda: todas las opciones tienen tiempo 1. Opciones de S2 en orden (menos rutas primero): `{r2a}`, `{r2b}`, `{r2a, r2b}`. Combinaciones: `{r2a}` cruza, `{r2b}` no cruza, `{r2a, r2b}` cruza. Gana `{'r2b': 1.0}`, `tramos_compartidos == 0`.
8. **Repartir solo si acorta.** Sin cierres, `rutas_plan=2`. S1: `r1a` (`['a-b-0']`, `tiempos=[1]`, capacidad 10) y `r1b` (`['c-d-0']`, `tiempos=[3]`, capacidad 10). Con demanda 100: `tiempo_conjunto` de `{r1a}` = 1 + 100/10 = 11, de `{r1b}` = 13 y de `{r1a, r1b}` = max(1 + 5, 3 + 5) = 8 → gana `{'r1a': 0.5, 'r1b': 0.5}`. Con demanda 10: `{r1a}` = 2 y `{r1a, r1b}` = max(1,5; 3,5) = 3,5 → gana `{'r1a': 1.0}`. Sin demanda: `{'r1a': 1.0}`.
9. **Histéresis.** Sin demanda, `rutas_plan=1`. S1: `r1a` (`['a-x-0']`, sin cierre) y `r1b` (`['a-y-0']`, cierre 30); `previo = {('S1','auto'): ['r1b']}`. Con `histeresis=True` queda `{'r1b': 1.0}` (margen 30 ≥ 10). Con `False`, `{'r1a': 1.0}` (`inf`). Con el cierre de `r1b` en 5 y `histeresis=True`, `{'r1a': 1.0}`.
10. **Modos por separado.** S1 auto `r1a` (`['x-y-0']`) y S2 pie `r2p` (`['x-y-0']`, `modo='pie'`), sin cierres: se asignan ambas y `tramos_compartidos == 0`.
11. **Ids.** `par('1-2-0') == par('2-1-0')`, `tramo_id(1, 2, 0) == '1-2-0'`, `parse_edge_id('1-2-0') == (1, 2, 0)`.

## Criterios de aceptación (A0a)

- [ ] `grep -nE "import (streamlit|osmnx|networkx)|simulador" src/convergencia/convergencia.py` no devuelve nada.
- [ ] `git status`: solo los tres archivos nuevos.
- [ ] Los 17 tests existentes y los 11 nuevos pasan.

## Comando de prueba (A0a)

```bash
uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q
```

---

# Parte A0c · Modelo de flujo del simulador

**Depende de:** A0a commiteada (usa `tramos.py`). Implementa la sección 3 de `docs/modelo-matematico.md`. **No** incluye la convergencia (eso es A0b): los grupos que obedecen siguen saliendo por la primera ruta del catálogo, y los que no, por la más rápida.

## Archivos (A0c)

- Modificar: `src/simulacion/simulador.py`
- Crear: `tests/test_flujo.py`

## Qué hacer (A0c)

### 1. Ids y cierres

- Importa `parse_edge_id`, `par` y `tramo_id` de `src.simulacion.tramos`. Deja `_parse_edge_id = parse_edge_id` como alias (los tests existentes lo importan) y borra su cuerpo.
- En `__init__`: `self.cierre_min = {par(edge): minutos}` desde `self.cierres`; si un par tiene varios cierres, gana el más temprano.
- Método `_cerrado(self, edge, t) -> bool`: `t >= self.cierre_min.get(par(edge), inf)`. Es la **única** forma de preguntar si un tramo está cerrado: cierra ambos sentidos (interfaz I1).

### 2. Precálculo (en `__init__`, sin modificar los dicts del catálogo)

- `self._tramos[ruta_id]`: `_tramos_de(grafo del modo, ruta)`.
- `self._T[(edge, modo)]`: `_tiempo_tramo(edge, modo)`, y `self._C[(edge, modo)]`: `_capacidad(edge, modo)`. Rellena en forma perezosa con un método `_t(edge, modo)` y `_c(edge, modo)` que consulta el dict y, si falta, calcula y guarda.
- `self._destinos[(sector, modo)]`: conjunto de nodos finales (el `v` del último tramo) de las rutas del catálogo de esa clave.

### 3. Paquetes

Reemplaza el movimiento por grupo con **paquetes**: porciones de un grupo que viajan juntas. Agrega:

```python
@dataclass
class Paquete:
    grupo: int          # índice del grupo en la lista de grupos
    personas: float
    camino: list        # ids de tramo que faltan, el primero es el tramo actual
    listo: float        # minuto en que puede salir del tramo actual (entrada + tiempo libre)
    seq: int            # orden de creación, para desempatar
```

El `Grupo` conserva sus campos de resultado (`at_destino`, `at_risk`, `fin_t`, `departed`, `ruta_id`). `people_in_edge` y `segments` dejan de usarse para mover: borra esos campos y `_mover_grupo`, `_colocar_pre_alerta` y `_ruta_abierta_mas_cercana`.

### 3b. Grupos (D2 y D3 del modelo)

Reordena `_inicializar_grupos` para que la obediencia se aplique **solo a quienes salen con la alerta**. Hoy se divide primero por obediencia y después por momento de salida, así que una parte de quienes salen antes de la alerta «obedece» y sale por `rutas[0]` sin que exista todavía una ruta asignada. Por cada sector y modo:

1. `pre = pop_modo * pct_sale_antes`: **un** grupo con `obedece_ruta=False`, `tiempo_salida = -rng.uniform(5, 30)` y la ruta más rápida (`_ruta_asignada(sector, modo, False)`).
2. `al = pop_modo * (1 - pct_sale_antes - pct_no_sale)`: para `obedece` en `(True, False)` con `al * pct_obedece` y `al * (1 - pct_obedece)`, las cohortes de `_tiempos_salida` como hoy, con `_ruta_asignada(sector, modo, obedece)`.
3. `no_sale = pop_modo * pct_no_sale`: **un** grupo con `obedece_ruta=False`, `tiempo_salida = inf` y sin ruta (`ruta_id=''`).

Omite los grupos de tamaño 0 **sin sacar números de `rng`** para ellos. Conserva el orden de uso de `rng`: primero `pre`, luego las cohortes de obedecen y luego las de no obedecen, por cada modo (auto, luego pie).

### 4. Reloj

- `t0 = min(0, floor(min(tiempo_salida finito de los grupos)))`; la simulación va de `t0` a `duracion` en pasos de `paso`. Así quien sale antes de la alerta se simula desde su salida real (ya no hace falta `_colocar_pre_alerta`).
- Los minutos siguen contados desde la alerta (los cierres también).

### 5. Un paso `[t, t + paso)`, en este orden

1. **Cierres.** Todo paquete cuyo tramo actual `_cerrado(e, t)`: sus personas pasan a `at_risk` de su grupo y el paquete se elimina. (R1 del modelo.)
2. **Salidas.** Cada grupo con `departed == False`, `tiempo_salida` finito y `tiempo_salida < t + paso`: `departed = True` y se llama a `_entrar(grupo, camino de su ruta, a=max(tiempo_salida, t0), personas=tamano, t=t)`. Si el grupo no tiene ruta, sus personas pasan a `at_risk`.
3. **Presupuesto.** `B[e] = _c(e, modo) * paso` para cada tramo con paquetes (dict nuevo en cada paso; la clave es `(edge, modo)`).
4. **Movimiento.** Un `heapq` con `(listo, seq, paquete)` de todos los paquetes con `listo < t + paso`. Mientras el heap no esté vacío, saca el primero:
   - `e = camino[0]`; si `B[(e, modo)] <= 0`, el paquete queda donde está (sigue en la lista) y se pasa al siguiente.
   - `q = min(personas, B)`; `B -= q`. Si `q < personas`, el resto se queda en `e` con el mismo `listo` y `seq` (FIFO).
   - `x = max(listo, t)`: minuto en que esas `q` personas salen de `e`.
   - Si `e` era el último tramo: `at_destino += q` del grupo y `fin_t = x` cuando el grupo completa `at_destino + at_risk >= tamano − 1e-6`.
   - Si no: `_entrar(grupo, camino[1:], a=x, personas=q, t=t)`; si el paquete nuevo tiene `listo < t + paso`, se empuja al heap (puede avanzar más de un tramo en el mismo paso).
5. **Ocupación.** `n[e] = suma de personas` de los paquetes en `e`; actualiza `colas_por_tramo[e] = max(...)`.

`_entrar(grupo, camino, a, personas, t)` (R2 y R3 del modelo):
- Si algún tramo de `camino` está `_cerrado(·, t)`, **reruta** desde el nodo `v` donde está (el `u` de `camino[0]`):
  1. entre las rutas del catálogo de su `(sector, modo)`, las que pasan por `v` como inicio de algún tramo y cuyo resto desde `v` no tiene tramos cerrados: toma la de menor suma de `_t` en ese resto, y `camino` = ese resto;
  2. si no hay, el camino más rápido (`nx.shortest_path`, peso `'time'`) en el grafo del modo sin los tramos cerrados (`nx.subgraph_view` con `filter_edge`), desde `v` hasta el más cercano de `self._destinos[(sector, modo)]`. Convierte el camino a ids con `tramo_id(u, v, k)`, con `k` la clave de menor `time` si el grafo es multigrafo y `0` si no;
  3. si tampoco hay, las personas pasan a `at_risk` (quedan atrapadas) y no se crea paquete.
- Crea `Paquete(grupo, personas, camino, listo=a + _t(camino[0], modo), seq=siguiente)` y agrégalo a la lista de paquetes.

### 6. Resultado

Las claves actuales se mantienen, con estos cambios de cálculo:
- `personas_pendientes_por_sector`: personas en paquetes al final + grupos que no salieron con `tiempo_salida` finito.
- `colas_por_tramo`: máximo en el tiempo de `n[e]` (todos los grupos juntos). `colas_finales_por_tramo`: `n[e]` al final.
- `tiempo_evacuacion`: el mayor `fin_t`, o `duracion` si algún grupo no terminó.
- Agrega `'balance_por_sector'`: `{sector: evacuadas + en riesgo + pendientes + no salieron}`. Debe igualar la población presente del sector (ecuación C1).
- Agrega `'desbordes_por_tramo'` (marca «cola desbordada», F8 del modelo): el modelo de cola puntual no limita cuánta gente cabe en un tramo, así que se reporta dónde se excede. Por cada `(edge, modo)` con paquetes:
  - almacenamiento `S = largo × pistas / m_por_persona`, con `largo` y `pistas` de `_highway_of` (en `pie`, `pistas = 1`) y `m_por_persona = p['almacenamiento_m_por_persona'][modo]`;
  - nuevo parámetro en `DEFAULT_PARAMS`: `'almacenamiento_m_por_persona': {'auto': 3.0, 'pie': 0.25}` con el comentario `# metros de tramo por persona en cola; a calibrar (auto: 7,5 m por vehículo / 2,5 personas; pie: 4 personas/m² en 1 m de ancho)`;
  - la cola de un tramo es la gente de los paquetes con `listo < t + paso` que siguen en él al final del paso 4 (ya lo recorrieron pero no salieron por falta de capacidad); quien va pasando no cuenta;
  - si la cola máxima supera `S`, agrega `{'tramo': edge, 'modo': modo, 'max_personas': round(max n, 1), 'almacenamiento': round(S, 1), 'razon': round(max n / S, 2)}`. La lista va ordenada por `razon` descendente. Un tramo con `S = 0` (largo 0) no se reporta.
  - Para esto, lleva el máximo de ocupación **por `(edge, modo)`**, aparte de `colas_por_tramo`.

## Tests (A0c, en `tests/test_flujo.py`)

Usa grafos sintéticos con `time` en **segundos** (como `preparar_grafo`) y `capacidad` en personas/min (el simulador la lee directo; ver `_capacidad`). Parámetros base para todos:

```python
P = {'proporcion_auto_pie': 1.0, 'pct_obedece': 1.0, 'pct_sale_antes': 0.0, 'pct_no_sale': 0.0,
     'distribucion_salida': 'uniforme', 'tiempo_salida': (0, 0.001), 'duracion': 60,
     'convergencia': {'activa': False}}
```

(`'convergencia'` aún no existe en A0c y se ignora; queda puesto para A0b.) Con `tiempo_salida = (0, 0.001)` todos salen en el paso 0.

1. **Tiempo de viaje.** Dos tramos en serie `o→v` y `v→d`, cada uno `time=90` (1,5 min) y `capacidad=1000`; 10 personas. Llegan en `1,5 + 1,5 = 3,0`: `tiempo_evacuacion == pytest.approx(3.0, abs=0.01)`.
2. **Capacidad.** Un tramo `o→d`, `time=120` (2 min), `capacidad=10`; 100 personas. Salen 10 por paso desde el paso 2 (minutos 2 a 11): `tiempo_evacuacion == pytest.approx(11.0, abs=0.01)`.
3. **Invariancia a los grupos.** El test 2 con `cohortes_salida` = 1, 10 y 40: el mismo `tiempo_evacuacion` (11) en los tres.
4. **Capacidad compartida entre sectores.** Tramos `a→c` y `b→c` (`time=60`, `capacidad=1000`) y `c→d` (`time=60`, `capacidad=10`). Sector `s1` (50 personas) con ruta `['a-c-0', 'c-d-0']`; `s2` (50) con `['b-c-0', 'c-d-0']`. Entran a `c→d` en el minuto 1; salen 10 por paso desde el 2: `tiempo_evacuacion == pytest.approx(11.0, abs=0.01)`. (El simulador actual da 2: cada uno de los 20 grupos recibe la capacidad completa.)
5. **Cierre con gente en el tramo.** El test 2 con cierre `{'edge': 'o-d-0', 'closes_at': 5}`: salen 30 (pasos 2, 3 y 4) y 70 quedan en riesgo.
6. **Cierre en ambos sentidos.** El test 5 con el cierre escrito como `'d-o-0'`: mismo resultado.
7. **Reruta por el catálogo.** Tramos `o→v`, `v→d1`, `v→d2` (`time=60`, `capacidad=1000`). Rutas `r1 = ['o-v-0', 'v-d1-0']` (primera) y `r2 = ['o-v-0', 'v-d2-0']`. Cierre de `v-d1-0` en el minuto 1. El paquete sale de `o→v` en el minuto 1, ve `v→d1` cerrado y sigue por el resto de `r2`: 100 evacuadas, 0 en riesgo, `tiempo_evacuacion ≈ 2,0`.
8. **Reruta por el grafo.** Como el 7, pero `r2 = ['o-w-0', 'w-d2-0']` (no pasa por `v`; agrega esos tramos) y el grafo tiene `v→d2`. No hay ruta del catálogo desde `v`; el camino más corto `v→d2` lleva a 100 evacuadas.
9. **Atrapados.** Como el 8 sin el tramo `v→d2`: 100 en riesgo.
10. **Salida antes de la alerta.** El test 2 con `capacidad=1000`, `pct_sale_antes=1.0` y cierre de `o-d-0` en el minuto 0: todos salen entre −30 y −5 y llegan antes del cierre: 100 evacuadas, 0 en riesgo.
11. **Balance.** Con `_grafo_pequeno`, `_catalogo_pequeno` y `_parametros` de `tests/test_simulacion.py`, el cierre `{'edge': 'sector-destino-0', 'closes_at': 15}` y `pct_no_sale=0.1`: para cada sector, `balance_por_sector == pytest.approx(100)`.
12. **Obediencia solo con la alerta.** `_grafo_pequeno` y `_catalogo_pequeno`, sin cierres, con `proporcion_auto_pie=1.0`, `pct_sale_antes=0.2`, `pct_no_sale=0.1`, `pct_obedece=0.5`: en `resultado['grupos']`, la suma de `tamano` con `obedece_ruta` es **35** (= 0,5 × 70; antes era 50); los grupos con `tiempo_salida < 0` suman 20 y ninguno obedece; los de `tiempo_salida` infinito suman 10 y ninguno obedece.
13. **Cola desbordada.** El test 2 con `length=100` y `lanes=1` en el tramo: `S = 100 × 1 / 3 = 33,3`; en el paso 2 salen 10 y quedan 90 en cola, así que `desbordes_por_tramo` tiene una entrada con `tramo == 'o-d-0'`, `max_personas == 90` y `razon == pytest.approx(2.7, abs=0.01)`. Con `capacidad=1000` y 10 personas, la lista está vacía.
14. **Varios tramos cortos en un paso.** 5 tramos en serie `o→a→b→c→d→f`, cada uno con `time=6` (0,1 min) y `capacidad=1000`; 10 personas. Llegan en 5 × 0,1 = 0,5: `tiempo_evacuacion == pytest.approx(0.5, abs=0.01)`. Verifica que el presupuesto de capacidad exista también para los tramos a los que se entra dentro del mismo paso.

## Criterios de aceptación (A0c)

- [ ] Los 17 tests existentes pasan sin modificarlos.
- [ ] Los 14 tests de `tests/test_flujo.py` pasan.
- [ ] `grep -nE "people_in_edge|_mover_grupo|_colocar_pre_alerta|_ruta_abierta_mas_cercana|in cerrados" src/simulacion/simulador.py` no devuelve nada.
- [ ] Rendimiento, con los datos reales (lo corre el revisor; `data/` no está en el repo):
  ```bash
  python3 -c "import time; from src.gemelo.adapter import ejecutar_simulacion as e; t=time.time(); e(); print(round(time.time()-t,1), 's')"
  ```
  debe tardar menos de 3 s.

## Comando de prueba (A0c)

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q
```

---

# Parte A0b · Convergencia en el simulador, escenario y app

**Depende de:** A0a y A0c commiteadas.

## Archivos (A0b)

- Modificar: `src/simulacion/simulador.py`, `src/gemelo/adapter.py` (solo `catalogo_para_simulador`), `src/config/escenario.py` (solo `_defaults_convergencia` y `parametros_simulacion`), `app/main.py` (`map_grafo`, las llamadas a `st.folium` y la pestaña «Mapa de convergencia»), `tests/test_convergencia.py` (agregar tests al final)

## Qué hacer (A0b)

### 1. `src/simulacion/simulador.py`

**Parámetros.** En `DEFAULT_PARAMS`, quita `'umbral_margen'` (confirma con `grep -rn umbral_margen src app tests`) y agrega `'convergencia': {'activa': True, 'umbral_margen': 10, 'rutas_plan': 3, 'histeresis': True, 'cada_min': 1}`. En `__init__`: `self.parametros['convergencia'] = {**DEFAULT_PARAMS['convergencia'], **(parametros or {}).get('convergencia', {})}`.

**Precálculo** (en `__init__`, sin modificar el catálogo):
- `self.rutas_conv = {ruta_id: ruta de convergencia}` con las claves de la tabla de A0a: `modo = _normalizar_modo(ruta['modo'])` (**el catálogo real trae `'autos'` y `'a_pie'`**), `tramos_ids = self._tramos[ruta_id]`, `tiempos = [_t(e, modo)]`, `capacidad = min(_c(e, modo))` (0 si no hay tramos). **No uses** `ruta['capacidad_cuello']`: en el catálogo real son pistas, no personas/min.
- `self.candidatas = {(sector, modo): [rutas de convergencia en orden del catálogo]}`.
- `self.asignacion = {}`.

**En cada paso**, si la convergencia está activa y `t >= 0` y `t >= proxima` (`proxima = 0` al inicio, luego `t + cada_min`; no uses módulo), **entre el paso 1 (cierres) y el 2 (salidas)** de A0c:
- `demanda[(s, m)]`: suma de `tamano` de los grupos con `departed == False` y `tiempo_salida` finito.
- `t_salida_ultimo[(s, m)]`: el mayor `tiempo_salida` finito entre esos grupos; si no queda ninguno, `t`.
- `ocupacion[(e, modo)]`: la ocupación por tramo y modo del paso anterior (no la suma de los modos).
- `plan = plan_del_cerro(self.candidatas, ctx, umbral, rutas_plan, previo, histeresis)`, con `previo = {k: list(v) for k, v in self.asignacion.items() if v}`. Guarda `self.asignacion = plan['asignacion']`.
- Historial: `{'t': t, 'asignacion': {f'{s}|{m}': {rid: round(f, 3)} | None}, 'descartadas': [...], 'decision_humana': [f'{s}|{m}'], 'margenes': {rid: valor}}`, donde `valor` es `round(m, 1)` si es finito, `None` si es `+inf` y `-9999.0` si es `-inf`.

**Salidas.** En el paso 2 de A0c, para un grupo con `obedece_ruta`, convergencia activa, `tiempo_salida >= 0` y `self.asignacion.get((sector, modo))` no vacía: en vez de un solo `_entrar`, llama a `_entrar` una vez por ruta del reparto, con `personas = tamano × fracción` (ecuación M2). `g.ruta_id` pasa a ser la ruta de mayor fracción (en empate, la primera) y se guarda `g.reparto = {rid: fraccion}` (campo nuevo de `Grupo`, por defecto `{}`). Si la asignación es `None`, el grupo sale por su ruta de siempre. Los que no obedecen y los que salen antes de la alerta no cambian.

**Resultado.** Agrega `'convergencia'` (el historial; `[]` si está desactivada), `'rutas_tramos'` (`{ruta_id: {'modo': modo, 'tramos': tramos_ids}}`) y `'reparto'` en cada entrada de `'grupos'`.

**Ids de ruta únicos.** El generador nombra las rutas `{sector}-{destino}-{tipo}` sin el modo, así que en el catálogo real 21 ids se repiten entre auto y a pie. En `__init__`, si dos rutas del catálogo tienen el mismo `id`, lanza `ValueError(f'ids de ruta repetidos: {lista}')`.

### 1b. `src/gemelo/adapter.py`

En `catalogo_para_simulador`, el `id` de cada ruta pasa a ser `f"{id}@{modo}"`, con `modo` normalizado a `'auto'` o `'pie'` (`'autos'` → `'auto'`, `'a_pie'` → `'pie'`), y se agrega `'id_catalogo': id` con el id original.

### 2. `src/config/escenario.py`

- `_defaults_convergencia` agrega `"activa": True` y `"cada_min": 1`. No borres `criterio_desempate`.
- `parametros_simulacion`: quita `"umbral_margen"` y agrega

```python
"convergencia": {
    "activa": self.convergencia.get("activa", True),
    "umbral_margen": self.convergencia.get("umbral_margen_min", 10),
    "rutas_plan": self.convergencia.get("rutas_plan", 3),
    "histeresis": self.convergencia.get("histeresis", True),
    "cada_min": self.convergencia.get("cada_min", 1),
},
```

(`.get` porque `scenarios/ejemplo_vina_2024.json` no trae `activa` ni `cada_min`; no edites ese JSON.)

### 3. `app/main.py`

**Streamlit.** En las llamadas nativas de Streamlit (`st.plotly_chart`, `st.button`, `st.dataframe`), reemplaza `use_container_width=True` por `width='stretch'` (está obsoleto). En `st_folium` se mantiene `use_container_width`, que es de esa librería.

**Mapas.** `st.folium` no existe en Streamlit. Agrega `from streamlit_folium import st_folium` y reemplaza **las tres** llamadas `st.folium(m, use_container_width=True, height=H)` por `st_folium(m, use_container_width=True, height=H, returned_objects=[], key='<único>')`, con las claves `'mapa_convergencia'`, `'mapa_lado_a'` y `'mapa_lado_b'`.

**`map_grafo(gemelo, resultado=None, grafos=None, t_min=None)`.** Sin `resultado`, `grafos` o `t_min`, dibuja lo mismo que hoy. Con ellos:
- toma el paso del historial con `t` más cercano a `t_min`; si el historial está vacío, no dibuja rutas;
- cada ruta asignada: polilínea verde (`#2ca02c`) con `weight = 2 + 6 × fracción`, por los nodos de `resultado['rutas_tramos'][rid]['tramos']`, con `[G.nodes[n]['y'], G.nodes[n]['x']]` del grafo `grafos[modo]`; `parse_edge_id` de `src.simulacion.tramos` para `u` y `v`; salta los nodos que no estén en el grafo. Tooltip: `"{sector} · {modo} · {fracción:.0%} · margen {m} min"` (`"sin cierre"` si el margen es `None`);
- cada ruta descartada: polilínea gris (`#888888`, `weight=3`, `dash_array="6,6"`), tooltip `"{rid} descartada"`.
- cada entrada de `resultado['desbordes_por_tramo']` (de toda la corrida, no depende del slider): polilínea roja (`#d62728`, `weight=7`, `opacity=0.6`) sobre el tramo, con tooltip `"Cola desbordada: {max_personas:.0f} personas, caben {almacenamiento:.0f}. El modelo subestima la congestión aquí."`. Debajo del mapa, si la lista no está vacía, `st.caption` con la cantidad de tramos desbordados y una nota: «El modelo no propaga colas hacia atrás (spillback); ver docs/modelo-matematico.md».

**Pestaña «Mapa de convergencia».**
- `t_min = hora_simulada − (minutos de escenario.hora_alerta − (17*60 + 40))`. Si `t_min < 0`, usa `0` y muestra `st.caption("Antes de la alerta: se muestra el plan del minuto 0.")`.
- `map_grafo(gemelo, resultado, grafos, t_min)`.
- Si hay historial, `st.dataframe` del paso elegido con columnas `Sector`, `Modo`, `Ruta`, `Fracción`, `Margen (min)`: una fila por ruta asignada. Las claves en `decision_humana` llevan una fila con `Ruta` = «Decisión humana: refugio o destino alternativo».

## Tests (A0b, agregar a `tests/test_convergencia.py`)

Importa `_grafo_pequeno`, `_catalogo_pequeno` y `_parametros` de `tests.test_simulacion`.

12. **Integración.** Cierre `{'edge': 'sector-destino-0', 'closes_at': 15}`, semilla 42: los grupos de auto que obedecen terminan con `ruta_id == 'r_auto_alt'` y `reparto == {'r_auto_alt': 1.0}`, y `resultado['convergencia']` no está vacío. Por qué: con fracción 0, `r_auto` tiene margen `15 − 19,2 − 0 < 10` (el último grupo de auto sale cerca del minuto 19,2), así que se descarta desde el minuto 0.
13. **Desactivada.** Igual que el 12 con `'convergencia': {'activa': False}`: los grupos de auto quedan en `'r_auto'` y `resultado['convergencia'] == []`.
14. **Modos del catálogo real.** Igual que el 12, con las rutas de auto en `'modo': 'autos'` y la de pie en `'a_pie'`: mismo resultado.
15. **Catálogo intacto.** Después del 12, el catálogo es igual a una `copy.deepcopy` tomada antes.
16. **Reparto en la simulación.** Sin cierres, el catálogo de `_catalogo_pequeno` y `rutas_plan=3`: los grupos de auto que obedecen tienen `reparto` con `r_auto` y `r_auto_alt`, en proporción a sus capacidades de cuello calculadas desde el grafo (`r_auto`: 160; `r_auto_alt`: 160; fracciones 0,5 y 0,5).
17. **Historial.** Cada entrada tiene `t`, `asignacion`, `descartadas`, `decision_humana` y `margenes`; en la primera del test 12, `'r_auto' in descartadas`.
19. **Ids repetidos.** Un catálogo con dos rutas de id `'r'` (una auto y una pie): `simular` lanza `ValueError`.
20. **Ids únicos desde el adapter.** `catalogo_para_simulador` con una ruta `'X'` en `autos` y otra `'X'` en `a_pie` devuelve ids `'X@auto'` y `'X@pie'`, con `id_catalogo == 'X'`.
18. **Parámetros del escenario.** `Escenario().parametros_simulacion()['convergencia'] == {'activa': True, 'umbral_margen': 10, 'rutas_plan': 3, 'histeresis': True, 'cada_min': 1}` y no hay `'umbral_margen'` suelto.

## Criterios de aceptación (A0b)

- [ ] Todos los tests pasan (17 existentes, `test_flujo.py` y los 18 de `test_convergencia.py`).
- [ ] `grep -rn "umbral_margen" src app tests` solo aparece dentro de `convergencia`.
- [ ] `grep -n "st.folium" app/main.py` no devuelve nada; `python3 -m py_compile app/main.py` no da error.
- [ ] El criterio de rendimiento de A0c sigue cumpliéndose (menos de 3 s).

## Comando de prueba (A0b)

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q
python3 -m py_compile app/main.py
```
