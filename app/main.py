"""Interfaz Streamlit: gemelo digital de evacuación."""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
import folium
import plotly.graph_objects as go
from streamlit_folium import st_folium

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.amenaza.cierres import ruta_cierres, cargar_cierres, preparar_cierres
from src.amenaza.llegada import LlegadaFuego
from src.config.escenario import COMPORTAMIENTOS, Escenario, ConfigEscenario, _minutos
from src.gemelo.adapter import (cargar_gemelo, cargar_catalogo, construir_catalogo_simulador,
                                DATA_DIR_CASO, ruta_llegada, ruta_campamentos,
                                agregar_campamentos,
                                llegada_por_sector,
                                minutos_desde_alerta)
from src.simulacion.simulador import control_salida, simular
from src.simulacion.tramos import parse_edge_id
from src.visor.mapa import datos_visor, html_visor
from src.visor.registro import simular_registrado
from src.comparacion import comparar_escenarios, figuras_lado_a_lado
from src.sae import mensajes_por_sector

REPO_ROOT = Path(__file__).resolve().parent.parent

# BBOX de El Olivar / Villa Independencia (lat, lon)
EL_OLIVAR_BBOX = (-33.04, -71.50, -33.02, -71.48)
EL_OLIVAR_CENTER = (-33.03, -71.49)

ESCENARIOS_DISPONIBLES = ["ejemplo_vina_2024", "aluvion_2026"]
# Frentes de la amenaza para el mapa animado (el aluvión no tiene isócronas)
ISOCRONAS_CASO = {'vina_2024': 'insumos/isocronas_2024.geojson', 'incendio_2024': 'insumos/isocronas_2024.geojson'}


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
    bbox = gemelo.get('bbox') if gemelo else None
    if bbox:
        lat_min, lat_max = bbox['lat_min'], bbox['lat_max']
        lon_min, lon_max = bbox['lon_min'], bbox['lon_max']
        center = ((lat_min + lat_max) / 2, (lon_min + lon_max) / 2)
    else:
        lat_min, lon_min, lat_max, lon_max = EL_OLIVAR_BBOX
        center = EL_OLIVAR_CENTER
    m = folium.Map(location=center, zoom_start=14, tiles="OpenStreetMap")

    # Polígono del cerro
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


def _hora_a_min(hora):
    """'HH:MM' → minutos desde medianoche."""
    hh, mm = str(hora).split(':')
    return int(hh) * 60 + int(mm)


def _min_a_hora(min_dia):
    return f"{min_dia // 60:02d}:{min_dia % 60:02d}"


def barrido_alerta(grafos, catalogo_sim, cierres, parametros, inicio, fin, paso, horas=None):
    """Recorre las horas de alerta de inicio a fin inclusive, cada paso minutos.

    Para cada hora corre una simulación con una copia de parametros donde
    hora_alerta es esa hora. Si se pasan 'horas' ({sector: datetime | None}),
    se recalcula llegada_fuego_sector para cada hora. Devuelve [(minutos_del_dia, total_en_riesgo)].
    """
    inicio_min = _hora_a_min(inicio)
    fin_min = _hora_a_min(fin)
    resultados = []
    for hora_min in range(inicio_min, fin_min + 1, paso):
        p = dict(parametros)
        p.pop('llegada_fuego_sector', None)
        hora = _min_a_hora(hora_min)
        p['hora_alerta'] = hora
        if horas is not None:
            p['llegada_fuego_sector'] = minutos_desde_alerta(horas, hora)
        res = simular(grafos, catalogo_sim, cierres, p, semilla=p.get('semilla', 42))
        riesgo = sum(res.get('personas_en_riesgo_por_sector', {}).values())
        resultados.append((hora_min, riesgo))
    return resultados


@st.cache_data
def _barrido_cacheado(_grafos, _catalogo, clave, cierres_json, parametros_json, horas_json,
                      inicio, fin, paso):
    """Barrido con caché: los grafos y el catálogo no se hashean (prefijo _)."""
    cierres = json.loads(cierres_json)
    parametros = json.loads(parametros_json)
    horas = None
    if horas_json:
        horas = {}
        for s, iso in json.loads(horas_json).items():
            horas[s] = datetime.fromisoformat(iso) if iso else None
    return barrido_alerta(_grafos, _catalogo, cierres, parametros, inicio, fin, paso, horas=horas)


def reloj_de_decision(barrido=None, escenario=None):
    """Gráfico de personas en riesgo según hora de alerta."""
    fig = go.Figure()

    inicio = _hora_a_min(escenario.inicio) if escenario else 17 * 60 + 40
    fin = _hora_a_min(escenario.fin) if escenario else 18 * 60 + 40
    hora_alerta = _hora_a_min(escenario.hora_alerta) if escenario else 18 * 60 + 37
    texto_alerta = escenario.hora_alerta if escenario else "18:37"

    if barrido:
        horas = [h for h, _ in barrido]
        riesgo = [r for _, r in barrido]
        fig.add_trace(go.Scatter(
            x=horas, y=riesgo, mode="lines+markers",
            line=dict(color="#d62728", width=2),
            marker=dict(size=6),
            name="Personas en riesgo",
        ))

    fig.add_vline(x=hora_alerta, line_color="#d62728", line_width=2,
                  annotation_text=f"{texto_alerta} (real)", annotation_position="top")
    fig.add_vline(x=18 * 60 + 0, line_color="#1f77b4", line_dash="dash",
                  annotation_text="18:00", annotation_position="top")
    fig.add_vline(x=18 * 60 + 15, line_color="#1f77b4", line_dash="dash",
                  annotation_text="18:15", annotation_position="top")

    tickvals = sorted({t for t in (inicio, fin, hora_alerta, 18 * 60 + 0, 18 * 60 + 15)
                       if inicio <= t <= fin})
    fig.update_layout(
        xaxis=dict(
            title="Hora de alerta",
            range=[inicio, fin],
            tickvals=tickvals,
            ticktext=[_min_a_hora(t) for t in tickvals],
        ),
        yaxis=dict(title="Personas en riesgo"),
        template="plotly_white",
        height=420,
    )
    return fig


def aviso_campamentos(escenario, resultado=None):
    """Aviso fijo si los campamentos no están modelados (P8-L1)."""
    if not escenario.poblacion.get("campamentos_modelados"):
        st.warning(escenario.poblacion["aviso_campamentos"])
    elif resultado is not None:
        st.metric("Personas en riesgo en campamentos",
                  f"{resultado['personas_en_riesgo_campamentos']:.0f}")
    else:
        st.caption("Campamentos modelados: ejecute la simulación para ver su riesgo.")


def _total_personas(resultado):
    return sum(resultado.get('balance_por_sector', {}).values()) or 1.0


def _riesgo(resultado):
    return sum(resultado.get('personas_en_riesgo_por_sector', {}).values())


def cifras_clave(resultado, barrido, escenario):
    """Fila de cifras sobre las pestañas: lo que cambia según la hora de la alerta."""
    total = _total_personas(resultado)
    riesgo = _riesgo(resultado)
    cols = st.columns(4)
    cols[0].metric(f"En riesgo con alerta {escenario.hora_alerta}", f"{riesgo / total:.0%}",
                   f"{riesgo:,.0f} personas".replace(',', '.'), delta_color="off")
    if barrido:
        h_min, r_min = min(barrido, key=lambda x: x[1])
        cols[1].metric(f"Con la mejor alerta ({_min_a_hora(h_min)})", f"{r_min / total:.0%}",
                       f"{(r_min - riesgo) / total:+.0%} vs. {escenario.hora_alerta}", delta_color="inverse")
        limite = (1 - escenario.pct_objetivo) * total
        validas = [h for h, r in barrido if r <= limite]
        cols[2].metric(f"Última alerta para que {escenario.pct_objetivo:.0%} quede a salvo",
                       _min_a_hora(max(validas)) if validas else "ninguna",
                       None if validas else f"ni con alerta a las {escenario.inicio}", delta_color="off")
    cols[3].metric("Población modelada", f"{total:,.0f}".replace(',', '.'))
    st.caption("Personas en riesgo bajo los supuestos del escenario, no víctimas.")


def ruta_asignada_por_sector(resultado, modo='pie'):
    """{sector: ruta_id del catálogo} con la ruta de mayor fracción en el primer plan tras la alerta."""
    plan = next((h for h in resultado.get('convergencia', []) if h['t'] >= 0), None)
    asignacion = {}
    for clave, reparto in (plan or {}).get('asignacion', {}).items():
        sector, m = clave.split('|', 1)
        if m == modo and reparto:
            asignacion[sector] = max(reparto, key=reparto.get).split('@')[0]
    return asignacion, set((plan or {}).get('decision_humana', []))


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

        adelantar_actual = escenario.amenaza.get('adelantar_minutos', 0)
        adelantar_actual = max(-30, min(30, int(adelantar_actual)))
        adelantar = st.slider(
            "Adelantar (+) o atrasar (−) la amenaza, min",
            min_value=-30, max_value=30, step=5, value=adelantar_actual,
        )
        escenario.amenaza['adelantar_minutos'] = adelantar

        # Cierres de la amenaza (la barra lateral va antes que la corrida)
        data_dir = REPO_ROOT / DATA_DIR_CASO.get(escenario.caso, 'data')
        path = ruta_cierres(escenario.caso, data_dir)
        cierres = []
        if path is not None and path.exists():
            try:
                cierres = preparar_cierres(cargar_cierres(path),
                                           escenario.amenaza['adelantar_minutos'],
                                           escenario.amenaza['confianza_minima'])
                st.caption(f"Cierres: {len(cierres)} tramos ({path.name})")
            except Exception as e:
                st.error(f"Error cargando cierres: {e}")
        else:
            st.info("Sin contrato de cierres para este caso: la amenaza no cierra calles en esta corrida.")

        # Campamentos del caso (C4): subsectores con rutas del padre y comportamiento pesimista
        path_campamentos = ruta_campamentos(escenario.caso, data_dir)
        datos_campamentos = None
        if path_campamentos is not None and path_campamentos.exists():
            try:
                datos_campamentos = json.loads(path_campamentos.read_text(encoding='utf-8'))
            except Exception as e:
                st.error(f"Error cargando campamentos: {e}")
                datos_campamentos = None
        if datos_campamentos is not None:
            try:
                gemelo_json = json.loads((data_dir / 'gemelo.json').read_text(encoding='utf-8'))
                sectores_ids = {s['id'] for s in gemelo_json.get('sectores', [])}
            except Exception:
                sectores_ids = set()
            personas_por_sector = datos_campamentos.get('personas_por_sector') or {}
            ignorados = [sid for sid, personas in personas_por_sector.items()
                         if personas > 0 and sid not in sectores_ids]
            modeladas = sum(personas for sid, personas in personas_por_sector.items()
                            if personas > 0 and sid in sectores_ids)
            st.caption(f"Personas en campamentos: {modeladas:,.0f} · "
                       f"comportamiento {escenario.comportamiento.get('campamentos_comportamiento', 'pesimista')}")
            if ignorados:
                st.caption(f"Sectores de C4 que no están en el gemelo: {', '.join(ignorados)}")
            sin_dato = datos_campamentos.get('sin_dato') or []
            if sin_dato:
                st.caption(f"{len(sin_dato)} campamentos sin dato quedan en 0.")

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
        gemelo, G_autos, G_pie = cargar_gemelo(data_dir)
        catalogo = cargar_catalogo(data_dir)
        catalogo_sim = construir_catalogo_simulador(gemelo, catalogo)
        grafos = {'auto': G_autos, 'pie': G_pie}
    except FileNotFoundError:
        st.info(f"Faltan los datos del caso {escenario.caso} en {data_dir}: ver data/README.md")
        gemelo = None
        catalogo = None
        catalogo_sim = None
        grafos = None
    except Exception as e:
        st.error(f"Error cargando datos: {e}")
        gemelo = None
        catalogo = None
        catalogo_sim = None
        grafos = None

    # Campamentos como subsectores: las personas se modelan aparte y el padre no cambia
    if datos_campamentos is not None and gemelo is not None and catalogo_sim is not None:
        catalogo_sim, ignorados = agregar_campamentos(
            catalogo_sim, datos_campamentos.get('personas_por_sector') or {},
            gemelo.get('poblacion', {}).get('fuente'))
        escenario.poblacion['campamentos_modelados'] = True
        ids_nuevos = [sid for sid, s in catalogo_sim['sectores'].items()
                      if isinstance(s, dict) and s.get('campamento')]
        parametros = escenario.parametros_simulacion(subsectores_campamento=ids_nuevos)

    # Raster de llegada del fuego: salida previa a la alerta por distancia al fuego
    raster_path = ruta_llegada(escenario.caso, data_dir)
    horas = None
    if raster_path is not None and raster_path.exists() and gemelo is not None:
        try:
            llegada = LlegadaFuego.cargar(raster_path)
            horas = llegada_por_sector(gemelo, llegada,
                                       escenario.comportamiento['distancia_salida_espontanea_m'])
        except Exception as e:
            st.error(f"Error cargando raster de llegada: {e}")
            horas = None
    if horas is not None:
        parametros['llegada_fuego_sector'] = minutos_desde_alerta(horas, escenario.hora_alerta)
    elif raster_path is None or not raster_path.exists():
        st.caption("Sin raster de llegada del fuego: la salida previa a la alerta es aleatoria (−30 a −5 min).")

    resultado = None
    barrido = None
    barrido_segundos = None
    comparacion = None
    if run and grafos:
        with st.spinner("Ejecutando simulación..."):
            try:
                # misma corrida que simular(), más el estado por minuto para el mapa animado
                resultado = simular_registrado(grafos, catalogo_sim, cierres, parametros, semilla=42)
            except Exception as e:
                st.error(f"Error en la simulación: {e}")
            t_inicio = time.time()
            try:
                parametros_barrido = {k: v for k, v in parametros.items() if k != 'llegada_fuego_sector'}
                horas_json = None
                if horas is not None:
                    horas_json = json.dumps({s: (h.isoformat() if h else None) for s, h in horas.items()},
                                            sort_keys=True)
                barrido = _barrido_cacheado(
                    grafos, catalogo_sim, escenario.caso,
                    json.dumps(cierres, sort_keys=True),
                    json.dumps(parametros_barrido, sort_keys=True),
                    horas_json,
                    escenario.inicio, escenario.fin, _minutos(escenario.paso),
                )
                barrido_segundos = time.time() - t_inicio
            except Exception as e:
                st.error(f"Error en el barrido: {e}")
            try:
                comparacion = comparar_escenarios(grafos, catalogo_sim, cierres, parametros, semilla=42)
            except Exception as e:
                st.error(f"Error en la comparación: {e}")

    if resultado:
        cifras_clave(resultado, barrido, escenario)

    tab_reloj, tab_anim, tab_mapa, tab_sae, tab_lado = st.tabs([
        "Reloj de decisión",
        "Simulación animada",
        "Mapa de convergencia",
        "Mensaje SAE",
        "Escenarios lado a lado",
    ])

    with tab_reloj:
        st.subheader("Personas en riesgo según hora de alerta")
        st.plotly_chart(reloj_de_decision(barrido, escenario), width='stretch')
        if barrido_segundos is not None:
            st.caption(f"Barrido: {barrido_segundos:.1f} s ({len(barrido)} horas)")
            if barrido_segundos > 10:
                st.warning("El barrido tardó más de 10 s: baje cohortes_salida o use un paso "
                           "de barrido mayor (docs/producto.md, tabla de riesgos).")
        if resultado:
            st.caption(
                f"Riesgo total: {sum(resultado.get('personas_en_riesgo_por_sector', {}).values()):.0f} personas · "
                f"Evacuadas: {sum(resultado.get('personas_evacuadas_por_sector', {}).values()):.0f} · "
                f"Tiempo de evacuación: {resultado.get('tiempo_evacuacion', 0):.0f} min"
            )
        elif not barrido:
            st.caption("Ejecute la simulación para llenar el gráfico")
        aviso_campamentos(escenario, resultado)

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
        aviso_campamentos(escenario, resultado)

    with tab_anim:
        if resultado and gemelo and resultado.get('serie'):
            iso_path = REPO_ROOT / ISOCRONAS_CASO.get(escenario.caso, '')
            isocronas = (json.loads(iso_path.read_text(encoding='utf-8'))
                         if escenario.caso in ISOCRONAS_CASO and iso_path.exists() else {})
            datos = datos_visor(gemelo, grafos, resultado, cierres, isocronas, escenario.hora_alerta,
                                titulo=f"{escenario.caso} · alerta {escenario.hora_alerta} · {comportamiento}")
            components.html(html_visor(datos), height=720)
            st.caption("▶ reproduce la evacuación minuto a minuto: frente del fuego, calles cerradas, "
                       "personas en cada tramo y rutas que asigna el sistema.")
        else:
            st.info("Ejecuta la simulación para ver la evacuación minuto a minuto.")

    with tab_sae:
        st.subheader("Mensaje SAE por sector")
        if resultado and gemelo:
            asignacion, decision = ruta_asignada_por_sector(resultado)
            mensajes = mensajes_por_sector(gemelo, catalogo, asignacion)
            for s in gemelo['sectores']:
                texto = mensajes.get(s['id'])
                st.markdown(f"**{s['id']} · {s['nombre']}** · {s['poblacion']:,} personas".replace(',', '.'))
                if texto:
                    st.code(texto, language=None)
                    nota = f"{len(texto)}/90 caracteres"
                    if f"{s['id']}|pie" in decision:
                        nota += " · ninguna ruta asegura el margen: confirmar o decidir refugio"
                    st.caption(nota)
                else:
                    st.warning("Sin ruta: decisión humana (refugio en el lugar u otro destino).")
            st.caption("Ruta a pie asignada por el sistema al momento de la alerta. Esto es lo que "
                       "llegaría al celular si SENAPRED lo confirma.")
        else:
            st.info("Ejecuta la simulación para armar el mensaje de cada sector.")

    with tab_lado:
        st.subheader("Escenarios lado a lado")
        if comparacion:
            fig_a, fig_b = figuras_lado_a_lado(comparacion)
            total = _total_personas(comparacion['a'])
            r_a, r_b = _riesgo(comparacion['a']), _riesgo(comparacion['b'])
            col_a, col_b = st.columns(2)
            with col_a:
                st.metric(f"A: {comparacion['titulos'][0]}", f"{r_a / total:.0%} en riesgo",
                          f"{r_a:,.0f} personas".replace(',', '.'), delta_color="off")
                st.plotly_chart(fig_a, width='stretch')
            with col_b:
                st.metric(f"B: {comparacion['titulos'][1]}", f"{r_b / total:.0%} en riesgo",
                          f"{(r_b - r_a) / total:+.0%} vs. A", delta_color="inverse")
                st.plotly_chart(fig_b, width='stretch')
            st.caption(f"Misma alerta ({escenario.hora_alerta}) y mismos supuestos; solo cambia si la gente "
                       "sigue la ruta que asigna el sistema o toma la más rápida.")
        else:
            st.info("Ejecuta la simulación para comparar.")


if __name__ == "__main__":
    main()
