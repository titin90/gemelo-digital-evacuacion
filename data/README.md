# data/

Datos descargados (no versionados).

- `chile-latest.osm.pbf` — extract Geofabrik de Chile (353 MB)
- `cerro.osm` — filtrado al bbox de El Olivar (28.718 nodos)
- `grafo_autos.graphml` — grafo de autos (2.677 nodos, 6.533 aristas)
- `grafo_a_pie.graphml` — grafo a pie (2.930 nodos, 7.433 aristas)
- `firms_2024_02_02_03.csv` — VIIRS focos de calor 2-3 feb 2024 (297 puntos)

Regenerar con: `scripts/filter_pbf.py` y `scripts/build_grafo.py`.
