# Visor · Animación fluida: transición entre minutos y partículas de flujo

**Rama:** `visor-animacion-fluida` (desde `main`) · **Tamaño:** mediano

## Contexto

La pestaña «Simulación animada» de la app embebe el visor de `src/visor/`:

- `registro.py` guarda, al final de cada minuto, cuántas personas hay en cada tramo (`ocupacion`).
- `mapa.py` (`datos_visor`) convierte eso en cuadros (`cuadros[k].oc = {indice_tramo: personas}`). Los tramos se indexan **sin sentido** (`par`): ambos sentidos comparten índice y geometría.
- `plantilla.html` dibuja cada cuadro: el grosor y el color de cada tramo según su ocupación. Al reproducir, avanza **un cuadro entero por tic** (`setInterval`).

La animación se ve a saltos por dos razones: cada minuto cambia de golpe, y en un minuto un paquete de personas puede cruzar varios tramos. Esta tarea agrega:

1. **Transición continua entre minutos:** el tiempo de la animación pasa a ser continuo, y la ocupación de cada tramo se interpola **linealmente** entre el minuto anterior y el siguiente. No uses splines ni polinomios: un spline cúbico se pasa de los valores (puede dar personas negativas) y un polinomio de alto grado oscila.
2. **Partículas de flujo:** puntos que avanzan por los tramos con gente en tránsito, en el sentido del movimiento y a la velocidad libre del tramo, con densidad proporcional a las personas. Muestran el flujo que simula el modelo; no son individuos.

**No se toca el simulador** (`src/simulacion/`) ni cambia ningún resultado.

## Archivos

- Modificar: `src/visor/registro.py`, `src/visor/mapa.py`, `src/visor/plantilla.html`, `tests/test_visor.py`
- No toques `src/simulacion/`, `app/main.py`, `tareas/` ni `docs/`.

## Qué hacer

### 1. `src/visor/registro.py`

En `_registrar(t)`, además de `ocupacion`, guarda en cada fila de la serie:

- `'flujo'`: lista de `[edge_id, modo, en_transito, en_cola]` agregada por `(edge_id, modo)`, donde `edge_id = pkg.camino[0]` (id **con** sentido, como `'a-b-0'`), `modo = self._grupos[pkg.grupo].modo`, y:
  - `en_transito` = personas de paquetes con `pkg.listo > t` (todavía recorren el tramo);
  - `en_cola` = personas de paquetes con `pkg.listo <= t` (llegaron al final y esperan capacidad).
  Redondea a 1 decimal y omite las entradas con `en_transito + en_cola < 0.5`.
- Guarda también, una sola vez por `(edge_id, modo)` que aparezca, el tiempo libre del tramo: `self.tiempos_tramo[(edge_id, modo)] = self._t(edge_id, modo)` (minutos).

En `simular_registrado`, agrega al resultado `resultado['tiempos_tramo'] = {edge_id: {modo: minutos}}`.

### 2. `src/visor/mapa.py`

- En `_Tramos`, guarda el id con sentido con el que se registró cada geometría (`self.origen[indice] = edge_id`). La geometría va de `u` a `v` de ese id.
- Escribe `sentido(edge_id) -> int`: `1` si `edge_id` va de `u` a `v` igual que `self.origen` de su índice; `-1` si va al revés (mismo `par`, `u` y `v` invertidos).
- En cada cuadro agrega `'fl'`: lista de `[indice, sentido, modo, en_transito, en_cola]`, con `en_transito` y `en_cola` redondeados a entero y omitiendo las entradas donde ambos son 0.
- Agrega a los datos `'tt'`: `{f'{indice}|{modo}': minutos}` desde `resultado['tiempos_tramo']`, con 3 decimales. Si un tramo tiene el mismo modo en ambos sentidos, usa el menor.
- `'cuadros'` mantiene `t`, `ev`, `ri`, `ca` y `oc` como hoy.

### 3. `src/visor/plantilla.html`

**Tiempo continuo.**

- La variable de la animación es `tau` (minutos desde la alerta, número real). El slider pasa a `min = D.cuadros[0].t`, `max = D.cuadros.at(-1).t`, `step = 0.05`, y su valor es `tau`.
- `mostrar(tau)`: busca el índice `k` con `D.cuadros[k].t <= tau < D.cuadros[k+1].t` (búsqueda binaria) y `alfa = (tau − t_k) / (t_{k+1} − t_k)`.
- **Ocupación interpolada:** para cada tramo, `p = (1 − alfa)·oc_k + alfa·oc_{k+1}` (un tramo ausente vale 0). Los tramos con `p < 0.5` se quitan; los demás se crean o se restilan con `p`, como hoy en `dibujarGente`.
- **Cifras interpoladas:** `ev`, `ca` y `ri` también se interpolan linealmente (y se redondean al mostrarlas). El reloj muestra `hora(tau)` redondeada al minuto.
- **Lo discreto, solo cuando cambia:** frentes, cierres y plan usan `tau`, pero `dibujarPlan` (borra y rehace capas y la lista de sectores) solo se llama cuando cambia el plan vigente (`planEn(tau)` devuelve otro objeto). `dibujarCierres` debe recorrer la lista ordenada con un puntero (o solo cuando `floor(tau)` cambia), no rehacer las 6.000 líneas en cada cuadro.
- **Reproducción:** reemplaza `setInterval` por `requestAnimationFrame`. `vel` sigue siendo milisegundos por minuto simulado (1x = 300, 2x = 120, 5x = 50): en cada cuadro, `tau += dt_ms / vel`. Al llegar al final, se detiene.

**Partículas de flujo.**

- Dibújalas en un `<canvas>` propio superpuesto al mapa (en un pane de Leaflet o posicionado sobre `#mapa`, con `pointer-events: none`), redibujado en cada `requestAnimationFrame` mientras se reproduce y en cada `mostrar` cuando se mueve el slider. Reajusta su tamaño con el `ResizeObserver` existente y reproyecta en `zoomend` y `moveend`.
- Precalcula, por tramo y por zoom, la polilínea en píxeles (`map.latLngToContainerPoint`) y sus largos acumulados. Recalcula ese caché solo en `zoomend`/`moveend`, y solo para los tramos que tienen flujo.
- Por cada entrada `[i, sentido, modo, en_transito, en_cola]` de los cuadros `k` y `k+1`, interpola `en_transito` con `alfa` (como la ocupación). Número de partículas: `n = en_transito / PERSONAS_POR_PARTICULA`, con `PERSONAS_POR_PARTICULA = max(1, ceil(max_k(ca_k) / 1500))` (así nunca hay más de ~1.500 partículas en total) y a lo más 40 por tramo.
- Partícula `j` (de 0 a `ceil(n) − 1`) en el tramo `i`: fracción recorrida `f = (j / ceil(n) + tau / T) mod 1`, con `T = D.tt[i|modo]` (si falta, 1 minuto). Si `sentido = −1`, la posición es `1 − f`. Opacidad `min(1, n − j)`, para que aparezcan y desaparezcan sin parpadeo.
- Estilo: círculo de 2,5 px de radio, color `#1d4ed8` a pie y `#7c3aed` en auto, con borde blanco de 1 px. Agrega a la leyenda: «Flujo de personas (puntos en movimiento; a pie / en auto)».
- **Cola:** no se dibuja con partículas; ya la muestra el grosor y el color del tramo.
- Con `prefers-reduced-motion: reduce`, no dibujes partículas ni reproduzcas en continuo: el botón avanza de a un minuto como hoy.

**Contrato de los datos:** el HTML debe funcionar también con datos sin `fl` ni `tt` (un visor generado antes de este cambio): en ese caso no hay partículas, solo la transición.

### 4. Segunda vuelta: fluidez

Medición de la primera versión (zoom inicial, tramos de 13 a 17 px en pantalla): a 2x una partícula de auto avanza ~35 px por cuadro, más que su tramo, y las partículas equiespaciadas producen aliasing (parecen parpadear o retroceder). Además, como cada partícula da vueltas en su tramo, no se ve un flujo continuo, y la ocupación se enciende y apaga cada 0,12 s. Cambios, solo en `plantilla.html`:

1. **Velocidad en pantalla separada del tiempo simulado.** Las partículas muestran sentido y velocidad relativa, no posiciones exactas. Velocidad en píxeles por segundo **reales** (no por minuto simulado): `VEL_PX_S = {pie: 12, auto: 40}`, multiplicada por `0.35` en tramos donde `en_cola > en_transito`. La posición avanza con un reloj propio (`performance.now()`), también cuando la reproducción está en pausa, mientras haya flujo en el cuadro actual. Ya no se usa `tau / T` ni `D.tt` para mover partículas (`tt` se mantiene en los datos). Agrega a la leyenda: «Dirección y velocidad relativa reales; la posición de cada punto es ilustrativa».
2. **Estelas y fases aleatorias.** En cada cuadro, en vez de `clearRect`, atenúa el canvas con `ctx.globalCompositeOperation = 'destination-out'` y un relleno de alfa `0.18` (y vuelve a `'source-over'` para dibujar), de modo que cada partícula deja un rastro que se desvanece. Al mover o hacer zoom el mapa, limpia el canvas por completo. Las partículas de un tramo salen en fases pseudoaleatorias fijas (un hash del índice del tramo y de `j`, no `j / n`). Su cantidad depende del **largo en píxeles** del tramo y de las personas: `n = min(40, (en_transito / PERSONAS_POR_PARTICULA) , largo_px / 6)`; con al menos 1 si hay personas en tránsito. Radio 2 px, sin borde.
3. **Ocupación suavizada en el tiempo.** Para dibujar las líneas, la ocupación de cada tramo en `tau` es el promedio ponderado de los cuadros entre `tau − 2` y `tau + 2` minutos, con peso triangular `max(0, 1 − |t_k − tau| / 2)` (y normalizado por la suma de pesos). Aplica lo mismo a `en_transito` para la cantidad de partículas. Las líneas de ocupación bajan a opacidad `0.55` y grosor `min(1.5 + sqrt(p) / 2.5, 9)`. Las cifras de la barra lateral siguen con interpolación lineal (no se suavizan).
4. **Velocidades de reproducción.** Opciones del selector: `1x = 1000`, `2x = 500` (seleccionada por defecto) y `5x = 200` ms por minuto simulado.

Lo demás de la primera vuelta se mantiene (tiempo continuo, `requestAnimationFrame`, plan y cierres solo cuando cambian, datos sin `fl`/`tt`, movimiento reducido).

## Tests (`tests/test_visor.py`)

Usa el grafo `a → b → c` y los `PARAMS` del archivo (500 personas a pie por `a-b-0`, `b-c-0`).

1. **Flujo cuadra con la ocupación.** En cada fila de la serie, la suma de `en_transito + en_cola` de `flujo` es igual a `en_camino` (tolerancia 1). Todas las entradas tienen `modo == 'pie'` y `edge_id` en `{'a-b-0', 'b-c-0'}`.
2. **Tiempos de tramo.** `resultado['tiempos_tramo']['a-b-0']['pie']` es igual a lo que devuelve el simulador para ese tramo (`Simulador(...)._t('a-b-0', 'pie')`) y es positivo.
3. **Sentido.** Con un grafo que además tiene `b → a` (`'b-a-0'`, misma geometría invertida), `_Tramos` asigna el mismo índice a `a-b-0` y `b-a-0`; `sentido('a-b-0') == 1` y `sentido('b-a-0') == -1` si `a-b-0` se registró primero.
4. **Datos del mapa.** `datos_visor` devuelve `tt` con claves `'<indice>|pie'`, y cada cuadro trae `fl` con entradas `[indice, 1, 'pie', en_transito, en_cola]` (en este grafo todos avanzan en el sentido de la geometría).
5. **Sin cambios en el simulador.** El test existente `test_serie_calza_con_el_simulador` sigue pasando sin cambios.
6. **JavaScript válido.** Extrae el contenido del `<script>` de `html_visor(datos)` a un archivo temporal y, si `node` está disponible (`shutil.which('node')`), `node --check` termina sin error; si no está, el test se salta con `pytest.skip`.

## Criterios de aceptación

- [ ] `git diff --stat` no toca `src/simulacion/` ni `app/main.py`.
- [ ] La reproducción usa `requestAnimationFrame` y tiempo continuo; no queda `setInterval`.
- [ ] `dibujarPlan` solo se ejecuta cuando cambia el plan vigente.
- [ ] El HTML funciona con datos sin `fl`/`tt`.
- [ ] Todos los tests pasan.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q
```
