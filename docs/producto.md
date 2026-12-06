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
| Megaincendio de Viña del Mar, 2 feb 2024 | El Olivar / Villa Independencia | 4 a 5 isócronas del fuego desde las detecciones GOES-16 y la zona quemada en Sentinel-2, generadas por script y revisadas a mano, marcadas como «aproximación» | Barrido de la alerta entre 17:40 y 18:40; la evacuación se simula hasta unas 3 h después | Con la alerta real (18:37), las personas en riesgo deben quedar donde hubo viviendas destruidas |
| Aluvión de Las Condes, 8 oct 2026 | San Carlos de Apoquindo, Quebrada Honda | Calles que cruzan el cauce, cerradas a la hora reportada | Corta: según la prensa, el flujo bajó entre 16:50 y 17:00 | Cualitativa: comparar las calles cerradas con las que reportó la prensa |

El aluvión modelado es el del 8 de octubre de 2026 en San Carlos de Apoquindo. Según Sernageomin fue un flujo de detritos por el desborde de Quebrada Honda ([Emol, 13 oct](https://www.emol.com/noticias/Nacional/2026/10/13/1213996/informe-sernaegomin-aluvion-las-condes.html); [Ex-Ante](https://www.ex-ante.cl/?p=381465); [Emol, 9 oct](https://www.emol.com/noticias/Nacional/2026/10/09/1213693/aluvion-las-condes-balance-bomberos.html)). Las cifras de afectados varían entre medios, así que se usan solo como contexto.

## Cómo funciona

El catálogo de rutas se arma una sola vez sobre el gemelo de la red vial. Después, minuto a minuto, los cierres de la amenaza descartan rutas y la simulación mueve a la gente por las que quedan.

```mermaid
flowchart TD
    OSM["OpenStreetMap y elevación<br/>calles, escaleras, DEM 30 m"] --> GEM
    CENSO["Censo 2017 o huellas de edificios<br/>personas por sector"] --> GEM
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
- **Sectores:** 4 sectores armados de forma automática según la salida del cerro por la que pasa la ruta más corta de cada manzana, con ajuste manual.
- **Destinos:** 3 zonas seguras, al menos una por dirección (`arriba`, `abajo`, `lateral`), elegidas entre plazas, canchas, avenidas anchas y el plan de la ciudad, con capacidad estimada. Además, las salidas del área del grafo funcionan como sumideros sin límite de capacidad.
- **Población:** Censo 2017 por manzana (refleja el cerro antes del incendio). Si no se descarga en 15 minutos, huellas de edificios de Google o Microsoft × 3,1 personas. Factor de % de residentes presentes, 100 % por defecto. La fuente usada se declara.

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
| % que sale antes de la alerta | 20 % (base); sale cuando el fuego queda a menos de 1 km | Muchos huyeron al ver el humo; sin esto la curva exagera el efecto de la alerta |
| % que no sale | 5 % (base) | Adultos mayores y personas con movilidad reducida |
| % que obedece la ruta asignada | 70 % | El resto toma la ruta más rápida |
| Tiempo de salida tras la alerta | Curva en S (Weibull) con t₅ = 15 y t₉₅ = 50 min; mediana ≈ 32 min | Rango de la literatura; los niveles socioeconómicos bajo y medio salen más tarde (Elejalde et al.). Control: la mitad debe salir antes de 75 min |
| Proporción auto / a pie | editable, 30 / 70 de partida | Mínima mortalidad en la simulación de Mati; no hay datos de Viña |
| Margen de distancia al fuego | 100 m (50, 100 o 200) | Una calle se cierra antes de que el fuego la toque |
| Umbral de margen de ruta | 10 min | Una ruta abierta ahora puede cerrarse mientras se recorre |
| Escenario de comportamiento | pesimista, base u optimista (`scenarios/comportamiento/`) | Muestra el rango sin mover cada variable a mano |

Una persona queda **en riesgo** si la amenaza alcanza el tramo donde está antes de que llegue a un destino. Cada corrida debe tardar pocos segundos, porque el barrido de la hora de alerta repite la simulación unas 60 veces. No hay curvas publicadas confirmadas: los valores son supuestos declarados (P5-S1) con un control contra el dato de Elejalde et al. (P5-M3).

### 6. Intervenciones

- **Autos abandonados:** si un tramo de auto sigue saturado cuando el fuego queda a menos del margen, su capacidad cae a cero y no se recupera. Así se reproduce el bloqueo de 2024.
- **Cortar accesos:** el analista cierra un tramo o una entrada al cerro desde un minuto dado (por ejemplo, para dejar paso a vehículos de emergencia), y el sistema recalcula.

### 7. Configuración de escenarios

Todos los valores por defecto se pueden editar, y también casi todas las variables del modelo, para probar opciones con mucho detalle. Cada escenario es un archivo de configuración JSON con todas sus variables y una semilla fija para el azar. Así cada corrida se puede repetir, guardar y comparar con otra en la vista lado a lado. La interfaz muestra los grupos en un panel lateral; lo que no se toque queda con su valor por defecto.

| Grupo | Variables editables |
| --- | --- |
| Escenario y tiempo | Caso (incendio 2024 o aluvión 2026), hora de la alerta, inicio, fin y paso del barrido (1 o 5 min), duración simulada, paso de simulación, % objetivo del reloj de decisión (90 % por defecto) |
| Red vial | Capacidad y velocidad por tipo de vía y modo, efecto de la pendiente en la velocidad, vías solo peatonales, sentidos de tránsito |
| Población y destinos | Fuente de población (Censo 2017 o huellas de edificios), % de residentes presentes, personas por vivienda, ajuste manual de la población por sector, autos por hogar, destinos activos y capacidad de cada uno |
| Generador de rutas | Factor de penalización (2), límite de lentitud frente a la principal (1,5 veces), parecido máximo entre rutas (40 %), k de Yen (20), rutas por par, capacidad mínima del cuello de botella |
| Amenaza | Margen de distancia al frente (100 m), adelantar o atrasar la amenaza en minutos, confianza mínima de un cierre |
| Convergencia | Umbral de margen de ruta (10 min), número de rutas del plan (hasta 3), histéresis activada o no, criterio de desempate |
| Comportamiento | % que sale antes de la alerta, % que no sale, % que obedece, forma, mínimo y máximo de la distribución del tiempo de salida, proporción auto/pie, qué hace un grupo que encuentra su ruta cerrada, escenario predefinido (pesimista, base, optimista), t₅ y t₉₅ de la curva de salida, distancia que dispara la salida espontánea; todos ajustables por sector |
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
| Elevación | Pendiente de cada tramo | Copernicus GLO-30 (bucket público de AWS) | SRTM 30 m; si nada funciona en 20 min, ignorar la pendiente y declararlo |
| Avance del fuego, 2 feb 2024 | Isócronas y raster de hora de llegada | Detecciones GOES-16 ABI-L2-FDCF cada 10 min (horas) y zona quemada en Sentinel-2 (borde); cronología de prensa para contraste. FIRMS descartado: VIIRS no pasa entre 17:30 y 19:30 | Isócronas aproximadas a mano desde la cronología |
| Población por manzana | Personas por sector | Censo 2017 por manzana (el Censo 2024 se levantó después del incendio) | Huellas de edificios de Google o Microsoft × 3,1 personas |
| Viviendas destruidas en 2024 | Validar dónde quedan las personas en riesgo | Catastros públicos de daño (Minvu, SENAPRED o mapas de prensa) | Polígono del área quemada |
| Curvas de salida de la gente | Calibrar % que sale antes y tiempo de salida | Figuras publicadas de [Elejalde et al.](https://arxiv.org/abs/2503.21497) | Supuestos declarados con control de 75 min (punto 5) |
| Destinos seguros | Puntos de llegada con capacidad | 3 puntos físicos con capacidad (área útil / 2 m² por persona) + salidas del área del grafo como sumideros | Criterio del equipo |
| Aluvión de Las Condes | Cauce, hora y calles afectadas | Informe de Sernageomin y prensa de octubre de 2026 | Trayectoria dibujada desde la boca de Quebrada Honda a 3 m/s desde las 16:50 + calles de prensa + tramos a menos de 50 m del cauce |
| Campamentos de los cerros | Población que no aparece en el Censo | Catastro Minvu o TECHO (máximo 15 min) | Polígonos dibujados sobre imagen satelital; si no, límite declarado en la app |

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

## Supuestos y métodos de los datos

La tabla viene de `docs/conclusiones-datos.md`, que registra las decisiones sobre los datos de entrada. Los IDs `P<n>-M` son métodos, `P<n>-S` supuestos y `P<n>-L` límites. Cada valor es editable por escenario, salvo que se diga otra cosa.

| ID | Punto | Tipo | Enunciado |
| --- | --- | --- | --- |
| P2-M1 | 2 | Método | El avance del fuego de 2024 se reconstruye con isócronas: horas desde GOES-16 ABI-L2-FDCF (cada 10 min) y borde desde la zona quemada en Sentinel-2 (dNBR ≥ 0,10). El borrador de las isócronas se genera por script y se revisa a mano. |
| P2-M2 | 2 | Método | El raster de hora de llegada (10 m, EPSG:32719) se interpola linealmente por distancia entre isócronas consecutivas. |
| P2-M3 | 2 | Método | Un tramo se cierra a la hora de llegada más temprana dentro de su buffer de margen (100 m por defecto, editable). |
| P2-S1 | 2 | Supuesto | Entre dos isócronas el fuego avanza de forma pareja; no se modelan saltos de brasas ni cambios de viento dentro de cada intervalo. |
| P2-S2 | 2 | Supuesto | La primera detección GOES en una zona, sostenida en dos pasadas seguidas, marca la hora de llegada del fuego a esa zona, con una incertidumbre de ±10 min y un píxel de unos 2 km. |
| P2-S3 | 2 | Supuesto | Las áreas fuera del perímetro de Sentinel-2 no se queman y sus tramos no se cierran. |
| P2-S4 | 2 | Supuesto | La confianza de cada cierre se asigna por la fuente de la isócrona: alta 0,8 (GOES + perímetro), media 0,6 (solo GOES), baja 0,4 (solo cronología). Los valores son convención del equipo, no calibrados. |
| P2-S5 | 2 | Supuesto | Si GOES y la cronología de prensa no coinciden, GOES manda para las horas del fuego y la cronología para las horas de decisión. |
| P2-S6 | 2 | Límite | La reconstrucción es una aproximación y se presenta así; la incertidumbre se explora con el parámetro «adelantar o atrasar la amenaza». |
| P2-S7 | 2 | Supuesto | Dentro de la zona quemada el fuego avanza igual en todas direcciones (sin viento ni pendiente): la forma de los frentes la da la mancha y el ritmo lo dan las detecciones GOES. Cada frente es la posición más tardía compatible con todas las detecciones. |
| P3-M1 | 3 | Método | La población sale del Censo 2017 por manzana; si no está disponible, de huellas de edificios (Google o Microsoft) × personas por edificio. |
| P3-M2 | 3 | Método | La población de cada manzana o edificio se reparte en partes iguales entre los nodos de la red peatonal en su borde. |
| P3-S1 | 3 | Supuesto | La población de 2017 representa la del 2 de febrero de 2024. Se descarta el Censo 2024 porque se levantó después del incendio. |
| P3-S2 | 3 | Supuesto | Cada edificio aloja en promedio 3,1 personas (promedio por hogar de 2017), editable. |
| P3-S3 | 3 | Supuesto | Por defecto, todos los residentes están en casa (100 % presentes); el porcentaje es editable. |
| P3-L1 | 3 | Límite | Ni el censo ni las huellas de edificios distinguen viviendas informales posteriores a 2017; ver punto 8. |
| P4-M1 | 4 | Método | La zona de evacuación sigue los límites naturales del cerro (quebradas y avenidas); el área del grafo es esa zona más un buffer de 1,5 km. |
| P4-M2 | 4 | Método | Los sectores agrupan las manzanas según la salida del cerro por la que pasa su ruta más corta, con ajuste manual. |
| P4-M3 | 4 | Método | Los destinos combinan 3 puntos físicos con capacidad y las salidas del área del grafo como sumideros sin límite. |
| P4-S1 | 4 | Supuesto | No existe un radio de evacuación estándar para incendios (NIST calcula las zonas como velocidad de avance × tiempo de evacuación). El buffer de 1,5 km es una decisión de diseño para incluir destinos y avenidas de salida. |
| P4-S2 | 4 | Supuesto | La capacidad de un destino físico es su área útil / 2 m² por persona, editable; es convención del equipo, no una norma verificada. |
| P4-S3 | 4 | Supuesto | Una persona está a salvo al llegar a un destino o salir del área del grafo por un sumidero. |
| P5-M1 | 5 | Método | El tiempo de salida tras la alerta sigue una Weibull ajustada a los minutos en que ha salido el 5 % y el 95 % (15 y 50 min por defecto). |
| P5-M2 | 5 | Método | La población se divide en tres grupos: sale antes de la alerta (cuando el fuego queda a 1 km), sale con la alerta (curva en S) y no sale. |
| P5-M3 | 5 | Método | Control: con los valores base, la mitad de quienes salen con la alerta lo hace antes de 75 minutos, en línea con el dato de Elejalde et al. |
| P5-S1 | 5 | Supuesto | Valores base: 20 % sale antes, 5 % no sale, 70 % sigue la ruta asignada, 30/70 auto/pie. No están calibrados con datos. |
| P5-S2 | 5 | Supuesto | Quien sale antes de la alerta lo hace al ver el fuego a menos de 1 km de su casa (editable). |
| P5-S3 | 5 | Supuesto | Quien no sigue la ruta asignada toma la ruta más rápida a cualquier destino abierto. |
| P5-S4 | 5 | Supuesto | Los escenarios pesimista y optimista son convenciones del equipo para mostrar el rango, no extremos observados. |
| P5-S5 | 5 | Supuesto | El comportamiento es igual en todos los sectores por defecto, aunque Elejalde et al. reportan que los niveles socioeconómicos bajos salen más tarde. |
| P6-M1 | 6 | Método | El aluvión se modela con el pipeline completo simplificado: grafo propio, población por huellas de edificios, 1 o 2 sectores y destinos laterales en altura. |
| P6-M2 | 6 | Método | Cada tramo se cierra a 16:50 + distancia a lo largo de la trayectoria del flujo / velocidad del flujo. |
| P6-M3 | 6 | Método | Se cierran las calles nombradas por la prensa a 300 m o menos de la trayectoria, y los tramos a menos de 50 m del cauce de Quebrada Honda (natural y canalizado, de OSM) o de la trayectoria. |
| P6-S1 | 6 | Supuesto | El flujo llega a la boca de Quebrada Honda a las 16:50 y avanza a 3 m/s (editable; rango típico 1–5 m/s, no medido para este evento). |
| P6-S2 | 6 | Supuesto | Los tramos cerrados por el aluvión no se reabren durante la simulación. |
| P6-S3 | 6 | Supuesto | Ante el aluvión se evacúa hacia los lados del cauce y en altura; ningún destino queda aguas abajo. |
| P6-S4 | 6 | Supuesto | La salida espontánea ante el aluvión se dispara cuando el flujo queda a 300 m (editable). |
| P6-S5 | 6 | Supuesto | La confianza de cada cierre es 0,6 para calles nombradas por la prensa y 0,4 para tramos agregados por el buffer del cauce. |
| P6-L1 | 6 | Límite | Sin el informe de Sernageomin ni un mapa de alcance, la extensión del flujo es una aproximación basada en prensa y en la geometría del cauce. |
| P7-M1 | 7 | Método | La elevación sale de Copernicus GLO-30 (plan B: SRTM de 30 m) y se asigna a los nodos del grafo; la pendiente de cada tramo tiene signo según el sentido. |
| P7-M2 | 7 | Método | La velocidad a pie sigue la función de Tobler: v = 6·e^(−3,5·\|S + 0,05\|) km/h. |
| P7-S1 | 7 | Supuesto | En autos, por encima del 10 % de pendiente la velocidad libre baja a la mitad (umbral y factor editables). |
| P7-S2 | 7 | Supuesto | En escaleras se camina a 0,5 m/s a lo largo del tramo, sin depender de la pendiente del modelo. |
| P7-L1 | 7 | Límite | A 30 m de resolución, el modelo de elevación suaviza desniveles cortos (escaleras, taludes); la pendiente de tramos cortos es aproximada. |
| P8-M1 | 8 | Método | Los campamentos se obtienen del catastro de Minvu o TECHO; si no está disponible, de polígonos dibujados sobre imagen satelital anterior al incendio, con población por huellas de edificios × 3,1. |
| P8-M2 | 8 | Método | Si la población base es del Censo 2017, la de campamentos se suma; si es de huellas de edificios, solo se marcan los nodos dentro de los polígonos. |
| P8-M3 | 8 | Método | La plataforma muestra aparte las personas en riesgo que viven en campamentos, o un aviso si no se modelaron. |
| P8-S1 | 8 | Supuesto | La población de campamentos se comporta por defecto según el escenario pesimista del punto 5 (editable). |
| P8-L1 | 8 | Límite | Si no hay catastro ni polígonos confiables, el modelo no representa a la población de campamentos, que concentró la mayoría de las víctimas de 2024. |
| P8-L2 | 8 | Límite | Los hogares del catastro de Minvu son un piso: en la zona quemada de Viña suman unos 1.200, frente a 2.175 viviendas de campamento afectadas según el municipio. |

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
- **El comportamiento no se valida con datos públicos.** Los datos de movilidad de Elejalde et al. son privados. Se valida la propagación contra 2024 y la salida de la gente usa supuestos declarados con un control de 75 min.
- **La amenaza es aproximada.** Las isócronas se reconstruyen desde píxeles GOES de unos 2 km y se revisan a mano. Por eso las cifras se muestran como rangos de personas en riesgo y se acompañan de un análisis de sensibilidad.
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
- [x] Fijar valores de partida para el % que sale antes de la alerta y el % que no sale, a partir de Elejalde et al. → punto 5 de conclusiones-datos.md
- [ ] Elegir el porcentaje objetivo del reloj de decisión (90 % propuesto)

**Próximos pasos después de la hackatón**

- Conectar un modelo predictivo de propagación (cell2fire con grillas KITRAL) por el contrato de cierres.
- Llevar las rutas a la gente si SENAPRED lo decide: SMS de unos 60 caracteres con IDs de ruta y app con catálogo offline que elige por GPS (diseño del plan de implementación).
- Evaluar contraflujo y paso de vehículos de emergencia, que suben contra el flujo de evacuados.
- Incorporar campamentos con catastros de Minvu o TECHO.
- Escalar a una comuna y generar planes por sector antes de cada temporada; extender a otras amenazas, como tsunami.
