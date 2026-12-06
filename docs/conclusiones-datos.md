# Conclusiones por punto: datos de entrada

Estado al 2026-12-06. Parte de `lo-que-falta.md` y registra qué se decidió en cada punto, cómo se ejecuta y qué supuestos introduce. Ningún paso de este archivo se ha ejecutado todavía: es la receta.

Cómo se usa: se agrega una sección por punto a medida que se revisa. La sección final, **Supuestos y métodos**, junta todo lo que hay que trasladar a la documentación general (`Gemelo digital de evacuación - descripción del producto.md`).

## Estado de los puntos

| # | Punto | Estado | Conclusión en una línea |
| --- | --- | --- | --- |
| 1 | Grafo de la red vial | Fuera de este archivo | Lo resuelve otra persona del equipo |
| 2 | Isócronas del fuego (2024) | Ejecutado (borrador) | Perímetro por dNBR de Sentinel-2 e isócronas generadas por script y calibradas con GOES-16; falta revisarlas a mano |
| 3 | Población por manzana | Método definido, sin ejecutar | Censo 2017 por manzana; plan B huellas de Google/Microsoft × 3,1; factor de presencia editable al 100 % |
| 4 | Polígono, sectores y destinos | Método definido, sin ejecutar | Zona por límites del cerro; grafo con buffer de 1,5 km; sectores automáticos por salida; destinos mixtos |
| 5 | Valores «a calibrar» | Método definido, sin ejecutar | Supuestos declarados con control de 75 min; salida en curva en S (Weibull); salida espontánea por distancia al fuego; 3 escenarios de comportamiento |
| 6 | Aluvión Las Condes (8 oct 2026) | Método definido, sin ejecutar | Pipeline completo simplificado; cierres escalonados aguas abajo a 3 m/s desde 16:50; prensa + cauce; barrido 16:00–17:00 |
| 7 | Elevación (DEM 30 m) | Método definido, sin ejecutar | Copernicus GLO-30 (plan B SRTM); Tobler a pie; factor leve en autos; escaleras a 0,5 m/s |
| 8 | Campamentos | Ejecutado (paso A) | Catastro Minvu 2024 desde GeoIDE: 69 campamentos en la zona, 55 con hogares; los demás, por huellas. Es un piso: unos 1.200 hogares en la zona quemada frente a 2.175 viviendas afectadas |

---

## Punto 2 · Isócronas del fuego (caso 2024)

### Conclusión

Las isócronas se dibujan a mano, pero no solo desde la cronología: las **horas** salen de las detecciones de GOES-16 (cada 10 min) y el **borde** sale de la zona quemada en imágenes Sentinel-2. NASA FIRMS no se necesita para el modelo y no vale la pena sacar la clave.

| Fuente | Aporta | No aporta | Rol |
| --- | --- | --- | --- |
| GOES-16 ABI-L2-FDCF | Hora de aparición del fuego, cada 10 min | Ubicación fina (píxel ≈ 2 km) | Ritmo de las isócronas |
| Sentinel-2 (antes y después) | Borde final de la zona quemada, 10–20 m | Ninguna hora | Límite exterior y validación |
| Cronología de prensa | Hitos: 17:39, 18:20, 18:32, 18:37 | Geometría | Contraste con GOES |
| NASA FIRMS (VIIRS) | Puntos de calor de unos 375 m | Horas entre 17:30 y 19:30 | Opcional: no se usa |

### Por qué cambia lo que proponía `lo-que-falta.md`

- **FIRMS no cubre la ventana crítica.** Los satélites VIIRS pasan unas dos veces al día (cerca de 13:30 y 01:30 hora solar). El 2 de febrero eso da una imagen antes de que el fuego llegue a la ciudad y otra de madrugada, ninguna entre 17:30 y 19:30. La clave no resuelve las horas intermedias.
- **GOES-16 sí es descargable.** `lo-que-falta.md` dice que no hay producto público claro. Sí lo hay: el bucket público `noaa-goes16` de AWS tiene `ABI-L2-FDCF` para el 2 de febrero de 2024, un archivo cada 10 minutos, sin clave. Se verificó el listado de archivos de 20:00 a 22:59 UTC (18 archivos de unos 3 MB); no se descargó ninguno.
- **El perímetro no necesita una publicación oficial.** Se obtiene de imágenes Sentinel-2 gratuitas comparando antes y después del incendio.
- **La velocidad de avance de 1–2 km/h no tiene fuente.** No se usa para dibujar. Si alguna vez se usa, va declarada como supuesto.
- **El equipo ya tenía datos GOES.** El plan de desarrollo original dice «GOES lo ve en la periferia 17:30 y en El Olivar 18:20 (nuestros datos)». Antes de ejecutar el paso A, preguntar quién lo hizo: puede que ya tenga los archivos.

### Qué hacer

**Paso A · Horas desde GOES-16** (unos 20–30 min)

1. Bucket público `https://noaa-goes16.s3.amazonaws.com`, producto `ABI-L2-FDCF`, ruta `ABI-L2-FDCF/2024/033/<hora UTC>/`. El día 033 es el 2 de febrero.
2. Chile estaba en UTC-3: las horas UTC 20, 21 y 22 cubren de 17:00 a 20:00 hora local. La hora de inicio del escaneo va en el nombre del archivo (`s20240332120208` = 21:20:20 UTC = 18:20 en Chile).
3. Correr el script del Anexo A (`uv run goes_fdc.py`). Descarga los 18 archivos (unos 55 MB), recorta al rectángulo de Viña del Mar (lon −71,60 a −71,40; lat −33,15 a −32,90), convierte la proyección del satélite a latitud y longitud y guarda los píxeles con fuego.
4. Resultado: `goes_fdc_vina_2024.csv` con `hora_local, lat, lon, mask, tipo, potencia_MW`, más un conteo de píxeles con fuego por pasada.
5. Leer la secuencia, no píxeles sueltos. Los códigos 12 y 32 son píxeles con nubes (el humo puede tapar el fuego). Anotar para cada zona del cerro la primera hora con fuego en dos pasadas seguidas.

**Paso B · Borde desde Sentinel-2** (unos 20 min)

1. Abrir [Copernicus Browser](https://browser.dataspace.copernicus.eu) (registro gratuito) sobre Viña del Mar.
2. Elegir la última imagen Sentinel-2 L2A sin nubes antes del 2 de febrero de 2024 y la primera sin nubes después del 3 de febrero.
3. Ver la imagen posterior con una visualización de zona quemada (NBR o falso color SWIR); comparar con la anterior para no confundir zonas quemadas antes.
4. Dibujar el polígono de la zona quemada dentro del área de estudio y exportarlo como GeoJSON: `perimetro_2024.geojson`.
5. El mismo polígono sirve después para validar el escenario «alerta 18:37» contra viviendas destruidas.

**Paso C · Cronología de contraste**

| Hora local | Hecho | Fuente |
| --- | --- | --- |
| 17:39 | Se informa el foco en Siete Hermanas | CIPER 2026 |
| 17:30 | GOES ve fuego en la periferia | Datos del equipo |
| 18:20 | GOES ve fuego en El Olivar | Datos del equipo |
| 18:32 | CONAF pide la primera alerta | CIPER 2026 |
| 18:37 | SENAPRED emite la alerta de Viña | CIPER 2026 |

Si GOES y la cronología no coinciden, manda GOES para las horas del fuego y la cronología para las horas de decisión.

**Paso D · Dibujar las isócronas** (unos 30 min)

1. En [geojson.io](https://geojson.io), cargar `perimetro_2024.geojson` y el CSV de GOES.
2. Dibujar 4 o 5 líneas desde el foco hacia el borde. Cada isócrona marca hasta dónde había llegado el fuego a esa hora; la última coincide con el borde de Sentinel-2.
3. Reglas: las isócronas no se cruzan, cada una queda dentro de la siguiente, y ninguna sale del perímetro.
4. Cada línea lleva estas propiedades:

```json
{"hora": "2024-02-02T18:20:00-03:00", "fuente": "goes+perimetro", "confianza": "alta",
 "nota": "aproximación"}
```

5. Exportar `isocronas_2024.geojson`.

**Paso E · De isócronas a cierres por tramo** (script, cuando el grafo esté listo)

1. Reproyectar todo a UTM 19S (EPSG:32719) para trabajar en metros.
2. Raster de hora de llegada a 10 m: para cada celda entre dos isócronas de horas t₁ y t₂, a distancias d₁ y d₂ de cada una, hora = t₁ + (t₂ − t₁) · d₁ / (d₁ + d₂). Celdas fuera del perímetro: el fuego no llega. Celdas dentro de la primera isócrona: la hora de esa isócrona.
3. Para cada tramo del grafo: `closes_at` = la hora de llegada más temprana dentro de un buffer del margen de distancia (100 m por defecto) alrededor del tramo. Si no hay ninguna celda con fuego en el buffer, el tramo no se cierra.
4. `confidence` del tramo = la de la isócrona más cercana: alta 0,8, media 0,6, baja 0,4.
5. Salida: `cierres_vina_2024.json` con el formato del contrato de cierres de la documentación general.
6. El desplazamiento «adelantar o atrasar la amenaza» y el margen de distancia se aplican al correr cada escenario. No se graban en el archivo, para que sigan siendo editables.

### Cómo se ejecutó (2026-12-06)

Los pasos A, B y D se ejecutaron con estos cambios respecto de lo de arriba:

| Paso | Plan | Lo que se hizo | Por qué |
| --- | --- | --- | --- |
| A · GOES | Script del Anexo A | Igual. 18 pasadas (17:00 a 19:50), 28 píxeles con fuego confirmado en dos pasadas seguidas. El fuego avanza de sur a norte: lat −33,15 a las 17:00, −33,08 a las 17:30, −33,05 a las 17:50–18:20, −33,03 (El Olivar) a las 18:40 y −33,01 a las 19:00 | — |
| B · Perímetro | Dibujar a mano en Copernicus Browser; última imagen sin nubes antes del 2 feb | dNBR con B8A y B12 a 20 m, por script (`scripts/perimetro_dnbr.py`), con los archivos de Planetary Computer firmados con su token anónimo. Antes: 2 feb 2024, 11:37 (1,6 % de nubes). Después: 12 feb 2024 (0,06 %). Umbral 0,10; manchas ≥ 5 ha a ≤ 1,5 km de la principal. Resultado: 8.772 ha | Las imágenes del 23 y 28 de enero tenían 76 % de nubes; la del 2 de febrero es de antes del fuego. Un primer trazo a mano sobre color verdadero dejaba fuera El Olivar y cubría el 23 % de la mancha: en zona urbana una casa quemada y un techo gris se ven parecidos. Con umbral 0,27 (severidad moderada) El Olivar casi desaparece, porque en zona urbana hay poca vegetación que perder |
| D · Isócronas | Dibujar 4 o 5 frentes a mano en geojson.io | Borrador por script (`scripts/isocronas_borrador.py`): distancia recorrida *dentro de la zona quemada* desde el extremo sur, convertida a hora con las detecciones GOES. Cada detección dice que el fuego llegó ahí a más tardar a esa hora; los frentes son la posición más tardía compatible con todas (envolvente inferior). Frentes: 18:00, 18:20, 18:40, 19:00 y el perímetro a las 19:40 | Los frentes quedan anidados por construcción y respetan GOES. Se omite 17:30 porque el escenario parte a las 17:40 y en El Olivar sirve más un frente a las 19:00 (pasa de 1 % a 55 % quemado). La envolvente es lo conservador para evacuar; el promedio (`--ajuste isotonica`) atrasa los frentes del norte entre 10 y 20 min |

Contraste con la cronología: GOES confirma fuego en el píxel de El Olivar a las 18:40. El «18:20 en El Olivar» del plan original coincide con el píxel inmediatamente al sur (autopista y Jardín Botánico), cuya huella llega hasta el borde de El Olivar.

### Validación con relatos y prensa (2026-12-06)

Ninguna fuente pública da la hora en que el fuego llegó a El Olivar o Villa Independencia. Se contrastaron los hitos con lugar y hora contra la primera hora en que el modelo (`data/llegada_vina_2024.npz`) alcanza cada calle (`minima_cerca` con radio de una celda):

| Hito reportado | Hora en las fuentes | Modelo | Lectura |
| --- | --- | --- | --- |
| Fuego en el píxel de El Olivar (GOES-16) | 18:40 | Camino El Olivar: primero 18:37, mediana 18:49 | Coincide |
| El fuego alcanza la Troncal Sur ([La Tercera](https://www.latercera.com/la-tercera-domingo/noticia/crisis-del-fuego-la-saga-de-fallas-y-errores-en-los-incendios-de-vina-del-mar-y-quilpue/YOSCAZ3H2ZCMZKXZ2YQOW7CYLU/); [Red Noticias](https://www.rednoticiasvregion.cl/categoria/conexion-directa/arista-megaincendio-torre-alerto-avance-vina-66-minutos-sae): cruzó el estero hacia la Troncal Sur) | 18:10 | Píxel GOES de la autopista y el Jardín Botánico: 18:20 | Compatible: GOES pasa cada 10 min |
| Fuego cerca de la Vía Las Palmas, «a metros de las viviendas» (La Tercera) | 18:00 | Ruta 64 dentro del mapa: 18:52 | No comparable: la vía es larga y la nota no dice en qué punto |
| Alerta SAE para El Olivar, Villa Hermosa, Canal Beagle, Villa Dulce y Jardín Botánico ([Emol](https://www.emol.com/noticias/Nacional/2025/02/02/1156018/cronologia-incendio-2-de-febrero.html), La Tercera) | 18:37–18:39 | Fuego en El Olivar desde 18:37 | Coincide con los relatos de vecinos de que no llegó aviso a tiempo ([The Clinic](https://www.theclinic.cl/2025/01/06/las-secuelas-de-los-vecinos-de-el-olivar-y-la-villa-independencia-a-casi-un-ano-del-incendio-que-quemo-sus-hogares-en-vina-del-mar/)) |
| Alerta SAE para Villa Independencia (Emol) | 19:40 | Frente 19:00 | Coincide con lo que se sabe: la alerta llegó tarde |
| «La emergencia se desarrolló en menos de 20 minutos» en El Olivar ([informe de daños CIGIDEN](https://www.researchgate.net/publication/378333969_INFORME_DE_DANOS_-_Fase_de_Emergencia_EVENTO_-_Incendios_02_y_03_de_febrero_de_2024_Vina_del_Mar_Region_de_Valparaiso)) | — | El fuego cruza El Olivar entre 18:37 y ~19:00 | Del mismo orden |

**Conclusión.** Las horas del modelo son coherentes con todo lo verificable, con un error de unos 10–20 min. Las isócronas toman la posición más tardía compatible con GOES, lo que sesga hacia lo prudente: promediando, los frentes del norte quedarían 10–20 min después. No es una validación independiente, porque las horas ya vienen de GOES-16: el contraste fuerte solo puede venir de la prensa y de los relatos.

**Pendiente.** Leer los informes técnicos de [WildFireX](https://wildfirex.cl/wp-content/uploads/2024/02/Reporte-incendios-Vina-del-Mar-2024_version-1_14.02.2024_compressed.pdf) y [CIGIDEN](https://cigiden.cl/wp-content/uploads/2026/08/CIGIDEN_2024_IncendiosVinadelMar_v04.pdf) (pueden traer mapas de propagación con horas), la bitácora de SENAPRED o CONAF y el informe de Contraloría N° 760.

### Entregables

| Archivo | Lo produce | Contenido |
| --- | --- | --- |
| `goes_fdc_vina_2024.csv` | Paso A | Píxeles con fuego por pasada de 10 min |
| `perimetro_2024.geojson` | Paso B | Borde de la zona quemada |
| `isocronas_2024.geojson` | Paso D | 4 o 5 líneas con hora, fuente y confianza |
| `cierres_vina_2024.json` | Paso E | Hora de cierre por tramo (contrato de cierres) |

### Pendientes

- [ ] Preguntar quién obtuvo los datos GOES citados en el plan de desarrollo original
- [x] Ejecutar los pasos A y B (pueden ir en paralelo)
- [x] Dibujar las isócronas (paso D): borrador por script
- [ ] Revisar a mano el borde urbano del perímetro y el corredor norte de las isócronas
- [ ] Escribir el script del paso E cuando el grafo esté listo

---

## Punto 3 · Población por manzana

### Conclusión

La población sale del **Censo 2017 por manzana**, porque refleja el cerro antes del incendio. Si no se puede descargar en 15 minutos, se usan las **huellas de edificios de Google Open Buildings o Microsoft × 3,1 personas por edificio**. Se agrega un parámetro editable de **% de residentes presentes**, con 100 % por defecto.

### Por qué no el Censo 2024 ni edificios de OSM × 3,5

- **El Censo 2024 se levantó después del incendio.** El trabajo de campo fue entre marzo y junio de 2024 (confirmar fechas exactas con el INE). Las viviendas quemadas en febrero no aparecen o aparecen vacías, justo en la zona que se modela. Además, por manzana solo se consulta en un tablero, sin descarga.
- **OSM puede tener muchos huecos en los cerros.** Las huellas de Google o Microsoft, generadas desde imágenes satelitales, suelen cubrir mejor los techos informales.
- **3,5 personas por edificio es alto.** El promedio nacional de personas por hogar en 2017 rondaba 3,1 (confirmar la cifra en el INE), y un edificio no siempre es una sola vivienda.
- **El censo cuenta residentes, no presentes.** El fuego llegó un viernes de verano entre 17:00 y 19:00. El factor de presencia permite explorar ese efecto; por defecto se usa el peor caso (100 %).

### Qué hacer

**Paso A · Censo 2017** (máximo 15 min; si no, paso B)

1. Buscar en el sitio del INE (sección Censo 2017, cartografía o bases por manzana) o en el geoportal IDE Chile la capa de manzanas de 2017 con conteo de personas. No está verificado que siga descargable.
2. Recortar las manzanas al polígono de la zona de evacuación (punto 4).
3. Resultado: `poblacion_2017.geojson` con un polígono por manzana y su número de personas.

**Paso B · Huellas de edificios** (si falla el paso A)

1. Descargar las huellas de edificios del área: Google Open Buildings (tile de la zona) o Microsoft Global ML Building Footprints (archivo de Chile).
2. Recortar al polígono de la zona de evacuación y descartar huellas de menos de 20 m² (casetas, errores).
3. Personas por edificio = 3,1 (editable). Si en alguna zona hay datos de 2017, calcular personas / edificios ahí y comparar.
4. Resultado: `poblacion_edificios.geojson` con una huella por edificio y su número de personas.

**Paso C · Asignación a la red**

1. A cada manzana (o edificio) se le asignan los nodos de la red peatonal que están en su borde, o el más cercano si no hay ninguno.
2. Su población se reparte en partes iguales entre esos nodos. Así nadie aparece de golpe en un solo punto.
3. Cada nodo queda con su población y el sector al que pertenece (punto 4).
4. Al correr un escenario, la población de cada nodo se multiplica por el % de residentes presentes.

### Entregables

| Archivo | Lo produce | Contenido |
| --- | --- | --- |
| `poblacion_2017.geojson` o `poblacion_edificios.geojson` | Paso A o B | Personas por manzana o por edificio |
| Población por nodo (dentro del grafo) | Paso C | Personas y sector de cada nodo de origen |

### Pendientes

- [ ] Confirmar las fechas de campo del Censo 2024 y el promedio de personas por hogar de 2017
- [ ] Probar la descarga del Censo 2017 por manzana (máximo 15 min)

---

## Punto 4 · Polígono del cerro, sectores y destinos

### Conclusión

Se dibujan **dos polígonos**: la **zona de evacuación**, con los límites naturales del cerro (quebradas y avenidas), y el **área del grafo**, que es la zona más un buffer de **1,5 km**. Los **4 sectores** se arman de forma automática, según la salida del cerro por la que pasa la ruta más corta de cada manzana, y después se ajustan a mano. Los **destinos son mixtos**: 3 puntos físicos con capacidad más las salidas del área del grafo como sumideros sin límite.

### Por qué

- **Dos polígonos.** Los destinos y las calles para llegar a ellos están fuera de la zona de evacuación. Con un solo polígono, las rutas quedan cortadas en el borde. Hay que avisarlo a quien arma el grafo (punto 1): el grafo se descarga para el área con buffer, no solo para la zona.
- **Límites del cerro y no la zona quemada.** Así la zona se define igual que lo haría SENAPRED antes de un incendio. La zona quemada se usa solo para validar (punto 2).
- **No hay un radio de evacuación estándar para incendios.** La guía de NIST para evacuación en la interfaz urbano-forestal calcula el ancho de las zonas de decisión como velocidad de avance del fuego × tiempo necesario para evacuar, y lo amplía para cubrir la incertidumbre ([NIST, WUI evacuation](https://escape.nist.gov/implementation4); [NIST TN 2262](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2262r1.pdf)). Las definiciones de interfaz urbano-forestal varían entre países ([Frontiers in Environmental Science, 2024](https://doaj.org/article/3581e51a4f2d46b884d0a2fdea340c99)). Ese cálculo es el mismo concepto del reloj de decisión, así que el producto ya lo aplica. El buffer del grafo cumple otra función: incluir los destinos y las avenidas de salida. Los 1,5 km son una decisión de diseño. Equivalen a unos 20 minutos a pie a 1,2 m/s, suficiente para llegar al plan o a avenidas que se alejan del cerro. *Nota: las fuentes de NIST se tomaron del resumen de una búsqueda; conviene abrirlas antes de citarlas en la presentación.*
- **Sectores automáticos.** Son reproducibles, salen rápido una vez que existe el grafo y siguen el criterio del plan de Tito: manzanas que salen por la misma calle colectora.
- **Destinos mixtos.** Los puntos físicos dan realismo (pueden llenarse); los sumideros evitan que alguien quede «sin destino» por un error de capacidad.

### Qué hacer

**Paso A · Zona de evacuación** (unos 20 min)

1. En geojson.io, sobre el mapa base, dibujar el polígono de El Olivar / Villa Independencia siguiendo las quebradas y avenidas que lo encierran.
2. Exportar `zona_evacuacion.geojson`.

**Paso B · Área del grafo** (inmediato)

1. Buffer de 1,5 km alrededor de `zona_evacuacion.geojson`, en UTM 19S (EPSG:32719) para que sea en metros.
2. Exportar `area_grafo.geojson` y pasarlo a quien arma el grafo.

**Paso C · Sectores** (cuando exista el grafo)

1. Las salidas del cerro son los nodos donde una calle cruza el borde de la zona de evacuación.
2. Para cada manzana, calcular la ruta más corta (por tiempo) desde su nodo central hasta cualquier destino o sumidero, y anotar por qué salida cruza el borde.
3. Las manzanas con la misma salida forman un sector. Si salen más de 4, juntar las salidas vecinas con menos población hasta tener 4; si salen menos, separar el sector más poblado por su calle colectora.
4. Revisar en el mapa y corregir a mano los casos raros (una manzana aislada en el sector equivocado).
5. Exportar `sectores.geojson`, con el identificador de sector y su población.

**Paso D · Destinos** (unos 30 min)

1. Elegir 3 puntos físicos fuera de la zona de evacuación, en direcciones distintas (canchas, plazas, explanadas), mirando el mapa base y la imagen satelital.
2. Para cada uno, medir el área útil y calcular la capacidad = área / 2 m² por persona (editable).
3. Marcar como sumideros las salidas del área del grafo por avenidas que se alejan del cerro. No tienen capacidad.
4. Exportar `destinos.geojson` con `id`, `tipo` (`punto` o `sumidero`), `direccion`, `area_m2` y `capacidad`.

### Entregables

| Archivo | Lo produce | Contenido |
| --- | --- | --- |
| `zona_evacuacion.geojson` | Paso A | Polígono de origen de la gente |
| `area_grafo.geojson` | Paso B | Zona + 1,5 km, para descargar el grafo |
| `sectores.geojson` | Paso C | 4 sectores con su población |
| `destinos.geojson` | Paso D | 3 puntos con capacidad + sumideros |

### Pendientes

- [ ] Avisar a quien arma el grafo que el área es `area_grafo.geojson` (zona + 1,5 km)
- [ ] Definir quién dibuja la zona y los destinos

---

## Punto 5 · Valores «a calibrar»

### Conclusión

Los valores de comportamiento son **supuestos declarados**, con un **control** contra el único dato público disponible. El tiempo de salida tras la alerta sigue una **curva en S (Weibull)**. Quienes salen antes de la alerta lo hacen cuando el **fuego queda a 1 km** de su casa. La plataforma trae **tres escenarios de comportamiento** precargados (pesimista, base y optimista), todos editables.

### Por qué

- **No hay curvas publicadas confirmadas.** De Elejalde et al. solo se confirmó el resumen y sus datos son privados. Digitalizar figuras que quizás no existen no compensa el tiempo.
- **El control da una referencia mínima.** A los ~75 minutos de la primera alerta, más del 82 % de las antenas alertadas había perdido la mitad de sus teléfonos (plan de desarrollo original, citando a [Elejalde et al.](https://arxiv.org/abs/2503.21497)). Con los valores base, la mitad de la gente que obedece la alerta debe haber salido antes de 75 minutos.
- **La curva en S es lo habitual en modelación de evacuaciones.** Pocos salen al principio, la mayoría al medio y quedan rezagados al final. Una distribución uniforme haría salir a la misma cantidad de gente cada minuto.
- **El disparador por distancia sigue la evidencia cualitativa.** Muchos huyeron al ver el humo, no al recibir la alerta. Sin este grupo, la curva exagera el efecto de la alerta.
- **Tres escenarios muestran el rango** sin que el analista tenga que mover cada variable a mano. Son convenciones del equipo para la sensibilidad, no datos.

### Qué hacer

**Paso A · Grupos de población**

Al iniciar un escenario, la población de cada nodo se divide en tres grupos:

| Grupo | Base | Cuándo sale |
| --- | --- | --- |
| Sale antes de la alerta | 20 % | Cuando el fuego queda a menos de 1 km de su nodo (editable). Si eso no ocurre antes de la alerta, sale con el grupo siguiente |
| Sale con la alerta | 75 % | Según la curva en S, contada desde la hora de la alerta |
| No sale | 5 % | Nunca; queda en riesgo si el fuego alcanza su nodo |

Entre los que salen, el 70 % sigue la ruta asignada y el resto toma la ruta más rápida a cualquier destino abierto. El modo (auto o a pie) se asigna por la proporción 30 / 70; en pasajes y escaleras solo se puede ir a pie.

**Paso B · Curva en S**

1. Se usa una Weibull F(t) = 1 − exp(−(t / λ)^k), donde t son los minutos desde la alerta.
2. k y λ se calculan a partir de los minutos en que ha salido el 5 % (t₅) y el 95 % (t₉₅):

```latex
k = \frac{\ln\left(\ln 0.05 / \ln 0.95\right)}{\ln\left(t_{95} / t_{5}\right)}, \qquad \lambda = \frac{t_{5}}{\left(-\ln 0.95\right)^{1/k}}
```

3. Con los valores base (t₅ = 15 y t₉₅ = 50 min) queda k ≈ 3,38 y λ ≈ 36,1 min, con una mediana de unos 32 minutos.
4. Cada grupo de personas de un nodo recibe su minuto de salida muestreando la curva, con la semilla fija del escenario.

**Paso C · Escenarios de comportamiento**

| Parámetro | Pesimista | Base | Optimista |
| --- | --- | --- | --- |
| % que sale antes de la alerta | 10 % | 20 % | 30 % |
| % que no sale | 10 % | 5 % | 2 % |
| % que sigue la ruta asignada | 50 % | 70 % | 85 % |
| Tiempo de salida, t₅–t₉₅ | 25–60 min | 15–50 min | 10–40 min |
| Auto / a pie | 50 / 50 | 30 / 70 | 30 / 70 |
| Distancia que dispara la salida espontánea | 1 km | 1 km | 1 km |

Todos los valores son editables y, por defecto, iguales en todos los sectores.

**Paso D · Control**

1. Correr el escenario base con la alerta a las 18:37.
2. Revisar en qué minuto ya salió la mitad del grupo «sale con la alerta». Debe ser antes de 75 minutos (con la curva base, unos 32).
3. Si el control falla después de cambiar valores, la plataforma muestra un aviso, pero deja correr igual.

### Pendientes

- [ ] Implementar los tres escenarios como archivos de configuración JSON predefinidos
- [ ] Agregar el aviso del control en la interfaz

---

## Punto 6 · Aluvión de Las Condes (8 de octubre de 2026)

### Conclusión

El aluvión corre el **pipeline completo en versión simplificada** en San Carlos de Apoquindo: grafo propio, población por huellas de edificios × 3,1, 1 o 2 sectores automáticos, destinos laterales en altura y simulación de evacuación. Los cierres son **escalonados aguas abajo**: el flujo llega a la boca de Quebrada Honda a las **16:50** y avanza a **3 m/s** (editable). Se cierran las **calles nombradas por la prensa y los tramos a menos de 50 m del cauce**. El reloj de decisión barre la alerta entre **16:00 y 17:00**.

### Por qué

- **Pipeline completo simplificado.** Muestra que todo el motor, no solo los cierres, funciona con otra amenaza. Se simplifica en sectores (1 o 2) y en población (sin buscar censo).
- **Cierres escalonados.** Un flujo de detritos no cierra todo a la vez: baja por el cauce y las calles en minutos. La velocidad de 3 m/s es el punto medio del rango típico de flujos de detritos (1–5 m/s); no está medida para este evento.
- **16:50 en la boca.** La prensa sitúa el flujo entre 16:50 y 17:00 ([Ex-Ante](https://www.ex-ante.cl/?p=381465)). Empezar a las 16:50 en la boca hace que las calles más bajas se cierren cerca de las 17:00, coherente con los reportes.
- **Prensa + cauce.** Los nombres de calles de la prensa no son exhaustivos. El buffer del cauce en OSM cubre los tramos que cruzan la quebrada aunque no se hayan nombrado.
- **Destinos laterales en altura.** Ante un aluvión se evacúa hacia los lados del cauce y hacia arriba, no aguas abajo. Esto cambia el criterio de destinos del punto 4.
- **Población por huellas de edificios.** El Censo 2024 sería el mejor dato (es anterior al evento), pero no se puede descargar por manzana. Se usa el mismo plan B del punto 3, para no agregar trabajo manual.
- **Barrido de 1 hora.** El flujo baja en minutos, así que la ventana de decisión es corta. Hubo alerta roja por remoción en masa ese día ([G5noticias](https://g5noticias.cl/2026/10/08/alerta-roja-para-san-jose-de-maipo-puente-alto-pirque-la-florida-penalolen-la-reina-las-condes-lo-barnechea-vitacura-y-colina-por-remocion-en-masa/)), pero no se sabe a qué hora. Si aparece, se marca en el gráfico como la alerta real.
- **Las calles no se reabren.** Quedan bloqueadas por barro y vehículos arrastrados durante toda la simulación.

### Qué hacer

**Paso A · Zona y área del grafo** (unos 20 min)

1. Dibujar la zona de evacuación de San Carlos de Apoquindo alrededor de la desembocadura de Quebrada Honda, incluyendo las calles afectadas y las manzanas a ambos lados del cauce.
2. Buffer de 1,5 km para el área del grafo, igual que en el punto 4. Pasar `area_grafo_aluvion.geojson` a quien arma el grafo.

**Paso B · Trayectoria del flujo** (unos 15 min)

1. Dibujar en geojson.io una línea desde la boca de Quebrada Honda (donde sale del cerro hacia la zona urbana) siguiendo el cauce y luego el eje Monseñor Álvaro del Portillo → General Blanche.
2. Marcar el punto de inicio como `boca`, con `hora = 2026-10-08T16:50:00-03:00`.
3. Exportar `trayectoria_aluvion.geojson`.

**Paso C · Tramos que se cierran**

1. Tramos de las calles nombradas por la prensa: Monseñor Álvaro del Portillo, General Blanche, San Ramón, Antonio Valech, Francisco Bulnes Correa, Camino Otoñal y Av. La Plaza.
2. Tramos a menos de 50 m (editable) del cauce de Quebrada Honda en OSM, o de la trayectoria del paso B donde el cauce no esté mapeado.
3. Para cada tramo, la distancia d es la distancia a lo largo de la trayectoria desde la boca hasta el punto de la trayectoria más cercano al tramo.

**Paso D · Hora de cierre**

1. `closes_at` = 16:50 + d / velocidad, con velocidad = 3 m/s por defecto. A 3 m/s, un tramo a 1 km de la boca se cierra a las 16:55 y uno a 2 km a las 17:01.
2. Los tramos de calles perpendiculares se cierran a la hora en que el flujo pasa por su intersección con el eje.
3. `confidence`: 0,6 para calles nombradas por la prensa, 0,4 para tramos agregados solo por el buffer del cauce.
4. Salida: `cierres_aluvion_2026.json` con el mismo contrato de cierres que el incendio (`"hazard": "debris_flow"`).
5. La velocidad, el buffer y el desplazamiento «adelantar o atrasar la amenaza» se aplican al correr el escenario, para que sigan siendo editables.

**Paso E · Población, sectores y destinos**

1. Población: huellas de edificios de Google o Microsoft × 3,1 personas, repartida en los nodos de la red peatonal, igual que el punto 3, paso B.
2. Sectores: 1 o 2, con el mismo método automático del punto 4. Si el cauce divide la zona, un sector a cada lado.
3. Destinos: 2 puntos en altura, uno a cada lado del cauce, más las salidas del área del grafo que se alejan del cauce como sumideros. Ningún destino aguas abajo.
4. Comportamiento: los mismos tres escenarios del punto 5. Con el barrido de 16:00 a 17:00, la salida espontánea se dispara cuando el flujo queda a 300 m (editable), porque el fuego se ve desde lejos y el aluvión no.

### Entregables

| Archivo | Lo produce | Contenido |
| --- | --- | --- |
| `zona_evacuacion_aluvion.geojson` y `area_grafo_aluvion.geojson` | Paso A | Zona y área del grafo |
| `trayectoria_aluvion.geojson` | Paso B | Línea del flujo desde la boca, con hora de inicio |
| `cierres_aluvion_2026.json` | Pasos C y D | Hora de cierre por tramo |
| `sectores_aluvion.geojson` y `destinos_aluvion.geojson` | Paso E | 1 o 2 sectores; destinos en altura |

### Pendientes

- [ ] Avisar a quien arma el grafo que hay una segunda área (`area_grafo_aluvion.geojson`)
- [ ] Buscar la hora de la alerta roja del 8 de octubre de 2026
- [ ] Confirmar en el mapa la ubicación de la boca de Quebrada Honda

---

## Punto 7 · Elevación (modelo digital de elevación de 30 m)

### Conclusión

La pendiente entra en los tiempos de viaje con el modelo **Copernicus GLO-30**; si falla, **SRTM de 30 m**; si ninguno funciona en 20 minutos, se ignora y se declara. A pie se usa la **función de Tobler**. Los autos tienen un **factor leve**: por encima del 10 % de pendiente, la velocidad libre baja a la mitad. Las **escaleras** van a una velocidad fija de **0,5 m/s**. Cada sentido de un tramo tiene su propio tiempo.

### Por qué

- **En los cerros, la pendiente decide qué ruta conviene.** Sin ella, subir cuesta lo mismo que bajar, y una ruta cuesta arriba puede parecer la más rápida.
- **Tobler es el estándar de modelación peatonal.** Da unos 5 km/h en plano y baja tanto en subida como en bajadas fuertes.
- **Factor leve en autos.** Las calles muy empinadas y estrechas de los cerros frenan a los autos, pero en ellos el efecto principal es la congestión, que ya está modelada.
- **Velocidad fija en escaleras.** A 30 m de resolución, el modelo de elevación suaviza el desnivel de una escalera. Los 0,5 m/s son prudentes para una evacuación con gente de todas las edades.
- **Tiempo distinto por sentido.** Con pendiente, subir y bajar un mismo tramo no tardan lo mismo.

### Qué hacer

**Paso A · Descargar el modelo de elevación** (unos 10 min)

1. Copernicus GLO-30 está en el bucket público `copernicus-dem-30m` de AWS, sin clave (verificar). Un archivo por cuadro de 1° × 1°, con nombres del tipo `Copernicus_DSM_COG_10_S34_00_W072_00_DEM`.
2. Viña del Mar está justo al sur del paralelo 33. Con el buffer de 1,5 km, el área puede cruzarlo y necesitar dos cuadros. Las Condes cae en otro cuadro, al este del meridiano 71. Revisar el nombre exacto de cada cuadro contra el área del grafo.
3. Plan B: SRTM de 30 m. Si ninguno funciona en 20 minutos, se marca la pendiente como ignorada y se declara.
4. Recortar al área del grafo de cada caso: `dem_vina.tif` y `dem_aluvion.tif`.

**Paso B · Pendiente en el grafo** (cuando exista el grafo)

1. Con OSMnx: `ox.elevation.add_node_elevations_raster(G, "dem_vina.tif")` para la altura de cada nodo y `ox.elevation.add_edge_grades(G)` para la pendiente de cada tramo, con signo según el sentido.
2. Cada tramo queda con dos tiempos: uno en el sentido de la pendiente y otro en contra.

**Paso C · Velocidades**

1. A pie (función de Tobler), con S = desnivel / largo del tramo en el sentido de avance:

```latex
v_{pie} = 6 \, e^{-3.5 \, |S + 0.05|} \ \text{km/h}
```

2. Escaleras (`highway=steps` en OSM): 0,5 m/s a lo largo del tramo, sin Tobler.
3. Autos: velocidad libre según el tipo de vía; si |S| > 10 %, se multiplica por 0,5. Umbral y factor son editables.
4. Tiempo del tramo = largo / velocidad, en cada sentido.

### Entregables

| Archivo | Lo produce | Contenido |
| --- | --- | --- |
| `dem_vina.tif`, `dem_aluvion.tif` | Paso A | Elevación recortada al área de cada grafo |
| Atributos `grade` y tiempos por sentido (dentro del grafo) | Pasos B y C | Pendiente y tiempo de cada tramo a pie y en auto |

### Pendientes

- [ ] Verificar el bucket de Copernicus y los nombres de los cuadros para Viña y Las Condes
- [ ] Coordinar con quien arma el grafo para agregar elevación y pendientes

---

## Punto 8 · Campamentos

### Conclusión

Los campamentos se intentan modelar en tres niveles, cada uno con un tiempo máximo:

1. **Catastro de Minvu o TECHO:** 15 minutos para encontrarlo.
2. **Polígonos dibujados desde la imagen satelital anterior al incendio:** si no hay catastro, con su población estimada por huellas de edificios.
3. **Límite declarado:** si tampoco se puede dibujar.

Dentro de los campamentos se aplica por defecto el **escenario pesimista** del punto 5. La plataforma muestra **aparte las personas en riesgo que viven en campamentos**, o un aviso de que no se modelaron.

### Por qué

- **Es el límite más importante del modelo.** La mayoría de las víctimas de 2024 vivía en barrios informales ([EGU26](https://meetingorganizer.copernicus.org/EGU26/EGU26-5690.html)). En Viña, 2.175 de 4.777 techos afectados eran de campamentos, que no aparecen en OSM ni en el Censo 2017.
- **Tres niveles con tiempo máximo** para intentar representarlos sin que bloqueen el resto del trabajo.
- **Escenario pesimista por defecto.** Elejalde et al. reportan que los niveles socioeconómicos bajos salen más tarde, y los pasajes de los campamentos suelen ser angostos o sin salida (por ejemplo, el pasaje Contulmo, con más de 60 familias; [El Mostrador](https://www.elmostrador.cl/noticias/2024/03/03/el-drama-de-los-sin-techo-el-olvido-de-los-campamentos-de-vina-del-mar-arrasados-por-el-fuego/)).
- **Cifra aparte.** Conecta el modelo con las víctimas reales y hace visible el límite, en vez de esconderlo en el total.

### Qué hacer

**Paso A · Catastro** (máximo 15 min)

1. Buscar el catastro nacional de campamentos de Minvu (mapa o datos abiertos) y el de TECHO-Chile.
2. Si alguno trae polígonos descargables (GeoJSON, KML o shapefile) con número de familias, recortar a la zona de evacuación.
3. Población = familias × 3,1 personas (el mismo factor del punto 3, editable).

**Paso B · Dibujo desde imagen satelital** (si falla el paso A; unos 20 min)

1. En una imagen satelital anterior a febrero de 2024 (histórico de Google Earth o Sentinel-2 de enero de 2024), buscar dentro de la zona de evacuación los asentamientos con trazado irregular, techos pequeños y sin calles pavimentadas.
2. Dibujar sus polígonos en geojson.io y exportar `campamentos.geojson`.
3. Población = huellas de edificios de Google o Microsoft dentro de cada polígono × 3,1 personas.
4. Si en el paso 1 no se encuentra ninguno con razonable seguridad, pasar al paso C.

**Paso C · Integración con la población del punto 3**

1. Si la población viene del Censo 2017, se **suma** la de los campamentos (son posteriores o no censados).
2. Si viene de huellas de edificios, esos techos probablemente ya están contados: no se suma nada; solo se **marcan** los nodos dentro de los polígonos.
3. Los nodos marcados reciben el escenario pesimista del punto 5 por defecto, editable.

**Paso D · Límite declarado** (si fallan A y B)

1. La plataforma muestra un aviso fijo junto al total de personas en riesgo: «No incluye campamentos: en 2024 fueron 2.175 de 4.777 techos afectados en Viña».
2. Se dice en voz alta en la presentación, antes de que lo pregunte el jurado.

**Paso E · Salida**

Junto al total de personas en riesgo se muestra la cifra de personas en riesgo en campamentos, o el aviso del paso D.

### Cómo se ejecutó (2026-12-06)

El paso A bastó: Minvu publica los polígonos del Catastro Nacional de Campamentos, con número de hogares, en su servicio GeoIDE (ArcGIS REST, público; capas 2011, 2019, 2022, 2024 y 2026). `scripts/campamentos_minvu.py` los descarga y escribe `insumos/campamentos.geojson`.

| Decisión | Lo que se hizo | Por qué |
| --- | --- | --- |
| Qué catastro | 2024 por defecto (`--capa 2022` como alternativa) | El 2022 es el último anterior al incendio, pero le faltan 6 campamentos de Viña que están dentro de la zona quemada. El 2024 los agrega; Minvu dijo después del incendio que había 6 polígonos afectados en Viña fuera del catastro. Para los campamentos que vienen del 2022, el 2024 conserva los mismos hogares |
| Qué campamentos | Los de Viña del Mar y Quilpué que tocan el perímetro quemado + 500 m o el bbox de `gemelo.json`: 69 (48 con el catastro 2022) | Los polígonos se guardan enteros; `campamentos_por_sector` cuenta solo la parte dentro de cada sector |
| Población | `familias` = hogares del catastro × 3,1. Hay 55 con hogares (5.814 en total). Los 14 restantes, nuevos en 2024 e identificados por el INE, vienen con 0 hogares y se cuentan con huellas de edificios cuando existan (B3); mientras tanto quedan en 0 y se avisa | P8-M1 |

Contraste: en la zona quemada de Viña, los hogares del catastro (ponderados por la fracción quemada de cada polígono) suman unos 1.200, frente a las 2.175 viviendas de campamento afectadas que informó el municipio. El catastro es un piso (P8-L2).

### Entregables

| Archivo | Lo produce | Contenido |
| --- | --- | --- |
| `campamentos.geojson` | Paso A o B | Polígonos de campamentos con población estimada |
| Marca `campamento` en los nodos (dentro del grafo) | Paso C | Nodos que usan el escenario pesimista |

### Pendientes

- [ ] Buscar el catastro de Minvu y el de TECHO (máximo 15 min)
- [ ] Si no hay catastro, revisar la imagen satelital anterior al incendio

---

## Supuestos y métodos

Lista para trasladar a la documentación general. Cada entrada lleva el punto de origen.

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

---

## Anexo A · Script `goes_fdc.py` (paso A)

Se corre con `uv run goes_fdc.py [carpeta_descargas] [salida.csv]`. `uv` instala las dependencias en un entorno aislado. Conviene guardarlo en el repo como `scripts/goes_fdc.py`. No se ha ejecutado todavía.

```python
# /// script
# requires-python = ">=3.10"
# dependencies = ["xarray", "netCDF4", "pyproj", "numpy"]
# ///
"""Extrae las detecciones de fuego de GOES-16 (ABI-L2-FDCF, cada 10 min)
sobre Viña del Mar el 2 de febrero de 2024, de 17:00 a 20:00 hora local.

Uso:  uv run goes_fdc.py [carpeta_descargas] [salida.csv]
"""
import csv
import re
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import xarray as xr
from pyproj import Proj

BUCKET = "https://noaa-goes16.s3.amazonaws.com"
DAY = "2024/033"                    # 2 feb 2024 = día 033 del año
HOURS_UTC = ["20", "21", "22"]      # 17:00 a 20:00 en Chile (UTC-3 en verano)
LON0, LON1, LAT0, LAT1 = -71.60, -71.40, -33.15, -32.90
# Códigos de Mask que indican fuego (10-15) y sus versiones con filtro temporal (30-35)
FIRE = {10: "procesado", 11: "saturado", 12: "nube", 13: "prob alta",
        14: "prob media", 15: "prob baja"}
FIRE.update({k + 20: v + " (filtrado)" for k, v in list(FIRE.items())})

dl = Path(sys.argv[1] if len(sys.argv) > 1 else "goes_fdc")
out_csv = Path(sys.argv[2] if len(sys.argv) > 2 else "goes_fdc_vina_2024.csv")
dl.mkdir(exist_ok=True)


def keys(hour):
    url = f"{BUCKET}/?list-type=2&prefix=ABI-L2-FDCF/{DAY}/{hour}/"
    xml = urllib.request.urlopen(url, timeout=60).read().decode()
    return re.findall(r"<Key>([^<]+\.nc)</Key>", xml)


def local_time(name):
    s = re.search(r"_s(\d{4})(\d{3})(\d{2})(\d{2})(\d{2})", name).groups()
    t = datetime(int(s[0]), 1, 1) + timedelta(days=int(s[1]) - 1, hours=int(s[2]),
                                              minutes=int(s[3]), seconds=int(s[4]))
    return t - timedelta(hours=3)


rows = []
for hour in HOURS_UTC:
    for key in keys(hour):
        f = dl / Path(key).name
        if not f.exists():
            urllib.request.urlretrieve(f"{BUCKET}/{key}", f)
        ds = xr.open_dataset(f)
        p = ds.goes_imager_projection
        H = float(p.perspective_point_height)
        proj = Proj(proj="geos", h=H, lon_0=float(p.longitude_of_projection_origin),
                    sweep=str(p.sweep_angle_axis), a=float(p.semi_major_axis),
                    b=float(p.semi_minor_axis))
        # Recorta la grilla de disco completo al bbox antes de proyectar
        xs, ys = proj([LON0, LON1, LON0, LON1], [LAT0, LAT0, LAT1, LAT1])
        sub = ds.sel(x=slice(min(xs) / H, max(xs) / H), y=slice(max(ys) / H, min(ys) / H))
        X, Y = np.meshgrid(sub.x.values * H, sub.y.values * H)
        lon, lat = proj(X, Y, inverse=True)
        mask = sub.Mask.values
        power = sub.Power.values
        t = local_time(f.name)
        n = 0
        for i, j in zip(*np.where(np.isin(mask, list(FIRE)))):
            n += 1
            rows.append({"hora_local": t.strftime("%H:%M"), "lat": round(float(lat[i, j]), 4),
                         "lon": round(float(lon[i, j]), 4), "mask": int(mask[i, j]),
                         "tipo": FIRE[int(mask[i, j])],
                         "potencia_MW": None if np.isnan(power[i, j]) else round(float(power[i, j]), 1)})
        print(f"{t:%H:%M}  {n:3d} pixeles con fuego")
        ds.close()

with out_csv.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["hora_local", "lat", "lon", "mask", "tipo", "potencia_MW"])
    w.writeheader()
    w.writerows(rows)
print(f"\n{len(rows)} detecciones guardadas en {out_csv}")
```
