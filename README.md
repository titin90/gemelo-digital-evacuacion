---
title: Gemelo digital de evacuación
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 8501
pinned: false
short_description: Rutas de evacuación ante incendios y aluviones
---

# Gemelo digital de evacuación

Plataforma de prueba para SENAPRED: gemelo digital de la red vial de un cerro (El Olivar / Villa Independencia, Viña del Mar) que muestra cómo las rutas de evacuación precalculadas se van reduciendo a las que siguen disponibles mientras avanza una catástrofe, y cuántas personas quedan en riesgo según la hora de la alerta.

Ver [docs/producto.md](docs/producto.md) para la descripción completa del producto.

## Cómo seguir el trabajo

- [docs/plan-trabajo.md](docs/plan-trabajo.md): tres flujos en paralelo (A · incendio y app, B · gemelo, C · insumos, aluvión y documentación), dueños por archivo, interfaces y cómo se hace el merge.
- `tareas/flujo-A.md`, `flujo-B.md`, `flujo-C.md`: subtareas de cada flujo.
- [docs/trabajo-con-inkling.md](docs/trabajo-con-inkling.md): cómo usar Inkling 2 Mini como ejecutor de tareas.

## Estructura

- `docs/` — producto, conclusiones de datos, plan de trabajo, guía de Inkling
- `src/` — código del motor (gemelo, generador, amenaza, convergencia, simulación)
- `app/` — interfaz Streamlit
- `data/` — datos descargados o generados (no versionados; ver `data/README.md`)
- `insumos/` — polígonos e isócronas dibujados a mano (versionados)
- `scenarios/` — configuraciones de escenarios JSON (`comportamiento/`: pesimista, base, optimista)
- `tareas/` — instrucciones de cada tarea y reglas para agentes ejecutores
- `tools/inkling/` — lanzador, instalador y script para trabajar con Inkling 2 Mini
- `scripts/kpis.py` — KPIs de valor agregado de cada caso (rutas del sistema frente a «cada uno por la más rápida»); escribe `docs/kpis.md` y `data/kpis/*.json`
- `tests/` — `uv run --no-project --python 3.12 --with osmnx --with osmium --with pytest python -m pytest tests -q`

## Stack

Python 3.12 · OSMnx · NetworkX · GeoPandas · Streamlit + Folium

## Publicar en Streamlit Community Cloud

En share.streamlit.io: *Create app* → repo `titin90/gemelo-digital-evacuacion`, rama `main`, archivo `app/main.py`.
En *Advanced settings*: Python 3.12 y, en *Secrets*, `SIMULACION_PROCESOS = "1"` (hay poca memoria para varios procesos).
Las dependencias salen de `app/requirements.txt`. Cada push a `main` actualiza la app.

## Publicar en Hugging Face Spaces (requiere PRO)

La app corre en un Space con Docker (`Dockerfile`, `requirements-app.txt`). Para publicar una versión nueva:

```bash
.venv/bin/python -m pip install huggingface_hub
.venv/bin/hf auth login                      # token con permiso de escritura
scripts/publicar_hf.sh usuario/gemelo-evacuacion
```

`SIMULACION_PROCESOS` (2 en el Space) limita los procesos del barrido de horas de alerta.
