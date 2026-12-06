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
