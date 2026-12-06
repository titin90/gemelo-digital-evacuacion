# Lo que falta para empezar: datos y decisiones

> **Superado.** Las decisiones de este archivo se revisaron el 2026-12-06 y las vigentes están en `conclusiones-datos.md` y `decisiones-2026-12-06.md`. Se conserva como registro de lo que se verificó en las fuentes.

Estado al 2026-12-06. Producto: gemelo digital de evacuación (El Olivar / Villa Independencia, Viña del Mar, caso 2024 + aluvión Las Condes 2026).

---

## Resumen ejecutivo

Lo que sí está listo: repo (privado, https://github.com/titin90/gemelo-digital-evacuacion), entorno Python 3.12 con osmnx/networkx/geopandas/shapely instalados, y verificación de que OSM/Nominatim responden.

Lo que **no** está listo: ningún dato de entrada del modelo. Los seis bloqueantes de abajo se resuelven con un plan B cada uno, pero cada plan B tiene un costo en fidelidad que hay que declarar.

| Bloqueante | Plan B | Costo |
|---|---|---|
| Grafo de calles | Geofabrik full-Chile (353 MB) + filtrado local | Descarga pesada; Overpass bloqueado |
| Isócronas del fuego | A mano desde cronología | Salida marcada como «aproximación» |
| Población por manzana | Edificios OSM × 3,5 | Población sobreestimada/subestimada |
| Polígono + sectores + destinos | Equipo dibuja a mano | Decisión de diseño, no dato externo |
| Valores «a calibrar» | Supuestos declarados | Cifras no calibradas |
| Aluvión: hora y duración | Calles de prensa a ~17:00 ±10 min | Hora exacta desconocida |

---

## 1. Grafo de la red vial

**Qué falta:** la red de autos (`drive`) y peatonal (`walk`) de El Olivar / Villa Independencia.

**Estado:**
- OSM vía Nominatim responde (200). BBOX de El Olivar: `-33.04,-71.50,-33.02,-71.48`.
- Overpass **no funciona**: `overpass-api.de` no conecta (bloqueado por la red de esta sesión). Mirrors probados:
  - `overpass.osm.ch` → responde pero devuelve **0 ways** en query de `highway` (DB rota).
  - `overpass.private.coffee` → responde para queries simples (504 nodos en 300 m) pero falla para queries complejas de grafo (`open64: 2 No such file or directory`).
  - `overpass.kumi.systems` → error `open64` (DB rota).
  - `overpass.openstreetmap.ru` → timeout.
  - `overpass.nchc.org.tw` → DNS fail.
- Geofabrik (download.geofabrik.de) **funciona**: `chile-latest.osm.pbf` = 353 MB, sin clave.

**Alternativas:**
1. **Geofabrik completo (353 MB)** — descargar el extract de Chile, filtrar con `osmium` al polígono del cerro, cargar con osmnx. Robusto, funciona sin Overpass. Costo: descarga de 353 MB (~2-5 min según conexión).
2. **Overpass por mirror** — solo si un mirror rehable aparece (overpass-api.de bloqueado por esta sesión, pero puede funcionar desde otro lugar).
3. **GeoJSON de Nominatim** — solo geocoding, no sirve para grafo.

**Decisión (2026-12-06):** Geofabrik. Descargando `chile-latest.osm.pbf` (353 MB). BBox Nominatim + margen 1 km.

---

## 2. Isócronas del fuego (caso 2024)

**Qué falta:** la hora en que el fuego llegó a cada tramo (raster de hora de llegada).

**Estado:**
- **NASA FIRMS** — requiere clave MAP_KEY gratuita (registro en firms.modaps.eosdis.nasa.gov). Endpoint: `/api/area/csv/[MAP_KEY]/VIIRS_NOAA20_NRT/[bbox]/[days]/[date]`. Para el 2-3 feb 2024: bbox `-71.60,-33.15,-71.40,-32.90`, días ≤5 por request. VIIRS NOAA-20/21, LANDSAT solo US/Canada. Sin clave: solo visualización web.
- **GOES-16** — no hay producto público claro de fire detection descargable. FIRMS usa VIIRS/MODIS, no GOES.
- **Perímetro de daño** — no encontrado en datos.gob.cl, geoportal.cl, ni prensa verificable en esta sesión. CONAF/ONEMI/SENAPRED pueden publicarlo en PDF/KML (no verificado).
- **Cronología** (del doc, no verificada en fuentes primarias): 17:39 foco Siete Hermanas · 18:20 GOES detecta fuego en El Olivar · 18:32 CONAF pide alerta · 18:37 SENAPRED emite alerta.

**Alternativas:**
1. **FIRMS con clave MAP_KEY** (recomendado si hay tiempo) — descargar VIIRS para 2-3 feb 2024, filtrar por timestamp, dibujar isócronas aproximadas desde el foco (Siete Hermanas, 17:39) con velocidad de avance estimada (1-2 km/h).
2. **Isócronas a mano desde la cronología** — dibujar 4-5 isócronas en geojson.io desde la cronología del doc, marcadas como «aproximación». No requiere clave.
3. **Perímetro de daño** — si existe en CONAF/ONEMI, usarlo como validación. Si no, el polígono de detección de FIRMS (contorno de puntos) como aproximación.

**Decisión (2026-12-06):** FIRMS con clave MAP_KEY (registro gratuito). VIIRS para 2-3 feb 2024.

**Reemplazada:** ver conclusiones-datos.md, punto 2.

---

## 3. Población por manzana

**Qué falta:** personas por manzana en los 4 sectores.

**Estado:**
- **Censo 2024 — SÍ descargable vía JSON directo** (verificado 2026-12-06):
  - Índice de manzanas por comuna: `https://visualizador.ine.gob.cl/Datos_Procesados/indicadores_finos/manzana_index/{CUT}.json` (Viña del Mar CUT 5109, 4055 manzanas, todas URBANO)
  - Datos de una manzana: `https://visualizador.ine.gob.cl/Datos_Procesados/indicadores_finos/manzana/{CUT}/{naturalId}.json` (arreglo posicional con 409 campos; zip con `schemas.json` → `n_per`, `n_hog`, `n_vp`, `dens_per`, `prom_edad`)
  - Esquema: `https://visualizador.ine.gob.cl/Datos_Procesados/indicadores_finos/schemas.json` (409 campos)
  - **Limitación:** el índice no tiene coordenadas — para mapear manzanas al polígono hace falta el PMTiles (1.76 GB, no parseado) o usar el visualizador interactivo
- **Censo 2017 — NO descargable** (resultados inaccesibles, Redatam roto)
- **Edificios OSM × 3,5** — verificado vía `api.openstreetmap.org/api/0.6/map?bbox=...`: 442 building ways (415 residenciales) en bbox de El Olivar (~4.1 km²). ~1.458 personas estimadas.

**Alternativas:**
1. **Censo 2024 vía JSON directo** (recomendado) — datos reales censales por manzana, scriptable. Limitación: sin coordenadas en el índice; la geometría requiere PMTiles (1.76 GB) o el visualizador interactivo.
2. **Edificios OSM × 3,5** (respaldo) — contar edificios en el polígono y multiplicar. Simple, sin clave, declarable como supuesto.
3. **Censo 2017** — NO descargable (descartado).

**Decisión (2026-12-06):** Censo 2024 vía JSON directo. Edificios OSM × 3,5 como respaldo.

**Reemplazada:** ver conclusiones-datos.md, punto 3.

---

## 4. Polígono del cerro, 4 sectores y 3 destinos

**Qué falta:** el diseño del gemelo — polígono del cerro, 4 sectores (manzanas que salen por la misma calle colectora), 3 destinos seguros (arriba, abajo, lateral) con capacidad estimada.

**Estado:** No hay dato externo. Es decisión del equipo.

**Alternativas:**
1. **Equipo dibuja a mano** — polígono en geojson.io, 4 sectores, 3 destinos con capacidad estimada. Es el plan del doc.
2. **Polígono desde OSM** — usar un barrio/subida de OSM como aproximación del cerro. No es lo mismo que el polígono real.

**Recomendación:** Equipo dibuja. Es el único camino.

**Reemplazada:** ver conclusiones-datos.md, punto 4.

---

## 5. Valores «a calibrar»

**Qué falta:** los valores de comportamiento que no tienen datos públicos.

| Parámetro | Valor propuesto | Fuente |
|---|---|---|
| % que sale antes de la alerta | a calibrar | Elejalde et al.: alta ingresos salen antes, caída 80% conectividad en 1.5h |
| % que no sale | a calibrar | Supuesto (adultos mayores, movilidad reducida) |
| % que obedece la ruta | 70% | Supuesto del doc |
| Forma de la distribución de salida | 15-50 min | Literatura; Elejalde da rango, no curva |
| Proporción auto/pie | 30/70 | Supuesto; sin datos de Viña |

**Estado:** Elejalde et al. (arXiv 2503.21497) — abstract confirmado: alertas iniciales disparan evacuación inmediata, alta ingresos salen antes, datos de movilidad son privados. No hay curvas exactas publicadas.

**Alternativas:**
1. **Supuestos declarados** (recomendado) — usar los valores del doc como supuestos, declararlos en la app.
2. **Calibrar con las curvas publicadas** — si se consiguen los datos de Elejalde (privados), ajustar.

**Decisión (2026-12-06):** Supuestos declarados. Valores del doc como supuestos: 70% obedece, 15-50 min de distribución, auto/pie 30/70, % sale antes y % no sale a calibrar.

**Reemplazada:** ver conclusiones-datos.md, punto 5.

---

## 6. Aluvión Las Condes (8 oct 2026)

**Qué falta:** hora exacta del ingreso, duración y lista exacta de calles a cerrar.

**Estado:**
- **Hora:** ~17:00h (Emol 13 oct, Ex-Ante). El doc dice "el flujo bajó entre 16:50 y 17:00" como aproximación. Dato citable: ~17:00h.
- **Duración:** NO publica. Emol 9 oct: "flash flood", sin hora de término.
- **Calles:** Monseñor Álvaro del Portillo → General Blanche (eje principal); San Ramón, Antonio Valech, Francisco Bulnes Correa, Camino Otoñal (perpendiculares, fracción menor); Av. La Plaza (intersección, box culvert obstruido).
- **Informe de Sernageomin:** NO es descargable (solo resumen en Emol). Hay que pedirlo a Sernageomin (biblioteca@sernageomin.cl o Dirección de Geología Aplicada).
- **Mapa de alcance:** NO disponible públicamente.

**Alternativas:**
1. **Calles de la prensa a ~17:00** (recomendado) — cerrar Monseñor Álvaro del Portillo y General Blanche a 17:00, perpendiculares a 17:00 o ~5-10 min después, sin orden temporal fiable. Declarar ±10 min de incertidumbre.
2. **Informe de Sernageomin** — solicitarlo directamente (no verificado, puede tardar días).

**Decisión (2026-12-06):** Calles de la prensa a ~17:00 ±10 min. Monseñor Álvaro del Portillo → General Blanche (eje principal) + perpendiculares San Ramón, Antonio Valech, Francisco Bulnes Correa, Camino Otoñal.

**Reemplazada:** ver conclusiones-datos.md, punto 6.

---

## 7. Elevación (DEM 30 m)

**Qué falta:** pendiente de cada tramo (largo / velocidad ajustada por pendiente).

**Estado:** Copernicus DEM completo NO es descargable (404 en .tif; solo XML de metadata y preview 1.5 MB de baja calidad). Decisión del equipo (2026-12-06): ignorar pendiente.

**Alternativas:**
1. **Ignorar pendiente** (decisión) — declarar como supuesto que la velocidad no baja con pendiente.
2. **Preview de baja calidad** — 1.5 MB, no es 30 m, no sirve para el modelo de pendiente.
3. **Otra fuente** — SRTM o similar. No verificado.

**Recomendación:** Copernicus si hay tiempo; si no, ignorar y declarar.

**Reemplazada:** ver conclusiones-datos.md, punto 7.

---

## 8. Campamentos

**Qué falta:** población que no aparece en Censo (2.175 de 4.777 techos afectados en 2024 eran campamentos).

**Estado:** No aparece en OSM ni Censo. Catastro Minvu/TECHO — no verificado si es descargable.

**Alternativas:**
1. **Catastro Minvu/TECHO** — si es descargable, usar.
2. **Declarar como límite principal** — 2.175 techos no representados.

**Decisión (2026-12-06):** Declarar como límite principal. 2.175 techos no representados; declarar en la app y en la presentación.

**Reemplazada:** ver conclusiones-datos.md, punto 8.

---

## 9. Infraestructura local

**Estado:** Python 3.12 vía uv. venv creado. osmnx 2.2.0, networkx 3.7, geopandas 1.2.1, shapely 2.2.0 instalados. Streamlit/Folium **no** instalados (se instalan en Fase 2).

---

## 10. Lo que sí está listo

- Repo privado: https://github.com/titin90/gemelo-digital-evacuacion
- Entorno Python 3.12 con geo packages
- Doc de producto: `docs/producto.md`
- README
- Verificación: Nominatim responde, OSM/Overpass vía mirror (con limitaciones)

---

## Resumen de bloqueantes antes de construir

| # | Bloqueante | Estado | Plan B |
|---|---|---|---|
| 1 | Grafo (Overpass bloqueado) | ⚠️ | Geofabrik 353 MB |
| 2 | Isócronas del fuego | ⚠️ | A mano desde cronología |
| 3 | Población por manzana | ⚠️ | Edificios OSM × 3,5 |
| 4 | Polígono + sectores + destinos | ❌ | Equipo dibuja |
| 5 | Valores «a calibrar» | ❌ | Supuestos declarados |
| 6 | Aluvión: hora y duración | ⚠️ | Calles prensa a ~17:00 |
| 7 | Elevación DEM | ⚠️ | Copernicus o ignorar |
| 8 | Campamentos | ⚠️ | Declarar como límite |

**Decisiones pendientes del equipo:**
- ¿FIRMS con clave o isócronas a mano?
- ¿Geofabrik completo o esperar Overpass?
- ¿Edificios × 3,5 o Censo 2024 vía dashboard?
- ¿Polígono/sectores/destinos: quién los dibuja y cuándo?
