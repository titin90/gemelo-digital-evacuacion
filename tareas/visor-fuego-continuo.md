# Visor · Avance continuo del fuego desde el raster de llegada

**Rama:** `simulacion-cierres-y-fuego` · **Depende de:** A7 (misma rama; no comparten archivos) · **Tamaño:** mediano

## Contexto

El visor (`src/visor/`) dibuja la amenaza como **un polígono por isócrona** (`frentes`), que aparece entero cuando pasa su hora. Las isócronas de 2024 están separadas por 20 a 40 min (18:00, 18:20, 18:40, 19:00, 19:40), así que el fuego avanza a saltos.

A2 ya interpola entre isócronas: `data/llegada_vina_2024.npz` (`src/amenaza/llegada.py::LlegadaFuego`) es una grilla de 10 m en UTM 19S (`EPSG:32719`) con el minuto de llegada del fuego a cada celda (`minutos`, desde `t_ref`; `NaN` sin fuego). Esta tarea dibuja el fuego desde ese raster: en cada instante, las celdas con llegada ≤ `tau`.

## Archivos

- Modificar: `src/visor/mapa.py`, `src/visor/plantilla.html`, `app/main.py` (solo para pasar el raster al visor), `tests/test_visor.py`
- No toques `src/simulacion/`, `src/amenaza/`, `tareas/` ni `docs/`.

## Qué hacer

### 1. `src/visor/mapa.py`

Agrega `fuego_para_visor(llegada, bbox, hora_alerta, paso_grados=0.0002, margen_grados=0.003) -> dict | None`:

- Arma una grilla **regular en lat/lon** que cubre `bbox` (el del gemelo: `lat_min`…) ampliado en `margen_grados` por lado, con paso `paso_grados` en latitud y `paso_grados * 1.2` en longitud (~22 m en ambos ejes a esta latitud). Fila 0 = latitud **máxima** (norte), como una imagen.
- Para cada centro de celda: transforma a `EPSG:32719` con un `pyproj.Transformer` (vectorizado sobre arrays de numpy, sin bucles de Python por celda) y toma el valor del raster en la celda que lo contiene (`col = floor((x − x0) / celda)`, `fila = floor((y − y0) / celda)`; fuera de la grilla = sin fuego).
- Convierte a **minutos desde la alerta**: `minutos + (t_ref − alerta)`, donde la alerta es `hora_alerta` (`'HH:MM'`) en la fecha y zona horaria de `t_ref`.
- Codifica como `int16` en décimas de minuto (`round(min × 10)`, recortado a ±32000), con `32767` para «sin fuego»; bytes little-endian en base64.
- Devuelve `{'bounds': [[lat_sur, lon_oeste], [lat_norte, lon_este]], 'w': columnas, 'h': filas, 'datos': base64}`, o `None` si `llegada` es `None` o ninguna celda tiene fuego.

En `datos_visor(...)` agrega el parámetro opcional `llegada=None` y la clave `'fuego': fuego_para_visor(llegada, gemelo['bbox'], hora_alerta)`. En `main()` (CLI) agrega `--raster` (por defecto `data/llegada_vina_2024.npz`; si no existe, `None`).

### 2. `src/visor/plantilla.html`

Si `D.fuego` existe:

- Decodifica `datos` a un `Int16Array` una sola vez. Crea un canvas fuera de pantalla de `w × h` y un `L.imageOverlay` con `bounds`, `opacity: 1`, `interactive: false`, debajo de las calles (pane `overlayPane`, `zIndex` bajo) y con `image-rendering` suave (no pixelado).
- Redibuja el canvas cuando `tau` cambió en 0,1 min o más desde el último dibujo (no en cada cuadro), y actualiza la imagen con `overlay.setUrl(canvas.toDataURL())`. Color de cada celda con llegada `a` (en minutos) y `tau`:
  - `a > tau` o sin fuego: transparente.
  - **Frente activo** (`tau − 10 < a ≤ tau`): naranja a rojo según la antigüedad: `rgba(239, 68, 68, α)` con `α` de 0,75 (recién alcanzada) a 0,45 (hace 10 min), y las celdas de los últimos 2 minutos en `rgba(249, 115, 22, 0.85)`.
  - **Quemado** (`a ≤ tau − 10`): `rgba(127, 29, 29, 0.30)`.
- Los polígonos de las isócronas siguen, pero **solo como contorno** (`fill: false`, `weight: 1`, `dashArray: '3 4'`, color `#b91c1c`, opacidad 0,6), visibles cuando pasó su hora, con su tooltip «Frente registrado de las HH:MM».
- Leyenda: reemplaza «Avance de la amenaza» por «Fuego (avance continuo, interpolado entre isócronas)» y agrega «Isócrona registrada (contorno)».

Si `D.fuego` no existe (visor generado sin raster, o el aluvión), todo queda como hoy: polígonos con relleno.

### 3. `app/main.py`

Donde se arma el visor (`datos_visor(...)` en la pestaña de la evacuación minuto a minuto): si `ruta_llegada(escenario.caso, data_dir)` existe, carga el raster una sola vez con una función `@st.cache_resource` que reciba la ruta como texto (`LlegadaFuego.cargar`) y pásalo como `llegada=`. Si no existe, `llegada=None`.

## Tests (`tests/test_visor.py`)

1. **Grilla y valores.** Con un `LlegadaFuego` armado desde las isócronas sintéticas de `tests/test_llegada.py` (`_standard`: cuadrados de 200/600/1000 m alrededor de `C`, 18:00/18:20/18:40) y un `bbox` de ±0,012° alrededor de `C` en lat/lon: `fuego_para_visor(..., hora_alerta='18:00')` devuelve `w × h` valores al decodificar; la celda que contiene `C` vale `0` (18:00 = alerta, tolerancia 10 décimas); la celda que contiene `C + (400, 0)` vale ≈ `100` (18:10, tolerancia 15 décimas); una esquina del bbox (fuera del perímetro) vale `32767`.
2. **Alerta desplazada.** Con `hora_alerta='18:20'`, la celda de `C` vale ≈ `−200`.
3. **Sin raster.** `fuego_para_visor(None, …)` es `None`, y `datos_visor` sin `llegada` trae `'fuego': None`.
4. **JavaScript válido.** El test de `node --check` existente pasa con datos que traen `fuego` y con datos sin `fuego`.

## Criterios de aceptación

- [ ] La grilla se arma sin bucles de Python por celda.
- [ ] El canvas del fuego se redibuja como máximo cada 0,1 min de `tau`, no en cada cuadro.
- [ ] Sin raster, el visor se ve como hoy.
- [ ] Todos los tests pasan.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q
```
