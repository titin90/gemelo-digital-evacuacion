"""Interfaz Streamlit: gemelo digital de evacuación."""
import sys
from pathlib import Path

import streamlit as st
import folium
import plotly.graph_objects as go
from streamlit_folium import st_folium

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config.escenario import COMPORTAMIENTOS, Escenario, ConfigEscenario
from src.gemelo.adapter import cargar_gemelo, cargar_catalogo, construir_catalogo_simulador
from src.simulacion.simulador import control_salida, simular
from src.simulacion.tramos import parse_edge_id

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


def _margen_txt(m):
    if m is None:
        return 'sin cierre'
    return f'margen {m} min'


def _polilinea_ruta(m, G, tramos, color, weight, tooltip, dash_array=None, opacity=None):
    """Dibuja la ruta sobre los nodos de sus tramos; salta los nodos ausentes."""
    if G is None:
        return
    coords = []
    for e in tramos:
        u, v, _ = parse_edge_id(e)
        for node in (u, v):
            if node in G.nodes:
                c = [G.nodes[node]['y'], G.nodes[node]['x']]
                if not coords or coords[-1] != c:
                    coords.append(c)
    if len(coords) < 2:
        return
    style = dict(color=color, weight=weight, tooltip=tooltip)
    if dash_array:
        style['dash_array'] = dash_array
    if opacity is not None:
        style['opacity'] = opacity
    folium.PolyLine(coords, **style).add_to(m)


def _dibujar_convergencia(m, resultado, grafos, t_min):
    """Rutas asignadas y descartadas del paso elegido, y tramos desbordados."""
    hist = resultado.get('convergencia') or []
    if hist:
        paso = min(hist, key=lambda e: abs(e['t'] - t_min))
        rutas_tramos = resultado.get('rutas_tramos', {})
        margenes = paso.get('margenes', {})
        for clave, reparto in paso.get('asignacion', {}).items():
            if not reparto:
                continue
            sector, modo = clave.split('|', 1)
            for rid, fraccion in reparto.items():
                info = rutas_tramos.get(rid)
                if not info:
                    continue
                m_txt = _margen_txt(margenes.get(rid))
                _polilinea_ruta(m, grafos.get(info['modo']), info['tramos'],
                                color='#2ca02c', weight=2 + 6 * fraccion,
                                tooltip=f"{sector} · {modo} · {fraccion:.0%} · {m_txt}")
        for rid in paso.get('descartadas', []):
            info = rutas_tramos.get(rid)
            if not info:
                continue
            _polilinea_ruta(m, grafos.get(info['modo']), info['tramos'],
                            color='#888888', weight=3, dash_array='6,6',
                            tooltip=f"{rid} descartada")
    # Tramos desbordados: de toda la corrida, no depende del slider
    for d in resultado.get('desbordes_por_tramo', []):
        G = grafos.get(d.get('modo'))
        if G is None or not d.get('tramo'):
            continue
        u, v, _ = parse_edge_id(d['tramo'])
        coords = []
        for node in (u, v):
            if node in G.nodes:
                coords.append([G.nodes[node]['y'], G.nodes[node]['x']])
        if len(coords) < 2:
            continue
        folium.PolyLine(
            coords, color='#d62728', weight=7, opacity=0.6,
            tooltip=f"Cola desbordada: {d['max_personas']:.0f} personas, caben {d['almacenamiento']:.0f}. "
                    "El modelo subestima la congestión aquí.",
        ).add_to(m)


def map_grafo(gemelo, resultado=None, grafos=None, t_min=None):
    """Mapa folium con el grafo, sectores y destinos."""
    m = folium.Map(location=EL_OLIVAR_CENTER, zoom_start=14, tiles="OpenStreetMap")

    # Polígono del cerro
    lat_min, lon_min, lat_max, lon_max = EL_OLIVAR_BBOX
    folium.Rectangle(
        bounds=[[lat_min, lon_min], [lat_max, lon_max]],
        color="#888888",
        fill=False,
        dash_array="6,6",
        tooltip="Polígono del cerro",
    ).add_to(m)

    # Sectores
    for s in gemelo.get('sectores', []):
        centro = s.get('centro', [0, 0])
        folium.Marker(
            location=[centro[0], centro[1]],
            popup=f"{s['id']}: {s['nombre']}",
            icon=folium.Icon(color="blue", icon="home"),
        ).add_to(m)

    # Destinos
    for d in gemelo.get('destinos', []):
        folium.Marker(
            location=[d['lat'], d['lon']],
            popup=f"{d['id']}: {d['nombre']} (cap {d['capacidad']})",
            icon=folium.Icon(color="green", icon="flag"),
        ).add_to(m)

    if resultado and grafos and t_min is not None:
        _dibujar_convergencia(m, resultado, grafos, t_min)

    return m


def reloj_de_decision(resultado=None):
    """Gráfico de personas en riesgo según hora de alerta."""
    fig = go.Figure()

    if resultado:
        # Simulación con barrido de alerta
        horas = list(range(17 * 60 + 40, 18 * 60 + 41, 5))  # 17:40 a 18:40
        riesgo = []
        for hora in horas:
            hora_str = f"{hora // 60:02d}:{hora % 60:02d}"
            # Simulación simple: 0 cierres, solo mostrar el valor base
            riesgo.append(sum(resultado.get('personas_en_riesgo_por_sector', {}).values()) if resultado else 0)

        fig.add_trace(go.Scatter(
            x=horas, y=riesgo, mode="lines+markers",
            line=dict(color="#d62728", width=2),
            marker=dict(size=6),
            name="Personas en riesgo",
        ))

    fig.add_vline(x=18 * 60 + 37, line_color="#d62728", line_width=2,
                  annotation_text="18:37 (real)", annotation_position="top")
    fig.add_vline(x=18 * 60 + 0, line_color="#1f77b4", line_dash="dash",
                  annotation_text="18:00", annotation_position="top")
    fig.add_vline(x=18 * 60 + 15, line_color="#1f77b4", line_dash="dash",
                  annotation_text="18:15", annotation_position="top")

    fig.update_layout(
        xaxis=dict(
            title="Hora de alerta",
            range=[17 * 60 + 40, 18 * 60 + 40],
            tickvals=[17 * 60 + 40, 18 * 60 + 0, 18 * 60 + 15, 18 * 60 + 37, 18 * 60 + 40],
            ticktext=["17:40", "18:00", "18:15", "18:37", "18:40"],
        ),
        yaxis=dict(title="Personas en riesgo"),
        template="plotly_white",
        height=420,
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

        comportamiento = st.selectbox(
            "Comportamiento", COMPORTAMIENTOS, index=COMPORTAMIENTOS.index("base"),
            help="Valores predefinidos en scenarios/comportamiento/. Son convenciones "
                 "del equipo para mostrar el rango, no datos observados.",
        )
        escenario.aplicar_comportamiento(comportamiento)
        c = escenario.comportamiento
        st.caption(
            f"Sale antes {c['pct_sale_antes_alerta']:.0%} · no sale {c['pct_no_sale']:.0%} · "
            f"sigue la ruta {c['pct_obedece']:.0%} · salida t5–t95 "
            f"{c['tiempo_salida_t5_min']}–{c['tiempo_salida_t95_min']} min · "
            f"auto {c['proporcion_auto_pie']:.0%}"
        )

        pct_presentes = st.slider(
            "% de residentes presentes", min_value=0, max_value=100,
            value=int(round(escenario.poblacion.get("pct_presentes", 1.0) * 100)), step=5,
            help="El censo cuenta residentes, no presentes. 100 % es el peor caso.",
        )
        escenario.poblacion["pct_presentes"] = pct_presentes / 100

        parametros = escenario.parametros_simulacion(semilla=42)
        control = control_salida(parametros)
        if not control["cumple"]:
            st.warning(
                f"Control: la mitad de quienes salen con la alerta lo hace a los "
                f"{control['mediana_min']:.0f} min, después del límite de "
                f"{control['limite_min']:.0f} min (Elejalde et al.). La simulación corre igual."
            )
        else:
            st.caption(f"Control OK: mediana de salida {control['mediana_min']:.0f} min "
                       f"(< {control['limite_min']:.0f} min)")

        hora_simulada = st.slider(
            "Hora simulada",
            min_value=0,
            max_value=140,
            value=57,
            step=5,
            format="%d min desde 17:40",
        )
        st.caption(f"Simulación en t = {hora_simulada} min (desde 17:40)")

        run = st.button("Ejecutar simulación", type="primary", width='stretch')

    # Cargar gemelo y catálogo
    try:
        gemelo, G_autos, G_pie = cargar_gemelo()
        catalogo = cargar_catalogo()
        catalogo_sim = construir_catalogo_simulador(gemelo, catalogo)
        grafos = {'auto': G_autos, 'pie': G_pie}
    except Exception as e:
        st.error(f"Error cargando datos: {e}")
        gemelo = None
        catalogo = None
        catalogo_sim = None
        grafos = None

    resultado = None
    if run and grafos:
        with st.spinner("Ejecutando simulación..."):
            try:
                resultado = simular(grafos, catalogo_sim, [], parametros, semilla=42)
            except Exception as e:
                st.error(f"Error en la simulación: {e}")

    tab_reloj, tab_mapa, tab_sae, tab_lado = st.tabs([
        "Reloj de decisión",
        "Mapa de convergencia",
        "Mensaje SAE",
        "Escenarios lado a lado",
    ])

    with tab_reloj:
        st.subheader("Personas en riesgo según hora de alerta")
        st.plotly_chart(reloj_de_decision(resultado), width='stretch')
        if resultado:
            st.caption(
                f"Riesgo total: {sum(resultado.get('personas_en_riesgo_por_sector', {}).values()):.0f} personas · "
                f"Evacuadas: {sum(resultado.get('personas_evacuadas_por_sector', {}).values()):.0f} · "
                f"Tiempo de evacuación: {resultado.get('tiempo_evacuacion', 0):.0f} min"
            )
        else:
            st.caption("Ejecute la simulación para llenar el gráfico")

    with tab_mapa:
        st.subheader("Convergencia y congestión")
        if gemelo:
            hh, mm = escenario.hora_alerta.split(':')
            hora_alerta_min = int(hh) * 60 + int(mm)
            t_min = hora_simulada - (hora_alerta_min - (17 * 60 + 40))
            if t_min < 0:
                t_min = 0
                st.caption("Antes de la alerta: se muestra el plan del minuto 0.")
            st_folium(map_grafo(gemelo, resultado, grafos, t_min),
                      use_container_width=True, height=520,
                      returned_objects=[], key='mapa_convergencia')
            if resultado and resultado.get('desbordes_por_tramo'):
                st.caption(
                    f"{len(resultado['desbordes_por_tramo'])} tramos desbordados. "
                    "El modelo no propaga colas hacia atrás (spillback); ver docs/modelo-matematico.md"
                )
            if resultado and (resultado.get('convergencia') or []):
                hist = resultado['convergencia']
                paso = min(hist, key=lambda e: abs(e['t'] - t_min))
                filas = []
                for clave, reparto in paso.get('asignacion', {}).items():
                    if not reparto:
                        continue
                    sector, modo = clave.split('|', 1)
                    for rid, fraccion in reparto.items():
                        m = paso.get('margenes', {}).get(rid)
                        filas.append({
                            'Sector': sector, 'Modo': modo, 'Ruta': rid,
                            'Fracción': f'{fraccion:.0%}',
                            'Margen (min)': 'sin cierre' if m is None else f'{m:.1f}',
                        })
                for clave in paso.get('decision_humana', []):
                    sector, modo = clave.split('|', 1)
                    filas.append({
                        'Sector': sector, 'Modo': modo,
                        'Ruta': 'Decisión humana: refugio o destino alternativo',
                        'Fracción': '', 'Margen (min)': '',
                    })
                st.dataframe(filas, width='stretch')
        else:
            st.warning("No se pudo cargar el gemelo")
        if resultado:
            st.caption(
                f"Riesgo por sector: " +
                " · ".join(f"{s}: {v:.0f}" for s, v in resultado.get('personas_en_riesgo_por_sector', {}).items())
            )

    with tab_sae:
        st.subheader("Mensaje SAE por sector")
        if resultado:
            for sector_id, riesgo in resultado.get('personas_en_riesgo_por_sector', {}).items():
                st.code(f"EVACUAR SECTOR {sector_id} POR ... HACIA ...", language=None)
        else:
            st.code("EVACUAR SECTOR EL OLIVAR ALTO POR AV. ... HACIA ...", language=None)
        st.caption("Texto de hasta 90 caracteres, sin tildes, armado con la ruta asignada.")

    with tab_lado:
        st.subheader("Escenarios lado a lado")
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("**A: Todos por la ruta más rápida**")
            if gemelo:
                st_folium(map_grafo(gemelo), use_container_width=True, height=380,
                          returned_objects=[], key='mapa_lado_a')
            st.plotly_chart(curve_placeholder("% evacuado — A"), width='stretch')
        with col_b:
            st.markdown("**B: Rutas repartidas por el sistema**")
            if gemelo:
                st_folium(map_grafo(gemelo), use_container_width=True, height=380,
                          returned_objects=[], key='mapa_lado_b')
            st.plotly_chart(curve_placeholder("% evacuado — B"), width='stretch')


if __name__ == "__main__":
    main()
