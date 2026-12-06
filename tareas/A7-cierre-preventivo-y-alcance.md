# A7 · Cierre preventivo y alcance del fuego

**Rama:** `simulacion-cierres-y-fuego` · **Tamaño:** mediano

## Contexto

El contrato de cierres trae `closes_at`: el minuto en que el fuego queda **a menos de `margen_m` (100 m)** de cada tramo (`src/amenaza/llegada.py::cierres_desde_llegada`). Es un **cierre preventivo**. Pero el simulador lo usa como si fuera el fuego mismo (reglas R1 y R2 de `docs/modelo-matematico.md`):

- **R1** (paso 1 de `simular`): quien está en un tramo que se cierra queda **en riesgo**.
- **R2** (`_entrar`): al pasar al tramo siguiente, si **cualquier** tramo del camino que falta está cerrado, reruta; si no hay alternativa, queda en riesgo.

Resultado: un grupo que ya va por su ruta queda «alcanzado por el fuego» cuando la calle se cierra por prevención, con el fuego todavía a 100 m.

Esta tarea separa dos momentos por tramo:

| | Qué es | Para qué se usa |
| --- | --- | --- |
| **Cierre preventivo** `c_e` (`closes_at`) | El fuego queda a `margen_m` del tramo | Definir rutas: plan de convergencia, asignación al salir y reruteo de quien **todavía no sale** |
| **Alcance** `a_e` (`reaches_at`, nuevo) | El fuego llega al tramo mismo | Decidir quién queda **en riesgo** |

Regla: **si la ruta ya está definida, se sigue.** Quien va en camino ignora los cierres preventivos; queda en riesgo solo si el fuego alcanza el tramo donde está, y si el fuego ya alcanzó un tramo que le falta, reruta evitando los tramos alcanzados.

## Archivos

- Modificar: `src/simulacion/simulador.py`, `src/amenaza/llegada.py`, `src/amenaza/cierres.py`
- Crear: `tests/test_alcance.py`
- No toques `src/convergencia/`, `src/visor/`, `app/main.py`, `tareas/` ni `docs/` (el revisor actualiza R1 y R2 del modelo).

## Qué hacer

### 1. `src/amenaza/llegada.py`

- En `cierres_desde_llegada(grafo, llegada, margen_m=100)`, además de `closes_at` (con `margen_m`), calcula el alcance con `llegada.minima_cerca(geom, llegada.celda)` (radio de una celda: el tramo mismo). Cada cierre lleva **siempre** la clave `'reaches_at'`: la hora ISO (sin microsegundos, como `closes_at`) o `None` si el fuego nunca alcanza el tramo dentro del perímetro.
- `unir_cierres`: al quedarse con el cierre más temprano de un `edge`, `reaches_at` es el **más temprano** de los dos (un `None` cuenta como «nunca»).
- El contrato que escribe `scripts/cierres_desde_isocronas.py` hereda `reaches_at` sin cambiar el script (`json.dump` escribe `None` como `null`).

### 2. `src/amenaza/cierres.py`

`preparar_cierres` conserva `reaches_at` en cada dict de salida cuando la clave existe en el cierre de entrada (también si es `None`), y le aplica el mismo `adelantar_minutos` que a `closes_at` (ISO → ISO, número → número; `None` queda `None`). Si la clave no existe en la entrada, tampoco existe en la salida.

### 3. `src/simulacion/simulador.py`

- `DEFAULT_PARAMS`: agrega `'minutos_alcance_tras_cierre': 5` con el comentario `# si un cierre no trae reaches_at: el fuego alcanza el tramo N min después del cierre preventivo (100 m a ~20 m/min); a calibrar`.
- `_parse_cierres` (y donde se arma `self.cierre_min`): arma además `self.alcance_min = {par: minuto}`:
  - Si el cierre trae la clave `reaches_at` con valor: ese minuto (mismo parseo que `closes_at`).
  - Si trae `reaches_at: None`: no se agrega (nunca alcanza).
  - Si no trae la clave: `closes_at + minutos_alcance_tras_cierre`.
  - Varios cierres del mismo `par`: el mínimo.
- Escribe `_alcanzado(edge, t)`: `t >= self.alcance_min.get(par(edge), inf)`.
- **R1 nueva (paso 1 de `simular`):** queda en riesgo quien está en un tramo **alcanzado** (`_alcanzado(pkg.camino[0], t)`), no en uno cerrado.
- **R2 nueva (`_entrar`):** agrega el parámetro `en_ruta=False`.
  - `en_ruta=False` (salida desde el origen, las dos llamadas del paso 2): igual que hoy, con `_cerrado`: cierre preventivo, reruteo con `_cerrado`.
  - `en_ruta=True` (la llamada del paso 4, al pasar al tramo siguiente): si algún tramo del camino que falta está **alcanzado**, reruta desde el nodo actual evitando tramos **alcanzados** (los cerrados preventivamente se pueden usar); si no hay camino, queda en riesgo. Si ninguno está alcanzado, sigue su camino aunque esté cerrado preventivamente.
- `_reruta(grupo, u, t, bloqueado=None)`: `bloqueado` es la función que decide si un tramo no se puede usar; por defecto `self._cerrado`. Úsala en las dos búsquedas (resto de rutas del catálogo y Dijkstra en el grafo). Desde `_entrar(..., en_ruta=True)` pásale `self._alcanzado`.
- La convergencia sigue usando `self.cierre_min` (preventivo): no cambia.
- Agrega al resultado `'alcance_por_tramo_min'`: cuántos pares tienen alcance (`len(self.alcance_min)`), solo como dato.

## Tests (`tests/test_alcance.py`)

Usa un grafo propio para tener tiempos largos y cuentas simples (no importes `app/main.py` ni `streamlit`):

```python
def _grafo():
    G = nx.MultiDiGraph()
    for n in ('o', 'm', 'd', 'x'):
        G.add_node(n)
    G.add_edge('o', 'm', key=0, length=3000.0, highway='footway', lanes=1)
    G.add_edge('m', 'd', key=0, length=1000.0, highway='footway', lanes=1)
    G.add_edge('m', 'x', key=0, length=500.0, highway='footway', lanes=1)
    G.add_edge('x', 'd', key=0, length=500.0, highway='footway', lanes=1)
    return G

CATALOGO = {'sectores': {'s1': {'poblacion': 100}},
            'rutas': [{'id': 'r', 'sector': 's1', 'destino': 'd', 'modo': 'pie',
                       'tramos': ['o-m-0', 'm-d-0'], 'tiempo_libre': 60.0}]}

PARAMS = {'proporcion_auto_pie': 0.0, 'pct_sale_antes': 0.0, 'pct_no_sale': 0.0, 'pct_obedece': 1.0,
          'distribucion_salida': 'uniforme', 'tiempo_salida': (10, 10), 'cohortes_salida': 1,
          'convergencia': {'activa': False}, 'duracion': 300}
```

Todos salen en el minuto 10 por `o-m-0`. Sea `T = Simulador(...)._t('o-m-0', 'pie')` (unos 40 min: el test lo lee, no lo fija). Con `G` igual para `'auto'` y `'pie'` y semilla 1:

1. **La ruta definida se sigue.** Cierre `{'edge': 'o-m-0', 'closes_at': 12, 'reaches_at': None}`: evacuados 100, en riesgo 0. (Con la regla anterior, los 100 quedaban en riesgo en el minuto 12).
2. **El alcance sí cuenta.** `{'edge': 'o-m-0', 'closes_at': 12, 'reaches_at': 20}`: en el minuto 20 los 100 siguen en `o-m-0` (salen en `10 + T > 20`): en riesgo 100.
3. **Sin `reaches_at`, alcance = cierre + N.** `{'edge': 'o-m-0', 'closes_at': 12}` sin la clave: en riesgo 100 (alcance en 17). Con `'minutos_alcance_tras_cierre': 400`: evacuados 100.
4. **Reruteo en camino por alcance.** `{'edge': 'm-d-0', 'closes_at': 0, 'reaches_at': 5}`: el grupo sale en 10 por la ruta del catálogo (`o-m-0` no está cerrado; `m-d-0` sí, pero la salida desde el origen reruta: ver test 5). Para aislar el reruteo en camino usa `closes_at: 1000` y `reaches_at: 5`: al llegar a `m`, `m-d-0` está alcanzado y el grupo sigue por `m-x-0`, `x-d-0`. Evacuados 100, en riesgo 0 y `'m-x-0'` en `colas_por_tramo`.
5. **Sin alternativa en camino.** Igual que el 4, pero además `{'edge': 'm-x-0', 'closes_at': 1000, 'reaches_at': 5}`: en riesgo 100.
6. **El cierre preventivo sigue rigiendo la salida.** `{'edge': 'm-d-0', 'closes_at': 0, 'reaches_at': None}`: al salir en 10, el camino tiene un tramo cerrado y reruta por `m-x-0`, `x-d-0` desde el origen: evacuados 100 y `'m-d-0'` **no** está en `colas_por_tramo`.
7. **Cerrado pero no alcanzado se puede usar en camino.** `{'edge': 'm-d-0', 'closes_at': 15, 'reaches_at': None}` (se cierra después de la salida): el grupo sigue por `m-d-0`. Evacuados 100 y `'m-x-0'` no está en `colas_por_tramo`.
8. **`preparar_cierres`.** Con `adelantar_minutos=10`: `reaches_at` ISO `"2024-02-02T18:30:00-03:00"` pasa a `18:20`; `None` sigue `None`; un cierre sin la clave sale sin la clave.
9. **`cierres_desde_llegada` escribe `reaches_at`.** Con las isócronas de `tests/test_llegada.py` (`_standard`): el tramo de `C + (400, 0)` a `C + (500, 0)` tiene `closes_at` ≈ 18:05 y `reaches_at` ≈ 18:10 (tolerancia 1 min); un tramo de `C + (1050, 0)` a `C + (1080, 0)` (fuera del perímetro de 1000 m, a menos de 100 m del fuego) tiene `closes_at` ≈ 18:40 y `reaches_at` `None`.
10. **`unir_cierres`.** Dos cierres del mismo `edge` con `reaches_at` `18:30` y `None`: el resultado tiene `18:30`; con `18:30` y `18:20`: `18:20`.

Los tests existentes de cierres (`tests/test_cierres.py`, `tests/test_simulacion.py`, `tests/test_flujo.py`) usan cierres sin `reaches_at` con `closes_at = 0`: con alcance en 5 min deben seguir pasando. Si alguno cambia, explica por qué en el informe; no cambies su valor esperado sin justificarlo.

## Criterios de aceptación

- [ ] Quien ya va en camino solo queda en riesgo por alcance (`_alcanzado`), nunca por cierre preventivo.
- [ ] La salida desde el origen y la convergencia siguen usando el cierre preventivo.
- [ ] Los contratos sin `reaches_at` funcionan (alcance = cierre + `minutos_alcance_tras_cierre`).
- [ ] Todos los tests pasan.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q
```
