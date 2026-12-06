# Impacto de las rutas para cualquier hora de alerta

**Rama:** `impacto-hora-alerta` · **Tamaño:** pequeño

## Contexto

En la pestaña «Impacto de las rutas» (`app/main.py`, bloque `with tab_comp:`), el gráfico de barrido muestra el riesgo para cada hora de alerta, pero lo que viene debajo está fijo a la hora del escenario (`escenario.hora_alerta`):

- «Resultado por sector con la alerta de las HH:MM» (`tabla_sectores(resultado, gemelo, comparacion['a'])`);
- «Evolución minuto a minuto con la alerta de las HH:MM» (`figuras_lado_a_lado(comparacion)` y las dos tarjetas).

El usuario no puede ver el desglose por sector ni la evolución minuto a minuto si la alerta se emitía a otra hora. Debe poder elegirla.

En la pestaña «Evacuación minuto a minuto» ya existe todo lo necesario para simular otra hora: la lista `opciones` (hora real + horas del barrido), `etiqueta_hora`, el caché `variantes` en `st.session_state` y la función `resultado_de(hora, rutas)`, que usa `simular_variante` con `rutas` = `'sistema'` o `'propia'` (todos por la más rápida, `pct_obedece = 0`). Hoy están definidas **dentro** de `with tab_anim:`.

## Archivos

- Modificar: `src/comparacion/curvas.py`, `app/main.py` (solo lo indicado abajo), `tests/test_comparacion.py`.
- No toques `src/simulacion/`, `src/visor/`, `src/convergencia/`, `tareas/`, `docs/` ni `data/`.

## Qué hacer

### 1. `src/comparacion/curvas.py`: nueva función `comparacion_por_hora`

```python
def comparacion_por_hora(hora, hora_real, comparacion_real, variante):
    """Comparación A/B (por su cuenta / rutas del sistema) para la alerta de las `hora`.

    Con `hora == hora_real` devuelve `comparacion_real` tal cual (no simula).
    Si no, arma {'a': variante(hora, 'propia'), 'b': variante(hora, 'sistema'),
    'titulos': comparacion_real['titulos']}.
    """
```

`variante` es un callable `(hora, rutas) -> resultado`. No importa nada de Streamlit. Expórtala también en `src/comparacion/__init__.py` **solo si** hace falta para importarla desde `app/main.py`; si no, impórtala desde `src.comparacion.curvas` (no está en la lista de archivos: si decides que hay que tocar `__init__.py`, anótalo en el informe y usa el import directo).

### 2. `app/main.py`

**a. Sacar de `tab_anim` lo compartido.** Mueve `hora_real`, `hora_mejor`, `opciones`, `etiqueta_hora`, `variantes` y `resultado_de` para que queden definidos **antes** de `tab_anim, tab_comp, ... = st.tabs([...])`, sin cambiar su código. Lo demás de `tab_anim` (isocronas, llegada, aluvión, `control`, `visor`, la vista) queda donde está. El comportamiento de la pestaña «Evacuación minuto a minuto» no cambia.

**b. `grafico_comparacion`.** Agrega el parámetro opcional `hora_marcada=None` (texto `'HH:MM'`). Si viene y es distinta de `escenario.hora_alerta`, dibuja una segunda línea vertical en esa hora, continua, color `C_ACENTO` si existe en el archivo (si no, `'#1d4ed8'`), `line_width=2`. Sin `hora_marcada`, la figura es la misma que hoy.

**c. Pestaña «Impacto de las rutas»** (`with tab_comp:`), dentro de `if comparacion:`:

1. Antes de la tabla, un selector:
   ```python
   hora_imp = st.selectbox("Hora de la alerta", opciones, index=opciones.index(hora_real),
                           format_func=etiqueta_hora, key=f'{escenario_nombre}_impacto_hora',
                           help="Elige otra hora para ver el resultado por sector y la evolución "
                                "minuto a minuto si la alerta se emitía a esa hora.")
   ```
   Como el gráfico va antes que el selector y necesita `hora_marcada`, lee el valor elegido de `st.session_state.get(f'{escenario_nombre}_impacto_hora', hora_real)` para el gráfico (y si no está en `opciones`, usa `hora_real`). Alternativa válida: poner el selector **arriba** del gráfico (justo después del párrafo `intro`) y usar su valor directamente. Elige la segunda si es más simple; anótalo en el informe.
2. `comp_h = comparacion_por_hora(hora_imp, hora_real, comparacion, resultado_de)`. Si `hora_imp != hora_real`, la llamada simula dos variantes (con `st.spinner` ya incluido en `resultado_de`); quedan cacheadas en `variantes`.
3. Reemplaza en el resto del bloque:
   - los textos «Resultado por sector con la alerta de las …» y «Evolución minuto a minuto con la alerta de las …» usan `hora_imp`;
   - `tabla_sectores(comp_h['b'], gemelo, comp_h['a'])` (antes: `resultado`, `comparacion['a']`);
   - `figuras_lado_a_lado(comp_h)`, `total = _total(comp_h['a'])`, `r_a, r_b = _riesgo(comp_h['a']), _riesgo(comp_h['b'])`, títulos de `comp_h['titulos']`.
4. Pasa `hora_marcada=hora_imp` a `grafico_comparacion`.

La lectura de arriba (la hora con más aporte), la función `conclusion` y las otras pestañas no cambian.

## Tests

En `tests/test_comparacion.py` (sin Streamlit, sin `data/`):

1. **Hora real: no simula.** `comparacion_por_hora('18:00', '18:00', comp, variante)` devuelve el mismo objeto `comp`, y un `variante` que cuenta llamadas fue llamado 0 veces.
2. **Otra hora: A por su cuenta, B rutas del sistema.** Con `variante` falso que devuelve `{'hora': h, 'rutas': r}`: `res['a'] == {'hora': '18:20', 'rutas': 'propia'}`, `res['b'] == {'hora': '18:20', 'rutas': 'sistema'}` y `res['titulos'] == comp['titulos']`.
3. **Con simulación real.** Usando `_grafo()`, `_catalogo()`, `PARAMS` y `simular_con_serie` dentro de un `variante` que hace `{**PARAMS, 'hora_alerta': h, 'pct_obedece': 0.0 if r == 'propia' else 1.0}`: `figuras_lado_a_lado(comparacion_por_hora('18:10', '18:00', comp, variante))` devuelve dos figuras sin error, y los totales de personas de `res['a']` y `res['b']` (`balance_por_sector`) son iguales.
4. Los tests existentes siguen pasando.

## Criterios de aceptación

- [ ] En «Impacto de las rutas» hay un selector «Hora de la alerta» con las mismas opciones y etiquetas que en «Evacuación minuto a minuto», por defecto la hora del escenario.
- [ ] La tabla «Resultado por sector» y la «Evolución minuto a minuto» (tarjetas y curvas) corresponden a la hora elegida, y sus textos la nombran.
- [ ] Con la hora del escenario no se simula nada nuevo (se reusa `comparacion`).
- [ ] El gráfico de barrido marca la hora elegida cuando no es la del escenario.
- [ ] La pestaña «Evacuación minuto a minuto» se comporta igual que antes.
- [ ] Todos los tests pasan y `python3 -m py_compile app/main.py` no da error.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with pytest python -m pytest tests -q && python3 -m py_compile app/main.py
```
