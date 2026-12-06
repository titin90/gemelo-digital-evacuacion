# Gemelo digital de evacuación

Plataforma de prueba para SENAPRED: gemelo digital de la red vial de un cerro (El Olivar / Villa Independencia, Viña del Mar) que muestra cómo las rutas de evacuación precalculadas se van reduciendo a las que siguen disponibles mientras avanza una catástrofe, y cuántas personas quedan en riesgo según la hora de la alerta.

Ver [docs/producto.md](docs/producto.md) para la descripción completa del producto.

## Estructura

- `docs/` — producto, supuestos, plan de trabajo
- `src/` — código del motor (gemelo, generador, amenaza, convergencia, simulación)
- `app/` — interfaz Streamlit
- `data/` — datos descargados (no versionados: `data/cache/`)
- `scenarios/` — configuraciones de escenarios JSON

## Stack

Python 3.12 · OSMnx · NetworkX · GeoPandas · Streamlit + Folium
