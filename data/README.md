# data/

Datos descargados o generados; no versionados.

| Archivo | Lo genera | Contenido |
| --- | --- | --- |
| `chile-latest.osm.pbf` | Descarga manual desde Geofabrik (353 MB) | Extract OSM de Chile |
| `cerro.osm` | `scripts/filter_pbf.py` | Extract filtrado al área del grafo (`insumos/area_grafo.geojson`), con las vías del borde completas |
| `grafo_autos.graphml` | `scripts/build_grafo.py` | Grafo de autos (con el área de 1,5 km: ~3.270 nodos, ~7.460 aristas) |
| `grafo_a_pie.graphml` | `scripts/build_grafo.py` | Grafo a pie, con avenidas (~3.650 nodos, ~9.120 aristas) |
| `poblacion_2017.geojson` | `scripts/poblacion_censo2017.py` | Manzanas del Censo 2017 en el área del grafo, con `personas` (servicio ArcGIS del INE) |
| `poblacion_nodos.json` | `python -m src.generador.rutas` (vía `construir_gemelo`) | Personas por nodo a pie: manzanas de la zona repartidas entre los nodos a ≤ 15 m (P3-M2) |
| `goes_fdc_vina_2024.csv` | `scripts/goes_fdc.py` | Detecciones de fuego GOES-16 (2 feb 2024) |
| `cierres_vina_2024.json` | `scripts/contrato_cierres_goes.py` | Contrato de cierres del fuego 2024 |
| `gemelo.json` | `python -m src.generador.rutas` | Gemelo: sectores, destinos y metadatos de grafos |
| `catalogo_rutas.json` | `python -m src.generador.rutas` | Catálogo de rutas por modo |

Los insumos dibujados a mano (polígonos, isócronas, destinos) no van aquí: van en `insumos/`, que sí se versiona.

## Orden para regenerar

Desde la raíz del repo, con el entorno del proyecto activado (osmnx, osmium, xarray, netCDF4, pyproj). Sin entorno, cada `python` se puede reemplazar por `uv run --no-project --python 3.12 --with osmnx --with osmium python`.

```bash
# 1. Descarga manual: chile-latest.osm.pbf desde Geofabrik (353 MB)
# 2. Área del grafo: zona de evacuación + 1,5 km (P4-M1) → insumos/area_grafo.geojson
python scripts/area_grafo.py
#    Filtrar el .pbf a esa área (sin el archivo de área, usa el bbox fijo con un aviso)
python scripts/filter_pbf.py
# 3. Construir los grafos
python scripts/build_grafo.py
#    Población por manzana del Censo 2017 (consulta el servicio del INE)
python scripts/poblacion_censo2017.py
# 4. Generar el contrato de cierres (GOES-16)
python scripts/goes_fdc.py
python scripts/contrato_cierres_goes.py
# 5. Construir el gemelo y el catálogo de rutas
python -m src.generador.rutas
```

El bbox de sectores y destinos del gemelo sale de `insumos/zona_evacuacion.geojson` (`src/gemelo/grafo.py::bbox_zona`). La población de cada sector es la suma de sus nodos, a partir de `poblacion_2017.geojson`; sin ese archivo, cada sector queda con 300 personas (placeholder) y el script lo avisa. `gemelo.json` registra la fuente en `poblacion.fuente`.

### Otro caso: aluvión 2026

Los mismos scripts, con la zona del caso y su carpeta (interfaz I3):

```bash
python scripts/area_grafo.py --zona insumos/zona_evacuacion_aluvion.geojson --salida insumos/area_grafo_aluvion.geojson
python scripts/filter_pbf.py --area insumos/area_grafo_aluvion.geojson --salida data/aluvion_2026/cerro.osm
python scripts/build_grafo.py --entrada data/aluvion_2026/cerro.osm --salida-dir data/aluvion_2026
python scripts/poblacion_censo2017.py --area insumos/area_grafo_aluvion.geojson --salida data/aluvion_2026/poblacion_2017.geojson
```

`construir_gemelo(data_dir, zona=...)` toma la población de `<data_dir>/poblacion_2017.geojson`.
