# Flujo C · Insumos de la amenaza, aluvión, campamentos y documentación

**Rama:** `flujo-c-insumos` · **Responsable:** por definir · **Plan:** [docs/plan-trabajo.md](../docs/plan-trabajo.md)

Consigue los insumos que el código de los otros flujos va a usar (perímetro e isócronas del fuego), arma el segundo caso (aluvión de Las Condes), modela los campamentos y pone la documentación al día. Corresponde a los puntos 2 (pasos A a D), 6 y 8 de `docs/conclusiones-datos.md`.

**Archivos propios:** `src/amenaza/aluvion.py`, `scripts/cierres_aluvion.py`, `scenarios/aluvion_2026.json`, `src/campamentos/`, `insumos/perimetro_2024.geojson`, `insumos/isocronas_2024.geojson`, `insumos/*aluvion*.geojson`, `insumos/campamentos.geojson`, `docs/producto.md`, `docs/lo-que-falta.md`, `docs/conclusiones-datos.md`.

**Entrega a otros flujos:** isócronas y perímetro para A2 (interfaz I4); contrato de cierres del aluvión (I1, en la carpeta de I3); `campamentos_por_sector` para A5 (I5).

**Usa de otros flujos:** los scripts de B1 y B3 con `--zona`/`--area` para el grafo y la población del aluvión, **después** de que B1 y B3 estén en `main`.

## Subtareas

| # | Tarea | Depende de | Estado |
| --- | --- | --- | --- |
| C1 | Perímetro e isócronas 2024; preguntar por los datos GOES | — | Borrador hecho y con formato válido (frentes cerrados, anidados, el último = perímetro). Falta revisión a mano, H8 y validar con A2. **Ojo:** las isócronas entran a la zona entre 18:40 y 19:00, y los cierres GOES (`cierres_vina_2024.json`) cierran 4.319 tramos a las 18:20: decidir cuál manda |
| C2 | Documentación al día (tabla de supuestos en `producto.md`) | — | Hecho |
| C3 | Aluvión: insumos, cierres escalonados, escenario | Código: —. Datos: B1 y B3 en `main` | Hecho con insumos en borrador: trayectoria, zona, sectores, destinos y aguas abajo (`scripts/aluvion_sectores_destinos.py`). Destinos: Plaza Dirt Jumps (sur, +38 m) y Colegio Cordillera (norte; esa ribera es plana, se elige a ≥ 400 m del flujo). Los sumideros aguas abajo se descartan. Datos I-3 generados. Falta revisar la boca en el mapa |
| C4 | Campamentos: insumos y módulo de población por sector | Código: —. Datos: B2 y B3 | Hecho. Con los sectores reales, 3.335 personas en campamentos (N, N2 y NE). De los 14 sin hogares, solo 3 tocan los sectores y en parte: con la densidad mediana del catastro (16,9 hogares/ha) serían ~26 personas, así que quedan en 0 sin buscar huellas (límite declarado) |

C1 conviene hacerlo primero: A2 queda programado con datos sintéticos y espera estas isócronas para la corrida real.

## C1 · Perímetro e isócronas del incendio 2024

Punto 2, pasos A a D. Todo manual, menos el paso A, que ya tiene script.

1. **H8**: preguntar al equipo quién obtuvo los datos GOES citados en el plan original («GOES lo ve en la periferia 17:30 y en El Olivar 18:20»). Si alguien ya tiene las detecciones, úsalas y salta el paso 2.
2. **Horas desde GOES-16**: los 18 archivos `.nc` ya están en `goes_fdc/`. Corre `python scripts/goes_fdc.py` (escribe `data/goes_fdc_vina_2024.csv`). Para cada zona del cerro, anota la primera hora con fuego en **dos pasadas seguidas** (P2-S2). Los códigos 12 y 32 son nubes o humo.
3. **H3, borde desde Sentinel-2**: en Copernicus Browser, compara la última imagen sin nubes antes del 2 de febrero de 2024 con la primera después del 3 de febrero (NBR o falso color SWIR). Dibuja la zona quemada → `insumos/perimetro_2024.geojson`.
4. **H4, isócronas**: en geojson.io, con el perímetro y el CSV de GOES, dibuja 4 o 5 **frentes cerrados** desde el foco hacia el borde. Reglas: no se cruzan, cada uno queda dentro del siguiente y el último coincide con el perímetro. Propiedades: `hora` (ISO con `-03:00`), `fuente`, `confianza` (`alta`, `media` o `baja`) y `nota: "aproximación"`. Guarda → `insumos/isocronas_2024.geojson`. Si GOES y la cronología no coinciden, manda GOES para las horas del fuego (P2-S5).
5. **Validación del formato**: cuando A2 esté en `main`, `src/amenaza/llegada.py::leer_isocronas` debe leer tu archivo sin errores. Si A2 todavía no está, revisa a mano el formato de `insumos/README.md`.

## C2 · Documentación

Instrucciones completas en [T05](T05-documentacion.md). Solo toca `docs/producto.md` y `docs/lo-que-falta.md`.

## C3 · Aluvión de Las Condes

Punto 6 (P6-M1, P6-M2, P6-M3 y P6-S1 a P6-S5).

1. **H5, insumos manuales** (~35 min):
   - `insumos/zona_evacuacion_aluvion.geojson`: San Carlos de Apoquindo alrededor de la desembocadura de Quebrada Honda, con las manzanas a ambos lados del cauce (paso A).
   - `insumos/trayectoria_aluvion.geojson`: una línea desde la boca de Quebrada Honda, siguiendo el cauce y luego el eje Monseñor Álvaro del Portillo → General Blanche. Su primer punto es la boca, con `hora: "2026-10-08T16:50:00-03:00"` en las propiedades de la feature (paso B). Antes, confirma en el mapa dónde está la boca.
2. **`src/amenaza/aluvion.py`** (nuevo; solo `shapely`, `pyproj`, `networkx`; sin `osmnx`):
   ```python
   CALLES_PRENSA = ['Monseñor Álvaro del Portillo', 'General Blanche', 'San Ramón',
                    'Antonio Valech', 'Francisco Bulnes Correa', 'Camino Otoñal',
                    'Avenida La Plaza']
   def cierres_aluvion(grafo, trayectoria, hora_boca, velocidad_ms=3.0,
                       buffer_cauce_m=50, calles=CALLES_PRENSA, cauce=None,
                       max_dist_prensa_m=300) -> list[dict]
   ```
   - Se cierra un tramo si su `name` coincide con alguna calle de la lista (compara sin tildes ni mayúsculas, y aceptando `Av.`/`Avenida`) y está a `max_dist_prensa_m` o menos de la trayectoria, o si está a menos de `buffer_cauce_m` del cauce o de la trayectoria. El cauce es Quebrada Honda en OSM, natural y canalizado (`insumos/cauce_aluvion.geojson`, de `scripts/aluvion_borrador.py`) (P6-M3).
   - El límite de 300 m evita cerrar enteras avenidas de varios kilómetros: sin él, el 45 % de los cierres quedaba a más de 500 m de la trayectoria.
   - La distancia `d` es la posición, a lo largo de la trayectoria, del punto más cercano al centro del tramo (`trayectoria.project(...)`, en metros en EPSG:32719).
   - `closes_at = hora_boca + d / velocidad_ms`, redondeada al segundo (P6-M2). Las calles perpendiculares quedan con la hora en que el flujo pasa frente a ellas.
   - `confidence`: 0,6 para calles de prensa y 0,4 para tramos que entran solo por el buffer (P6-S5).
   - Los cierres no se reabren (P6-S2): el contrato no tiene hora de reapertura.
3. **`scripts/cierres_aluvion.py`**: argumentos `--trayectoria`, `--grafo` (`data/aluvion_2026/grafo_autos.graphml`), `--velocidad 3.0`, `--buffer 50`, `--cauce` (`insumos/cauce_aluvion.geojson`; si no existe, el buffer usa solo la trayectoria), `--max-dist-prensa 300` (negativo = sin límite) y `--salida` (`data/aluvion_2026/cierres_aluvion_2026.json`). Escribe el contrato `{"case": "aluvion_2026", "hazard": "debris_flow", "velocidad_ms": …, "closures": [...]}`.
4. **`scenarios/aluvion_2026.json`**: copia la estructura de `ejemplo_vina_2024.json` con estos cambios:
   - `"caso": "aluvion_2026"`, `"inicio": "16:00"`, `"fin": "17:00"`, `"paso": "5min"`;
   - `"hora_alerta": "16:40"`, con la nota en este archivo de que es **provisional**: la hora de la alerta roja del 8 de octubre no se conoce (punto 6, pendiente);

     > **Nota (2026-12-06):** `scenarios/aluvion_2026.json` usa `hora_alerta: "16:40"` como valor **provisional**. La nota va aquí y no en el JSON porque `Escenario.from_dict` no acepta claves extra en el nivel superior.
   - `poblacion.fuente: "huellas"`;
   - `comportamiento` igual al base, pero con `distancia_salida_espontanea_m: 300` (P6-S4).
5. **Tests** (`tests/test_aluvion.py`): una trayectoria recta de 2 km en metros, convertida a lon/lat. Un tramo de una calle de prensa a 1 km de la boca se cierra a las 16:55:33 (±5 s); uno a 30 m del cauce, sin nombre, se cierra con confianza 0,4; uno a 200 m y sin nombre de prensa no se cierra; `Av. La Plaza` coincide con `Avenida La Plaza`; una calle de prensa a 500 m no se cierra con el límite de 300 m, salvo que pase junto al cauce (entonces entra por el buffer con 0,4); el cauce se suma a la trayectoria, no la reemplaza.
6. **Datos** (integración I-3, cuando B1 y B3 estén en `main`): genera `data/aluvion_2026/` con los scripts de B (los comandos están en `data/README.md`) y luego corre `scripts/cierres_aluvion.py`. Usa 1 o 2 sectores (si el cauce divide la zona, uno a cada lado) y destinos en altura a ambos lados del cauce, ninguno aguas abajo (P6-S3).

## C4 · Campamentos

Punto 8 (P8-M1, P8-M2, P8-S1, P8-L1).

1. **H7, insumos** (con tiempo máximo):
   - Catastro de campamentos de Minvu o TECHO, **máximo 15 min**. Si trae polígonos con número de familias, recórtalos a la zona → `insumos/campamentos.geojson` con `familias`.
   - Si no hay catastro (~20 min): en una imagen anterior a febrero de 2024, dibuja los asentamientos de trazado irregular dentro de la zona → `insumos/campamentos.geojson` sin `familias`.
   - Si tampoco se puede, anota «no disponible» en este archivo: la app mantiene el aviso de A4 y no hay más trabajo.

     > **Resultado (2026-12-06):** hay catastro. Minvu publica los polígonos con hogares en GeoIDE; `scripts/campamentos_minvu.py` descarga el de 2024 y deja 69 campamentos en la zona (detalle en `docs/conclusiones-datos.md`, punto 8, «Cómo se ejecutó»).
2. **`src/campamentos/campamentos.py`** (nuevo; interfaz I5):
   - `leer_campamentos(path, personas_por_vivienda=3.1, huellas=None)` → lista de `{'poligono', 'personas'}`. `personas = familias × 3,1`; sin `familias`, cuenta las huellas de edificios (B3) dentro del polígono × 3,1.
   - `campamentos_por_sector(gemelo, campamentos) -> {sector_id: personas}`: reparte las personas de cada campamento según el área de intersección con el polígono de cada sector de `gemelo.json`.
   - `nodos_en_campamentos(grafo, campamentos) -> set`: nodos dentro de algún polígono.
3. **Script** `python -m src.campamentos.campamentos --gemelo data/gemelo.json --campamentos insumos/campamentos.geojson --salida data/campamentos_por_sector.json`. A5 lee ese archivo: `{"personas_por_sector": {sector_id: personas}, "total", "personas_por_vivienda", "campamentos", "huellas", "sin_dato": [nombres]}`. `--huellas` es `data/poblacion_edificios.geojson` (B3) por defecto; si no existe, los campamentos sin `familias` quedan en 0 y salen en `sin_dato`.
   - `campamentos_por_sector` y `nodos_en_campamentos` aceptan la lista de `leer_campamentos` o la ruta del GeoJSON (como dice I5 en `docs/plan-trabajo.md`); `gemelo` puede ser el dict o la ruta.
4. **Tests**: un campamento que cae mitad en cada uno de dos sectores reparte 50/50; uno sin `familias` usa las huellas; `nodos_en_campamentos` con un grafo sintético.

## Al terminar el flujo

- [ ] Todos los tests en verde después de `git merge origin/main`.
- [ ] Insumos en `insumos/` con el formato de `insumos/README.md`.
- [ ] PR `flujo-c-insumos → main` revisado por otra persona.
- [ ] Integración I-3 del plan.
