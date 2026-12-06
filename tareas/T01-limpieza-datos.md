# T01 · Limpieza de scripts y rutas de datos

**Estado:** hecha (`2003cfd`) · **Depende de:** nada · **Tamaño:** chico

## Contexto

FIRMS se descartó (ver `docs/conclusiones-datos.md`, punto 2): los satélites VIIRS no pasan entre 17:30 y 19:30. Quedan dos scripts de FIRMS que ya no se usan. Además, `scripts/goes_fdc.py` guarda su CSV en la carpeta desde donde se ejecuta, mientras que `scripts/contrato_cierres_goes.py` lo busca en `data/`. Los scripts deben funcionar igual sin importar desde dónde se corran.

## Archivos

- Borrar: `scripts/isocromas.py`, `scripts/contrato_cierres.py`
- Modificar: `scripts/goes_fdc.py`, `scripts/contrato_cierres_goes.py`, `data/README.md`

## Qué hacer

1. Borra `scripts/isocromas.py` y `scripts/contrato_cierres.py` (con `rm`, no con git).
2. En `scripts/goes_fdc.py`:
   - Define `ROOT = Path(__file__).resolve().parents[1]` después de los imports.
   - La carpeta de descargas por defecto pasa a ser `ROOT / "goes_fdc"` y el CSV por defecto `ROOT / "data" / "goes_fdc_vina_2024.csv"`. Los argumentos de línea de comandos siguen funcionando igual y tienen prioridad.
   - Crea la carpeta del CSV si no existe (`out_csv.parent.mkdir(parents=True, exist_ok=True)`).
   - Actualiza la línea `Uso:` del docstring: `uv run scripts/goes_fdc.py [carpeta_descargas] [salida.csv]`, y agrega que por defecto escribe `data/goes_fdc_vina_2024.csv`.
   - No cambies la lógica de lectura de GOES.
3. En `scripts/contrato_cierres_goes.py`:
   - Define el mismo `ROOT` y usa `ROOT / "data" / ...` para las tres rutas: `goes_fdc_vina_2024.csv`, `grafo_autos.graphml` y `cierres_vina_2024.json`.
   - Agrega al docstring del módulo una línea: «Provisional: el método definitivo es scripts/cierres_desde_isocronas.py (tarea T06).»
   - No cambies la lógica de cierres.
4. Reescribe `data/README.md` con esta estructura:
   - Una línea: datos descargados o generados, no versionados.
   - Tabla `Archivo | Lo genera | Contenido` con: `chile-latest.osm.pbf` (descarga manual desde Geofabrik, 353 MB), `cerro.osm` (`scripts/filter_pbf.py`), `grafo_autos.graphml` y `grafo_a_pie.graphml` (`scripts/build_grafo.py`), `goes_fdc_vina_2024.csv` (`scripts/goes_fdc.py`), `cierres_vina_2024.json` (`scripts/contrato_cierres_goes.py`), `gemelo.json` y `catalogo_rutas.json` (`python -m src.generador.rutas`).
   - Sección «Orden para regenerar» con los comandos en ese orden.
   - Ninguna mención a FIRMS. Los insumos dibujados a mano no van aquí: van en `insumos/`, que sí se versiona.

## Criterios de aceptación

- [ ] `grep -rni firms scripts src app data/README.md` no devuelve nada.
- [ ] `python3 -m py_compile scripts/goes_fdc.py scripts/contrato_cierres_goes.py` no da error.
- [ ] Ninguna ruta de `data/` en esos dos scripts es relativa a la carpeta de trabajo: todas parten de `ROOT`.
- [ ] Los tests existentes siguen pasando.

## Comando de prueba

```bash
uv run --no-project --python 3.12 --with networkx --with pytest python -m pytest tests -q
```
