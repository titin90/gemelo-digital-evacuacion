# Gemelo digital de evacuación: descripción del producto

Dec 6, 2026

## Resumen

Construimos un gemelo digital de la red vial de un cerro: muestra cómo las rutas de evacuación precalculadas se van reduciendo a las que siguen disponibles mientras avanza una catástrofe, y cuántas personas quedan en riesgo según la hora de la alerta. Es una plataforma de prueba para SENAPRED, el único organismo facultado por ley para alertar a la población.

En la hackatón el motor se demuestra con dos reconstrucciones de casos reales: el megaincendio de Viña del Mar de 2024 en El Olivar / Villa Independencia (caso principal) y el aluvión de Las Condes de 2026 (caso liviano). No usamos modelos predictivos de propagación: la amenaza entra como cierres de calles con su hora, y un modelo predictivo futuro se conecta por ese mismo contrato.

Track «Digital Twins para la movilidad urbana». Criterios: 35 % impacto, 15 % dificultad técnica, 25 % creatividad, 25 % funcionalidad.

## Problema

En 2024 no faltó tecnología para avisar: faltó saber cuándo y por dónde. El megaincendio del 2 y 3 de febrero dejó 137 muertos, y la demora de unos 50 minutos estuvo en decidir la alerta, no en enviarla.

| Hora (2 feb 2024) | Hecho |
| --- | --- |
| 17:39 | Se informa el foco en Siete Hermanas |
| 18:20 | GOES detecta fuego en El Olivar |
| 18:32 | CONAF pide la primera alerta |
| 18:37 | SENAPRED emite la alerta de Viña, por iniciativa propia |

Fuente de la cronología: [CIPER 2026](https://www.ciperchile.cl/2026/07/25/megaincendio-de-valparaiso-pdi-concluye-que-funcionario-de-conaf-ordeno-anotar-alertas-de-evacuacion-falsas-en-la-bitacora/). La detección GOES de las 18:20 es análisis propio del equipo.

- **No había rutas.** Viña no tenía un plan de evacuación ante incendios vigente, y el borrador no definía rutas ni puntos de encuentro ([CIPER 2024](https://www.ciperchile.cl/2024/02/09/municipalidad-de-vina-del-mar-no-tenia-vigente-el-plan-de-emergencia-comunal-ni-un-plan-de-evacuacion-ante-incendios/)). Quienes recibieron el SAE no sabían hacia dónde ir ([CIGIDEN](https://eldesconcierto.cl/2024/02/22/informe-cientifico-trazado-de-calles-y-falta-de-simulacros-agravaron-incendios-de-valparaiso)).
- **La calle se saturó.** La congestión en calles y pasajes estrechos colapsó la evacuación, y los autos abandonados y quemados bloquearon vías (CIGIDEN).
- **La red cayó.** La conectividad móvil cayó 80 % a los 90 minutos del primer mensaje ([CR2](https://uchile.cl/noticias/243275/hacia-donde-escapar-del-fuego-propuesta-para-evacuar-ante-incendios)).
- **Solo SENAPRED alerta.** Según la Ley 21.364, CONAF declara la alerta de incendio y la comunica a SENAPRED (art. 48), y SENAPRED declara y difunde las alertas a la población (art. 38) ([texto de la ley](https://geo.cepal.org/kbtx/auxwim84jdna7n95PoDqhG/Chile-21364.pdf)).

Por eso el producto apoya la decisión de SENAPRED en lugar de enviar rutas por su cuenta: dice cuándo alertar, por dónde evacuar cada sector y qué calles se van a saturar.

## Usuario y alcance

El usuario es un analista de SENAPRED, regional o nacional, que trabaja en oficina con conexión. Antes de la temporada lo usa para preparar planes por sector, y durante un siniestro para comparar escenarios y decidir cuándo alertar y qué decir.

| Dentro de la hackatón | Fuera (próximos pasos) |
| --- | --- |
| Un cerro: El Olivar / Villa Independencia | Varios cerros o una comuna entera |
| Generador de rutas candidatas para auto y a pie | Envío de rutas a cada persona por SMS y app |
| Amenaza reconstruida de casos reales (isócronas, cierres por quebrada) | Modelo predictivo de propagación (cell2fire u otro) |
| Convergencia de rutas y simulación de evacuación con colas por calle | Ubicación de personas en tiempo real |
| Intervenciones: autos abandonados y cortar accesos | Contraflujo |
| Reloj de decisión, mensaje SAE y escenarios lado a lado | Emisión automática de alertas, que la ley no permite |
| Validación contra 2024 y aluvión de Las Condes como caso liviano | Campamentos fuera del Censo, salvo que aparezca un catastro descargable |

SUMO queda como extra opcional: solo si la simulación propia está terminada y sobra tiempo.

## Casos de estudio

El incendio de 2024 es el caso principal y se construye completo. El aluvión de 2026 entra solo después, como cierres de calles por quebrada, para mostrar que el motor no depende del tipo de amenaza.

| Caso | Zona | Cómo entra la amenaza | Ventana simulada | Validación |
| --- | --- | --- | --- | --- |
| Megaincendio de Viña del Mar, 2 feb 2024 | El Olivar / Villa Independencia | 4 a 5 isócronas del fuego dibujadas a mano desde FIRMS, GOES y reportes, marcadas como «aproximación» | Barrido de la alerta entre 17:40 y 18:40; la evacuación se simula hasta unas 3 h después | Con la alerta real (18:37), las personas en riesgo deben quedar donde hubo viviendas destruidas |
| Aluvión de Las Condes, 8 oct 2026 | San Carlos de Apoquindo, Quebrada Honda | Calles que cruzan el cauce, cerradas a la hora reportada | Corta: según la prensa, el flujo bajó entre 16:50 y 17:00 | Cualitativa: comparar las calles cerradas con las que reportó la prensa |

El aluvión modelado es el del 8 de octubre de 2026 en San Carlos de Apoquindo. Según Sernageomin fue un flujo de detritos por el desborde de Quebrada Honda ([Emol, 13 oct](https://www.emol.com/noticias/Nacional/2026/10/13/1213996/informe-sernaegomin-aluvion-las-condes.html); [Ex-Ante](https://www.ex-ante.cl/?p=381465); [Emol, 9 oct](https://www.emol.com/noticias/Nacional/2026/10/09/1213693/aluvion-las-condes-balance-bomberos.html)). Las cifras de afectados varían entre medios, así que se usan solo como contexto.

## Cómo funciona

El catálogo de rutas se arma una sola vez sobre el gemelo de la red vial. Después, minuto a minuto, los cierres de la amenaza descartan rutas y la simulación mueve a la gente por las que quedan.

```mermaid
flowchart TD
    OSM["OpenStreetMap y elevación<br/>calles, escaleras, DEM 30 m"] --> GEM
    CENSO["Censo por manzana<br/>personas por sector"] --> GEM
    CASO["Caso reconstruido<br/>isócronas 2024, quebrada 2026"] --> CONT
    GEM["Gemelo de la red vial<br/>grafo auto y a pie, tiempo y capacidad por tramo<br/>4 sectores con su población, 3 destinos seguros"] --> GEN
    CONT["Contrato de cierres<br/>hora de cierre de cada tramo<br/>margen de 100 m al frente"]
    GEN["Generador de rutas<br/>Dijkstra, penalización y Yen<br/>catálogo de 24 rutas por modo, antes del evento"] --> CONV
    CONT -- "cierres por tramo" --> CONV
    subgraph LOOP["Cada minuto simulado"]
        CONV["Convergencia de rutas<br/>descarta rutas con margen bajo 10 min<br/>elige hasta 3 y asigna sectores"]
        SIM["Simulación de evacuación<br/>grupos por sector y modo, con colas<br/>autos abandonados, accesos cortados"]
        CONV -- "rutas" --> SIM
        SIM -- "colas" --> CONV
    end
    SIM --> SAL["Salidas para SENAPRED<br/>reloj de decisión, mapa de convergencia y congestión<br/>mensaje SAE por sector, escenarios lado a lado"]
    SAL -- "barrido de la alerta" --> LOOP
```

La convergencia y la simulación se alimentan entre sí: las rutas asignadas mueven a la gente, y las colas resultantes cambian el margen de cada ruta. El barrido repite todo el ciclo una vez por cada hora de alerta para armar el reloj de decisión.

## Componentes

Son seis piezas en Python y una configuración de escenarios editable que las controla. Las rutas se calculan una sola vez antes del evento; durante la simulación el sistema no inventa rutas nuevas, solo descarta las que la amenaza corta y reparte a la gente entre las que quedan.

### 1. Gemelo de la red vial

- **Grafo:** calles de OpenStreetMap con OSMnx, red de autos (`drive`) y red peatonal (`walk`), recortadas al polígono del cerro dibujado en GeoJSON.
- **Tiempo por tramo:** largo / velocidad. La velocidad baja con la pendiente (modelo de elevación de 30 m, Copernicus o SRTM), con calles de una pista y con calles sin pavimentar.
- **Capacidad por tramo:** valores estándar según tipo de vía y número de pistas de OSM. Pasajes y escaleras son solo a pie. Se respetan los sentidos de tránsito.
- **Sectores:** 4 sectores, cada uno formado por las manzanas que salen por la misma calle colectora, con poblaciones parecidas.
- **Destinos:** 3 zonas seguras, al menos una por dirección (`arriba`, `abajo`, `lateral`), elegidas entre plazas, canchas, avenidas anchas y el plan de la ciudad, con capacidad estimada.
- **Población:** Censo 2024 por manzana. Si no está a ese nivel, Censo 2017. Si ninguno se puede descargar a tiempo, edificios de OSM × 3,5 personas. La fuente usada se declara.

### 2. Generador de rutas candidatas

Para cada par (sector, destino) se calcula una ruta principal y una o dos alternativas que se parezcan poco entre sí.

1. **Principal:** ruta más rápida (Dijkstra por tiempo) desde el punto de entrada del sector hasta el destino.
2. **Por penalización:** se duplica el peso de los tramos ya usados y se recalcula, hasta tener 3 rutas o hasta que la nueva sea 1,5 veces más lenta que la principal.
3. **Por k rutas más cortas (Yen):** de las 20 más rápidas (`shortest_simple_paths` de NetworkX) se conserva cada una que comparta menos del 40 % de su largo con las ya elegidas.
4. **Filtro:** se eliminan duplicados y rutas 1,5 veces más lentas que la principal, con calles sin salida, giros en U o un cuello de botella bajo el mínimo.
5. **A pie:** el mismo proceso sobre la red peatonal. En los cerros, las escaleras suelen ser la ruta a pie más directa.

El resultado es un catálogo JSON versionado; cada ruta trae su lista de tramos, largo, tiempo a flujo libre, capacidad del cuello y dirección. Para la hackatón: 4 sectores × 3 destinos × 2 rutas = 24 rutas por modo. Los umbrales (factor 2, 1,5 veces, 40 %) son el punto de partida y se ajustan mirando el mapa.

### 3. Amenaza: contrato de cierres

El motor no sabe si la amenaza es un incendio o un aluvión. Solo recibe la hora en que se cierra cada tramo:

```json
{"case": "vina_2024", "hazard": "fire",
 "closures": [{"edge": "123-456-0", "closes_at": "2024-02-02T18:24:00-03:00", "confidence": 0.7},
              {"edge": "456-789-0", "closes_at": "2024-02-02T18:51:00-03:00", "confidence": 0.5}]}
```

- **Incendio:** se interpolan las isócronas a un raster de hora de llegada del fuego. Cada tramo se cierra a la hora en que el fuego llega a menos del margen de distancia por calor y brasas (parámetro, 100 m por defecto).
- **Aluvión:** se cierran los tramos que cruzan el cauce de Quebrada Honda, a la hora reportada.
- Los casos reconstruidos usan hora absoluta (`closes_at`). Un modelo predictivo futuro entrega el mismo archivo.

### 4. Convergencia de rutas

A cada minuto simulado el selector revisa el catálogo con los cierres pronosticados.

1. **Margen de cada ruta:** para cada tramo, la hora de cierre menos la hora en que pasaría el último evacuado (salida + viaje + cola, donde la cola ≈ demanda / capacidad del cuello). El margen de la ruta es el de su peor tramo.
2. **Descarte:** sale toda ruta cuyo margen quede bajo el umbral (parámetro, 10 min por defecto) o cuyo destino se cierre.
3. **Plan del cerro:** entre las que quedan, la combinación de hasta 3 rutas que no comparten tramos y que maximiza el margen mínimo; en empate gana la de más capacidad.
4. **Asignación:** cada sector queda asignado a una de esas rutas, repartiendo la población según su capacidad y sin cruzar la ruta de otro sector.
5. **Histéresis:** una ruta asignada solo cambia si su margen cae bajo el umbral.
6. **Sin rutas:** si en un sector no sobrevive ninguna, se marca para decisión humana (refugio en el lugar u otro destino).

### 5. Simulación de evacuación

Es una simulación propia por pasos de 1 minuto sobre el grafo. La gente se mueve en grupos por sector y modo, y cada tramo deja pasar por minuto solo lo que admite su capacidad: el resto hace cola. Si al llegar a un tramo su ruta ya está cerrada, el grupo toma la ruta abierta más cercana.

| Parámetro | Valor por defecto (editable) | Por qué existe |
| --- | --- | --- |
| Hora de la alerta | 18:37 (real); barrido 17:40–18:40 | Es la variable del reloj de decisión |
| % que sale antes de la alerta | a calibrar | Muchos huyeron al ver el humo; sin esto la curva exagera el efecto de la alerta |
| % que no sale | a calibrar | Adultos mayores y personas con movilidad reducida |
| % que obedece la ruta asignada | 70 % | El resto toma la ruta más rápida |
| Tiempo de salida tras la alerta | distribución entre 15 y 50 min | Rango de la literatura; los niveles socioeconómicos bajo y medio salen más tarde (Elejalde et al.) |
| Proporción auto / a pie | editable, 30 / 70 de partida | Mínima mortalidad en la simulación de Mati; no hay datos de Viña |
| Margen de distancia al fuego | 100 m (50, 100 o 200) | Una calle se cierra antes de que el fuego la toque |
| Umbral de margen de ruta | 10 min | Una ruta abierta ahora puede cerrarse mientras se recorre |

Una persona queda **en riesgo** si la amenaza alcanza el tramo donde está antes de que llegue a un destino. Cada corrida debe tardar pocos segundos, porque el barrido de la hora de alerta repite la simulación unas 60 veces. Los valores "a calibrar" se ajustan con las curvas publicadas de Elejalde et al. y se declaran como supuestos.

### 6. Intervenciones

- **Autos abandonados:** si un tramo de auto sigue saturado cuando el fuego queda a menos del margen, su capacidad cae a cero y no se recupera. Así se reproduce el bloqueo de 2024.
- **Cortar accesos:** el analista cierra un tramo o una entrada al cerro desde un minuto dado (por ejemplo, para dejar paso a vehículos de emergencia), y el sistema recalcula.

### 7. Configuración de escenarios

Todos los valores por defecto se pueden editar, y también casi todas las variables del modelo, para probar opciones con mucho detalle. Cada escenario es un archivo de configuración JSON con todas sus variables y una semilla fija para el azar. Así cada corrida se puede repetir, guardar y comparar con otra en la vista lado a lado. La interfaz muestra los grupos en un panel lateral; lo que no se toque queda con su valor por defecto.

| Grupo | Variables editables |
| --- | --- |
| Escenario y tiempo | Caso (incendio 2024 o aluvión 2026), hora de la alerta, inicio, fin y paso del barrido (1 o 5 min), duración simulada, paso de simulación, % objetivo del reloj de decisión (90 % por defecto) |
| Red vial | Capacidad y velocidad por tipo de vía y modo, efecto de la pendiente en la velocidad, vías solo peatonales, sentidos de tránsito |
| Población y destinos | Fuente de población (Censo 2024, Censo 2017 o edificios), personas por vivienda, ajuste manual de la población por sector, autos por hogar, destinos activos y capacidad de cada uno |
| Generador de rutas | Factor de penalización (2), límite de lentitud frente a la principal (1,5 veces), parecido máximo entre rutas (40 %), k de Yen (20), rutas por par, capacidad mínima del cuello de botella |
| Amenaza | Margen de distancia al frente (100 m), adelantar o atrasar la amenaza en minutos, confianza mínima de un cierre |
| Convergencia | Umbral de margen de ruta (10 min), número de rutas del plan (hasta 3), histéresis activada o no, criterio de desempate |
| Comportamiento | % que sale antes de la alerta, % que no sale, % que obedece, forma, mínimo y máximo de la distribución del tiempo de salida, proporción auto/pie, qué hace un grupo que encuentra su ruta cerrada; todos ajustables por sector |
| Intervenciones | Autos abandonados activada o no, umbral de saturación que la dispara, lista de tramos cortados con el minuto de cierre |

Los valores entre paréntesis son los de partida. El análisis de sensibilidad varía una variable a la vez sobre esta misma configuración.

## Salidas de la plataforma

La interfaz es una sola app web en Streamlit con mapa folium y un slider de tiempo. Muestra cuatro salidas; la principal es el reloj de decisión.

1. **Reloj de decisión.** Un gráfico de personas en riesgo según la hora de la alerta, de 17:40 a 18:40, con 18:37 (lo que pasó) marcado y 18:00 y 18:15 destacadas como horas plausibles. Por cada sector muestra la hora más tardía de alerta con la que, por ejemplo, el 90 % evacúa antes de la amenaza: los «puntos de activación» que propone CR2, ya calculados.
2. **Mapa de convergencia y congestión.** Al mover el slider, la amenaza avanza, las rutas candidatas se apagan cuando se descartan y quedan visibles solo las asignadas. Las calles se pintan de verde a rojo según su saturación por la cola de gente, no por el fuego. Al costado aparecen los 3 tramos más congestionados y los tramos bloqueados por autos.
3. **Mensaje SAE por sector.** Texto de hasta 90 caracteres, sin tildes, armado con la ruta asignada, por ejemplo `EVACUAR SECTOR EL OLIVAR ALTO POR AV ... HACIA ...`. Se presenta como «esto es lo que llegaría al celular» si SENAPRED lo confirma.
4. **Escenarios lado a lado.** Dos mapas y dos curvas de % evacuado en el tiempo, con los mismos ejes. La comparación base es «todos por la ruta más rápida» frente a «rutas repartidas por el sistema»; también se pueden comparar la hora de la alerta, el % de obediencia o una intervención.

Todas las cifras se muestran como rangos de «personas en riesgo» bajo los supuestos declarados, nunca como «vidas salvadas» ni «atrapados».

## Datos a conseguir

El equipo todavía no tiene datos propios: todo sale de fuentes abiertas en internet. Cada dato tiene un plan B para que ninguno bloquee la simulación más de 10 minutos.

| Dato | Para qué | Fuente candidata | Plan B |
| --- | --- | --- | --- |
| Calles, sentidos, pistas, escaleras | Grafo de autos y peatonal | OpenStreetMap vía OSMnx | Ninguno necesario |
| Elevación | Pendiente de cada tramo | Copernicus DEM o SRTM, 30 m | Ignorar la pendiente y declararlo |
| Avance del fuego, 2 feb 2024 | Isócronas y raster de hora de llegada | Focos de calor NASA FIRMS (VIIRS/MODIS), detecciones GOES-16, perímetro final y cronología de prensa | Isócronas aproximadas a mano desde la cronología |
| Población por manzana | Personas por sector | Censo INE 2024 | Censo 2017, o edificios OSM × 3,5 |
| Viviendas destruidas en 2024 | Validar dónde quedan las personas en riesgo | Catastros públicos de daño (Minvu, SENAPRED o mapas de prensa) | Polígono del área quemada |
| Curvas de salida de la gente | Calibrar % que sale antes y tiempo de salida | Figuras publicadas de [Elejalde et al.](https://arxiv.org/abs/2503.21497) | Rango 15–50 min de la literatura |
| Destinos seguros | Puntos de llegada con capacidad | Zonas oficiales si existen; si no, plazas, canchas y avenidas de OSM | Criterio del equipo |
| Aluvión de Las Condes | Cauce, hora y calles afectadas | Informe de Sernageomin y prensa de octubre de 2026 | Cauce de Quebrada Honda en OSM y la hora de la prensa |
| Campamentos de los cerros | Población que no aparece en el Censo | Catastro Minvu o TECHO, si es descargable | Declarar la limitación en voz alta |

## Supuestos de trabajo

De 16 supuestos, ninguno queda validado tal como estaba escrito: 8 son parciales, 3 no están verificados y 5 están refutados. La versión anterior marcaba como «Validado» cuatro supuestos con evidencia sólida que en realidad no se cumplen (#2, #5, #14 y #16); aquí quedan corregidos. El detalle de la evidencia está en el plan de desarrollo original.

| # | Supuesto | Estado | Qué asumimos |
| --- | --- | --- | --- |
| 1 | Se conoce la ubicación de la gente cuando cae la señal | Parcial | Densidad por manzana, no ubicación individual |
| 2 | El SAE puede llevar una ruta por persona | Refutado (corregido) | El SAE es por polígono y de 90 caracteres: un mensaje por sector |
| 3 | Podemos enviar la alerta automáticamente | Refutado | Apoyo a la decisión de SENAPRED (Ley 21.364) |
| 4 | Validar con SENAPRED agrega demora crítica | Parcial | La demora de 2024 estuvo en decidir; el reloj de decisión apunta ahí |
| 5 | Hoy el Estado define rutas, pero sin repartir flujo | Parcial (corregido) | En Viña no había rutas: damos rutas y además repartimos el flujo |
| 6 | Un organismo oficial entrega la proyección del incendio | Refutado | Reconstruimos la amenaza; un modelo futuro entra por el contrato de cierres |
| 7 | Las rutas se planifican antes o en el momento | Parcial | Ambas: catálogo precalculado y selección durante el evento |
| 8 | Se conoce la ventana de tiempo de trabajo | Parcial | Barrido de alerta 17:40–18:40 y margen al frente del fuego |
| 9 | Se sabe si la gente evacúa en auto o a pie | Parcial | Proporción auto/pie como parámetro; pasajes y escaleras solo a pie |
| 10 | Carabineros o Bomberos habilitan rutas o contraflujo | No verificado | Solo cortar accesos en la hackatón; contraflujo a próximos pasos |
| 11 | Se conoce la capacidad real de las calles | No verificado | Capacidad estándar por tipo de vía de OSM |
| 12 | La gente reacciona en promedio en 1 h 15 min | Refutado | Tiempo de salida como distribución de 15 a 50 min |
| 13 | Se conoce la población que no puede moverse sola | Parcial | Parámetro de % que no sale; campamentos fuera del Censo como límite |
| 14 | El mensaje llega a todos | Refutado (corregido) | Una parte no recibe nada; la ruta también debe comunicarse en terreno |
| 15 | Hay puntos de encuentro con capacidad conocida | No verificado | Destinos propuestos por el equipo con capacidad estimada |
| 16 | Se puede validar con un solo evento | Parcial (corregido) | Validamos la propagación contra 2024 y calibramos con curvas publicadas; no afirmamos capacidad predictiva |

## Plan de trabajo

Quedan 12 horas y hay 4 agentes Claude Pro, uno por línea de trabajo. Lo primero es tener el grafo y las isócronas, porque todo lo demás depende de esas dos piezas.

| Fase | Datos y red | Amenaza | Rutas | Simulación y app |
| --- | --- | --- | --- | --- |
| 1 · Base (0 a 2 h) | Polígono del cerro; grafo auto y a pie; pendiente y capacidad | Isócronas 2024 en geojson.io; raster de llegada | Generador sobre grafo de prueba | Esqueleto del simulador y de la app |
| **Control H2** | Grafo e isócronas listos | | | |
| 2 · Motor (2 a 6 h) | Población por sector; destinos con capacidad | Contrato de cierres por tramo, con margen al fuego | Catálogo de rutas; selector y convergencia | Simulación por pasos con colas; autos abandonados |
| **Control H6 (regla de corte)** | Simulación de punta a punta; si no corre, se congela el alcance y se presenta un escenario | | | |
| 3 · Salidas (6 a 9 h) | Validación contra viviendas destruidas | Aluvión: cierres por Quebrada Honda | Barrido de la alerta; reloj de decisión; mensaje SAE | Mapa con slider; escenarios y cortar accesos |
| **Control H9** | Alcance congelado: desde aquí solo pruebas y pulido | | | |
| 4 · Pruebas (9 a 11 h) | Análisis de sensibilidad | Aluvión en la app | Rendimiento del barrido | Pulido de la interfaz |
| 5 · Entrega (11 a 12 h) | Todo el equipo: video de respaldo, ensayo de la demo y material de presentación | | | |

En la hora 2 se revisa que el grafo y las isócronas estén listos, en la hora 6 que la simulación corra de punta a punta (regla de corte) y en la hora 9 se congela el alcance. Inkling 2 Mini apoya el desarrollo solo como ejecutor de instrucciones precisas (código repetitivo, conversiones de formato), con revisión de un agente; su clave va en una variable de entorno y nunca en el repositorio.

## Límites y riesgos

El modelo es una estimación sobre una reconstrucción aproximada, no una predicción. Estos límites se dicen antes de que los pregunte el jurado.

- **No ve a la mayoría de las víctimas.** La mayoría vivía en barrios informales ([EGU26](https://meetingorganizer.copernicus.org/EGU26/EGU26-5690.html)); en Viña, 2.175 de 4.777 techos afectados eran de campamentos, que no aparecen en OSM ni en el Censo. Si no se consigue un catastro, se declara como el límite principal.
- **El comportamiento no se valida con datos públicos.** Los datos de movilidad de Elejalde et al. son privados. Se valida la propagación contra 2024 y se calibra la salida de la gente con las curvas publicadas.
- **La amenaza es aproximada.** Las isócronas se dibujan a mano. Por eso las cifras se muestran como rangos de personas en riesgo y se acompañan de un análisis de sensibilidad.
- **Ya existen simuladores de fuego y evacuación** (WUI-NITY, el estudio de Mati). Lo nuevo es el contexto local, el reloj de decisión y la salida en formato SAE.
- **Tono.** El caso 2024 se presenta sin buscar culpables (CONAF, municipio): el punto es que faltaba una herramienta, no señalar personas.

| Riesgo de ejecución | Señal | Respuesta |
| --- | --- | --- |
| El alcance crece más rápido que el código | Hora 6 sin la simulación corriendo de principio a fin | Se congela el alcance y se presenta un solo escenario |
| Un dato no se descarga | Más de 10 min intentándolo | Se usa el plan B de la tabla de datos |
| El barrido de la alerta es lento | Una corrida tarda más de 10 s | Pasos de 5 min en el barrido o grupos de personas más grandes |
| Las rutas candidatas no tienen sentido en el mapa | Rutas por calles sin salida o cruzando quebradas | Ajustar umbrales del generador y revisar a mano |

**¿Por qué es un gemelo digital y no solo una simulación?** Porque es la red vial real del cerro, con su capacidad, que se degrada en el tiempo según el estado de la amenaza, y está hecha para que SENAPRED la vuelva a correr con datos nuevos en el próximo evento.

## Decisiones y próximos pasos

Estas decisiones resuelven las diferencias entre el plan de desarrollo, el plan de implementación y la evaluación del consejo.

| Tema | Decisión | Qué se descartó y por qué |
| --- | --- | --- |
| Núcleo del producto | Simulador de convergencia de rutas con reloj de decisión, como plataforma de prueba para SENAPRED | Envío de rutas por SMS a las personas: choca con la Ley 21.364 y con la caída de la red |
| Fuente de la amenaza | Reconstrucciones de casos reales (isócronas 2024, cierres por quebrada) | cell2fire: compilarlo y preparar grillas KITRAL puede consumir la hackatón |
| Simulador de tráfico | Simulación propia en Python por pasos de 1 min | SUMO como base: más preparación y calibración; queda como extra opcional |
| Zona | El Olivar / Villa Independencia | Otros cerros: sin el mismo respaldo para validar |
| Segundo caso | Aluvión de Las Condes 2026, liviano | Caso completo: duplica el trabajo de datos |
| Modo de viaje | Auto y a pie, proporción editable | Solo autos: los pasajes y escaleras son clave en los cerros |
| Intervenciones | Autos abandonados y cortar accesos | Contraflujo: no hay protocolo público verificado |
| Comunicación del resultado | Personas en riesgo como rangos. Casi todas las variables del modelo se pueden editar por escenario | «Vidas salvadas» o «atrapados»: falsa precisión frente a 137 muertos reales |

**Pendientes**

- [ ] Conseguir la hora y las calles afectadas del aluvión del 8 de octubre en el informe de Sernageomin
- [ ] Dibujar el polígono del cerro, los 4 sectores y los 3 destinos
- [ ] Fijar valores de partida para el % que sale antes de la alerta y el % que no sale, a partir de Elejalde et al.
- [ ] Elegir el porcentaje objetivo del reloj de decisión (90 % propuesto)

**Próximos pasos después de la hackatón**

- Conectar un modelo predictivo de propagación (cell2fire con grillas KITRAL) por el contrato de cierres.
- Llevar las rutas a la gente si SENAPRED lo decide: SMS de unos 60 caracteres con IDs de ruta y app con catálogo offline que elige por GPS (diseño del plan de implementación).
- Evaluar contraflujo y paso de vehículos de emergencia, que suben contra el flujo de evacuados.
- Incorporar campamentos con catastros de Minvu o TECHO.
- Escalar a una comuna y generar planes por sector antes de cada temporada; extender a otras amenazas, como tsunami.
