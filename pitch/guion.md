# Pitch Ruteo · 2:40 · versión final (revisada)

Láminas: `pitch/index.html` (flechas para avanzar, N = notas, F = pantalla completa). La lámina 4 es la app en vivo desde https://ruteocl.streamlit.app/.

`[ ]` = pendiente · *cursiva* = acción en pantalla · `/` = pausa corta · `//` = pausa larga

| Bloque | Tiempo | Palabras aprox. |
| --- | --- | --- |
| Gancho | 0:00–0:22 | 45 + 3 s de silencio |
| Qué hacemos | 0:22–0:37 | 40 |
| Demo | 0:37–1:50 | 140 + pausas del relato |
| Desafío técnico | 1:50–2:18 | 70 |
| Qué sigue | 2:18–2:33 | 38 |
| Cierre | 2:33–2:40 | 5 |

---

## 0:00–0:22 · Gancho

*Imagen: la fila de autos quemados. 3 segundos en silencio.*

Estos autos no chocaron. / Estaban haciendo fila. //
Viña del Mar, 2024. /
Todo el cerro intentó salir a la vez, por las mismas calles. /
Cuando sonó la alerta, el fuego ya venía por la quebrada. /
Y nadie sabía hacia dónde ir.

## 0:22–0:37 · Qué hacemos

Ese día faltaron dos respuestas: / cuándo avisar / y por dónde salir. //
Somos Ruteo. /
Utilizamos gemelos digitales / para ensayar incendios, aluviones u otras catástrofes antes de que ocurran. /

## 0:37–1:50 · Demo

*Evacuación minuto a minuto → Lado a lado → Ver el relato.*

Esta es una de esas zonas: El Olivar/
Ruteo considera a todos sus vecinos: / quiénes siguen en casa, / quiénes salen y por dónde, / y quiénes van quedando sin salida mientras avanza el fuego. //
Reconstruimos el mismo incendio, dos veces. / A la izquierda, lo que pasó: la alerta a las 18:37 y cada uno por su cuenta. / A la derecha, la alerta a las 17:40 con las rutas de Ruteo.

*Relato: el fuego avanza hacia las viviendas.*
A la derecha, la gente ya está saliendo por la ruta con más margen antes de que el fuego la corte. / A la izquierda, nadie ha recibido aviso aún.

*Relato: máximo de personas en la calle.*
Miren la escalera de Guatacondo con Avenida Tamarugal: / 879 personas esperando para pasar, / todas a la vez.

*Relato: resultado → pestaña «Impacto de las rutas».*
Probamos la alerta cada 5 minutos, de 17:40 a 18:40. /
Con la alerta real, tres de cada cuatro vecinos se quedan sin una salida que no cruce el fuego. /
Avisando casi una hora antes, uno de cada cuatro. /
Y si además Ruteo reparte las rutas, / uno de cada veinte. //
Con la misma hora, solo repartir las rutas saca de riesgo a 3.174 personas / y la peor fila baja de 2.136 a 820. /
Y cada minuto que se demoró la alerta sumó 143 personas en riesgo.

*Pestaña «Rutas y congestión» → «Cambio siguiente» → pestaña «Mensajes SAE».*
Cuando una calle se corta, el plan cambia, / y Ruteo deja listo el mensaje que SENAPRED puede enviar a cada sector.

## 1:50–2:18 · Desafío técnico

Lo difícil fue simular cómo se mueve la gente. /
Cruzamos la red real de calles, pasajes y escaleras, / la elevación del terreno / y la población del Censo y de los campamentos: 15 mil personas. /
La pendiente fija la velocidad de cada una, / y cada calle deja pasar solo a quienes caben. /
Cada minuto, Ruteo calcula cuánto margen le queda a cada ruta antes de que el fuego la corte / y reparte a cada sector según la capacidad de sus calles. /
Probamos 28 escenarios completos en 3 segundos. //
Y como no existe un registro oficial del avance del fuego, / lo reconstruimos con satélite cada 10 minutos / y lo contrastamos con prensa y testimonios: / 4.358 calles con su hora de corte.

## 2:18–2:33 · Qué sigue

Hoy lo probamos reconstruyendo catástrofes reales, / porque podemos compararlas con lo que pasó. /
El siguiente paso es usarlo durante la emergencia: / un simulador de propagación predice hacia dónde avanzará el incendio, / y en 3 segundos Ruteo calcula las mejores rutas para 15 mil personas. /
Así SENAPRED puede evacuar con un plan estudiado: / quién sale primero, por dónde, y sin colapsar las calles. /
Y llevarlo a cada región.

## 2:33–2:40 · Cierre

*Vuelve la imagen de los autos.*
Somos Ruteo: / prevé y prioriza seguridad.
*(Silencio.)*

---

## Notas

- **Imagen:** foto de Felipe Figueroa publicada por The Clinic (10 feb 2024), tres filas de autos que no alcanzaron a salir durante la evacuación de Achupallas. Confirmar el pie de foto, dar crédito en la lámina y revisar que no aparezcan personas.
- **Testimonio:** «el fuego venía por la quebrada» y la falta de indicaciones vienen de vecinos de Villa Independencia (Achupallas), informe de daños de CIGIDEN (15 feb 2024).
- **Movilidad (respaldo para preguntas):** red de autos y peatonal de OpenStreetMap con escaleras; velocidad a pie según pendiente (Tobler); capacidad por calle con colas, pasos de 1 minuto; tiempo de reacción en curva en S (5 % sale a los 15 min, 95 % a los 50), con control contra Elejalde et al.; población del Censo por manzana; % que sale antes, que no sale y que sigue la ruta, todo editable.
- **Lado a lado:** izquierda «Por su cuenta» a las 18:37 y derecha «Rutas del sistema» a las 17:40. Es la configuración por defecto de la app desde el commit `a35d99a`.
- **«En riesgo» (definición para preguntas):** al salir, el fuego ya cortó todos sus caminos, o lo alcanzó en la calle. No es «su casa se quemó»: solo el 34 % de los residentes del Censo vivía dentro del área quemada.
- **«Ruta segura»:** no decirlo. Incluso a las 17:40 ningún sector tiene una ruta a pie con 10 min de margen para el último en salir; Ruteo asigna la de mayor margen y la marca «Confirmar».
- **¿Era posible alertar a las 17:40?** Una torre de vigilancia alertó del avance hacia Viña 66 minutos antes del SAE (Red Noticias).
- **Backtest, no «validado»:** lo contrastado es la reconstrucción del fuego (10 a 20 min de error frente a la prensa). El aluvión es un escenario: el aporte de las rutas allí depende del comportamiento (de −159 a +388 personas).
- **Cifras (respaldo):** barrido de la alerta cada 5 min entre 17:40 y 18:40. Alerta 18:37 por su cuenta: 75 % en riesgo (11.235 de 15.011). Alerta 17:40 por su cuenta: 26 %; con rutas del sistema: 5 %. Alerta 18:37 con rutas: 72 % (436 personas menos) y la peor cola baja de 879 a 701 (−20 %). De los 10.799 en riesgo con rutas, 1.845 viven en campamentos. A las 18:37 ningún sector tiene ruta con margen seguro.
- **Elejalde et al.:** estudio de las alertas del incendio de 2024 con datos de unos 580.000 celulares (IJDRR, 2025). En la app se usa como control del tiempo de salida, no como calibración: decir «contrastado».
- **Antes de subir:** dejar corrida la simulación y abrir una vez la vista «Lado a lado» con las horas elegidas, para que no calcule en vivo.

---

## Fuentes

Cada afirmación del pitch con su respaldo. ✔ = verificado al escribir el guion · ◐ = documentado por el equipo en `docs/producto.md` o `docs/conclusiones-datos.md`, no revisado de nuevo.

### Gancho

| Afirmación | Fuente |
| --- | --- |
| La fila de autos quemados (imagen) | ◐ Foto de Felipe Figueroa, [The Clinic, 10 feb 2024](https://www.theclinic.cl/2024/02/10/historia-detras-foto-mas-impactante-incendio-vina-del-mar-achupallas/): tres filas de autos que no alcanzaron a salir en la evacuación de Achupallas, que tardó cerca de hora y media. La nota no se pudo abrir: confirmar el pie de foto. |
| Todo el cerro intentó salir a la vez, por las mismas calles | ✔ [Informe de daños CIGIDEN, 15 feb 2024](https://cigiden.cl/wp-content/uploads/2026/08/CIGIDEN_2024_IncendiosVinadelMar_v04.pdf): «mucha congestión vehicular»; «se generó un desorden, entre quienes quisieron evacuar en vehículos y otros a pie»; entre los factores que agravaron la evacuación, «la irregularidad del trazado de calles» y «la falta de diseño urbano resiliente (vías de evacuación…)». |
| Cuando sonó la alerta, el fuego ya venía por la quebrada | ✔ CIGIDEN, sección Villa Independencia (Achupallas): «Estábamos todos evacuando por el tema de alarma, y ya veíamos que el fuego venía por la quebrada». |
| Nadie sabía hacia dónde ir | ✔ CIGIDEN: «la alerta SAE no se recibió o generó confusión en la evacuación»; en El Olivar la alerta sonó pero «no vino acompañada de indicaciones de evacuación (por ejemplo vías de evacuación o zonas seguras)»; en Villa Independencia, «no saber hacia dónde dirigirse». |

### Qué hacemos

| Afirmación | Fuente |
| --- | --- |
| Faltó saber por dónde salir | ✔ CIGIDEN (arriba). ◐ [CIPER, 9 feb 2024](https://www.ciperchile.cl/2024/02/09/municipalidad-de-vina-del-mar-no-tenia-vigente-el-plan-de-emergencia-comunal-ni-un-plan-de-evacuacion-ante-incendios/): Viña no tenía vigente un plan de evacuación ante incendios. |
| SENAPRED es quien alerta a la población (para preguntas) | ✔ [Ley 21.364](https://www.bcn.cl/leychile/navegar?idNorma=1163423), art. 38 a): el Servicio «deberá declarar los estados de alerta […] y difundirlos a la población»; art. 38 b) y c) ii; art. 48 (CONAF declara la alerta de incendio y la comunica a SENAPRED). Texto leído desde la [copia de CEPAL](https://geo.cepal.org/kbtx/auxwim84jdna7n95PoDqhG/Chile-21364.pdf). |

### Demo

| Afirmación | Fuente |
| --- | --- |
| Alerta real a las 18:37 | ◐ [Emol, cronología del 2 de febrero](https://www.emol.com/noticias/Nacional/2025/02/02/1156018/cronologia-incendio-2-de-febrero.html): alerta SAE para El Olivar y sectores vecinos a las 18:37–18:39. ◐ [CIPER, 25 jul 2026](https://www.ciperchile.cl/2026/07/25/megaincendio-de-valparaiso-pdi-concluye-que-funcionario-de-conaf-ordeno-anotar-alertas-de-evacuacion-falsas-en-la-bitacora/). |
| Todos los vecinos de la zona (15.011) | ◐ Censo 2017 por manzana (INE) y catastro de campamentos de Minvu, procesados en el repositorio. |
| 3 de cada 4 · 1 de cada 4 · 1 de cada 20 · 436 personas menos | ✔ Simulaciones propias de Ruteo: barrido de la alerta cada 5 min entre 17:40 y 18:40, valores base (detalle en «Cifras», arriba). Son personas **en riesgo**, no víctimas. |
| Mensajes que SENAPRED puede enviar | ✔ Ley 21.364, art. 38 c) ii. ✔ Reglamento de mensajería de alerta D.147/2024 ([resumen de Carey](https://www.carey.cl/se-publica-nuevo-reglamento-sobre-mensajeria-de-alerta-e-infraestructura-critica-de-telecomunicaciones)): la plataforma central del SAE la administra SENAPRED. ◐ Formato de 90 caracteres por zona: [GSMA, Chile Emergency Alert System, 2025](https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/wp-content/uploads/2025/09/GSMA_Chile_Emergency-Alert-System_2025_WEB.pdf). |

### Desafío técnico

| Afirmación | Fuente |
| --- | --- |
| Red real de calles, pasajes y escaleras | ◐ OpenStreetMap (red de autos y peatonal, con sentidos de tránsito y escaleras). |
| Elevación del terreno | ◐ Copernicus GLO-30, modelo de elevación de 30 m. |
| Población del Censo y catastro de campamentos | ◐ Censo 2017 por manzana (INE); catastro de campamentos de Minvu. |
| La pendiente define la velocidad a pie | ◐ Función de Tobler (Tobler, 1993, *Three presentations on geographical analysis and modeling*, NCGIA): v = 6·e^(−3,5·\|S + 0,05\|) km/h; escaleras a 0,5 m/s. |
| Cada calle deja pasar solo a quienes caben | ◐ Capacidad por tipo de vía y pistas (OSM), colas en pasos de 1 minuto (`docs/modelo-matematico.md`). |
| El momento de salir sigue modelos de evacuación, contrastados con 580 mil celulares | ✔ Elejalde et al., [*Behavioral response to mobile phone evacuation alerts* (arXiv 2503.21497)](https://arxiv.org/html/2503.21497v1); publicado en *International Journal of Disaster Risk Reduction* 131 (2025) ([ficha ANID](https://investigadores.anid.cl//en/public_search/work?id=857056)): unos 580.000 dispositivos, incendio de Valparaíso 2024. Se usa como control del tiempo de salida. |
| No hay un registro oficial de cómo avanzó el fuego | ✔ CIGIDEN registra daños y área afectada, no la propagación con horas. ◐ `conclusiones-datos.md`: «Ninguna fuente pública da la hora en que el fuego llegó a El Olivar o Villa Independencia». |
| Reconstrucción con satélite | ◐ GOES-16 ABI-L2-FDCF, una detección cada 10 min (bucket público `noaa-goes16` de NOAA en AWS); Sentinel-2 antes y después (dNBR), vía Microsoft Planetary Computer. |
| Validación con prensa y testimonios | ◐ [La Tercera](https://www.latercera.com/la-tercera-domingo/noticia/crisis-del-fuego-la-saga-de-fallas-y-errores-en-los-incendios-de-vina-del-mar-y-quilpue/YOSCAZ3H2ZCMZKXZ2YQOW7CYLU/), [Emol](https://www.emol.com/noticias/Nacional/2025/02/02/1156018/cronologia-incendio-2-de-febrero.html), [Red Noticias](https://www.rednoticiasvregion.cl/categoria/conexion-directa/arista-megaincendio-torre-alerto-avance-vina-66-minutos-sae), CIGIDEN. Error del modelo frente a los hitos: unos 10–20 min. |
| Fuego o aluvión, mismo motor | ✔ El aluvión de Las Condes corre con el mismo contrato de cierres (`scenarios/aluvion_2026.json`). Fuentes del evento: ✔ [Emol, informe de Sernageomin, 13 oct 2026](https://www.emol.com/noticias/Nacional/2026/10/13/1213996/informe-sernaegomin-aluvion-las-condes.html); ◐ [Ex-Ante](https://www.ex-ante.cl/?p=381465) (hora del flujo). El informe completo de Sernageomin no está publicado. |

### Qué sigue

| Afirmación | Fuente |
| --- | --- |
| Modelos de propagación | ◐ Candidato: Cell2Fire con combustibles KITRAL (Pais et al., 2021, *Frontiers in Forests and Global Change*), conectado por el mismo contrato de cierres. |
| Alianza con SENAPRED en cada región | ✔ Ley 21.364, art. 20 g): SENAPRED puede «celebrar acuerdos, convenios o protocolos con organismos e instituciones públicas o privadas»; art. 38 a): una Unidad Regional de Alerta Temprana, al menos, por región. |
