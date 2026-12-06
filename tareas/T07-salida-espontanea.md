# T07 · Salida espontánea por distancia al fuego

**Flujo:** A (A3) · **Depende de:** T03 y T06 · **Tamaño:** mediano

## Contexto

Punto 5 de `docs/conclusiones-datos.md`, paso A (P5-M2, P5-S2): quienes salen antes de la alerta lo hacen **cuando el fuego queda a menos de 1 km de su casa** (editable). Si eso no ocurre antes de la alerta, salen con el grupo siguiente («sale con la alerta»).

Hoy el simulador sortea una salida previa uniforme entre −30 y −5 min (`src/simulacion/simulador.py`, `_inicializar_grupos`). La distancia ya existe en la configuración (`comportamiento.distancia_salida_espontanea_m`, 1000), pero nada la usa. Desde T06, `src/amenaza/llegada.py::LlegadaFuego.minima_cerca` da la hora en que el fuego queda a un radio dado de un punto.

Mientras no existan los nodos con población (tarea futura), el punto de cada sector es su `centro` (`[lat, lon]`, en `gemelo['sectores']`).

## Archivos

- Modificar: `src/simulacion/simulador.py`, `src/gemelo/adapter.py`, `app/main.py`
- Crear: `tests/test_salida_espontanea.py`

## Qué hacer

### 1. `src/simulacion/simulador.py`

- Agrega a `DEFAULT_PARAMS`: `'llegada_fuego_sector': None` con el comentario `# {sector: minutos desde la alerta en que el fuego queda a la distancia de salida; None = sin datos}`.
- En `_inicializar_grupos`, para el grupo «sale antes de la alerta» (`pre`):
  - Si `p['llegada_fuego_sector']` es `None` (no hay datos de llegada): conserva el comportamiento actual (`-rng.uniform(5, 30)`).
  - Si es un dict y el valor del sector es un número **menor que 0** (el fuego llegó a la distancia antes de la alerta): `tiempo_salida` = ese valor; el grupo sale en ese minuto: desde A0c el simulador arranca antes de la alerta y lo simula desde su salida.
  - Si es un dict y el valor del sector es `None`, falta o es ≥ 0: no se crea el grupo `pre`. Esa población se suma a `post` y sale con la curva de salida.
- Agrega al resultado de `simular` la clave `'salida_previa'`: `'distancia_al_fuego'` si se usó el dict y `'aleatoria'` si no.
- No cambies nada más.

### 2. `src/gemelo/adapter.py`

Agrega:

```python
def llegada_por_sector(gemelo, llegada, radio_m):
    """{sector_id: datetime | None}: hora en que el fuego queda a radio_m del centro del sector."""
```

Usa `shapely.geometry.Point(lon, lat)` (ojo: el `centro` del sector es `[lat, lon]`) y `llegada.minima_cerca(punto, radio_m)[0]`.

Y:

```python
def minutos_desde_alerta(horas_por_sector, hora_alerta):
    """Convierte {sector: datetime | None} a {sector: minutos desde la alerta | None}.
    hora_alerta es 'HH:MM' y se interpreta en la fecha y la zona horaria de cada datetime."""
```

### 3. `app/main.py`

- Si existe `data/llegada_vina_2024.npz` (para el caso `vina_2024` o `incendio_2024`; usa un dict caso → archivo como en `src/amenaza/cierres.py`), cárgalo con `LlegadaFuego.cargar` y calcula una sola vez `horas = llegada_por_sector(gemelo, llegada, escenario.comportamiento['distancia_salida_espontanea_m'])`.
- En cada corrida, incluido cada paso del barrido de T03, pasa `parametros['llegada_fuego_sector'] = minutos_desde_alerta(horas, hora_alerta_de_esa_corrida)`. Revisa `barrido_alerta` de T03: el dict cambia con cada hora de alerta.
- Si no existe el archivo, no pases nada (queda `None`) y muestra `st.caption("Sin raster de llegada del fuego: la salida previa a la alerta es aleatoria (−30 a −5 min).")`.

## Tests (`tests/test_salida_espontanea.py`)

Reutiliza `_grafo_pequeno`, `_catalogo_pequeno` y `_parametros` de `tests/test_simulacion.py`, con `pct_sale_antes=0.2` y `pct_no_sale=0.0`.

1. `llegada_fuego_sector={'s1': -20}`: todos los grupos con `tiempo_salida < 0` tienen exactamente `-20`; `salida_previa == 'distancia_al_fuego'`.
2. `llegada_fuego_sector={'s1': None}`: ningún grupo tiene `tiempo_salida < 0` y la suma de `tamano` sigue siendo 100.
3. `llegada_fuego_sector={'s1': 15}` (el fuego llega después de la alerta): igual que el test 2.
4. Sin la clave: hay grupos con `tiempo_salida` entre −30 y −5; `salida_previa == 'aleatoria'`.
5. `minutos_desde_alerta({'s1': datetime(2024, 2, 2, 18, 17, tzinfo=timezone(timedelta(hours=-3))), 's2': None}, '18:37')` da `{'s1': -20.0, 's2': None}`.
6. `llegada_por_sector` con un `LlegadaFuego` de prueba. Reutiliza el constructor de geometrías de `tests/test_llegada.py` si puedes importarlo; si no, arma una grilla mínima a mano. Comprueba que un sector con centro dentro del radio devuelve un `datetime` y uno lejos devuelve `None`.

## Criterios de aceptación

- [ ] Sin datos de llegada, el comportamiento es idéntico al actual (los tests existentes no cambian).
- [ ] Con datos, nadie sale antes de la alerta en un sector donde el fuego no llegó a la distancia antes de la alerta.
- [ ] En el barrido, `llegada_fuego_sector` se recalcula para cada hora de alerta.
- [ ] Todos los tests pasan; `python3 -m py_compile app/main.py` no da error.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q
```
