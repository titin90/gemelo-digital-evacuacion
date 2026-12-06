# data/

Datos descargados o generados. Van en el repo para que la app corra al clonarlo, sin regenerar nada. La excepción es `chile-latest.osm.pbf` (353 MB, sobre el límite de GitHub): solo hace falta para regenerar los grafos.

| Archivo | Lo genera | Contenido |
| --- | --- | --- |
| `chile-latest.osm.pbf` | Descarga manual desde Geofabrik (353 MB) | Extract OSM de Chile |
| `dem.tif` | `scripts/dem.py` | Elevación de 30 m (Copernicus GLO-30; respaldo SRTM) recortada al área del grafo |
| `cerro.osm` | `scripts/filter_pbf.py` | Extract filtrado al área del grafo (`insumos/area_grafo.geojson`), con las vías del borde completas |
| `grafo_autos.graphml` | `scripts/build_grafo.py` | Grafo de autos (con el área de 1,5 km: ~3.230 nodos, ~7.250 aristas), con elevación si hay DEM |
| `grafo_a_pie.graphml` | `scripts/build_grafo.py` | Grafo a pie, con avenidas (~3.650 nodos, ~9.120 aristas), con elevación si hay DEM |
| `poblacion_2017.geojson` | `scripts/poblacion_censo2017.py` | Manzanas del Censo 2017 en el área del grafo, con `personas` (servicio ArcGIS del INE) |
| `poblacion_nodos.json` | `python -m src.generador.rutas` (vía `construir_gemelo`) | Personas por nodo a pie: manzanas de la zona repartidas entre los nodos a ≤ 15 m (P3-M2) |
| `goes_fdc_vina_2024.csv` | `scripts/goes_fdc.py` | Detecciones de fuego GOES-16 (2 feb 2024) |
| `cierres_vina_2024.json` | `scripts/contrato_cierres_goes.py` | Contrato de cierres del fuego 2024 |
| `gemelo.json` | `python -m src.generador.rutas` | Gemelo: sectores por salida del cerro, destinos físicos y sumideros, salidas, población y metadatos de grafos (interfaz I2) |
| `catalogo_rutas.json` | `python -m src.generador.rutas` | Catálogo de rutas por modo |

Los insumos dibujados a mano (polígonos, isócronas, destinos) no van aquí: van en `insumos/`, que sí se versiona.

## Orden para regenerar

Desde la raíz del repo, con el entorno del proyecto activado (osmnx, osmium, rasterio, xarray, netCDF4, pyproj). Sin entorno, cada `python` se puede reemplazar por `uv run --no-project --python 3.12 --with osmnx --with osmium --with rasterio python`. rasterio solo hace falta para `dem.py` y `build_grafo.py`: la elevación queda guardada en los GraphML, y la app y el simulador no lo necesitan.

```bash
# 1. Descarga manual: chile-latest.osm.pbf desde Geofabrik (353 MB)
# 2. Área del grafo: zona de evacuación + 1,5 km (P4-M1) → insumos/area_grafo.geojson
python scripts/area_grafo.py
#    Filtrar el .pbf a esa área (sin el archivo de área, usa el bbox fijo con un aviso)
python scripts/filter_pbf.py
#    Elevación del área (lee por HTTP solo la ventana necesaria del DEM)
python scripts/dem.py
# 3. Construir los grafos (con data/dem.tif guarda la elevación de cada nodo)
python scripts/build_grafo.py
#    Población por manzana del Censo 2017 (consulta el servicio del INE)
python scripts/poblacion_censo2017.py
# 4. Generar el contrato de cierres (GOES-16)
python scripts/goes_fdc.py
python scripts/contrato_cierres_goes.py
# 5. Construir el gemelo y el catálogo de rutas
python -m src.generador.rutas
```

Cómo arma el gemelo `construir_gemelo` (`src/gemelo/grafo.py` y `src/gemelo/sectores.py`):

- **Población:** se reparte por nodo desde `poblacion_2017.geojson`. Sin ese archivo, cada sector queda con 300 personas (placeholder) y el script lo avisa. La fuente queda en `poblacion.fuente`.
- **Destinos:** los de `insumos/destinos.geojson`, con capacidad = `area_m2` / `m2_por_persona_destino` (2). A eso se suman los **sumideros** (`tipo: "sumidero"`, `capacidad: null`): vías principales que cruzan hacia afuera el borde de `insumos/area_grafo.geojson`, en el sentido del tránsito.
- **Pendiente:** si los GraphML traen elevación, el tiempo de cada tramo depende de su sentido. A pie se usa Tobler, las escaleras van a 0,5 m/s y los autos van a la mitad de velocidad sobre 10 % de pendiente. La pendiente se calcula sobre al menos 30 m, la resolución del DEM. Con `red_vial.efecto_pendiente: false`, los tiempos quedan planos. `grafo.<modo>.pendiente` dice si se aplicó.
- **Sectores:** se agrupan por la primera salida del cerro de la ruta más rápida a pie, hasta 4 sectores. Si existe `insumos/sectores.geojson`, manda ese ajuste manual. Sin zona, quedan los cuadrantes del bbox. `sectores_origen` dice cuál se usó.
- **Sumideros en la amenaza:** se descartan los que quedan dentro de `insumos/perimetro_2024.geojson` o a menos de 100 m (el margen de calor). Otro caso pasa su área con `--amenaza` (aluvión: `aguas_abajo_aluvion.geojson`); `--amenaza ninguna` no descarta.
- **Rutas:** el generador arma, por sector, rutas a todos los destinos físicos y a los 2 sumideros más cercanos.

### Otro caso: aluvión 2026

Los mismos scripts, con la zona del caso y su carpeta (interfaz I3):

```bash
python scripts/area_grafo.py --zona insumos/zona_evacuacion_aluvion.geojson --salida insumos/area_grafo_aluvion.geojson
python scripts/filter_pbf.py --area insumos/area_grafo_aluvion.geojson --salida data/aluvion_2026/cerro.osm
python scripts/dem.py --area insumos/area_grafo_aluvion.geojson --salida data/aluvion_2026/dem.tif
python scripts/build_grafo.py --entrada data/aluvion_2026/cerro.osm --salida-dir data/aluvion_2026 --dem data/aluvion_2026/dem.tif
python scripts/poblacion_censo2017.py --area insumos/area_grafo_aluvion.geojson --salida data/aluvion_2026/poblacion_2017.geojson
python scripts/aluvion_sectores_destinos.py   # borrador de sectores y destinos en altura (solo si no existen)
python -m src.generador.rutas --data-dir data/aluvion_2026 --zona insumos/zona_evacuacion_aluvion.geojson \
    --area insumos/area_grafo_aluvion.geojson --destinos insumos/destinos_aluvion.geojson \
    --sectores insumos/sectores_aluvion.geojson --amenaza insumos/aguas_abajo_aluvion.geojson
python scripts/cierres_aluvion.py --cauce insumos/cauce_aluvion.geojson
```

`construir_gemelo(data_dir, zona=...)` toma la población de `<data_dir>/poblacion_2017.geojson`.
