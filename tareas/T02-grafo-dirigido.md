# T02 · Grafo dirigido y el mismo grafo en generador y simulador

**Estado:** hecha (`25d4f56`) · **Depende de:** nada · **Tamaño:** mediano

## Contexto

Hoy hay dos problemas encadenados:

1. `src/gemelo/grafo.py::_simplificar` convierte el grafo de OSMnx (`MultiDiGraph`) en un `nx.Graph` **no dirigido**. El generador de rutas (`src/generador/rutas.py`) calcula sobre ese grafo, así que puede mandar autos contra el sentido de una calle de un solo sentido.
2. El simulador recibe otro grafo: `src/gemelo/adapter.py::cargar_gemelo` carga el `.graphml` crudo, sin los atributos `time` ni `capacity` que agrega `cargar_grafo`. Cuando una ruta recorre un tramo `(u, v)` que en el grafo crudo solo existe como `(v, u)`, `src/simulacion/simulador.py::_tramos_de` no lo encuentra y **descarta el tramo sin avisar**.

La documentación exige respetar los sentidos de tránsito y, más adelante, tener un tiempo distinto en cada sentido por la pendiente (punto 7 de `docs/conclusiones-datos.md`). Para eso el grafo tiene que ser dirigido en todo el motor.

## Archivos

- Modificar: `src/gemelo/grafo.py`, `src/generador/rutas.py`, `src/gemelo/adapter.py`, `src/simulacion/simulador.py`
- Crear: `tests/test_grafo_dirigido.py`

## Qué hacer

### 1. `src/gemelo/grafo.py`

- Separa `cargar_grafo(path, modo)` en dos funciones:
  - `preparar_grafo(G, modo)`: recibe un `MultiDiGraph` ya cargado y hace todo lo que hoy hace el cuerpo de `cargar_grafo` después de `ox.load_graphml` (atributos `lat`/`lon`, `highway`, `length`, `pedestrian_only`, `speed_kmh`, `time`, `capacity`), y al final devuelve `_simplificar(G, modo)`.
  - `cargar_grafo(path, modo)`: carga con `ox.load_graphml`, valida que no esté vacío (mismo `ValueError` de hoy) y llama a `preparar_grafo`.
- Reescribe `_simplificar(G, modo)` para que devuelva un `nx.DiGraph`:
  - Copia todos los nodos con sus atributos.
  - Para cada par dirigido `(u, v)` conserva solo la arista paralela con menor `time`. Guarda en sus atributos `key` = la clave original de esa arista en el `MultiDiGraph`.
  - Si `modo == 'a_pie'`: para cada arista `(u, v)` sin su inversa `(v, u)`, agrega la inversa con una copia de los mismos atributos y `reverso=True`. A pie se puede caminar en ambos sentidos.
  - Si `modo == 'autos'`: no agregues inversas. Solo existen los sentidos que trae OSM.
- Actualiza los docstrings de `cargar_grafo` y `_simplificar` con este comportamiento.

### 2. `src/generador/rutas.py`

- `_filtrar_solo_pie(G)`: crea `H = G.__class__()` en vez de `nx.Graph()`, para mantener el tipo dirigido. El resto queda igual.
- `_ruta_json`: agrega a cada tramo la clave `'key': d.get('key', 0)`.
- No cambies nada más. En particular, `nx.shortest_simple_paths` (Yen) funciona con `DiGraph` pero no con multigrafos; por eso `_simplificar` devuelve `DiGraph`.

### 3. `src/gemelo/adapter.py`

- `cargar_gemelo` debe cargar los grafos con `cargar_grafo` de `src.gemelo.grafo`: `cargar_grafo(data_dir / 'grafo_autos.graphml', 'autos')` y `cargar_grafo(data_dir / 'grafo_a_pie.graphml', 'a_pie')`. Así el simulador usa el mismo grafo que el generador.
- Usa import absoluto: `from src.gemelo.grafo import cargar_grafo`.

### 4. `src/simulacion/simulador.py` (solo estas dos funciones)

- `_edge_data(grafo, edge_id)`: si `not grafo.is_multigraph()`, devuelve `grafo.get_edge_data(u, v)` e ignora la clave. Hoy, en un `DiGraph`, `get_edge_data(u, v, key)` interpreta la clave como valor por defecto y devuelve `0` cuando el tramo no existe.
- `_tramos_de(grafo, ruta)`, rama de tramos tipo dict: si el grafo no es multigrafo, el id es `f'{desde}-{hasta}-{data.get("key", 0)}'`. Si `t` trae `'key'`, usa esa. Si el tramo no existe en el grafo, mantén el comportamiento actual (se omite). La rama de multigrafo queda igual.

### 5. `tests/test_grafo_dirigido.py`

Arma un `MultiDiGraph` sintético con nodos que tengan `x` y `y` (longitudes y latitudes cerca de -71.49, -33.03) y aristas con `length` y `highway`:

- Nodos `1, 2, 3, 4`.
- Calle de un solo sentido: `1 → 2`, `residential`, 100 m (no hay `2 → 1`).
- Desvío de doble sentido: `2 ↔ 3` y `3 ↔ 1`, `residential`, 300 m cada uno.
- Dos aristas paralelas `1 → 4`: la clave 0 `residential` de 500 m y la clave 1 `tertiary` de 500 m (más rápida por velocidad).
- Una escalera `4 → 2`, `steps`, 50 m, solo en ese sentido.

Tests mínimos:

1. `preparar_grafo(G, 'autos')` devuelve `nx.DiGraph`; tiene `(1, 2)` y no `(2, 1)`.
2. Con `ruta_principal` en modo `autos` de 2 a 1, la ruta pasa por 3 (no usa `2 → 1`).
3. `preparar_grafo(G, 'a_pie')` tiene `(2, 1)` con `reverso=True` y también `(2, 4)`.
4. En autos, la arista `(1, 4)` conservada tiene `key == 1` (la `tertiary`, más rápida).
5. De punta a punta: arma un catálogo con `_ruta_json` para una ruta en autos de 2 a 1, pásalo a `src.simulacion.simulador.simular` con el grafo de autos preparado, 100 personas en el sector y `pct_sale_antes=0`, `pct_no_sale=0`, `proporcion_auto_pie=1.0`, `duracion=120`. Comprueba que los ids de tramo que arma `_tramos_de` existen en el grafo y que hay personas evacuadas (> 0).

Para el sector y el destino de `_ruta_json` usa dicts mínimos: `{'id': 's1'}`, `{'id': 'd1'}` y puntos `(lat, lon)` cualesquiera.

## Criterios de aceptación

- [ ] `_simplificar` devuelve `nx.DiGraph` en ambos modos; en `autos` no aparecen sentidos que OSM no trae.
- [ ] `cargar_gemelo` usa `cargar_grafo` (generador y simulador ven el mismo grafo).
- [ ] Ninguna llamada a `get_edge_data(u, v, key)` sobre un `DiGraph` puede devolver `0` en lugar de `None`.
- [ ] Los 5 tests nuevos y todos los existentes pasan.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q
```
