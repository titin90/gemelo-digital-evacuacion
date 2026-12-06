# T06 · De isócronas a raster de llegada y cierres por tramo

**Flujo:** A (A2) · **Depende de:** A0 (orden del flujo) · **Tamaño:** grande

## Contexto

Es el paso E del punto 2 de `docs/conclusiones-datos.md`. Las personas del equipo dibujarán a mano:

- `insumos/isocronas_2024.geojson`: 4 o 5 frentes del fuego, cada uno con `hora` (ISO 8601 con zona, por ejemplo `"2024-02-02T18:20:00-03:00"`), `fuente` y `confianza` (`"alta"`, `"media"` o `"baja"`).
- `insumos/perimetro_2024.geojson`: el borde final de la zona quemada, un polígono.

Esos archivos todavía no existen. Esta tarea escribe y prueba el código con geometrías sintéticas, para que funcione apenas lleguen.

El método reemplaza a `scripts/contrato_cierres_goes.py`, que usa círculos de píxeles GOES de unos 2 km. Ese script no se toca en esta tarea.

## Archivos

- Crear: `src/amenaza/llegada.py`, `scripts/cierres_desde_isocronas.py`, `tests/test_llegada.py`

Los cierres se calculan sobre **los dos grafos** (autos y a pie): veredas, pasajes y escaleras solo existen en el grafo a pie, y el 70 % evacúa a pie.

## Qué hacer

### 1. `src/amenaza/llegada.py`

Dependencias permitidas: `numpy`, `shapely` (≥ 2, funciones vectorizadas), `pyproj`, `json`, `datetime`. **No** importes `osmnx` ni `geopandas` en este módulo.

Constantes:

```python
CRS_METRICO = 'EPSG:32719'   # UTM 19S, metros (P2-M2)
CELDA_M = 10                 # P2-M2
CONFIANZA = {'alta': 0.8, 'media': 0.6, 'baja': 0.4}   # P2-S4
```

Crea **una sola vez**, a nivel de módulo, los `pyproj.Transformer` de lon/lat a `CRS_METRICO` y de vuelta (`always_xy=True`). `minima_cerca` se llama una vez por tramo (~14.000 veces con los dos grafos reales): no crees un `Transformer` en cada llamada.

Funciones:

- `leer_isocronas(path) -> list[dict]`: lee el GeoJSON. Cada feature se convierte en `{'hora': datetime, 'confianza': float, 'poligono': shapely Polygon en CRS_METRICO}`.
  - La geometría puede ser `Polygon`, `MultiPolygon` o `LineString` **cerrada** (primer punto igual al último). Una `LineString` cerrada se convierte en `Polygon`. Una línea abierta lanza `ValueError` con el índice de la feature y el mensaje «la isócrona debe ser un frente cerrado».
  - `confianza` acepta los textos de `CONFIANZA` o un número entre 0 y 1.
  - Devuelve la lista ordenada por `hora`. Si un polígono no contiene al anterior (con tolerancia: `poligono.buffer(1).contains(anterior)`), lanza `ValueError` («las isócronas no se cruzan y cada una queda dentro de la siguiente»).
- `leer_perimetro(path) -> Polygon | MultiPolygon` en `CRS_METRICO` (une todas las features).
- `class LlegadaFuego` con atributos `x0`, `y0` (esquina inferior izquierda de la grilla en metros), `celda`, `t_ref` (datetime), `minutos` (array 2D `float32`: minutos desde `t_ref`, `NaN` donde no hay fuego) y `confianza` (array 2D `float32`). La fila 0 corresponde a `y0`. Métodos:
  - `@classmethod desde_isocronas(cls, isocronas, perimetro, celda=CELDA_M)`: construye la grilla sobre los límites del perímetro. Para cada centro de celda `p`:
    - Fuera del perímetro: `NaN` (P2-S3).
    - Dentro de la primera isócrona: la hora de la primera.
    - Si la primera isócrona que lo contiene es la `k`, con `k > 0`: `t = t[k-1] + (t[k] - t[k-1]) * d1 / (d1 + d2)`, donde `d1` es la distancia de `p` al borde de la isócrona `k-1` y `d2` la distancia al borde de la isócrona `k` (P2-M2). **El borde es `poligono.boundary`**: `shapely.distance(punto, poligono)` vale 0 para un punto dentro del polígono y haría `d2 = 0`. La confianza es la de la isócrona más cercana de las dos.
    - Dentro del perímetro pero fuera de todas las isócronas: la hora y la confianza de la última isócrona. Cuenta esas celdas y guárdalas en el atributo `celdas_fuera_de_isocronas`.
    - Usa operaciones vectorizadas (`shapely.contains_xy`, `shapely.distance` sobre arrays de `shapely.points`), no bucles de Python por celda.
    - `t_ref` es la hora de la primera isócrona.
  - `guardar(path)` y `@classmethod cargar(path)`: un `.npz` con `x0`, `y0`, `celda`, `t_ref` (string ISO), `minutos` y `confianza`.
  - `minima_cerca(geom_lonlat, radio_m) -> tuple[datetime | None, float | None]`: recibe una geometría de shapely en lon/lat (un punto o una línea), la transforma a `CRS_METRICO` y busca la hora mínima de llegada entre los centros de celda que están a `radio_m` o menos de la geometría. Devuelve `(hora, confianza de esa celda)`, o `(None, None)` si no hay fuego en ese radio. Por rendimiento, filtra primero la ventana de índices de la grilla con los límites de `geom.buffer(radio_m)`.
- `cierres_desde_llegada(grafo, llegada, margen_m=100) -> list[dict]`:
  - Recorre `grafo.edges(keys=True, data=True)` si el grafo es multigrafo, o `grafo.edges(data=True)` si no; en ese caso la clave es `data.get('key', 0)`.
  - La geometría del tramo es `data['geometry']` si existe (en lon/lat) y, si no, la línea recta entre los nodos (`x`, `y`).
  - `closes_at` = `llegada.minima_cerca(geom, margen_m)` (P2-M3). Si es `None`, el tramo no se cierra.
  - Devuelve dicts `{'edge': f'{u}-{v}-{k}', 'closes_at': hora.isoformat(), 'confidence': confianza}`.
- `unir_cierres(*listas) -> list[dict]`: une listas de cierres (una por grafo). Si un `edge` aparece en más de una, conserva el de `closes_at` más temprano (y su `confidence`). Orden de salida: por `edge`.

### 2. `scripts/cierres_desde_isocronas.py`

CLI con `argparse` y estas rutas por defecto, relativas a `ROOT = Path(__file__).resolve().parents[1]`:

| Argumento | Valor por defecto |
| --- | --- |
| `--isocronas` | `insumos/isocronas_2024.geojson` |
| `--perimetro` | `insumos/perimetro_2024.geojson` |
| `--grafos` | `data/grafo_autos.graphml data/grafo_a_pie.graphml` (`nargs='+'`) |
| `--margen` | `100` |
| `--caso` | `vina_2024` |
| `--raster` | `data/llegada_vina_2024.npz` |
| `--salida` | `data/cierres_vina_2024.json` |

Pasos: leer las isócronas y el perímetro → `LlegadaFuego.desde_isocronas` → `guardar(raster)` → para cada grafo de `--grafos`: cargarlo con `ox.load_graphml` (importa `osmnx` dentro de `main`) y `cierres_desde_llegada` → `unir_cierres` → escribir el contrato `{"case": caso, "hazard": "fire", "margen_m": margen, "closures": [...]}` con `indent=2`. Imprime cuántas celdas tienen fuego, cuántas quedaron fuera de las isócronas y cuántos tramos se cierran por grafo y en total. Si falta algún insumo, termina con un mensaje claro que nombre el archivo y diga que se dibuja a mano (paso D del punto 2).

### 3. `tests/test_llegada.py`

Arma las geometrías en metros (`EPSG:32719`), con centro `C = (266000, 6343000)`, y conviértelas a lon/lat con `pyproj` para escribir GeoJSON temporales con `tmp_path`:

- Isócronas cuadradas centradas en `C`, con medio lado 200, 600 y 1000 m y horas 18:00, 18:20 y 18:40 (`-03:00`) del 2024-02-02. Confianzas `alta`, `media` y `baja`.
- Perímetro: el cuadrado de medio lado 1000 m.

Tests (tolerancia de 1 minuto, por las celdas de 10 m):

1. Punto en `C` → 18:00.
2. Punto en `C + (400, 0)` → 18:10.
3. Punto en `C + (800, 0)` → 18:30.
4. Punto en `C + (1200, 0)` → `(None, None)`.
5. `minima_cerca` con el punto `C + (700, 0)` y radio 150 → ≈ 18:17,5 (la celda más temprana está cerca de `C + (550, 0)`).
6. Una isócrona como `LineString` abierta lanza `ValueError`.
7. Isócronas desordenadas en el archivo se ordenan por hora. Isócronas que se cruzan lanzan `ValueError`: usa la de medio lado 200 centrada en `C` y una de medio lado 600 centrada en `C + (500, 0)`, que va de x = −100 a 1100 y no contiene a la primera (que llega a x = −200).
8. `guardar` y `cargar` conservan `minutos`, `t_ref` y la geometría de la grilla.
9. `cierres_desde_llegada` sobre un `nx.MultiDiGraph` con dos tramos: uno de `C + (400, 0)` a `C + (500, 0)` (con margen 100, la celda más temprana queda cerca de `C + (300, 0)`: se cierra ≈ 18:05). Nota sobre el test 5: con celdas de 10 m la celda más temprana está en x = 555 y da 18:17,75, dentro de la tolerancia y otro de `C + (1500, 0)` a `C + (1600, 0)` (no se cierra). Usa `x` y `y` en lon/lat en los nodos.
10. `unir_cierres` con `[{'edge': 'a-b-0', 'closes_at': '2024-02-02T18:20:00-03:00', 'confidence': 0.6}]` y `[{'edge': 'a-b-0', 'closes_at': '2024-02-02T18:10:00-03:00', 'confidence': 0.4}, {'edge': 'c-d-0', ...}]` devuelve 2 cierres, y el de `a-b-0` es el de 18:10 con confianza 0.4.

## Criterios de aceptación

- [ ] `src/amenaza/llegada.py` no importa `osmnx` ni `geopandas`.
- [ ] Construir la grilla no recorre las celdas con bucles de Python.
- [ ] El contrato de salida tiene el formato de `docs/producto.md` («3. Amenaza: contrato de cierres») más `margen_m`.
- [ ] Los 10 tests nuevos y todos los existentes pasan.
- [ ] Hay un solo `Transformer` por sentido, a nivel de módulo (`grep -n "Transformer" src/amenaza/llegada.py`).
- [ ] El script procesa los dos grafos por defecto.
- [ ] `python3 -m py_compile scripts/cierres_desde_isocronas.py` no da error.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q
```
