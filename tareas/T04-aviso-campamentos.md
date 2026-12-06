# T04 · Aviso de campamentos en la app

**Flujo:** A (A4) · **Depende de:** T03 (ambas tocan `app/main.py`) · **Tamaño:** chico

## Contexto

Es el límite principal del modelo (`docs/conclusiones-datos.md`, punto 8, P8-L1): en Viña, 2.175 de 4.777 techos afectados en 2024 eran de campamentos, que no aparecen en OSM ni en el Censo. Mientras no se modelen, la plataforma debe mostrar un aviso fijo junto al total de personas en riesgo (punto 8, paso D). Cuando se modelen (tarea futura), la misma sección mostrará la cifra de personas en riesgo que viven en campamentos.

## Archivos

- Modificar: `src/config/escenario.py`, `scenarios/ejemplo_vina_2024.json`, `app/main.py`, `tests/test_comportamiento.py`

## Qué hacer

1. En `src/config/escenario.py`, `_defaults_poblacion()`, agrega después de `pct_presentes`:
   ```python
   "campamentos_modelados": False,  # P8-L1
   "aviso_campamentos": ("No incluye campamentos: en 2024 fueron 2.175 de "
                         "4.777 techos afectados en Viña."),
   ```
2. En `scenarios/ejemplo_vina_2024.json`, dentro de `"poblacion"` y después de `"pct_presentes"`, agrega las mismas dos claves con los mismos valores. Edita solo esas líneas; no reformatees el archivo.
3. En `app/main.py`, escribe `aviso_campamentos(escenario)`:
   - Si `escenario.poblacion.get("campamentos_modelados")` es falso, muestra `st.warning(escenario.poblacion["aviso_campamentos"])`.
   - Si es verdadero, no muestra nada por ahora: deja un comentario `# T13: mostrar personas en riesgo en campamentos`.
4. Llama a `aviso_campamentos(escenario)` en la pestaña «Reloj de decisión», después del bloque `if resultado: … elif …` del caption con el riesgo total, y en la pestaña «Mapa de convergencia», después del bloque `if resultado:` del caption de riesgo por sector. La llamada va **fuera** de esos `if`, al nivel de la pestaña: debe aparecer también cuando todavía no se corrió la simulación.
5. En `tests/test_comportamiento.py` (sin importar `app/main.py` ni `streamlit`), agrega `test_aviso_campamentos_por_defecto`: un `Escenario()` tiene `campamentos_modelados` en `False` y un aviso que contiene `"2.175"` y `"4.777"`. Agrega una comprobación igual para el escenario cargado de `ejemplo_vina_2024`.

## Criterios de aceptación

- [ ] El aviso aparece en las dos pestañas, con o sin simulación corrida.
- [ ] El texto del aviso sale de la configuración, no está escrito en `app/main.py`.
- [ ] `python3 -m py_compile app/main.py` no da error; todos los tests pasan.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q
```
