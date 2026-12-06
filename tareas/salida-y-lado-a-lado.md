# Salida con calles cerradas, 20 min antes de la alerta y lado a lado sincronizado

**Rama:** `salida-y-lado-a-lado` · **Tamaño:** mediano (tres partes independientes)

## Contexto

Tres problemas observados en la app con los datos reales (Censo 2017, 15.011 personas):

1. **Gente en riesgo sin que el fuego la toque.** Al salir, si la ruta del grupo tiene una calle **cerrada preventivamente** (`closes_at`: el fuego a 100 m) y no hay otra ruta sin calles cerradas, `Simulador._entrar(..., en_ruta=False)` marca al grupo en riesgo de inmediato. Con la alerta de las 18:37 son 1.055 personas. La regla de A7 (`docs/modelo-matematico.md`, R2) dice que el cierre preventivo sirve para **definir** rutas, y que solo el **alcance** (`reaches_at`) pone a la gente en riesgo. Si no hay alternativa cerrada, el grupo debe seguir la ruta que tenía.
2. **Margen antes de la alerta.** La línea de tiempo del visor empieza en el primer cierre o frente anterior a la alerta (con tope de 60 min). Para algunas horas de alerta empieza muy cerca de ella. Debe empezar **siempre al menos 20 min antes de la alerta**.
3. **Lado a lado.** Con dos mapas de horas de alerta distintas, cada uno tiene su propia ventana de tiempo. Al apretar «Ver el relato» en uno, el otro lo sigue por el reloj, pero la reproducción se detiene en el último momento del mapa que se apretó. Ambos deben partir a la hora más temprana de los dos y terminar a la hora más tardía de los dos, avanzando juntos.

## Archivos

- Modificar: `src/simulacion/simulador.py`, `src/visor/mapa.py`, `src/visor/plantilla.html`, `app/main.py` (solo la función `visor` y la vista «Lado a lado» de la pestaña de evacuación), `tests/test_alcance.py`, `tests/test_visor.py`
- No toques `src/convergencia/`, `src/amenaza/`, `tareas/`, `docs/` ni `data/`.

## Qué hacer

### 1. Salida con calles cerradas (`src/simulacion/simulador.py`)

En `_entrar`, rama `en_ruta=False` (salida desde el origen), el orden pasa a ser:

1. Si ningún tramo del camino está cerrado: sale por su camino, como hoy.
2. Si alguno está cerrado: `_reruta(grupo, u, t)` con la regla `'cerrado'`, como hoy. Si hay camino, sale por él.
3. **Nuevo.** Si no hay camino sin cerrados y **ningún** tramo del camino original está alcanzado (`_alcanzado`): **sale por su camino original**.
4. **Nuevo.** Si algún tramo del camino original está alcanzado: `_reruta(..., regla='alcanzado')`. Si hay camino, sale por él.
5. Si tampoco hay: queda en riesgo, como hoy.

La rama `en_ruta=True` no cambia. Actualiza el docstring de `_entrar`.

### 2. Al menos 20 min antes de la alerta (`src/visor/mapa.py`)

En `datos_visor`, el primer cuadro debe ser **como máximo** `-20` (minutos desde la alerta). Hoy `inicio = max(-60, min(antes) - 3)` solo si hay cierres o frentes anteriores al primer cuadro. La regla nueva es:

`inicio = min(cuadros[0]['t'], -20, max(-60, min(antes) - 3) si hay 'antes')`

Los cuadros que faltan se rellenan con cuadros vacíos, como hoy (`'ev': 0, 'ri': 0, 'ca': 0, 'oc': {}, 'fl': [], 'sg': ...`). Agrega la constante `MARGEN_ANTES_ALERTA_MIN = 20` a nivel de módulo.

### 3. Ventana común en lado a lado

**`src/visor/mapa.py`:**

- `datos_visor(..., recortar=True)`: con `recortar=False`, no aplica el recorte del final («último evento + 12 min»). En ambos casos, agrega a los datos `'ventana_natural': [ini, fin]`, en **minutos del día** (hora de la alerta + `t` del primer cuadro, y hora de la alerta + el `t` donde recortaría). Con `recortar=True`, la salida es la misma que hoy más esa clave.
- Nueva función `aplicar_ventana(datos, ini_dia, fin_dia)`. Convierte a minutos desde la alerta de esos datos (`ini_dia − alerta`, `fin_dia − alerta`) y luego:
  - quita los cuadros fuera de `[ini, fin]`;
  - rellena al principio con cuadros vacíos, minuto a minuto, si el primero empieza después de `ini`;
  - rellena al final copiando las cifras del último cuadro (`ev`, `ri`, `sg`; con `ca: 0`, `oc: {}`, `fl: []`), si el último termina antes de `fin`.

  Devuelve los datos modificados. Los `eventos` fuera de la ventana se quitan.

**`app/main.py`, vista «Lado a lado»:** arma los datos de los dos mapas con `recortar=False`, calcula `ini = min(ini de los dos)` y `fin = max(fin de los dos)` desde `ventana_natural`, aplica `aplicar_ventana` a los dos y recién entonces arma los iframes. La vista «Un mapa» no cambia. Para separar «armar datos» de «dibujar el iframe», puedes partir `visor()` en dos funciones.

**`src/visor/plantilla.html`, sincronización** (solo cuando `D.sync` existe):

- **Momentos clave del otro mapa.** Al cargar, cada visor envía `{eventos: [horas del día de sus EVENTOS]}` (hora de la alerta + `t`). Cuando recibe ese mensaje de otro visor por primera vez, responde con los suyos, para que ambos se conozcan aunque carguen en distinto orden.
- **Quién avanza.** El visor donde se aprieta «Ver el relato» o «Libre» es el **líder**: avanza su reloj y envía `{reloj}` como hoy. Además envía `{accion: 'arrancar', relato}`. El otro deja de avanzar por su cuenta y solo sigue el reloj recibido, mostrando sus propias tarjetas a medida que pasan sus eventos (como hoy con `eventoVigente`).
- **Pausas del relato.** El líder se detiene ~4,2 s en los momentos clave de **los dos** mapas: los propios (mostrando su tarjeta) y los del otro (sin tarjeta propia; el otro muestra la suya al recibir el reloj). Si dos momentos están a menos de 0,5 min, cuentan como uno.
- **Inicio y fin.** El relato parte en `max(tMin, primer momento de los dos − 3)`. Termina en `tMax`, que ahora es el mismo para los dos, y no en el último evento propio. La pausa infinita del evento `'final'` solo aplica si es el último momento de los dos.
- **Pausar.** Pausar en cualquiera de los dos envía `{accion: 'detener'}`, y ambos quedan detenidos.

Sin `D.sync` (vista «Un mapa»), el visor se comporta exactamente como hoy.

## Tests

**`tests/test_alcance.py`** (grafo `_grafo()` y `CATALOGO`/`PARAMS` del archivo; todos salen en el minuto 10):

1. **Cerrado sin alternativa, sin alcance: sigue su ruta.** `m-d-0` y `m-x-0` con `closes_at: 0` y `reaches_at: None`: evacuados 100, en riesgo 0. Antes, en riesgo 100.
2. **Ruta alcanzada: busca evitando solo alcanzados.** `m-d-0` con `closes_at: 0, reaches_at: 5` y `m-x-0` con `closes_at: 0, reaches_at: None`: evacuados 100 y `'m-x-0'` en `colas_por_tramo`.
3. **Todo alcanzado: en riesgo.** `m-d-0` y `m-x-0` con `closes_at: 0, reaches_at: 5`: en riesgo 100.
4. Los tests existentes, incluido el test 6 de A7 (cerrado con alternativa abierta → reruta), siguen pasando sin cambios.

**`tests/test_visor.py`:**

5. **Margen de 20 min.** Un resultado sin cierres ni frentes anteriores a la alerta da un primer cuadro con `t <= -20`.
6. **`ventana_natural`.** Con `recortar=True` el último cuadro coincide con `ventana_natural[1] − alerta`. Con `recortar=False` hay al menos tantos cuadros como con `recortar=True`.
7. **`aplicar_ventana`.** Con datos de alerta `'18:00'` y ventana `[17:30, 19:00]` en minutos del día (1050, 1140): el primer cuadro es `t = -30` y el último `t = 60`, minuto a minuto, sin huecos. Un cuadro de relleno al final copia `ev` y `ri` del último cuadro original.
8. El test de `node --check` sigue pasando, con datos que traen `sync` y con datos sin `sync`.

## Criterios de aceptación

- [ ] Al salir, nadie queda en riesgo solo por un cierre preventivo.
- [ ] El visor empieza siempre al menos 20 min antes de la alerta.
- [ ] En «Lado a lado», los dos mapas tienen la misma ventana (inicio más temprano, término más tardío) y avanzan juntos hasta el final, con pausas en los momentos de ambos.
- [ ] «Un mapa» se comporta como hoy, salvo el margen de 20 min.
- [ ] Todos los tests pasan.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q
```
