# T03 · Cierres en la app y reloj de decisión real

**Flujo:** A (A1) · **Depende de:** A0 · **Tamaño:** mediano

## Contexto

`app/main.py` llama a `simular(grafos, catalogo_sim, [], parametros, ...)` con la lista de cierres **vacía**: la amenaza nunca entra en una corrida. Además, `reloj_de_decision` dibuja el mismo valor para todas las horas de alerta, porque no corre un barrido.

Lo que se pide:

- Leer el contrato de cierres del caso (formato en `docs/producto.md`, sección «3. Amenaza: contrato de cierres»).
- Aplicar los parámetros del grupo `amenaza` del escenario: `adelantar_minutos` y `confianza_minima`.
- Que un cierre corte la calle en **ambos sentidos**: el fuego no respeta el sentido de tránsito. Desde T02 el grafo es dirigido, y un cierre `"123-456-0"` debe cerrar también el tramo `456 → 123`.
- Correr el barrido de la hora de alerta para el reloj de decisión.

## Archivos

- Crear: `src/amenaza/cierres.py`, `tests/test_cierres.py`
- Modificar: `src/simulacion/simulador.py`, `app/main.py`

## Qué hacer

### 1. `src/amenaza/cierres.py`

```python
CASO_A_ARCHIVO = {
    'vina_2024': 'cierres_vina_2024.json',
    'incendio_2024': 'cierres_vina_2024.json',
    'aluvion_2026': 'cierres_aluvion_2026.json',
    'aluvión_2026': 'cierres_aluvion_2026.json',
}
```

- `ruta_cierres(caso, data_dir='data') -> Path | None`: la ruta del archivo según `CASO_A_ARCHIVO`; `None` si el caso no está en el mapa.
- `cargar_cierres(path) -> dict`: lee el JSON del contrato. Si el archivo no existe, lanza `FileNotFoundError`.
- `preparar_cierres(contrato, adelantar_minutos=0, confianza_minima=0.0) -> list[dict]`:
  - Recorre `contrato['closures']`.
  - Descarta los cierres con `confidence` menor que `confianza_minima`. Un cierre sin `confidence` cuenta como 1.0.
  - `adelantar_minutos` positivo significa que la amenaza llega **antes**: `closes_at` nuevo = `closes_at` − `adelantar_minutos`. Negativo la atrasa. Si `closes_at` es un string ISO, devuelve un string ISO con la misma zona horaria. Si es un número (minutos desde la alerta), devuelve un número.
  - Devuelve una lista nueva de dicts `{'edge', 'closes_at', 'confidence'}`. No modifica el contrato original.

### 2. `src/simulacion/simulador.py`

- Importa `par` de `src/simulacion/tramos.py` (lo crea A0, que va antes). No dupliques esa función.
- En `Simulador.simular`, el conjunto de cerrados pasa a ser de pares: `cerrados = {par(edge) for edge, closes_at in self.cierres if closes_at <= t}`.
- Reemplaza **todas** las comprobaciones `e in cerrados` / `edge in cerrados` (hay en `_ruta_abierta_mas_cercana` y en `_mover_grupo`) por `par(e) in cerrados`. Búscalas con `grep -n "in cerrados" src/simulacion/simulador.py` y revisa que no quede ninguna sin cambiar.
- No cambies nada más del simulador. En particular, no toques la convergencia de A0: ya usa los cierres por pares.

### 3. `app/main.py`

- Al cargar el escenario, intenta leer los cierres:
  ```python
  path = ruta_cierres(escenario.caso, REPO_ROOT / 'data')
  ```
  - Si el archivo existe: `cierres = preparar_cierres(cargar_cierres(path), escenario.amenaza['adelantar_minutos'], escenario.amenaza['confianza_minima'])`. Muestra en la barra lateral `st.caption(f"Cierres: {len(cierres)} tramos ({path.name})")`.
  - Si no existe o el caso no tiene archivo: `cierres = []` y `st.info("Sin contrato de cierres para este caso: la amenaza no cierra calles en esta corrida.")`.
- En la barra lateral agrega un `st.slider` «Adelantar (+) o atrasar (−) la amenaza, min», de −30 a 30, paso 5, con valor inicial `escenario.amenaza['adelantar_minutos']`. Guarda su valor en `escenario.amenaza['adelantar_minutos']` **antes** de preparar los cierres.
- La corrida del botón «Ejecutar simulación» usa `cierres` en lugar de `[]`.
- Barrido del reloj de decisión:
  - Escribe `barrido_alerta(grafos, catalogo_sim, cierres, parametros, inicio, fin, paso)`. Recorre las horas de alerta de `inicio` a `fin` inclusive, cada `paso` minutos (strings `'HH:MM'`, `paso` entero). Para cada hora corre `simular` con una copia de `parametros` donde `hora_alerta` es esa hora. Devuelve una lista de tuplas `(minutos_del_dia, total_en_riesgo)`.
  - Toma `inicio`, `fin` y `paso` del escenario (`escenario.inicio`, `escenario.fin`, `escenario.paso`; `paso` viene como `'5min'`, conviértelo a entero).
  - Envuelve el barrido en una función con `@st.cache_data`, con `hash_funcs` o con argumentos serializables (por ejemplo, pasa `json.dumps` de parámetros y cierres), para no repetirlo si nada cambió.
  - El barrido corre al presionar «Ejecutar simulación», junto con la corrida simple.
  - Cambia `reloj_de_decision(resultado)` por `reloj_de_decision(barrido)`: dibuja los puntos reales del barrido y mantiene las líneas verticales de 18:00, 18:15 y 18:37. Sin barrido, muestra el gráfico vacío como hoy.
  - Muestra el tiempo total del barrido con `st.caption`. Si pasa de 10 segundos, agrega `st.warning` sugiriendo bajar `cohortes_salida` o usar un paso de barrido mayor (`docs/producto.md`, tabla de riesgos).

## Tests (`tests/test_cierres.py`)

1. `preparar_cierres` con `adelantar_minutos=10` sobre `"2024-02-02T18:30:00-03:00"` devuelve `"2024-02-02T18:20:00-03:00"`; con `-10`, `18:40`.
2. `preparar_cierres` con números: `closes_at=30` y `adelantar_minutos=5` da `25`.
3. `confianza_minima=0.6` descarta un cierre con `confidence=0.4` y conserva uno sin `confidence`.
4. El contrato original no cambia después de `preparar_cierres`.
5. Con el grafo y el catálogo de `tests/test_simulacion.py` (`_grafo_pequeno`, `_catalogo_pequeno`, `_parametros`): un cierre sobre el sentido **inverso** `'destino-sector-0'` con `closes_at=0` deja a la ruta `r_auto` (tramo `sector-destino-0`) como cerrada. Comprueba que nadie del grupo que obedece llega por `r_auto`, por ejemplo que el resultado difiere del de la corrida sin cierres, o que `_ruta_abierta_mas_cercana` no devuelve `r_auto`.
6. `ruta_cierres('incendio_2024', 'data')` termina en `cierres_vina_2024.json`; `ruta_cierres('otro')` es `None`.

## Criterios de aceptación

- [ ] `grep -n "in cerrados" src/simulacion/simulador.py`: todas las líneas usan `par(...)`.
- [ ] `app/main.py` ya no llama a `simular` con `[]` como cierres.
- [ ] El reloj de decisión usa resultados del barrido, no un valor repetido.
- [ ] La app sigue funcionando sin archivo de cierres (muestra el aviso y corre).
- [ ] `python3 -m py_compile app/main.py` no da error; todos los tests pasan.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q
```
