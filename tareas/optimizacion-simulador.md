# Optimización · Reruteo con árbol inverso y barrido en varios núcleos

**Rama:** `optimizacion-simulador` · **Tamaño:** mediano

## Contexto

Con la población real del Censo 2017 (11.676 personas, más 3.335 en campamentos), una simulación tarda unos 15 s y «Simular» en la app tarda unos 6 minutos: corre el barrido de 13 horas de alerta más varias variantes.

El perfil de una simulación con datos reales muestra:

- **Reruteo en el grafo: unos 8 de los 15 s.** `Simulador._reruta` (en `src/simulacion/simulador.py`), cuando no encuentra un resto de ruta del catálogo, corre `nx.single_source_dijkstra` desde el nodo `u` sobre todo el grafo (unas 430 veces por simulación), con una función de peso que llama a `bloqueado(tramo_id(uu, vv, 0), t)` en cada arista.
- **Barrido secuencial.** `barrido_alerta` (en `app/main.py`) corre las 13 simulaciones una tras otra, en un solo núcleo. La máquina tiene 8.

Esta tarea **no cambia el modelo**: los resultados deben quedar iguales.

## Archivos

- Modificar: `src/simulacion/simulador.py`, `app/main.py` (solo `barrido_alerta` y su llamada cacheada)
- Crear: `tests/test_optimizacion.py`
- No toques `src/convergencia/`, `src/visor/`, `src/amenaza/`, `tareas/`, `docs/` ni `data/`.

## Qué hacer

### 1. Árbol inverso por destinos (`src/simulacion/simulador.py`)

Reemplaza el Dijkstra desde `u` del paso 2 de `_reruta` por un **árbol de caminos más cortos hacia los destinos**, calculado una vez y reutilizado:

- **Qué se calcula.** Para un modo `m`, un conjunto de destinos `D` y una regla de bloqueo, un Dijkstra **multi-origen sobre el grafo invertido**, desde todos los nodos de `D` a la vez. El resultado, para cada nodo `x`, es su distancia (tiempo) al destino más cercano y el **siguiente nodo** del camino. Un camino desde `u` se arma siguiendo el siguiente nodo hasta llegar a un destino.
- **Mismo costo que hoy.** El peso de la arista `(uu, vv)` es el mínimo de `time` entre las aristas paralelas, y no existe si `bloqueado(tramo_id(uu, vv, 0), t)`. El tramo que se emite para cada par es el de menor `time`, igual que hoy.
- **Cuándo se recalcula.** Solo cuando cambia el conjunto de tramos bloqueados. Para eso, guarda al crear el simulador las horas de cierre y de alcance ordenadas (`sorted(self.cierre_min.values())` y `sorted(self.alcance_min.values())`). La «versión» del bloqueo en `t` es `bisect_right(horas, t)`: cuántos pares ya están bloqueados. La clave de caché es `(modo, frozenset(D), regla, versión)`, con `regla` = `'cerrado'` o `'alcanzado'`.
- **Cómo pasar la regla.** `_reruta(grupo, u, t, bloqueado=None)` hoy recibe una función. Cámbialo a recibir la regla como texto, `regla='cerrado'` por defecto o `'alcanzado'`, y actualiza las llamadas desde `_entrar`. Internamente, `'cerrado'` usa `self._cerrado` y `'alcanzado'` usa `self._alcanzado`.
- **Sin camino.** Si `u` no está en el árbol (no llega a ningún destino), devuelve `None`, como hoy.
- Implementa el Dijkstra multi-origen inverso con `heapq` sobre `grafo.pred` (en un `MultiDiGraph`, `grafo.pred[v]` da los `u` con arista `u → v`), o con `nx.multi_source_dijkstra` sobre `grafo.reverse(copy=False)`. En ese último caso, el peso recibe la arista invertida: cuida usar `tramo_id(uu, vv, 0)` con el sentido **original**.
- El paso 1 de `_reruta` (resto de rutas del catálogo) no cambia.

### 2. Barrido en varios núcleos (`app/main.py`)

`barrido_alerta(grafos, catalogo_sim, cierres, parametros, inicio, fin, paso, horas=None)` corre las horas en paralelo:

- Usa `concurrent.futures.ProcessPoolExecutor` con `multiprocessing.get_context('fork')` y `max_workers = min(número de horas, os.cpu_count() or 1)`.
- **No serialices los grafos en cada tarea.** Antes de crear el pool, guarda `grafos`, `catalogo_sim`, `cierres`, `parametros` y `horas` en una variable global del módulo. Los procesos hijos la heredan al hacer `fork`, y cada tarea recibe solo la hora (`'HH:MM'`) y devuelve `(minutos_del_dia, total_en_riesgo)`.
- **Sin cambios en los resultados.** Cada simulación usa la misma semilla que hoy, y la lista se devuelve ordenada por hora.
- **Respaldo.** Si no hay `fork` (`ValueError` de `get_context`), si hay una sola hora, o si el pool falla con cualquier excepción, corre secuencial como hoy.
- Pon la función que corre en cada proceso a nivel de módulo, para que se pueda llamar desde el pool.

## Tests (`tests/test_optimizacion.py`)

No importes `app/main.py` ni `streamlit`. Para el barrido, extrae la lógica a una función que se pueda probar, o pruébala con una copia mínima. Lo más simple es mover la parte paralela a `src/simulacion/barrido.py`, con una función `barrido(grafos, catalogo, cierres, parametros, horas_alerta, horas_llegada=None, simular_fn=simular)`, y que `app/main.py` la use. Si lo haces, agrega ese archivo a la lista.

1. **Mismo camino.** En el grafo de `tests/test_alcance.py` (`_grafo`, con destino `d`), con `m-d-0` alcanzado: `_reruta` desde `m` con `regla='alcanzado'` devuelve `['m-x-0', 'x-d-0']`. Sin bloqueos devuelve `['m-d-0']`. Con `m-d-0` y `m-x-0` alcanzados devuelve `None`.
2. **Mismo costo que el Dijkstra de hoy.** En un grafo de 30 nodos generado con semilla fija (`random.Random(7)`, aristas en ambos sentidos con `time` aleatorio, algunas paralelas) y 3 destinos, para 20 nodos de origen y un conjunto fijo de tramos bloqueados, el tiempo del camino que devuelve el árbol es igual (`abs < 1e-9`) al de `nx.single_source_dijkstra` con la función de peso de hoy.
3. **Caché.** Dos reruteos con la misma versión de bloqueo calculan el árbol una sola vez (cuéntalo con un contador o con `unittest.mock`). Si entre los dos se bloquea un tramo nuevo, se calcula de nuevo.
4. **Barrido paralelo = secuencial.** Con el grafo y el catálogo pequeños de `tests/test_simulacion.py` y 3 horas de alerta, el barrido paralelo da exactamente la misma lista que el secuencial.
5. Todos los tests existentes siguen pasando sin cambiar sus valores esperados.

## Criterios de aceptación

- [ ] `_reruta` no corre un Dijkstra completo por cada grupo: consulta un árbol en caché, que se recalcula solo cuando cambia la versión del bloqueo.
- [ ] El barrido usa varios núcleos, con respaldo secuencial.
- [ ] Todos los tests pasan sin cambiar valores esperados.
- [ ] Informa el tiempo de una simulación con los datos reales antes y después. El revisor lo mide de nuevo.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q
```
