# T07 · Salida espontánea por distancia al fuego

**Flujo:** A (A3) · **Depende de:** T03 y T06 · **Tamaño:** mediano

## Contexto

Punto 5 de `docs/conclusiones-datos.md`, paso A (P5-M2, P5-S2): quienes salen antes de la alerta lo hacen **cuando el fuego queda a menos de 1 km de su casa** (editable). Si eso no ocurre antes de la alerta, salen con el grupo siguiente («sale con la alerta»).

Hoy el simulador sortea una salida previa uniforme entre −30 y −5 min (`src/simulacion/simulador.py`, `_inicializar_grupos`). La distancia ya existe en la configuración (`comportamiento.distancia_salida_espontanea_m`, 1000), pero nada la usa. Desde T06, `src/amenaza/llegada.py::LlegadaFuego.minima_cerca` da la hora en que el fuego queda a un radio dado de un punto.

Mientras no existan los nodos con población (tarea futura), el punto de cada sector es su `centro` (`[lat, lon]`, en `gemelo['sectores']`).

## Archivos

- Modificar: `src/simulacion/simulador.py`, `src/gemelo/adapter.py`, `app/main.py`
- No toques `docs/` (el revisor actualiza D2 en `docs/modelo-matematico.md`).
- Crear: `tests/test_salida_espontanea.py`

## Qué hacer

### 1. `src/simulacion/simulador.py`

- Agrega a `DEFAULT_PARAMS`: `'llegada_fuego_sector': None` con el comentario `# {sector: minutos desde la alerta en que el fuego queda a la distancia de salida; None = sin datos}`.
- En `_inicializar_grupos`, para el grupo «sale antes de la alerta» (`pre`):
  - Si `p['llegada_fuego_sector']` es `None` (no hay datos de llegada): conserva el comportamiento actual (`-rng.uniform(5, 30)`).
  - Si es un dict y el valor del sector es un número **menor que 0** (el fuego llegó a la distancia antes de la alerta): `tiempo_salida` = ese valor; el grupo sale en ese minuto: desde A0c el simulador arranca antes de la alerta y lo simula desde su salida.
  - Si es un dict y el valor del sector es `None`, falta o es ≥ 0: no se crea el grupo `pre`. Esa población se suma a la que sale con la alerta (`al`) **antes** de repartirla entre quienes obedecen y quienes no: quien no vio el fuego sale con la alerta y se comporta como ese grupo (D3 de `docs/modelo-matematico.md`: `pct_obedece` se aplica a quienes salen con la alerta).
- En el camino sin datos, conserva la llamada `rng.uniform(5, 30)` en el mismo orden que hoy, para que las corridas con la misma semilla den lo mismo que antes.
- Agrega al resultado de `simular` la clave `'salida_previa'`: `'distancia_al_fuego'` si se usó el dict y `'aleatoria'` si no.
- No cambies nada más.

### 2. `src/gemelo/adapter.py`

Agrega:

```python
def llegada_por_sector(gemelo, llegada, radio_m):
    """{sector_id: datetime | None}: hora en que el fuego queda a radio_m del centro del sector."""
```

Usa `shapely.geometry.Point(lon, lat)` (ojo: el `centro` del sector es `[lat, lon]`) y `llegada.minima_cerca(punto, radio_m)[0]`.

Y, junto a `DATA_DIR_CASO`:

```python
CASO_A_RASTER = {'vina_2024': 'llegada_vina_2024.npz', 'incendio_2024': 'llegada_vina_2024.npz'}

def ruta_llegada(caso, data_dir='data'):
    """Path del raster de llegada del caso, o None si el caso no tiene raster en el mapa."""
```

Y:

```python
def minutos_desde_alerta(horas_por_sector, hora_alerta):
    """Convierte {sector: datetime | None} a {sector: minutos desde la alerta | None}.
    hora_alerta es 'HH:MM' y se interpreta en la fecha y la zona horaria de cada datetime."""
```

### 3. `app/main.py`

- Busca el raster con `ruta_llegada(escenario.caso, data_dir)`, donde `data_dir` es la misma carpeta del caso que ya usa la app (`REPO_ROOT / DATA_DIR_CASO[...]`, A1b). Si existe, cárgalo con `LlegadaFuego.cargar` y calcula una sola vez `horas = llegada_por_sector(gemelo, llegada, escenario.comportamiento['distancia_salida_espontanea_m'])`.
- Corrida simple: `parametros['llegada_fuego_sector'] = minutos_desde_alerta(horas, escenario.hora_alerta)`.
- Barrido: agrega a `barrido_alerta` el argumento opcional `horas=None`. Si no es `None`, en cada hora de alerta pon `p['llegada_fuego_sector'] = minutos_desde_alerta(horas, esa_hora)` (el dict cambia con cada hora). Agrega también `horas_json` a `_barrido_cacheado`, como `json.dumps({s: h.isoformat() if h else None ...}, sort_keys=True)`, para que la caché cambie si cambia la distancia, y vuelve a convertirlo a `datetime` adentro.
- `parametros` que va al barrido **no** debe llevar `llegada_fuego_sector` fijo de la corrida simple: el barrido lo recalcula.
- Si no existe el archivo, no pases nada (queda `None`) y muestra `st.caption("Sin raster de llegada del fuego: la salida previa a la alerta es aleatoria (−30 a −5 min).")`.

### 4. Corrección (segunda vuelta): el grupo sensible al fuego reacciona a lo que ocurra primero

Con la primera versión, si el fuego queda a la distancia **en el minuto de la alerta o después** (`valor ≥ 0`), el grupo `pre` pasaba entero a la curva de salida y podía salir hasta 50 min después de ver el fuego. Resultado: en el reloj de decisión el riesgo **bajaba** al retrasar la alerta (con fuego sintético: 1.131 con alerta a las 18:20 y 984 a las 18:30).

Regla nueva: esas personas siguen sumándose a las que salen con la alerta y se reparten por obediencia, pero **cada cohorte de esa parte sale en `min(τ_k, valor)`**: nadie del grupo sensible al fuego espera más allá del minuto en que ve el fuego.

- Usa los **mismos** `τ_k` de `_tiempos_salida` que la cohorte base (no sortees de nuevo).
- Si `τ_k ≤ valor`, o si `valor` es `None` o falta: un solo `Grupo` con la base y la parte `pre` juntas, como hoy. Si `τ_k > valor`: dos grupos, uno con la base en `τ_k` y otro con la parte `pre` en `valor`.
- Sin datos (`llegada_fuego_sector` es `None`) y con `valor` `None`, el resultado es idéntico al de la primera versión.

## Tests (`tests/test_salida_espontanea.py`)

Reutiliza `_grafo_pequeno`, `_catalogo_pequeno` y `_parametros` de `tests/test_simulacion.py`, con `pct_sale_antes=0.2` y `pct_no_sale=0.0`.

1. `llegada_fuego_sector={'s1': -20}`: todos los grupos con `tiempo_salida < 0` tienen exactamente `-20`; `salida_previa == 'distancia_al_fuego'`.
2. `llegada_fuego_sector={'s1': None}`: ningún grupo tiene `tiempo_salida < 0` y la suma de `tamano` sigue siendo 100.
3. `llegada_fuego_sector={'s1': 15}` (el fuego llega después de la alerta): igual que el test 2.
4. Sin la clave: hay grupos con `tiempo_salida` entre −30 y −5; `salida_previa == 'aleatoria'`.
4b. Con `{'s1': None}` y `pct_obedece=0.7`: la población que obedece es `0.7 × 100 × (1 − pct_no_sale)` = 70 (la de `pre` se repartió por obediencia), y la que no obedece, 30.
5. `minutos_desde_alerta({'s1': datetime(2024, 2, 2, 18, 17, tzinfo=timezone(timedelta(hours=-3))), 's2': None}, '18:37')` da `{'s1': -20.0, 's2': None}`.
6. `llegada_por_sector` con un `LlegadaFuego` de prueba: importa `_standard` de `tests/test_llegada.py` (isócronas cuadradas de 200/600/1000 m alrededor de `C`) y construye la grilla con `LlegadaFuego.desde_isocronas`. Un sector con centro en `C` (convertido a `[lat, lon]`) con radio 1000 devuelve un `datetime` de 18:00; uno en `C + (3000, 0)` con radio 1000 devuelve `None`.
7. `ruta_llegada('vina_2024', 'data')` termina en `llegada_vina_2024.npz`; `ruta_llegada('aluvion_2026')` es `None`.
8. (Corrección) Dos corridas con la misma semilla, `pct_sale_antes=0.2`, `pct_no_sale=0.0`: una con `{'s1': None}` y otra con `{'s1': 15}`. En la segunda: (a) la población con `tiempo_salida > 15` es exactamente el **80 %** de la población con `tiempo_salida > 15` de la primera (`pytest.approx`): la parte `pre` de esas cohortes salió en el minuto 15; (b) la población total sigue siendo 100; (c) ningún grupo tiene `tiempo_salida < 0`.

## Criterios de aceptación

- [ ] Sin datos de llegada, el comportamiento es idéntico al actual (los tests existentes no cambian).
- [ ] Con datos, nadie sale antes de la alerta en un sector donde el fuego no llegó a la distancia antes de la alerta.
- [ ] En el barrido, `llegada_fuego_sector` se recalcula para cada hora de alerta, y la clave de caché incluye las horas por sector.
- [ ] Los tests no importan `app/main.py` ni `streamlit`.
- [ ] Todos los tests pasan; `python3 -m py_compile app/main.py` no da error.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q
```
