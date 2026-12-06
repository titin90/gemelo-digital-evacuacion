# insumos/

Archivos hechos a mano por el equipo (polígonos, isócronas, destinos). A diferencia de `data/`, **sí** se versionan: no se pueden regenerar con un script.

Todos en GeoJSON con coordenadas lon/lat (EPSG:4326), como los exporta [geojson.io](https://geojson.io).

| Archivo | Contenido | Propiedades por feature | Ver |
| --- | --- | --- | --- |
| `zona_evacuacion.geojson` | Polígono del cerro (origen de la gente) | — | `docs/conclusiones-datos.md`, punto 4, paso A |
| `area_grafo.geojson` | Zona + 1,5 km. **No se dibuja**: lo genera `scripts/area_grafo.py` | `zona`, `buffer_m`, `crs_buffer` | Punto 4, P4-M1 |
| `destinos.geojson` | 3 puntos físicos | `id`, `tipo` (`punto`), `direccion`, `area_m2` | Punto 4, paso D |
| `sectores.geojson` | **Opcional.** Ajuste manual de sectores: si existe, manda sobre el cálculo automático de B2 | `id`, `nombre` | Punto 4, paso C |
| `perimetro_2024.geojson` | Borde de la zona quemada (Sentinel-2) | — | Punto 2, paso B |
| `isocronas_2024.geojson` | 4 o 5 frentes cerrados del fuego, cada uno dentro del siguiente | `hora` (`2024-02-02T18:20:00-03:00`), `fuente`, `confianza` (`alta`, `media` o `baja`), `nota` | Punto 2, paso D |
| `zona_evacuacion_aluvion.geojson` | Zona del aluvión en San Carlos de Apoquindo | — | Punto 6, paso A |
| `trayectoria_aluvion.geojson` | Línea del flujo desde la boca de Quebrada Honda | `hora` en el punto de inicio (`2026-10-08T16:50:00-03:00`) | Punto 6, paso B |
| `cauce_aluvion.geojson` | Quebrada Honda en OSM: cauce natural y canalizado (lo genera `scripts/aluvion_borrador.py`) | `tipo` (`natural` o `canalizado`) | Punto 6, P6-M3 (buffer de 50 m) |
| `area_grafo_aluvion.geojson` | Zona del aluvión + 1,5 km (lo genera `scripts/area_grafo.py`) | `zona`, `buffer_m`, `crs_buffer` | Punto 6, paso A |
| `sectores_aluvion.geojson` | 2 sectores, uno a cada lado del cauce (borrador de `scripts/aluvion_sectores_destinos.py`) | `id`, `nombre` | Punto 6, paso E |
| `destinos_aluvion.geojson` | Destinos en altura a cada lado del cauce, ninguno aguas abajo (mismo script) | `id`, `tipo`, `direccion`, `area_m2`, `sobre_cauce_m` | Punto 6, paso E; P6-S3 |
| `aguas_abajo_aluvion.geojson` | Semiplano más allá del fin del flujo (mismo script): los sumideros ahí se descartan | `nota` | P6-S3 |
| `campamentos.geojson` | Polígonos del catastro de campamentos de Minvu (lo genera `scripts/campamentos_minvu.py`) | `nombre`, `folio`, `familias` (hogares del catastro, si hay), `catastro` | Punto 8, paso A |

Las isócronas deben ser **frentes cerrados** (polígonos o líneas cuyo último punto es igual al primero) que no se cruzan; la última coincide con el perímetro.
