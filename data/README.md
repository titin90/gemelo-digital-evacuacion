# data/

Datos descargados o generados; no versionados.

| Archivo | Lo genera | Contenido |
| --- | --- | --- |
| `chile-latest.osm.pbf` | Descarga manual desde Geofabrik (353 MB) | Extract OSM de Chile |
| `cerro.osm` | `scripts/filter_pbf.py` | Extract filtrado al bbox de El Olivar |
| `grafo_autos.graphml` | `scripts/build_grafo.py` | Grafo de autos (2.677 nodos, 6.533 aristas) |
| `grafo_a_pie.graphml` | `scripts/build_grafo.py` | Grafo a pie (2.930 nodos, 7.433 aristas) |
| `goes_fdc_vina_2024.csv` | `scripts/goes_fdc.py` | Detecciones de fuego GOES-16 (2 feb 2024) |
| `cierres_vina_2024.json` | `scripts/contrato_cierres_goes.py` | Contrato de cierres del fuego 2024 |
| `gemelo.json` | `python -m src.generador.rutas` | Gemelo: sectores, destinos y metadatos de grafos |
| `catalogo_rutas.json` | `python -m src.generador.rutas` | Catálogo de rutas por modo |

Los insumos dibujados a mano (polígonos, isócronas, destinos) no van aquí: van en `insumos/`, que sí se versiona.

## Orden para regenerar

Desde la raíz del repo, con el entorno del proyecto activado (osmnx, osmium, xarray, netCDF4, pyproj).

```bash
# 1. Descarga manual: chile-latest.osm.pbf desde Geofabrik (353 MB)
# 2. Filtrar al bbox del cerro
python scripts/filter_pbf.py
# 3. Construir los grafos
python scripts/build_grafo.py
# 4. Generar el contrato de cierres (GOES-16)
python scripts/goes_fdc.py
python scripts/contrato_cierres_goes.py
# 5. Construir el gemelo y el catálogo de rutas
python -m src.generador.rutas
```
