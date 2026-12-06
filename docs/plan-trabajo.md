# Plan de trabajo: del estado actual a las conclusiones de datos

Estado al 2026-12-06. Parte de la revisión del repo contra `conclusiones-datos.md`: el punto 5 (comportamiento) ya está en `main` (commit `51ca208`) y el resto está pendiente.

## Forma de trabajo

| Rol | Quién | Qué hace |
| --- | --- | --- |
| Planificación y revisión | Claude | Escribe este plan y cada tarea en `tareas/`, lanza al ejecutor, revisa el diff, corre los tests y hace commit y push a `main` si pasa |
| Ejecución | Inkling 2 Mini (`claude-inkling`) | Implementa una tarea a la vez siguiendo `tareas/_reglas.md` y la tarea; no hace commits |
| Insumos manuales | Personas del equipo | Dibujan polígonos e isócronas, revisan mapas y buscan datos que requieren criterio (tabla «Tareas para personas») |

### Ciclo de cada tarea

1. Claude lanza al ejecutor con las reglas y la tarea:
   ```bash
   claude-inkling -p "$(cat tareas/_reglas.md tareas/TNN-*.md)" \
     --permission-mode acceptEdits \
     --allowedTools "Read Edit Write Glob Grep Bash(uv run:*) Bash(python3:*) Bash(git diff:*) Bash(git status:*) Bash(grep:*) Bash(rm:*)" \
     --output-format json
   ```
2. El ejecutor responde con el informe de `_reglas.md` (estado, archivos, tests, criterios).
3. Claude revisa: que el diff se limite a los archivos de la tarea, que se cumplan los criterios de aceptación y que pasen todos los tests. Si algo falla, le devuelve las correcciones en la misma sesión (`--resume`), con un máximo de 3 vueltas. Si no se resuelve, Claude lo corrige o divide la tarea.
4. Si pasa: un commit por tarea (`TNN: …`) y push a `main`. Si no pasa, no se sube nada.
5. Se actualiza la tabla de estado de abajo.

Las tareas tocan archivos compartidos (`simulador.py`, `app/main.py`), así que se ejecutan **en orden**, una a la vez.

## Estado

### Oleada 1: sin insumos manuales

| Tarea | Qué resuelve | Depende de | Estado |
| --- | --- | --- | --- |
| [T01](../tareas/T01-limpieza-datos.md) | Borra scripts de FIRMS; rutas de `data/` fijas; `data/README.md` | — | Hecha |
| [T02](../tareas/T02-grafo-dirigido.md) | Grafo dirigido; generador y simulador usan el mismo grafo (y `intervenciones.py`) | — | Hecha |
| [T03](../tareas/T03-cierres-y-reloj.md) | Cierres en la app (ambos sentidos, adelantar/atrasar, confianza mínima); barrido real del reloj de decisión | T02 | Pendiente |
| [T04](../tareas/T04-aviso-campamentos.md) | Aviso fijo de campamentos junto al riesgo total | T03 | Pendiente |
| [T05](../tareas/T05-documentacion.md) | `producto.md` y `lo-que-falta.md` al día; tabla de supuestos y métodos | — | Pendiente |
| [T06](../tareas/T06-isocronas-a-cierres.md) | Isócronas → raster de llegada (10 m) → cierres por tramo | T02 | Pendiente |
| [T07](../tareas/T07-salida-espontanea.md) | Salida antes de la alerta cuando el fuego queda a 1 km | T03, T06 | Pendiente |

Orden de ejecución: T01 → T02 → T05 → T03 → T04 → T06 → T07.

### Oleada 2: necesita insumos manuales

Las instrucciones detalladas se escriben cuando termine la oleada 1. El código lee los archivos de `insumos/` y, mientras no existan, sigue funcionando con los valores actuales.

| Tarea | Qué resuelve | Punto | Necesita |
| --- | --- | --- | --- |
| T08 | Área del grafo = zona + 1,5 km; `filter_pbf.py` recorta por polígono y conserva las calles que cruzan el borde | 4 | H1 |
| T09 | Sectores automáticos por salida del cerro (4, con ajuste); destinos con capacidad (área / 2 m²) y sumideros | 4 | H1, H2, T08 |
| T10 | Población: Censo 2017 o huellas de edificios × 3,1, repartida en nodos; % presentes por nodo | 3 | H1, H6 |
| T11 | Pendiente: DEM GLO-30, Tobler a pie, factor en autos, escaleras a 0,5 m/s, tiempo por sentido | 7 | T02 |
| T12 | Aluvión: cierres escalonados a 3 m/s desde 16:50, escenario `aluvion_2026` y barrido 16:00–17:00 | 6 | H5 |
| T13 | Campamentos: nodos marcados, escenario pesimista y cifra aparte en la app | 8 | H7 |

T11 no depende de insumos manuales, pero descarga el DEM: se lanza después de confirmar la descarga.

## Tareas para personas

Los archivos van en `insumos/`, que **sí** se versiona (ver `insumos/README.md`).

| ID | Qué | Entregable | Cómo (en `conclusiones-datos.md`) | Responsable |
| --- | --- | --- | --- | --- |
| H1 | Zona de evacuación de El Olivar / Villa Independencia | `insumos/zona_evacuacion.geojson` | Punto 4, paso A | Por definir |
| H2 | 3 destinos físicos en direcciones distintas, con área útil | `insumos/destinos.geojson` | Punto 4, paso D | Por definir |
| H3 | Borde de la zona quemada en Sentinel-2 | `insumos/perimetro_2024.geojson` | Punto 2, paso B | Por definir |
| H4 | Isócronas 2024 con hora, fuente y confianza | `insumos/isocronas_2024.geojson` | Punto 2, pasos C y D | Por definir |
| H5 | Zona y trayectoria del aluvión desde la boca de Quebrada Honda | `insumos/zona_evacuacion_aluvion.geojson`, `insumos/trayectoria_aluvion.geojson` | Punto 6, pasos A y B | Por definir |
| H6 | Probar la descarga del Censo 2017 por manzana (máximo 15 min) | Enlace o archivo, o «no disponible» | Punto 3, paso A | Por definir |
| H7 | Catastro de campamentos Minvu o TECHO (máximo 15 min); si no, polígonos | `insumos/campamentos.geojson` o «no disponible» | Punto 8, pasos A y B | Por definir |
| H8 | Preguntar quién obtuvo los datos GOES del plan original | Respuesta | Punto 2, pendientes | Por definir |

Además: avisar a quien arma el grafo que el área es la zona + 1,5 km (y que hay una segunda área para el aluvión).

## Decisiones abiertas

- **Datos locales.** `data/` no se versiona y este clon no tiene grafos. Las tareas se prueban con grafos sintéticos. Para probar de punta a punta hay que regenerar los datos (Geofabrik, 353 MB) o copiarlos de quien los tiene.
- **Responsables** de H1 a H8.

## Riesgos

| Riesgo | Señal | Respuesta |
| --- | --- | --- |
| El ejecutor sale del alcance de la tarea | El diff toca archivos que la tarea no lista | Se rechaza y se relanza con la corrección |
| Una tarea es demasiado grande para el ejecutor | Informe «parcial» o tests rojos después de 3 vueltas | Claude la divide o la termina |
| El barrido se vuelve lento (cohortes × horas) | Más de 10 s en la app | Bajar `cohortes_salida` o usar un paso de barrido mayor |
| Los insumos manuales no llegan | La oleada 2 sin archivos en `insumos/` | Se presenta con los valores actuales y se declara como límite |
