"""Interfaz Streamlit: gemelo digital de evacuación."""
import sys
from pathlib import Path

import streamlit as st
import folium
import plotly.graph_objects as go

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config.escenario import Escenario, ConfigEscenario

REPO_ROOT = Path(__file__).resolve().parent.parent

# BBOX de El Olivar / Villa Independencia (lat, lon)
EL_OLIVAR_BBOX = (-33.04, -71.50, -33.02, -71.48)
EL_OLIVAR_CENTER = (-33.03, -71.49)

ESCENARIOS_DISPONIBLES = ["incendio_2024", "aluvión_2026"]


def load_escenario(nombre):
    cfg = ConfigEscenario()
    try:
        return cfg.load(nombre)
    except FileNotFoundError:
        return Escenario(caso=nombre)


def map_placeholder():
    m = folium.Map(location=EL_OLIVAR_CENTER, zoom_start=14, tiles="OpenStreetMap")
    lat_min, lon_min, lat_max, lon_max = EL_OLIVAR_BBOX
    folium.Rectangle(
        bounds=[[lat_min, lon_min], [lat_max, lon_max]],
        color="#888888",
        fill=False,
        dash_array="6,6",
        tooltip="Polígono del cerro (por dibujar)",
    ).add_to(m)
    return m


def reloj_de_decision_placeholder():
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 60], y=[0, 0], mode="lines",
                             line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_vline(x=57, line_color="#d62728", line_width=2,
                  annotation_text="18:37 (real)", annotation_position="top")
    fig.add_vline(x=20, line_color="#1f77b4", line_dash="dash",
                  annotation_text="18:00", annotation_position="top")
    fig.add_vline(x=35, line_color="#1f77b4", line_dash="dash",
                  annotation_text="18:15", annotation_position="top")
    fig.update_layout(
        xaxis=dict(title="Hora de alerta", range=[0, 60],
                   tickvals=[0, 20, 35, 40, 60],
                   ticktext=["17:40", "18:00", "18:15", "18:20", "18:40"]),
        yaxis=dict(title="Personas en riesgo"),
        template="plotly_white",
        height=420,
        annotations=[dict(
            text="Sin datos: ejecute la simulación para llenar el gráfico",
            x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
            font=dict(size=16, color="#888888"),
        )],
    )
    return fig


def curve_placeholder(titulo):
    fig = go.Figure()
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=14)),
        xaxis=dict(title="Tiempo"),
        yaxis=dict(title="% evacuado", range=[0, 100]),
        template="plotly_white",
        height=300,
        annotations=[dict(
            text="Sin datos",
            x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
            font=dict(size=14, color="#888888"),
        )],
    )
    return fig


def main():
    st.set_page_config(page_title="Gemelo digital de evacuación", layout="wide")
    st.title("Gemelo digital de evacuación")

    with st.sidebar:
        st.header("Configuración")
        escenario_nombre = st.selectbox("Escenario", ESCENARIOS_DISPONIBLES)
        escenario = load_escenario(escenario_nombre)
        st.caption(f"Caso: {escenario.caso} · alerta {escenario.hora_alerta}")

        hora_simulada = st.slider(
            "Hora simulada",
            min_value=0,
            max_value=140,
            value=57,
            step=5,
            format="%d min desde 17:40",
        )
        st.caption(f"Simulación en t = {hora_simulada} min (desde 17:40)")

        st.button("Ejecutar simulación", type="primary", use_container_width=True)

    tab_reloj, tab_mapa, tab_sae, tab_lado = st.tabs([
        "Reloj de decisión",
        "Mapa de convergencia",
        "Mensaje SAE",
        "Escenarios lado a lado",
    ])

    with tab_reloj:
        st.subheader("Personas en riesgo según hora de alerta")
        st.plotly_chart(reloj_de_decision_placeholder(), use_container_width=True)
        st.caption(
            "Placeholder: el barrido de la hora de alerta (17:40–18:40) llenará esta curva. "
            "18:37 = alerta real; 18:00 y 18:15 = horas plausibles."
        )

    with tab_mapa:
        st.subheader("Convergencia y congestión")
        st.folium(map_placeholder(), use_container_width=True, height=520)
        st.caption(
            "Placeholder: aquí se dibujarán el grafo, los sectores, los destinos, "
            "las rutas asignadas y la saturación por tramo."
        )

    with tab_sae:
        st.subheader("Mensaje SAE por sector")
        st.code(
            "EVACUAR SECTOR EL OLIVAR ALTO POR AV. ... HACIA ...",
            language=None,
        )
        st.caption(
            "Placeholder: texto de hasta 90 caracteres, sin tildes, armado con la ruta "
            "asignada. Ejemplo de formato: «EVACUAR SECTOR EL OLIVAR ALTO POR AV ... HACIA ...». "
            "Se presentaría como «esto es lo que llegaría al celular» si SENAPRED lo confirma."
        )

    with tab_lado:
        st.subheader("Escenarios lado a lado")
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("**A: Todos por la ruta más rápida**")
            st.folium(map_placeholder(), use_container_width=True, height=380)
            st.plotly_chart(curve_placeholder("% evacuado — A"), use_container_width=True)
        with col_b:
            st.markdown("**B: Rutas repartidas por el sistema**")
            st.folium(map_placeholder(), use_container_width=True, height=380)
            st.plotly_chart(curve_placeholder("% evacuado — B"), use_container_width=True)
        st.caption(
            "Placeholder: dos mapas y dos curvas de % evacuado en el tiempo, "
            "con los mismos ejes."
        )


if __name__ == "__main__":
    main()
