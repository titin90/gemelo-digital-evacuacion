# Plan de trabajo: tres flujos en paralelo

Estado al 2026-12-06. El trabajo restante se reparte en **tres flujos** independientes, uno por persona. Cada flujo trabaja en su propia rama y se integra a `main` con merge. Los flujos no comparten archivos, salvo las zonas indicadas en «Archivos compartidos».

## Lo que ya está en `main`

| Commit | Qué |
| --- | --- |
| `51ca208` | Punto 5: curva de salida Weibull, escenarios pesimista/base/optimista, control de 75 min, % presentes, 3,1 personas |
| `2003cfd` | T01: limpieza de scripts FIRMS y rutas fijas en `data/` |
| `25d4f56` | T02: grafo dirigido, el mismo en el generador y el simulador (17 tests) |

## Los tres flujos

| Flujo | Rama | Responsable | Qué resuelve | Archivo |
| --- | --- | --- | --- | --- |
| **A · Incendio y app** | `flujo-a-incendio` | Por definir | **Convergencia de rutas (primero)**; cierres en la app y reloj de decisión real; isócronas → cierres; salida espontánea; aviso de campamentos; comportamiento por sector | [tareas/flujo-A.md](../tareas/flujo-A.md) |
| **B · Gemelo** | `flujo-b-gemelo` | RuackD | Zona y área del grafo; sectores automáticos; destinos y sumideros; población; pendiente | [tareas/flujo-B.md](../tareas/flujo-B.md) |
| **C · Insumos, aluvión y documentación** | `flujo-c-insumos` | Por definir | Perímetro e isócronas 2024; aluvión de Las Condes; campamentos; documentación | [tareas/flujo-C.md](../tareas/flujo-C.md) |

```mermaid
flowchart LR
    M0["main @ plan de flujos"] --> A & B & C
    subgraph A["Flujo A · Incendio y app"]
        A0["A0 convergencia de rutas"] --> A1 & A2
        A1["A1 cierres + reloj (T03)"] --> A3["A3 salida espontánea (T07)"]
        A2["A2 isócronas → cierres (T06)"] --> A3
        A1 --> A4["A4 aviso campamentos (T04)"] --> A5["A5 comportamiento por sector"]
    end
    subgraph B["Flujo B · Gemelo"]
        B1["B1 zona + área + grafo"] --> B2["B2 sectores + destinos"]
        B1 --> B3["B3 población"] --> B2
        B1 --> B4["B4 pendiente"]
    end
    subgraph C["Flujo C · Insumos, aluvión y docs"]
        C1["C1 perímetro + isócronas 2024"]
        C2["C2 documentación (T05)"]
        C3["C3 aluvión"]
        C4["C4 campamentos"]
    end
    A & B & C --> INT["Integración en main<br/>datos de punta a punta"]
    C1 -. "insumos/isocronas_2024.geojson" .-> A2
    B1 -. "scripts con --zona" .-> C3
    C4 -. "campamentos por sector" .-> A5
```

Las flechas punteadas son **dependencias de datos, no de código**. Cada flujo programa y prueba con datos sintéticos sin esperar a los otros. Los archivos reales se cruzan en la integración.

## Archivos y dueños

Cada archivo tiene un solo flujo dueño. Si necesitas cambiar un archivo de otro flujo, coordínalo con su responsable; no lo edites en tu rama.

| Archivos | Dueño |
| --- | --- |
| `src/convergencia/`, `src/simulacion/simulador.py`, `src/simulacion/tramos.py`, `app/main.py`, `src/gemelo/adapter.py`, `src/amenaza/cierres.py`, `src/amenaza/llegada.py`, `scripts/cierres_desde_isocronas.py`, `scripts/contrato_cierres_goes.py`, `src/intervenciones/` | A |
| `src/gemelo/grafo.py`, `src/gemelo/sectores.py`, `src/generador/rutas.py`, `scripts/filter_pbf.py`, `scripts/build_grafo.py`, `scripts/area_grafo.py`, `scripts/dem.py`, `scripts/poblacion_*.py`, `src/poblacion/`, `insumos/zona_evacuacion.geojson`, `insumos/area_grafo.geojson`, `insumos/destinos.geojson`, `insumos/sectores.geojson`, `data/README.md` | B |
| `src/amenaza/aluvion.py`, `scripts/cierres_aluvion.py`, `scenarios/aluvion_2026.json`, `src/campamentos/`, `insumos/perimetro_2024.geojson`, `insumos/isocronas_2024.geojson`, `insumos/*aluvion*.geojson`, `insumos/campamentos.geojson`, `docs/producto.md`, `docs/lo-que-falta.md`, `docs/conclusiones-datos.md` | C |
| `tests/test_<tema>.py` | Quien lo crea. No edites tests de otro flujo. `tests/test_comportamiento.py` y `tests/test_simulacion.py` son de A; `tests/test_grafo_dirigido.py` es de B |

### Archivos compartidos (zonas)

| Archivo | Zona de A | Zona de B | Zona de C |
| --- | --- | --- | --- |
| `src/config/escenario.py` | `_defaults_amenaza`, `_defaults_comportamiento`, `_defaults_convergencia`, `_defaults_intervenciones`, `parametros_simulacion`, `aplicar_comportamiento`; en `_defaults_poblacion`, solo las claves de campamentos, **justo después de `pct_presentes`** | `_defaults_red_vial`, `_defaults_generador` y el resto de `_defaults_poblacion`; claves nuevas **al final** del dict, después de `capacidad_destinos` | Ninguna |
| `scenarios/ejemplo_vina_2024.json` | Bloques `amenaza`, `comportamiento`, `convergencia`, `intervenciones` y las claves de campamentos (después de `pct_presentes`) | Bloques `red_vial`, `generador` y el resto de `poblacion` (claves nuevas al final) | Ninguna |
| `docs/plan-trabajo.md` | Solo su fila en las tablas de estado | Igual | Igual |

## Interfaces entre flujos

Son los acuerdos que permiten trabajar sin esperarse. **No se cambian sin avisar a los otros dos.**

| ID | Interfaz | Produce | Consume | Formato |
| --- | --- | --- | --- | --- |
| I1 | Contrato de cierres | A2 (incendio), C3 (aluvión) | A1 (app) | `docs/producto.md`, sección «3. Amenaza: contrato de cierres». Ids de tramo `u-v-k` del grafo del caso. El simulador cierra ambos sentidos |
| I2 | `gemelo.json` | B | A | Como hoy (`src/gemelo/grafo.py::construir_gemelo`), más: `sectores[*].nodos` (lista de ids, opcional), `sectores[*].poblacion` (residentes; el % de presentes se aplica al simular), `destinos[*].tipo` (`punto` o `sumidero`) y `destinos[*].capacidad` (`null` = sin límite). Ninguna clave existente cambia de nombre |
| I3 | Carpeta de datos por caso | B (scripts), C (aluvión) | A (app) | Viña 2024 en `data/` (como hoy). Aluvión 2026 en `data/aluvion_2026/`, con los mismos nombres de archivo (`grafo_autos.graphml`, `grafo_a_pie.graphml`, `gemelo.json`, `catalogo_rutas.json`, `cierres_aluvion_2026.json`) |
| I4 | Insumos manuales | B (zona, destinos), C (perímetro, isócronas, aluvión, campamentos) | A2, B1, B2, C3, C4 | `insumos/README.md` |
| I5 | Campamentos por sector | C4 | A5 | `src/campamentos/campamentos.py::campamentos_por_sector(gemelo, path) -> {sector_id: personas}` y `nodos_en_campamentos(grafo, path) -> set` |

## Ramas y merge

1. Cada responsable crea su rama desde `main` actualizado:
   ```bash
   git switch main && git pull
   git switch -c flujo-a-incendio      # o flujo-b-gemelo / flujo-c-insumos
   ```
2. Un commit por subtarea, con prefijo del flujo: `A1: cierres en la app y reloj de decisión`. Push frecuente de la rama (`git push -u origin flujo-a-incendio`).
3. **Sincronización.** Al terminar cada subtarea, trae lo que otros ya integraron: `git fetch && git merge origin/main`. Los conflictos se resuelven en la rama propia, no en `main`.
4. **Antes de integrar** (cuando se termina el flujo o una subtarea que otro necesita):
   ```bash
   git fetch && git merge origin/main
   uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q
   ```
   Con los tests en verde, se abre un pull request a `main` y otra persona del equipo lo revisa.
5. **Merge** con merge commit (sin squash), para conservar el detalle por subtarea.
6. Se puede integrar una subtarea antes de terminar el flujo si otro la necesita. Por ejemplo, C3 necesita los scripts de B1 para generar el grafo del aluvión.

Orden sugerido de merges finales: **C → B → A**. C toca casi solo archivos nuevos y documentos. B cambia el gemelo. A integra en la app lo que llega de los otros dos.

Cada tarea la puede hacer la persona directamente o con un agente. Para Inkling 2 Mini, la instalación, el ciclo de revisión y cómo escribir tareas están en [docs/trabajo-con-inkling.md](trabajo-con-inkling.md). El commit lo hace siempre la persona, después de revisar.

## Integración en `main` (todos, al final)

| Paso | Qué | Quién |
| --- | --- | --- |
| I-1 | Regenerar los datos de Viña: `data/README.md` → B1 → B3 → B2 → `python -m src.generador.rutas` | B |
| I-2 | `scripts/cierres_desde_isocronas.py` con las isócronas de C1 → `data/cierres_vina_2024.json` y `data/llegada_vina_2024.npz` | A |
| I-3 | Aluvión: scripts de B1/B3 con la zona de C3 → `data/aluvion_2026/`, y luego `scripts/cierres_aluvion.py` | C |
| I-4 | Campamentos en la app con I5: cifra aparte y comportamiento pesimista por defecto (A5) | A |
| I-5 | Correr la app con ambos casos y revisar las rutas en el mapa (`docs/producto.md`, riesgos) | Todos |

## Fuera de los tres flujos (decidir)

La convergencia de rutas (componente 4 de `docs/producto.md`) quedó en el flujo A como A0, antes del resto. Estas otras piezas del producto no salen de `conclusiones-datos.md` y hoy **no están implementadas**:

- **Mensaje SAE por sector**: hoy es un texto fijo («EVACUAR SECTOR … POR … HACIA …»).
- **Escenarios lado a lado**: las curvas son marcadores de posición.
- **Validación** contra viviendas destruidas y **análisis de sensibilidad**.

## Datos

**Por ahora, cada persona trabaja con sus propios archivos.** `data/` no se versiona: cada uno genera o consigue localmente lo que necesita (`data/README.md`) y prueba con datos sintéticos en los tests. Los archivos reales se cruzan en la integración (I-1 a I-3). Solo los insumos dibujados a mano se suben, en `insumos/`.

## Decisiones abiertas

- **Responsables** de cada flujo.
- **Hora de la alerta del aluvión** (punto 6, pendiente): mientras no aparezca, el escenario usa una hora provisional marcada como tal.
