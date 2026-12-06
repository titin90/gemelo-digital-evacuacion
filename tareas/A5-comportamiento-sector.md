# A5 · Comportamiento por sector y campamentos como subsectores

**Flujo:** A (A5, integración I-4) · **Depende de:** A3, A4 y C4 (interfaz I5) · **Tamaño:** grande

## Contexto

A4 solo avisa que el modelo no incluye a los campamentos, donde vivía la mayoría de las víctimas de 2024. C4 ya entrega las personas en campamentos por sector (`src/campamentos/campamentos.py`; su script escribe `data/campamentos_por_sector.json` con `{"personas_por_sector": {sector_id: personas}, "total", "sin_dato": [nombres], ...}`).

Esta tarea:

- Permite que cada sector tenga su propio comportamiento (`docs/producto.md`: «ajustable por sector»).
- Modela cada campamento como un **subsector** (`'<sector>-campamento'`) que usa las rutas de su sector padre y el comportamiento **pesimista** por defecto (`docs/conclusiones-datos.md`, P8-S1).
- Suma o resta esas personas según la fuente de la población (P8-M2): el Censo 2017 no las contó, así que se **suman**; las huellas de edificios sí, así que se **restan** del padre.
- Muestra en la app «Personas en riesgo en campamentos: N» en lugar del aviso de A4.

## Archivos

- Modificar: `src/simulacion/simulador.py`, `src/config/escenario.py`, `src/gemelo/adapter.py`, `app/main.py`
- Crear: `tests/test_comportamiento_sector.py`
- No toques `src/campamentos/` (es de C4), `tareas/` ni `docs/`.

## Qué hacer

### 1. `src/simulacion/simulador.py`

**a. Comportamiento por sector.**

- Agrega a `DEFAULT_PARAMS`: `'comportamiento_por_sector': {}` con el comentario `# {sector_id: {pct_sale_antes, pct_no_sale, pct_obedece, tiempo_salida, proporcion_auto_pie}}: sobrescribe los globales en ese sector`.
- En `_inicializar_grupos`, calcula para cada sector `ps = {**p, **p['comportamiento_por_sector'].get(sector_id, {})}` y usa `ps` en vez de `p` para `pct_obedece`, `pct_sale_antes`, `pct_no_sale`, `proporcion_auto_pie` y la llamada a `_tiempos_salida(rng, ps)`. Sin entradas en el dict, el resultado es idéntico al actual (mismas llamadas a `rng`, en el mismo orden).

**b. Subsectores que usan las rutas de otro sector.**

Un sector del catálogo puede traer `'rutas_de': '<sector_padre>'` y `'campamento': True`.

- Agrega a `Grupo` el campo `sector_rutas: str = ''`. En `_inicializar_grupos`, `sector_rutas = sector.get('rutas_de') or sector_id`. Si `rutas_de` nombra un sector que no está en `catalogo['sectores']`, lanza `ValueError` con ambos ids.
- **Toda búsqueda de rutas, destinos, demanda o asignación usa `g.sector_rutas`; `g.sector` queda solo para los resultados.** Los lugares son:
  - `_ruta_asignada(...)` y `_rutas_para(...)`, cuando se llaman para un grupo (en `_inicializar_grupos`, para la parte `pre` y para las cohortes de la alerta);
  - `_reruta`: el filtro `ruta.get('sector') != sector` y `self._destinos.get((sector, modo))`;
  - el paso de convergencia: la clave de la demanda y del último en salir, `k = (g.sector_rutas, g.modo)`. Así la gente del subsector cuenta en la demanda del plan de su padre;
  - la asignación al salir: `self.asignacion.get((g.sector_rutas, g.modo))`.

  Busca con `grep -n "g.sector\|sector = g\." src/simulacion/simulador.py` y revisa cada uso. Los de los resultados (`en_riesgo`, `evacuados`, `no_salieron`, `pendientes`, `balance`, `grupos`) siguen con `g.sector`.
- **Llegada del fuego (A3).** El valor de `llegada_fuego_sector` de un sector es `llegada[sector_id]` si la clave existe; si no, el de `llegada[sector_rutas]`. Un subsector sin dato propio hereda el de su padre.
- **Resultado.** Agrega `'personas_en_riesgo_campamentos'`: la suma de `personas_en_riesgo_por_sector` de los sectores del catálogo con `'campamento': True`. Si no hay ninguno, `0.0`.

### 2. `src/config/escenario.py` (tu zona: grupo `comportamiento` y `parametros_simulacion`)

- En `_defaults_comportamiento` agrega `"por_sector": {}` y `"campamentos_comportamiento": "pesimista",  # P8-S1`.
- Escribe `traducir_comportamiento(c, base=None) -> dict` (función de módulo): traduce las claves del escenario a las del simulador.

  | Escenario | Simulador |
  | --- | --- |
  | `pct_sale_antes_alerta` | `pct_sale_antes` |
  | `pct_no_sale` | `pct_no_sale` |
  | `pct_obedece` | `pct_obedece` |
  | `tiempo_salida_t5_min` + `tiempo_salida_t95_min` | `tiempo_salida` = `(t5, t95)` |
  | `proporcion_auto_pie` | `proporcion_auto_pie` |

  Solo traduce las claves presentes en `c`. Si `c` trae solo uno de t5 o t95, el otro sale de `base` (el comportamiento global del escenario); si no hay `base`, no se emite `tiempo_salida`. Las demás claves (`distancia_salida_espontanea_m`, `_nota`, etc.) se ignoran.
- `parametros_simulacion(self, semilla=42, subsectores_campamento=())`:
  - Usa `traducir_comportamiento(self.comportamiento)` para las claves globales que hoy escribe a mano (el resultado para un `Escenario()` debe ser el mismo de hoy).
  - Agrega `"comportamiento_por_sector"`:
    - primero, para cada id de `subsectores_campamento`, `traducir_comportamiento(cargar_comportamiento(self.comportamiento["campamentos_comportamiento"]))`;
    - después, encima, `traducir_comportamiento(v, base=self.comportamiento)` para cada `(sector, v)` de `por_sector`. Un override explícito de un subsector gana sobre el de campamentos.

### 3. `src/gemelo/adapter.py`

```python
CASO_A_CAMPAMENTOS = {'vina_2024': 'campamentos_por_sector.json',
                      'incendio_2024': 'campamentos_por_sector.json'}

def ruta_campamentos(caso, data_dir='data'):
    """Path del archivo de C4 del caso, o None si el caso no tiene campamentos."""

def agregar_campamentos(catalogo_sim, personas_por_sector, fuente_poblacion):
    """Devuelve (catalogo_nuevo, ignorados). No modifica catalogo_sim."""
```

- `catalogo_nuevo` es una copia profunda de `catalogo_sim`. Por cada `(sector_id, personas)` con `personas > 0`:
  - Si `sector_id` no está en `catalogo_sim['sectores']`, se agrega a `ignorados` (lista de ids) y se salta.
  - Si `fuente_poblacion == 'huellas'`: `n = min(personas, poblacion del padre)`; el padre queda con `poblacion − n`. Esas personas ya estaban contadas: la población total no cambia y el padre nunca queda negativo.
  - Con cualquier otra fuente (`censo_2017`, `placeholder`, `None`): `n = personas` y el padre no cambia.
  - Crea `catalogo_nuevo['sectores'][f'{sector_id}-campamento'] = {'id': ..., 'nombre': f'{nombre del padre} (campamento)', 'poblacion': n, 'rutas_de': sector_id, 'campamento': True}`.
- La fuente se lee del gemelo: `gemelo.get('poblacion', {}).get('fuente')`. **No** la tomes del escenario.

### 4. `app/main.py`

- Busca el archivo con `ruta_campamentos(escenario.caso, data_dir)`, con la misma carpeta del caso que ya usa la app (A1b).
- Si existe:
  - `catalogo_sim, ignorados = agregar_campamentos(catalogo_sim, datos['personas_por_sector'], gemelo.get('poblacion', {}).get('fuente'))`;
  - `escenario.poblacion['campamentos_modelados'] = True`;
  - `parametros = escenario.parametros_simulacion(subsectores_campamento=[ids nuevos])`. La corrida simple y el barrido usan esos `parametros` y ese `catalogo_sim`;
  - en la barra lateral, `st.caption` con el total de personas en campamentos y el comportamiento que usan; si hay `ignorados`, otro caption que los nombre («sectores de C4 que no están en el gemelo»); si `datos['sin_dato']` no está vacío, otro caption con cuántos campamentos quedaron en 0 por falta de dato.
- Si no existe: todo sigue como hoy y se ve el aviso de A4.
- En `aviso_campamentos(escenario, resultado=None)`, reemplaza el comentario `# T13: …`: si `campamentos_modelados` es verdadero y hay `resultado`, muestra `st.metric("Personas en riesgo en campamentos", f"{resultado['personas_en_riesgo_campamentos']:.0f}")`; si es verdadero y no hay resultado, `st.caption("Campamentos modelados: ejecute la simulación para ver su riesgo.")`. Actualiza las dos llamadas para pasar `resultado`.

## Tests (`tests/test_comportamiento_sector.py`)

Reutiliza `_grafo_pequeno`, `_catalogo_pequeno` y `_parametros` de `tests/test_simulacion.py` (`s1` con 100 personas; sin cierres se evacúan las 100; con cierres en `sector-destino-0` y `sector-medio-0` a `closes_at=0` quedan las 100 en riesgo: valores verificados). No importes `app/main.py` ni `streamlit`. Para agregar un subsector, copia el catálogo y agrega la entrada a `catalogo['sectores']`.

1. **Override de un sector.** Catálogo con `s1` (100) y `s2` (100, `rutas_de: 's1'`), `pct_no_sale=0` global y `comportamiento_por_sector={'s2': {'pct_no_sale': 0.5}}`: la suma de `tamano` de los grupos con `tiempo_salida` infinito es 50 en `s2` y 0 en `s1`.
2. **Subsector con las rutas del padre.** `s1-campamento` (100, `rutas_de: 's1'`, `campamento: True`), convergencia inactiva, sin cierres: todos sus grupos tienen `ruta_id` en `{'r_auto', 'r_auto_alt', 'r_pie'}` y `personas_evacuadas_por_sector['s1-campamento'] == pytest.approx(100)`.
3. **Subsector en el plan del padre.** Igual que el 2, con la convergencia activa (`{'activa': True}`): todo grupo de `s1-campamento` que obedece y sale en `tiempo_salida ≥ 0` tiene `reparto` no vacío, y sus claves son rutas de `s1` de su modo.
4. **Llegada heredada.** `pct_sale_antes=0.2`, `llegada_fuego_sector={'s1': -20}` y `s1-campamento` (100, `rutas_de: 's1'`): `s1-campamento` tiene grupos con `tiempo_salida == -20` y su población total sigue siendo 100.
5. **Riesgo en campamentos.** `s1` (100) y `s1-campamento` (40, `rutas_de: 's1'`, `campamento: True`), con los dos cierres de arriba: `personas_en_riesgo_campamentos == pytest.approx(40)` y el riesgo total es 140. Sin subsectores, `personas_en_riesgo_campamentos == 0.0`.
6. **`agregar_campamentos`.** Catálogo con `N` (1000) y `S` (500), `personas_por_sector={'N': 300, 'X': 10}`:
   - `censo_2017`: `N` sigue en 1000, `N-campamento` tiene 300, `rutas_de == 'N'` y `campamento` es verdadero; población total 1800; `ignorados == ['X']`; el catálogo original no cambió.
   - `huellas`: `N` queda en 700 y el total sigue en 1500.
   - `huellas` con `{'N': 1200}`: `N` queda en 0, `N-campamento` en 1000 y el total sigue en 1500.
7. **`traducir_comportamiento`.** El contenido de `scenarios/comportamiento/pesimista.json` da `{'pct_sale_antes': 0.1, 'pct_no_sale': 0.1, 'pct_obedece': 0.5, 'tiempo_salida': (25, 60), 'proporcion_auto_pie': 0.5}`. `{'tiempo_salida_t5_min': 30}` con `base` = defaults del escenario (t95 = 50) da `{'tiempo_salida': (30, 50)}`.
8. **`parametros_simulacion`.** Un `Escenario()` da las mismas claves globales que antes, más `comportamiento_por_sector == {}`. Con `por_sector={'N': {'pct_no_sale': 0.3}}` y `subsectores_campamento=['N-campamento']`: `['N'] == {'pct_no_sale': 0.3}` y `['N-campamento']['pct_obedece'] == 0.5`. Si además `por_sector` trae `{'N-campamento': {'pct_obedece': 0.9}}`, gana 0.9.
9. **`rutas_de` inválido.** Un sector con `rutas_de: 'no_existe'` hace que `simular` lance `ValueError`.
10. `ruta_campamentos('vina_2024', 'data')` termina en `campamentos_por_sector.json`; `ruta_campamentos('aluvion_2026')` es `None`.

## Criterios de aceptación

- [ ] Sin `comportamiento_por_sector` ni subsectores, el resultado del simulador es idéntico al actual (los tests existentes no cambian).
- [ ] `grep -n "g.sector\b" src/simulacion/simulador.py`: los usos que quedan son solo de resultados; rutas, destinos, demanda y asignación usan `sector_rutas`.
- [ ] El tipo de fuente de la población sale del gemelo, no del escenario.
- [ ] La app funciona con y sin `campamentos_por_sector.json`.
- [ ] Todos los tests pasan; `python3 -m py_compile app/main.py` no da error.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q
```
