---
title: Ruteo
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 8501
pinned: false
short_description: Rutas de evacuación ante incendios y aluviones
---

# Ruteo · Gemelo digital de evacuación

**App en línea:** https://ruteocl.streamlit.app/ · Track: *digital twins para movilidad urbana*

Ruteo es un gemelo digital de la red vial de un barrio amenazado por un incendio forestal o un aluvión. Simula minuto a minuto a cada residente, a pie y en auto, desde su vivienda hasta un punto de encuentro, por calles reales de OpenStreetMap. Cada minuto el sistema recalcula qué rutas siguen siendo seguras y reparte a cada sector entre ellas para que no colapse ninguna calle. El resultado es la ruta que se enviaría por el Sistema de Alerta de Emergencia (SAE).

La pregunta que responde: **¿cuánto mejora la movilidad de una evacuación si el Estado asigna rutas, frente a que cada uno salga por su cuenta por el camino más rápido?** Y, como segunda variable, a qué hora conviene emitir la alerta.

## Resultado principal (incendio de Viña del Mar, 2 de febrero de 2024)

Son 15.011 residentes en 4 sectores: 11.676 del Censo y 3.335 en campamentos. Todos los valores de los supuestos son los de partida.

| Hora de la alerta | Cada uno por su cuenta | Con las rutas del sistema |
| --- | --- | --- |
| **18:37** (la alerta real) | 75 % en riesgo · peor cola en una calle: 879 personas | 72 % en riesgo · peor cola: 701 (−20 %) |
| **17:40** (la hora de menor riesgo) | 26 % en riesgo · peor cola: 2.136 personas | **5 % en riesgo** · peor cola: 820 (−62 %) |

- **Las rutas no empeoran nunca el riesgo.** En las 14 horas de alerta evaluadas, las rutas del sistema dejan igual o menos personas en riesgo.
- **El gemelo completo, alerta a tiempo más rutas**, deja 798 personas en riesgo, frente a las 11.235 de lo que pasó. Es una reducción del 93 %.
- **Cada minuto de demora** entre la detección (18:20) y la alerta suma unas 143 personas en riesgo.

Las cifras son *personas en riesgo bajo supuestos declarados*, no víctimas. Todos los KPIs (K0–K17) y cómo se calculan están en [docs/kpis.md](docs/kpis.md), generados por `scripts/kpis.py`.

## Qué muestra la app

| Pestaña | Contenido |
| --- | --- |
| Cabecera | La conclusión en una frase, y tarjetas con el riesgo por su cuenta, el riesgo con rutas, la peor cola, la mejor hora, los campamentos y los sectores sin ruta segura. |
| **Evacuación minuto a minuto** | El visor Leaflet. Cada punto son 10 residentes. Muestra el avance continuo de la amenaza, las calles cortadas, los flujos por calle y una línea de tiempo con los hitos. «Ver el relato» recorre los momentos clave. La vista **lado a lado** (la de partida) sincroniza dos variantes por hora de reloj, por ejemplo 18:37 por su cuenta frente a 17:40 con rutas. |
| **Impacto de las rutas** | El reloj de decisión: el riesgo según la hora de alerta, con y sin rutas, y la comparación por sector. |
| **Rutas y congestión** | El plan de rutas paso a paso, saltando entre los minutos en que cambia. Muestra qué ruta se reasigna, por qué (margen) y qué calles ya cortó la amenaza. |
| **Mensajes SAE** | Un mensaje por sector, de 90 caracteres como máximo, sin tildes y con la ruta concreta. |
| **KPIs** | Los indicadores de valor agregado para la hora de alerta que se elija, siempre comparados con la alerta real y cada uno por su cuenta. Se pueden descargar en JSON. |

Todos los supuestos se editan en el panel izquierdo: salida antes de la alerta, no evacúan, obediencia, proporción en auto, curva de demora, distancia de salida espontánea, margen mínimo, rutas por sector, presentes y adelanto de la amenaza. Al volver a simular, se recalcula todo.

## Arquitectura

```
datos abiertos ──► gemelo de la red ──► catálogo de rutas ──► amenaza (cierres por tramo)
 (OSM, DEM,          (grafos dirigidos      (Dijkstra +           (raster de llegada
  Censo, GOES,        auto / a pie,          penalización,          o trayectoria del
  Sentinel-2,         pendiente, sectores,   Yen como respaldo)     aluvión)
  Minvu)              destinos)                     │                      │
                                                    ▼                      ▼
                         convergencia: plan de rutas por minuto (margen + reparto)
                                                    │
                                                    ▼
                  simulador de flujo (cola puntual por tramo, FIFO, capacidad compartida)
                                                    │
                       ┌────────────────────────────┼─────────────────────────┐
                       ▼                            ▼                         ▼
           barrido de horas de alerta       visor minuto a minuto       KPIs y mensajes SAE
          (multiproceso, con y sin rutas)   (Leaflet + canvas)
```

| Módulo | Qué hace |
| --- | --- |
| `src/gemelo/` | Carga los grafos y calcula los atributos por tramo: tiempo según pendiente y sentido, y capacidad por tipo de vía y pistas. Arma los sectores y los destinos, incluidos los sumideros. |
| `src/generador/rutas.py` | Arma el catálogo de rutas candidatas por sector, modo y destino. |
| `src/amenaza/` | Raster de llegada del fuego desde isócronas (`llegada.py`), cierres del aluvión (`aluvion.py`) y el contrato de cierres por tramo (`cierres.py`). |
| `src/convergencia/` | Plan de rutas: margen, descarte, reparto proporcional, histéresis y decisión humana. |
| `src/simulacion/` | Simulador de flujo por paquetes y barrido de horas de alerta en paralelo (`barrido.py`). |
| `src/poblacion/`, `src/campamentos/` | Población por nodo desde manzanas censales, y población de campamentos por sector. |
| `src/kpis/`, `src/comparacion/` | Indicadores y curvas con y sin rutas. |
| `src/sae/` | Mensajes SAE: normalización, abreviaturas y límite de 90 caracteres. |
| `src/visor/` | Datos y plantillas HTML/JS de los dos visores: evacuación, y rutas y congestión. |
| `app/main.py` | La interfaz en Streamlit. |

## Técnicas y algoritmos

El modelo matemático completo, con ecuaciones numeradas, está en [docs/modelo-matematico.md](docs/modelo-matematico.md). En resumen:

### 1. Red vial (gemelo)
- **Grafos dirigidos** separados para auto y a pie, construidos con OSMnx desde un extracto OSM filtrado con osmium. Viña tiene unos 3.230 nodos y 7.250 aristas en auto, y unos 3.650 nodos y 9.120 aristas a pie. Los autos respetan el sentido del tránsito.
- **Pendiente desde el DEM** Copernicus GLO-30 (30 m), medida sobre al menos 30 m de tramo y según el sentido de recorrido:
  - a pie, con la **función de Tobler**: `v = 6·exp(−3,5·|s + 0,05|)` km/h;
  - en escaleras, a 0,5 m/s;
  - en auto, a la mitad de la velocidad sobre 10 % de pendiente.
- **Capacidad por tramo** en personas por minuto, según el tipo de vía de OSM por el número de pistas. Por ejemplo, una calle residencial da 80 en auto y 80 a pie, y una primaria 200 en auto. Las tablas están en `src/simulacion/simulador.py`.
- **Sectores** agrupados por la primera salida del cerro de la ruta a pie más rápida.
- **Destinos:** puntos de encuentro físicos, con capacidad = área / 2 m² por persona, más **sumideros**: vías principales que cruzan hacia afuera el borde del área. Se descartan los sumideros dentro de la amenaza o a menos de 100 m de ella.

### 2. Catálogo de rutas
- La ruta principal se calcula con **Dijkstra** sobre el tiempo de viaje.
- Las alternativas salen por **penalización iterativa**: cada tramo usado multiplica su costo por 2. Se acepta una alternativa si es como máximo 1,5 veces más lenta y comparte como máximo el 40 % del largo con las otras.
- Si la penalización no encuentra alternativas, se usan los **k caminos más cortos de Yen** (`networkx.shortest_simple_paths`), con k hasta 20.
- Hay 40 rutas por modo en Viña.

### 3. Amenaza
- **Incendio (Viña 2024):**
  - Hay 5 isócronas del frente, de 18:00 a 19:40 (`scripts/isocronas_borrador.py`). Se calculan con la **distancia geodésica dentro de la zona quemada** desde el foco, en una grilla de 30 m.
  - Esa distancia se calibra contra las detecciones **GOES-16 FDC**: un píxel confirmado en dos pasadas fija una cota de llegada.
  - La curva distancia → hora es la envolvente inferior de las detecciones. Es la opción conservadora: los tramos se cierran antes, no después.
  - El perímetro final es el área quemada por **dNBR de Sentinel-2 L2A**: `NBR = (B8A − B12)/(B8A + B12)`.
  - Con eso se arma un **raster de hora de llegada** de 10 m, en UTM 19S, con 2.428 × 865 celdas. Entre dos isócronas, la hora se interpola linealmente según la distancia a cada contorno: `t = t₁ + (t₂ − t₁)·d₁/(d₁ + d₂)`.
- **Contrato de cierres por tramo:**
  - `closes_at` es el cierre preventivo, con un margen de 100 m antes de que llegue el fuego.
  - `reaches_at` es el minuto en que la amenaza alcanza el tramo.
  - Viña tiene 4.358 tramos con cierre y el aluvión 534.
- **Aluvión (Las Condes, octubre de 2026):** se cierran los tramos a menos de un buffer del cauce o de la trayectoria, más las calles que nombró la prensa. La hora de cierre es la llegada a la boca de la quebrada más el tiempo de recorrido a lo largo de la trayectoria.

### 4. Demanda (comportamiento)
- Población del **Censo 2017** (INE) por manzana, repartida en partes iguales entre los nodos a pie a 15 m o menos. Se suman los **campamentos del catastro Minvu**: familias × 3,1 personas, repartidas por intersección de áreas.
- Cada sector se divide en grupos:
  - los que salen antes de la alerta, cuando el fuego queda a 1 km de su sector;
  - los que salen con la alerta, divididos entre quienes obedecen la ruta asignada y quienes no;
  - los que no salen.
- La **curva de salida es Weibull**, ajustada a dos percentiles: 5 % a los 15 min y 95 % a los 50 min.
- Se toman **10 cohortes por grupo con muestreo estratificado** por la inversa de la distribución, como en el hipercubo latino.

### 5. Convergencia (el «sistema de rutas»)
Cada minuto, para cada sector y modo:
- **Margen de una ruta:** la hora de cierre de cada tramo menos la hora en que pasaría el último evacuado por él. Esa hora es su salida, más el viaje hasta el tramo, más la espera en el cuello con la cola actual. El margen de la ruta es el de su peor tramo.
- **Descarte** de las rutas con un margen menor que el umbral (10 min).
- **Reparto proporcional a la capacidad del cuello**, que iguala la espera entre las rutas al estilo del primer principio de **Wardrop**. Se combinan hasta K = 3 rutas por sector.
- **Plan del área**, elegido lexicográficamente:
  1. maximizar el peor margen;
  2. minimizar los tramos compartidos entre sectores;
  3. minimizar el tiempo estimado de evacuación.
- **Histéresis:** si el plan vigente sigue siendo factible, no se cambia, para que la orden no varíe cada minuto.
- Si un sector no tiene ruta factible, se marca para **decisión humana** y recibe la ruta de mayor margen.

Es una heurística explicable, inspirada en los flujos dinámicos en redes (Ford-Fulkerson) y en el *Capacity Constrained Route Planner* (CCRP, Lu-George-Shekhar 2005). No busca el óptimo global.

### 6. Simulador de flujo
- **Modelo de cola puntual por tramo**, como Vickrey y el modelo de colas de Gawron, que es la base de MATSim. Cada tramo tiene tiempo a flujo libre, capacidad de salida compartida por todos los sectores y orden **FIFO**.
- La gente viaja en **paquetes** que se dividen si no caben. El paso es de 1 minuto, y un paquete puede recorrer varios tramos cortos en el mismo paso.
- **Riesgo:** quien está en un tramo cuando la amenaza lo alcanza queda en riesgo.
- **Reruteo** cuando el camino se cierra:
  1. el resto de otra ruta del catálogo;
  2. si no hay, Dijkstra evitando los tramos bloqueados;
  3. si tampoco hay, la persona queda atrapada.
- **Cola desbordada:** se diagnostica cuando la cola supera lo que cabe en la calle, con 7,5 m por vehículo y 2,5 personas por vehículo, o 4 personas/m² a pie.
- **Invariantes verificados en los tests:** la población se conserva por sector y los contadores de llegados y en riesgo nunca bajan.

### 7. Contrafactual «por su cuenta»
Es la misma simulación con `pct_obedece = 0`: todos toman la ruta más rápida del catálogo. Mantiene los mismos cierres, la misma población, la misma semilla y los mismos supuestos. La diferencia entre las dos corridas es el aporte de las rutas a la movilidad.

## Tiempos de cómputo

- **Una simulación completa** de Viña (15.011 personas, 180 min a paso de 1 min, 2 modos) toma unos 0,4 s en un solo núcleo.
- **El barrido de horas de alerta** son 14 horas × 2 variantes (con y sin rutas), o sea 28 simulaciones. Corre en paralelo con `multiprocessing` (fork, grafos compartidos por herencia) y toma unos 2,7 s en un portátil (unos 11 s en un solo núcleo).
- **«Simular escenario» en la app** demora unos 5 s localmente: la alerta real más el barrido. En Streamlit Cloud el barrido corre en un solo proceso (`SIMULACION_PROCESOS=1`) por la memoria disponible.
- Las variantes del visor (otra hora u otro modo de rutas) se simulan bajo demanda y quedan en caché.

## Datos utilizados (todos abiertos y versionados en `data/` e `insumos/`)

| Dato | Fuente | Uso |
| --- | --- | --- |
| Red vial | OpenStreetMap (extracto de Geofabrik, filtrado con osmium) | Grafos para autos y a pie |
| Elevación | Copernicus DEM GLO-30, con SRTM de respaldo | Pendiente y velocidad por tramo |
| Población | Censo 2017, manzanas (servicio ArcGIS del INE) | Residentes por nodo |
| Campamentos | Catastro de Campamentos del Minvu | Población adicional por sector |
| Fuego activo | GOES-16 ABI-L2-FDCF (bucket público `noaa-goes16` de AWS), cada 10 min el 2 de febrero de 2024 | Calibra las isócronas del frente y los cierres. FIRMS (VIIRS) se descartó: sus pasadas no cubren la ventana de 17:30 a 19:30 |
| Área quemada | Sentinel-2 L2A (dNBR) | Perímetro del incendio |
| Aluvión 2026 | Cauce de OSM, trayectoria y calles reportadas por la prensa | Cierres del caso aluvión |
| Puntos de encuentro | Dibujados en `insumos/destinos*.geojson` | Destinos de las rutas |

El orden para regenerar cada archivo está en [data/README.md](data/README.md). El único archivo fuera del repo es `chile-latest.osm.pbf` (353 MB), que solo hace falta para reconstruir los grafos.

## Escenarios

- `scenarios/ejemplo_vina_2024.json`: incendio de Viña del Mar (El Olivar y Villa Independencia), con la alerta real a las 18:37.
- `scenarios/aluvion_2026.json`: aluvión de Quebrada Honda, Las Condes (5.984 residentes, 2 sectores).

Cada escenario fija la red vial, la población, el generador, la amenaza, la convergencia y el comportamiento. Agregar un caso nuevo consiste en generar su carpeta de datos con los scripts y crear su JSON.

## Correr localmente

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r app/requirements.txt pytest
.venv/bin/python -m streamlit run app/main.py
.venv/bin/python -m pytest tests -q          # 206 tests
.venv/bin/python scripts/kpis.py             # regenera docs/kpis.md
```

## Límites conocidos

- **Sin *spillback*:** una cola no bloquea los tramos de atrás, así que el modelo subestima la congestión donde hay cola desbordada. Esos tramos se marcan en el mapa.
- **Autos y peatones** usan grafos separados y no se estorban entre sí.
- **El pronóstico de la amenaza es perfecto** dentro de la corrida. La incertidumbre entra por el umbral de margen y por adelantar la amenaza.
- **Los valores de partida de los supuestos** de comportamiento son convenciones del equipo, que se pueden ajustar en el panel. El rango entre perfiles está en el KPI K17.

## Documentación

- [docs/modelo-matematico.md](docs/modelo-matematico.md): ecuaciones y bibliografía.
- [docs/producto.md](docs/producto.md): el producto y sus componentes.
- [docs/kpis.md](docs/kpis.md): KPIs por caso.
- [docs/conclusiones-datos.md](docs/conclusiones-datos.md): decisiones sobre los datos.
- `docs/revision/`: mapas HTML para revisar el perímetro y las isócronas de 2024.

## Stack

Python 3.12 · OSMnx · NetworkX · GeoPandas · Shapely · Rasterio · NumPy · Streamlit · Leaflet · Plotly · Folium

## Publicación

**Streamlit Community Cloud** (en uso): https://ruteocl.streamlit.app/
- Repo `titin90/gemelo-digital-evacuacion`, rama `main`, archivo `app/main.py`.
- Python 3.12, con el secreto `SIMULACION_PROCESOS = "1"`.
- Cada push a `main` actualiza la app.

**Hugging Face Spaces** (requiere PRO): se usan `Dockerfile` y `scripts/publicar_hf.sh`.
