# Flujo B · Gemelo: zona, red, sectores, destinos, población y pendiente

**Rama:** `flujo-b-gemelo` · **Responsable:** RuackD · **Plan:** [docs/plan-trabajo.md](../docs/plan-trabajo.md)

Reemplaza los valores de relleno del gemelo por datos reales. Hoy el grafo usa el bbox de Nominatim, los sectores son 4 cuadrantes con 300 personas fijas, los destinos son 3 puntos inventados de capacidad 1000 y no hay pendiente. Corresponde a los puntos 3, 4 y 7 de `docs/conclusiones-datos.md`.

**Archivos propios:** `src/gemelo/grafo.py`, `src/gemelo/sectores.py`, `src/generador/rutas.py`, `scripts/filter_pbf.py`, `scripts/build_grafo.py`, `scripts/area_grafo.py`, `scripts/dem.py`, `scripts/poblacion_*.py`, `src/poblacion/`, `insumos/zona_evacuacion.geojson`, `insumos/area_grafo.geojson`, `insumos/destinos.geojson`, `insumos/sectores.geojson`, `data/README.md`. En `src/config/escenario.py` y `scenarios/ejemplo_vina_2024.json`, solo tus zonas (ver el plan).

**Entrega a otros flujos:** `gemelo.json` con el formato de la interfaz I2 (A lo consume); scripts que aceptan `--zona` y `--salida-dir` (C los usa para el aluvión, interfaz I3).

## Subtareas

| # | Tarea | Depende de | Estado |
| --- | --- | --- | --- |
| B0 | Insumos manuales: zona de evacuación (H1), 3 destinos (H2), probar Censo 2017 (H6) | — | Hecho (zona y destinos validados) |
| B1 | Área del grafo = zona + 1,5 km; filtrado por polígono; grafos por caso | B0 (zona); se programa antes con datos sintéticos | Hecho |
| B2 | Sectores automáticos por salida del cerro; destinos con capacidad y sumideros | B1, B3 | Hecho (por validar en el mapa) |
| B3 | Población por manzana o por edificio, repartida en nodos | B1 | Hecho (Censo 2017) |
| B4 | Pendiente: DEM, Tobler a pie, factor en autos, escaleras, tiempo por sentido | B1 | Hecho |

Integra B1 a `main` apenas esté lista: C3 la necesita para generar el grafo del aluvión.

## B0 · Insumos manuales

| ID | Qué | Entregable | Cómo |
| --- | --- | --- | --- |
| H1 | Zona de evacuación de El Olivar / Villa Independencia, siguiendo quebradas y avenidas | `insumos/zona_evacuacion.geojson` | `docs/conclusiones-datos.md`, punto 4, paso A (geojson.io, ~20 min) |
| H2 | 3 destinos físicos fuera de la zona, en direcciones distintas, con área útil medida | `insumos/destinos.geojson` (`id`, `tipo: "punto"`, `direccion`, `area_m2`) | Punto 4, paso D (~30 min) |
| H6 | Probar la descarga del Censo 2017 por manzana: **máximo 15 min** | Enlace o archivo, o «no disponible» anotado en este archivo | Punto 3, paso A |

### Resultado de B0 (2026-12-06)

- **H6 · Censo 2017: disponible.** El INE publica las manzanas urbanas 2017 en un servicio ArcGIS público y consultable (sin clave): `https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services/Manzana_2017_2/FeatureServer/0`, con campos `MANZENT`, `COMUNA`, `TOTAL_PERSONAS`, `TOTAL_VIVIENDAS` y tipos de vivienda (`VIV_TIPO_MEDIAGUA`, materiales). Máximo 2.000 registros por consulta: paginar con `resultOffset`. Se encontró a través del visor «CENSO 2017 · Manzanas y Entidades» del INE. En el área de la zona + 1,5 km hay 1.006 manzanas de Viña del Mar (78.045 personas) y 173 de Quilpué (16.390): el área del grafo cruza a Quilpué. B3 usa esta fuente (plan A del punto 3); las huellas de edificios quedan como respaldo.
- **H1 · Zona (propuesta, por validar):** unión de las Unidades Vecinales del INE Olivar Norte, Olivar Sur y Villa Independencia (servicio `https://geodatos.ine.cl/server/rest/services/Geodatos_Abiertos/Dato_Vecino/MapServer/0`): 1,65 km², 143 manzanas y 11.676 personas en 2017. La capa de UV trae 6.851 personas en esas tres UV, al parecer del Censo 2024 (levantado después del incendio; no verificado). La caída frente a 2017 respalda descartar el Censo 2024 (P3-S1). En OSM, El Olivar y Villa Independencia son puntos, sin polígono.
- **H2 · Destinos (revisados el 2026-12-06 con imagen satelital):**
  - **Liceo Industrial A-35** (noroeste): 9.222 m² libres, que es el predio OSM (14.852 m²) menos los edificios OSM (5.630 m²). Los edificios están bien mapeados.
  - **Cancha de fútbol oeste**: 6.996 m², despejada.
  - **Cancha de fútbol norte** (OSM 202499243): 5.097 m² de pasto sintético despejado. **Reemplaza al Colegio Manneken Pis**, cuyo predio es casi todo arboleda densa: combustible y sin espacio abierto. Queda ~350 m fuera del área de 1,5 km, pero el grafo llega (nodo a 42 m).
  - Se evitó el sureste (el fuego de 2024 llegó desde ese lado) y el Jardín Botánico (vegetación).
  - Capacidad total a 2 m² por persona: **10.657**, por debajo de la población de la zona (11.676). El resto depende de los sumideros (sin límite).

## B1 · Zona, área del grafo y grafos por caso

P4-M1: el área del grafo es la zona de evacuación más un buffer de 1,5 km.

1. **`scripts/area_grafo.py`** (nuevo): `--zona` (por defecto `insumos/zona_evacuacion.geojson`), `--buffer` (1500 m), `--salida` (`insumos/area_grafo.geojson`). El buffer se calcula en EPSG:32719 y el resultado se guarda en lon/lat.
2. **`scripts/filter_pbf.py`**:
   - Argumentos `--pbf` (`data/chile-latest.osm.pbf`), `--area` (`insumos/area_grafo.geojson`) y `--salida` (`data/cerro.osm`).
   - Filtra por el **polígono**, no por el bbox.
   - Estrategia de vías completas: conserva toda vía con al menos un nodo dentro del área, **con todos sus nodos**, aunque queden fuera. Hoy se descartan las vías que cruzan el borde. Con `pyosmium` se hace en dos pasadas: la primera junta las vías y los ids de sus nodos, la segunda escribe esos nodos y vías.
   - Sin `--area`, conserva el comportamiento actual por bbox, con un aviso.
3. **`scripts/build_grafo.py`**:
   - Argumentos `--entrada` (`data/cerro.osm`) y `--salida-dir` (`data`).
   - Reescribe `filter_by_highway` con `G.edge_subgraph(...)`: la versión actual recorre todas las aristas por cada nodo (cuadrática).
4. **`src/gemelo/grafo.py`**: `BBOX` y los rangos de `definir_sectores`/`definir_destinos` salen de `insumos/zona_evacuacion.geojson` si existe; si no, quedan los valores actuales.
5. **`data/README.md`**: agrega `area_grafo.py` al orden de regeneración y un ejemplo para el aluvión:
   ```bash
   python scripts/area_grafo.py --zona insumos/zona_evacuacion_aluvion.geojson --salida insumos/area_grafo_aluvion.geojson
   python scripts/filter_pbf.py --area insumos/area_grafo_aluvion.geojson --salida data/aluvion_2026/cerro.osm
   python scripts/build_grafo.py --entrada data/aluvion_2026/cerro.osm --salida-dir data/aluvion_2026
   ```
6. **Tests** (`tests/test_area_grafo.py`):
   - el área contiene la zona y la distancia entre bordes es 1500 ± 1 m;
   - con un `.osm` XML mínimo escrito en `tmp_path`, una vía que cruza el borde se conserva completa y una vía totalmente afuera se descarta.

### Resultado de B1 (2026-12-06)

- `insumos/area_grafo.geojson` generado: 17,8 km².
- Prueba completa con un recorte de OSM del área en lugar del `.pbf` de Chile: 30.704 nodos dentro del área, 36.429 nodos y 5.031 vías escritos. Grafo de autos con 3.269 nodos y 7.458 aristas; a pie, 3.549 y 8.255. El gemelo se construye con el bbox de la zona.
- `filter_pbf.py` no usa `self.area` en el handler: pyosmium lo toma como callback de áreas y falla con las vías cerradas. El test incluye una vía cerrada.
- Sin `--area`, `filter_pbf.py` usa el bbox fijo con margen como polígono, con la nueva estrategia de vías completas: ya no descarta las vías que cruzan el borde.
- `filter_by_highway` con `edge_subgraph` ya no arrastra aristas de otro tipo entre nodos conservados (antes, una `footway` entre dos nodos de calle quedaba en el grafo de autos).
- El test del filtro necesita `osmium`; sin él se omite. Para correrlo: agregar `--with osmium` al comando de tests.
- Pendiente para la integración: `src.generador.rutas` llama a `construir_gemelo(data_dir)` con la zona de Viña por defecto; el caso del aluvión tiene que pasar su zona (`construir_gemelo(data_dir, zona=...)`).

## B2 · Sectores automáticos, destinos y sumideros

P4-M2, P4-M3, P4-S2 y P4-S3.

1. **Destinos físicos** desde `insumos/destinos.geojson`: `capacidad = area_m2 / m2_por_persona`. Agrega `"m2_por_persona_destino": 2` al final de `_defaults_poblacion` (P4-S2). Si el archivo no existe, quedan los 3 destinos actuales.
2. **Sumideros**: nodos del grafo de autos a menos de 100 m del borde del área del grafo, en vías `trunk`, `primary`, `secondary` o `tertiary`, que estén más lejos de la zona que su vecino interior (la vía sale del cerro). Los que están a menos de 200 m entre sí se agrupan y se deja uno por grupo. `tipo: "sumidero"` y `capacidad: null`.
3. **Salidas del cerro**: nodos de las aristas que cruzan el borde de la zona de evacuación (un extremo adentro y otro afuera).
4. **Sectores**:
   - Para cada nodo con población (B3; mientras no exista, cada nodo dentro de la zona con peso 1), calcula la ruta más rápida a pie hasta el destino o sumidero más cercano. Usa un Dijkstra multi-origen desde los destinos sobre el grafo invertido.
   - Anota la primera salida del cerro por la que cruza la ruta. Los nodos con la misma salida forman un sector.
   - Si salen más de 4, junta la salida con menos población con su salida vecina más cercana, hasta tener 4. Si salen menos, divide el sector más poblado.
   - Si existe `insumos/sectores.geojson` (ajuste manual), manda sobre el cálculo automático.
5. **`gemelo.json`** (interfaz I2): cada sector con `id`, `nombre`, `centro` (`[lat, lon]`), `poblacion`, `polygon` (WKT, envolvente de sus nodos) y `nodos`. Destinos y sumideros juntos en `destinos`, con `tipo`.
6. **Generador**: por cada sector, rutas a los 3 destinos físicos y a los **2 sumideros más cercanos**. No a todos, para que el catálogo no crezca de más.
7. **Tests**: grafo sintético con una zona cuadrada, 3 salidas y 2 sumideros; comprobar la asignación de nodos a salidas, la fusión hasta N sectores, la capacidad = área / 2 y la detección de sumideros.

### Resultado de B2 (2026-12-06)

- `src/gemelo/sectores.py` (nuevo): destinos físicos, sumideros, salidas del cerro, sectores automáticos, ajuste manual y elección de destinos por sector.
- Con los datos reales (grafos de la prueba de B1, población de B3, **con la pendiente de B4**):
  - **NE**, salida por Millaray: 4.753 personas (los sectores no cambian con los destinos revisados).
  - **SE**: 1.930 personas (la salida es una vía sin nombre).
  - **S**, salida por Camino Troncal: 2.601 personas.
  - **SO**, salida por Darwin: 2.392 personas.
  - 3 destinos físicos y 9 sumideros; ninguna ruta con error. La simulación corre de punta a punta. Sin pendiente, los sectores eran NE 5.051, E 2.287, S 2.142 y SO 2.196.
  - Mapa para revisar: `Documentos/b2_sectores_destinos.html` (fuera del repo).
- **Cambio de criterio en los sumideros:** son las aristas de vía principal que cruzan el borde del área **hacia afuera y en el sentido del tránsito**, y el sumidero va en el extremo más cercano al borde (a ≤ 100 m). El criterio de la tarea («el vecino está más cerca de la zona») tomaba calles que bordean el área (4 sumideros seguidos en Las Azucenas) y la pista de entrada de vías dobles (4 rutas en auto sin camino). Las Azucenas todavía da 2 sumideros, a ~230 m, porque cruza el borde dos veces.
- Sectores nombrados por el rumbo de su salida desde el centro de la zona (`N`, `NE`, …; `S2` si se repite). El `centro` es el nodo del sector más cercano al centroide ponderado por población: es el origen de las rutas.
- `gemelo.json` agrega `sectores[*].salida`, `sectores_origen` (`automatico`, `manual` o `cuadrantes`) y `salidas_cerro`, y deja `version` en `1.1.0`. Ninguna clave existente cambió de nombre.
- `m2_por_persona_destino: 2` al final de `poblacion`, en `escenario.py` y en `ejemplo_vina_2024.json`. `construir_gemelo` lo lee de los defaults del escenario.
- La capacidad de los destinos todavía no la usa el simulador (flujo A). Ya usa el espacio libre medido (ver B0).

### Resultado de B4 (2026-12-06)

- `scripts/dem.py`: Copernicus GLO-30. Los cuadros se nombran por su esquina sudoeste (el área de Viña cae en `S34_00_W072_00`). Se leen por HTTP solo las ventanas necesarias, sin bajar los cuadros completos. El respaldo SRTM (cuadros «skadi» de `elevation-tiles-prod`) también funciona. En el área, la elevación va de 9 a 451 m. El archivo es `dem.tif` y no `dem_vina.tif`, para que cada carpeta de caso use los mismos nombres (interfaz I3).
- `build_grafo.py --dem`: guarda la elevación de cada nodo en los GraphML. `preparar_grafo` aplica la pendiente **después** de simplificar, así que cada sentido tiene la suya. La app y el simulador no necesitan rasterio.
- Escenario (`red_vial`, al final): `umbral_pendiente_autos` 0,10, `factor_pendiente_autos` 0,5, `velocidad_escaleras_ms` 0,5 y **`largo_minimo_pendiente_m` 30** (nuevo). La pendiente se calcula sobre al menos 30 m: con celdas de 30 m, los tramos cortos daban pendientes de ruido (hasta 219 %, el 4,5 % de los tramos sobre 30 %). Con este ajuste, a pie sin escaleras: mediana 5 %, percentil 90 de 18 %, 1,6 % de los tramos sobre 30 %.
- **Corrección de reproducibilidad (también afectaba a B1-B3):** OSMnx deja una lista de tipos de vía en orden variable cuando simplifica tramos mixtos, y el filtro tomaba el primero. El grafo de autos cambiaba entre corridas (3.249 a 3.269 nodos con la misma entrada). Ahora `filter_by_highway` exige que **todos** los tipos sean del modo, y `tipo_highway` elige de forma determinista. Dos corridas dan el mismo grafo (3.231 nodos de autos, 3.651 a pie) y los mismos sectores.
- `construir_gemelo(..., red_vial=...)` permite apagar la pendiente desde el escenario.

## B3 · Población

P3-M1, P3-M2, P3-S2 y P3-S3.

1. **Fuente.** Si H6 encontró el Censo 2017: `scripts/poblacion_censo2017.py` → `data/poblacion_2017.geojson` (un polígono por manzana con `personas`). Si no: `scripts/poblacion_huellas.py` → `data/poblacion_edificios.geojson`, con huellas de Google Open Buildings o Microsoft Global ML Building Footprints para el área del grafo, descartando las de menos de 20 m², y `personas = personas_por_vivienda` (3,1). El script acepta `--area` y `--salida`; C lo usa para el aluvión.
2. **`scripts/download_censo.py`** (Censo 2024, descartado por P3-S1): bórralo.
3. **`src/poblacion/asignar.py`** (nuevo): `asignar_a_nodos(unidades, grafo_pie) -> {nodo: personas}`. Cada manzana o edificio reparte sus personas en partes iguales entre los nodos a pie a menos de 15 m de su borde, o al más cercano si no hay ninguno (P3-M2).
4. **Gemelo**: la población de cada sector es la suma de sus nodos. Guarda también `data/poblacion_nodos.json`. Si no hay datos de población, queda `POBLACION_SECTOR` con un aviso en la salida del script.
5. **Escenario**: `poblacion.fuente` toma `censo_2017` o `huellas` según lo que se usó. C4 y A5 dependen de este valor (P8-M2).
6. **Tests**: asignación con un polígono de 2 nodos en el borde (mitad cada uno), un edificio sin nodos cerca (va al más cercano) y el filtro de 20 m².

### Resultado de B3 (2026-12-06)

- `scripts/poblacion_censo2017.py`: 906 manzanas en el área del grafo (67.798 personas, Viña del Mar y Quilpué). Las huellas de edificios no se implementaron: el censo está disponible (H6). Sin huellas, tampoco el filtro de 20 m².
- `src/poblacion/asignar.py::asignar_a_nodos`: los nodos que cuentan son los que están a ≤ 15 m de la manzana, de su borde **o adentro** (pasajes interiores). Si no hay ninguno, va al más cercano.
- `construir_gemelo`: solo cuentan las manzanas cuyo punto interior cae en la zona de evacuación: 143 manzanas, 11.676 personas, repartidas en 398 nodos. Con los cuadrantes actuales: NE 3.174, NW 1.185, SE 2.295, SW 5.022. `gemelo.json` agrega `poblacion` (`fuente`, `archivo`, `unidades`, `total`). Si un sector trae `nodos` (B2), se suman esos.
- `poblacion.fuente` del escenario ya era `censo_2017`, que es lo que se usa: no cambió.
- **Corrección de B1:** `WALK_TYPES` no tenía avenidas (`primary`, `secondary`, `tertiary` y sus enlaces). El filtro anterior las colaba por accidente; con `edge_subgraph`, el grafo a pie quedaba en 109 componentes y 5 rutas a pie fallaban. Con las avenidas: 4 componentes (3.640 nodos en el principal), 0 rutas con error y la simulación corre de punta a punta.
- `scripts/download_censo.py` borrado.

## B4 · Pendiente

Punto 7 (P7-M1, P7-M2, P7-S1, P7-S2).

1. **`scripts/dem.py`**: descarga los cuadros de Copernicus GLO-30 (bucket público de AWS `copernicus-dem-30m`; primero verifica el nombre exacto de los cuadros) que cubren el área del grafo, los une y los recorta → `data/dem_vina.tif`. Plan B: SRTM de 30 m. Si nada funciona en 20 min, anótalo aquí: la pendiente queda ignorada y se declara.
2. **`src/gemelo/grafo.py`**: `preparar_grafo(G, modo, dem=None, red_vial=None)`. Con DEM:
   - elevación de los nodos (`ox.elevation.add_node_elevations_raster`);
   - **pendiente por arista dirigida**, `S = (z_v − z_u) / largo`. Ojo: las inversas que `_simplificar` agrega a pie deben quedar con la pendiente de su propio sentido, así que calcula la pendiente **después** de simplificar;
   - a pie: `v = 6 · e^(−3,5 · |S + 0,05|)` km/h (Tobler); en `highway=steps`, 0,5 m/s fijo;
   - autos: si `|S|` supera el umbral, la velocidad libre se multiplica por el factor;
   - `time = largo / v` en cada sentido.
3. **Escenario**: en `_defaults_red_vial` agrega `"umbral_pendiente_autos": 0.10`, `"factor_pendiente_autos": 0.5` y `"velocidad_escaleras_ms": 0.5`. `efecto_pendiente: false` desactiva todo lo anterior.
4. **Tests**: grafo sintético con elevaciones puestas a mano (sin raster): subir y bajar un mismo tramo dan tiempos distintos; la escalera tarda largo / 0,5; en autos, una pendiente de 12 % reduce la velocidad a la mitad y una de 8 % no.

## Al terminar el flujo

- [ ] Todos los tests en verde después de `git merge origin/main`.
- [ ] `gemelo.json` cumple la interfaz I2: ninguna clave existente cambió de nombre.
- [ ] PR `flujo-b-gemelo → main` revisado por otra persona.
- [ ] Integración I-1 del plan.
