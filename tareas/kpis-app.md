# Pestaña «KPIs» en la app

Flujo B · depende de `src/kpis/` (ya existe) · tamaño: chico

## Contexto

`src/kpis/indicadores.py::kpis_caso` calcula los KPIs de valor agregado (rutas del sistema frente a «cada uno por la más rápida») y `scripts/kpis.py` los escribe en `docs/kpis.md`. La app todavía no los muestra. La app ya calcula todo lo que `kpis_caso` necesita al presionar «Simular escenario» (`app/main.py::main`, dentro de `st.session_state['corrida']`):

| Argumento de `kpis_caso` | De dónde sale en `main` |
| --- | --- |
| `sistema` | `resultado` |
| `base` | `comparacion['a']` (misma hora, `pct_obedece = 0`) |
| `barrido_sistema` | `barrido` |
| `barrido_base` | `corrida.get('barrido_a')` |
| `hora_alerta` | `escenario.hora_alerta` |
| `pct_objetivo` | `escenario.pct_objetivo` |
| `hora_deteccion` | `info.get('deteccion')` (clave nueva en `CASOS`, ver paso 3) |
| `segundos_corrida` | `corrida.get('segundos')` |
| `sectores_sin_ruta`, `n_sectores`, `largo_sae` | ver paso 4 |

El formateo de números hoy vive en `scripts/kpis.py::_fmt` y `_u`. Se mueve a `src/kpis/indicadores.py` para que la app y el script usen el mismo.

## Archivos

- `src/kpis/indicadores.py` (modificar)
- `scripts/kpis.py` (modificar)
- `app/main.py` (modificar)
- `tests/test_kpis.py` (modificar)

No toques ningún otro archivo. `app/main.py` ya tiene cambios sin commit de otra tarea: no los reviertas ni los reformatees.

## Qué hacer

### 1. `src/kpis/indicadores.py`

Agrega al final del archivo tres funciones públicas:

```python
def formatear(valor, unidad):
    """Texto del valor en su unidad, con punto de miles y coma decimal."""

def unidad_visible(unidad):
    """Unidad a mostrar junto al valor: '' para '%' y 'hora' (ya van en el texto)."""

def favorable(kpi):
    """True si el KPI muestra aporte del sistema, False si muestra lo contrario, None si no se puede decir."""
```

- `formatear` es exactamente la lógica actual de `scripts/kpis.py::_fmt` (con `None` → `'—'`, listas unidas con `' a '`, dicts como `'k: v, k: v'`, str tal cual, `'%'` → `f"{100 * v:.0f} %"`, `'s'` y `'personas/min'` con un decimal y coma decimal, resto entero con punto de miles). En la recursión llama a `formatear`.
- `unidad_visible` es la lógica actual de `scripts/kpis.py::_u`.
- `favorable(kpi)`:
  - `kpi['valor']` es `None` o `str` → `None`.
  - `kpi['valor']` es `list` (K17) → `True` si `min(valor) > 0`, `False` si `max(valor) < 0`, si no `None`.
  - número y `kpi['mejor'] == 'menor'` → `None` (K8 y K14 no comparan con la línea base).
  - número y `kpi['mejor'] == 'mayor'` → `True` si `valor > 0`, `False` si `valor < 0`, `None` si `valor == 0`.

### 2. `scripts/kpis.py`

- Borra `_fmt` y `_u`; importa `formatear` y `unidad_visible` desde `src.kpis.indicadores` y úsalas en su lugar en `reporte`. La salida de `docs/kpis.md` no debe cambiar.

### 3. `app/main.py`: datos del caso

- En `CASOS['ejemplo_vina_2024']` agrega `'deteccion': '18:20',` (detección GOES en El Olivar, `docs/producto.md`). `aluvion_2026` no lleva la clave.
- Agrega el import `from src.kpis import kpis_caso` y `from src.kpis.indicadores import favorable, formatear, unidad_visible` junto a los otros imports de `src`.

### 4. `app/main.py`: función `tab_kpis`

Agrega una función nueva después de `mensajes_sae`:

```python
def tab_kpis(corrida, escenario, info, gemelo, catalogo):
```

Que haga, en este orden:

1. `resultado = corrida['resultado']`, `base = (corrida.get('comparacion') or {}).get('a')`. Si `base` es `None` o falta `corrida.get('barrido_a')`, muestra `st.info("Simula el escenario para calcular los KPIs.")` y termina.
2. `asignacion, decision = ruta_asignada_por_sector(resultado)`; `sectores = gemelo['sectores']`;
   `sin_ruta = sum(1 for s in sectores if f"{s['id']}|pie" in decision or s['id'] not in asignacion)`;
   `mensajes = mensajes_por_sector(gemelo, catalogo, asignacion)`;
   `largo_sae = {sid: (len(m) if m else 999) for sid, m in mensajes.items()}`.
3. `kpis = kpis_caso(resultado, base, corrida['barrido'], corrida['barrido_a'], escenario.hora_alerta, pct_objetivo=escenario.pct_objetivo, hora_deteccion=info.get('deteccion'), segundos_corrida=corrida.get('segundos'), sectores_sin_ruta=sin_ruta, n_sectores=len(sectores), largo_sae=largo_sae)`.
4. Si existe el KPI `K0`, muestra su `lectura` en `st.markdown(f'<p class="lectura">{escape(k0["lectura"])}</p>', unsafe_allow_html=True)`.
5. Por cada dimensión en el orden `('Impacto', 'Decisión', 'Eficiencia', 'Operación')`: un `st.markdown(f'<p class="paso">{dimension}</p>', unsafe_allow_html=True)` y un `st.dataframe` (con `hide_index=True`, `width='stretch'`) de las filas con esa dimensión y estas columnas, en este orden:
   - `'KPI'`: `k['id']`
   - `'Indicador'`: `k['nombre']`
   - `'Valor'`: `formatear(k['valor'], k['unidad'])` seguido de `' ' + unidad_visible(k['unidad'])` cuando `k['valor']` no es `None`, con `.strip()`
   - `'Línea base'`: `formatear(k['base'], k['unidad_ref'])`
   - `'Sistema'`: `formatear(k['sistema'], k['unidad_ref'])`
   - `'¿Aporta?'`: `{True: 'Sí', False: 'No', None: '—'}[favorable(k)]`
   - `'Lectura'`: `k['lectura']`
6. `st.caption("Línea base: cada persona sale por su ruta más rápida, sin plan. Cifras en personas en riesgo bajo los supuestos declarados, no vidas salvadas. La robustez entre perfiles de comportamiento (K17) se calcula con scripts/kpis.py.")`
7. `st.download_button("Descargar KPIs (JSON)", json.dumps(kpis, ensure_ascii=False, indent=2), file_name=f"kpis_{escenario.caso}.json", mime='application/json')`.

### 5. `app/main.py`: la pestaña

- En `st.tabs([...])` de `main`, agrega `"KPIs"` como **última** pestaña y su variable `tab_kpi` al final de la tupla.
- Después del bloque `with tab_comp:` (al final de `main`), agrega:
  ```python
  with tab_kpi:
      st.markdown('<p class="intro">Indicadores que muestran qué aporta el gemelo frente a que cada uno salga por su '
                  'cuenta, con la línea base al lado de cada uno.</p>', unsafe_allow_html=True)
      tab_kpis(corrida, escenario, info, gemelo, catalogo)
  ```

### 6. `tests/test_kpis.py`

Agrega estos tests (los valores ya están calculados):

```python
from src.kpis.indicadores import favorable, formatear, unidad_visible

def test_formatear():
    assert formatear(None, 'personas') == '—'
    assert formatear(0.934, '%') == '93 %'
    assert formatear(11235.4, 'personas') == '11.235'
    assert formatear(142.63, 'personas/min') == '142,6'
    assert formatear([436, 648], 'personas') == '436 a 648'
    assert formatear('17:40', 'hora') == '17:40'
    assert unidad_visible('%') == '' and unidad_visible('min') == 'min'

def test_favorable():
    assert favorable({'valor': 3, 'mejor': 'mayor'}) is True
    assert favorable({'valor': -0.05, 'mejor': 'mayor'}) is False
    assert favorable({'valor': 0, 'mejor': 'mayor'}) is None
    assert favorable({'valor': 142.6, 'mejor': 'menor'}) is None
    assert favorable({'valor': '17:40', 'mejor': 'mayor'}) is None
    assert favorable({'valor': [-159, 388], 'mejor': 'mayor'}) is None
    assert favorable({'valor': [436, 648], 'mejor': 'mayor'}) is True
```

Pon el import junto a los otros imports de `src.kpis.indicadores` del archivo.

## Criterios de aceptación

- [ ] `grep -n "def _fmt\|def _u" scripts/kpis.py` no devuelve nada.
- [ ] `grep -n "def formatear\|def unidad_visible\|def favorable" src/kpis/indicadores.py` devuelve 3 líneas.
- [ ] `grep -n '"KPIs"' app/main.py` devuelve la línea de `st.tabs`.
- [ ] `grep -n "'deteccion': '18:20'" app/main.py` devuelve 1 línea.
- [ ] `python3 -m py_compile app/main.py scripts/kpis.py src/kpis/indicadores.py` sin errores.
- [ ] Comando de prueba en verde.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest --with plotly python -m pytest tests -q
```
