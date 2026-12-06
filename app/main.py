"""Interfaz Streamlit: gemelo digital de evacuación."""
import json
import sys
import time
from datetime import datetime
from html import escape
from pathlib import Path

import folium
import plotly.graph_objects as go
import streamlit as st
from shapely import wkt
from streamlit_folium import st_folium

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.amenaza.cierres import ruta_cierres, cargar_cierres, preparar_cierres
from src.amenaza.llegada import LlegadaFuego
from src.config.escenario import Escenario, ConfigEscenario, _minutos
from src.gemelo.adapter import (cargar_gemelo, cargar_catalogo, construir_catalogo_simulador,
                                DATA_DIR_CASO, ruta_llegada, ruta_campamentos,
                                agregar_campamentos,
                                llegada_por_sector,
                                minutos_desde_alerta)
from src.simulacion.barrido import barrido
from src.simulacion.simulador import control_salida, simular
from src.simulacion.tramos import parse_edge_id
from src.visor.mapa import COLORES_SECTOR, aluvion_para_visor, datos_visor, html_visor
from src.visor.registro import simular_registrado
from src.comparacion import comparar_escenarios, figuras_lado_a_lado
from src.sae import mensajes_por_sector
from src.kpis import kpis_caso
from src.kpis.indicadores import favorable, formatear, unidad_visible

REPO_ROOT = Path(__file__).resolve().parent.parent
ESTILO = Path(__file__).resolve().parent / 'estilo.css'

ESCENARIOS_DISPONIBLES = ["ejemplo_vina_2024", "aluvion_2026"]
CASOS = {
    'ejemplo_vina_2024': {
        'nombre': 'Incendio de Viña del Mar, 2024',
        'tipo': 'Caso real reconstruido',
        'titulo': 'Incendio forestal en Viña del Mar',
        'lugar': 'El Olivar y Villa Independencia · 2 de febrero de 2024',
        'amenaza': 'el fuego',
        'etiqueta_alerta': 'Alerta real',
        'deteccion': '18:20',
    },
    'aluvion_2026': {
        'nombre': 'Aluvión en Quebrada Honda (hipotético)',
        'tipo': 'Escenario hipotético',
        'titulo': 'Aluvión en Quebrada Honda',
        'lugar': 'San Carlos de Apoquindo, Las Condes',
        'amenaza': 'el aluvión',
        'etiqueta_alerta': 'Alerta del escenario',
    },
}
# Frentes de la amenaza para el mapa animado (el aluvión no tiene isócronas)
ISOCRONAS_CASO = {'vina_2024': 'insumos/isocronas_2024.geojson', 'incendio_2024': 'insumos/isocronas_2024.geojson'}
# Trayectoria del aluvión para dibujar su avance en el mapa animado (la misma de sus cierres)
TRAYECTORIA_CASO = {'aluvion_2026': 'insumos/trayectoria_aluvion.geojson'}

FUENTE = "IBM Plex Sans, system-ui, sans-serif"
C_NAVY, C_EV, C_CA, C_RI, C_MUT = '#1e3a5f', '#15803d', '#d97706', '#b91c1c', '#64748b'
MODO_TXT = {'pie': 'A pie', 'auto': 'Auto'}


def miles(n):
    return f"{n:,.0f}".replace(',', '.')


def pct(x):
    return f"{100 * x:.0f} %"


def load_escenario(nombre):
    try:
        return ConfigEscenario().load(nombre)
    except FileNotFoundError:
        return Escenario(caso=nombre)


@st.cache_resource(show_spinner=False)
def cargar_caso(data_dir):
    gemelo, G_autos, G_pie = cargar_gemelo(data_dir)
    catalogo = cargar_catalogo(data_dir)
    return gemelo, catalogo, construir_catalogo_simulador(gemelo, catalogo), {'auto': G_autos, 'pie': G_pie}


@st.cache_resource(show_spinner=False)
def cargar_llegada(raster_path):
    return LlegadaFuego.cargar(raster_path)


@st.cache_resource(show_spinner=False)
def horas_llegada(raster_path, _gemelo, caso, distancia_m):
    return llegada_por_sector(_gemelo, LlegadaFuego.cargar(raster_path), distancia_m)


# ---------- Mapa de rutas (folium) ----------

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


def _cambios_de_plan(hist):
    """Minutos en que cambia la asignación, con lo que cambió: [(t, [(clave, antes, ahora)])]."""
    cambios, previo = [], None
    for paso in hist:
        actual = {k: tuple(sorted(v)) for k, v in paso.get('asignacion', {}).items()}
        if previo is not None and actual != previo:
            difs = [(k, previo.get(k, ()), actual.get(k, ())) for k in sorted(set(actual) | set(previo))
                    if actual.get(k) != previo.get(k)]
            cambios.append((paso['t'], difs))
        previo = actual
    return cambios


def _minutos_cierre(cierres, hora_alerta):
    """{edge: minutos desde la alerta en que se corta}."""
    out = {}
    for c in cierres:
        cierra = datetime.fromisoformat(c['closes_at'])
        hh, mm = map(int, hora_alerta.split(':'))
        alerta = cierra.replace(hour=hh, minute=mm, second=0, microsecond=0)
        out[c['edge']] = (cierra - alerta).total_seconds() / 60
    return out


def _paso_convergencia(resultado, t_min):
    hist = resultado.get('convergencia') or []
    return min(hist, key=lambda e: abs(e['t'] - t_min)) if hist else None


def mapa_area(gemelo, resultado=None, grafos=None, t_min=None, nombre_ruta=None, cortadas=()):
    """Sectores y destinos; con resultado, además las rutas del plan en t_min y los tramos desbordados."""
    b = gemelo['bbox']
    # centro y zoom fijos: fit_bounds falla si el mapa se dibuja en una pestaña oculta
    m = folium.Map(location=[(b['lat_min'] + b['lat_max']) / 2, (b['lon_min'] + b['lon_max']) / 2],
                   zoom_start=14, tiles=None, control_scale=True)
    folium.TileLayer('OpenStreetMap', opacity=0.55).add_to(m)

    color = {}
    for i, s in enumerate(gemelo.get('sectores', [])):
        color[s['id']] = COLORES_SECTOR[i % len(COLORES_SECTOR)]
        folium.GeoJson(
            wkt.loads(s['polygon']).__geo_interface__,
            style_function=lambda _, c=color[s['id']]: dict(color=c, weight=1.5, fillOpacity=0.07, dashArray='4 4'),
            tooltip=f"{s['nombre']} · {miles(s['poblacion'])} residentes",
        ).add_to(m)

    if resultado and grafos and t_min is not None:
        paso = _paso_convergencia(resultado, t_min)
        rutas_tramos = resultado.get('rutas_tramos', {})
        if paso:
            for rid in paso.get('descartadas', []):
                info = rutas_tramos.get(rid)
                if info:
                    _polilinea_ruta(m, grafos.get(info['modo']), info['tramos'], color='#94a3b8', weight=2.5,
                                    dash_array='6,6', tooltip=f"Descartada: {nombre_ruta(rid)}")
            # a pie: línea ancha y translúcida; en auto: punteada encima, para ver ambas aunque compartan calles
            asignacion = sorted(paso.get('asignacion', {}).items(), key=lambda kv: kv[0].endswith('|auto'))
            for clave, reparto in asignacion:
                sector, modo = clave.split('|', 1)
                auto = modo == 'auto'
                for rid, fraccion in (reparto or {}).items():
                    info = rutas_tramos.get(rid)
                    if info:
                        _polilinea_ruta(m, grafos.get(info['modo']), info['tramos'],
                                        color=color.get(sector, C_NAVY),
                                        weight=(2.5 + 2 * fraccion) if auto else (5 + 5 * fraccion),
                                        opacity=0.95 if auto else 0.45, dash_array='9,7' if auto else None,
                                        tooltip=f"{sector} · {MODO_TXT.get(modo, modo)} · {nombre_ruta(rid)} · {fraccion:.0%}")
        dibujadas = set()
        for edge in cortadas:
            u, v, _ = parse_edge_id(edge)
            if (v, u) in dibujadas:
                continue
            dibujadas.add((u, v))
            G = grafos.get('auto') if u in grafos.get('auto', {}) else grafos.get('pie')
            if G is None or u not in G.nodes or v not in G.nodes:
                continue
            folium.PolyLine([[G.nodes[n]['y'], G.nodes[n]['x']] for n in (u, v)], color='#111827', weight=3,
                            opacity=0.85, dash_array='5,4', tooltip="Calle cortada por la amenaza").add_to(m)
        for d in resultado.get('desbordes_por_tramo', []):
            G = grafos.get(d.get('modo'))
            if G is None or not d.get('tramo'):
                continue
            u, v, _ = parse_edge_id(d['tramo'])
            coords = [[G.nodes[n]['y'], G.nodes[n]['x']] for n in (u, v) if n in G.nodes]
            if len(coords) == 2:
                folium.PolyLine(coords, color=C_RI, weight=8, opacity=0.55,
                                tooltip=f"Cola desbordada: {d['max_personas']:.0f} personas, caben {d['almacenamiento']:.0f}").add_to(m)

    for d in gemelo.get('destinos', []):
        sumidero = d.get('tipo') == 'sumidero'
        folium.CircleMarker(
            [d['lat'], d['lon']], radius=5 if sumidero else 7, weight=2, color='#ffffff',
            fill=True, fill_color='#475569' if sumidero else C_EV, fill_opacity=1,
            tooltip=d['nombre'] + ('' if sumidero else f" · capacidad {miles(d.get('capacidad') or 0)}"),
        ).add_to(m)
    return m


def leyenda_rutas():
    st.markdown(
        '<div class="leyenda">'
        '<span><i style="background:#2563eb;height:8px;opacity:.45"></i>Ruta a pie (color del sector)</span>'
        '<span><i style="background:repeating-linear-gradient(90deg,#2563eb 0 9px,transparent 9px 16px);height:3px"></i>Ruta en auto</span>'
        '<span><i style="background:repeating-linear-gradient(90deg,#94a3b8 0 6px,transparent 6px 10px)"></i>Ruta descartada por falta de margen</span>'
        '<span><i style="background:repeating-linear-gradient(90deg,#111827 0 5px,transparent 5px 9px)"></i>Calle cortada en ese minuto</span>'
        f'<span><i style="background:{C_RI};opacity:.6;height:7px"></i>Tramo con cola desbordada</span>'
        f'<span><i class="punto" style="background:{C_EV}"></i>Punto de encuentro</span>'
        '<span><i class="punto" style="background:#475569;width:9px;height:9px"></i>Salida del área</span>'
        '</div>', unsafe_allow_html=True)


# ---------- Barrido de horas de alerta ----------

def _hora_a_min(hora):
    """'HH:MM' → minutos desde medianoche."""
    hh, mm = str(hora).split(':')
    return int(hh) * 60 + int(mm)


def _min_a_hora(min_dia):
    return f"{min_dia // 60:02d}:{min_dia % 60:02d}"


RUTAS_VISOR = {'sistema': 'Rutas del sistema', 'propia': 'Por su cuenta'}


def simular_variante(grafos, catalogo_sim, cierres, parametros, horas, hora, rutas):
    """La misma simulación con otra hora de alerta y/o sin plan (todos por su ruta más rápida)."""
    p = dict(parametros)
    p.pop('llegada_fuego_sector', None)
    p['hora_alerta'] = hora
    if horas is not None:
        p['llegada_fuego_sector'] = minutos_desde_alerta(horas, hora)
    if rutas == 'propia':
        p['pct_obedece'] = 0.0
    return simular_registrado(grafos, catalogo_sim, cierres, p, semilla=42)


def barrido_alerta(grafos, catalogo_sim, cierres, parametros, inicio, fin, paso, horas=None):
    """Recorre las horas de alerta de inicio a fin inclusive, cada paso minutos.

    Para cada hora corre una simulación con una copia de parametros donde
    hora_alerta es esa hora. Si se pasan 'horas' ({sector: datetime | None}),
    se recalcula llegada_fuego_sector para cada hora. Devuelve [(minutos_del_dia, total_en_riesgo)].
    """
    horas_alerta = [_min_a_hora(m) for m in range(_hora_a_min(inicio), _hora_a_min(fin) + 1, paso)]
    return barrido(grafos, catalogo_sim, cierres, parametros, horas_alerta,
                   horas_llegada=horas, simular_fn=simular)


@st.cache_data(show_spinner=False)
def _barrido_cacheado(_grafos, _catalogo, clave, cierres_json, parametros_json, horas_json,
                      inicio, fin, paso):
    """Barrido con caché: los grafos y el catálogo no se hashean (prefijo _)."""
    horas = None
    if horas_json:
        horas = {s: (datetime.fromisoformat(iso) if iso else None) for s, iso in json.loads(horas_json).items()}
    return barrido_alerta(_grafos, _catalogo, json.loads(cierres_json), json.loads(parametros_json),
                          inicio, fin, paso, horas=horas)


# ---------- Gráficos ----------

def _estilo(fig, altura):
    fig.update_layout(
        template='plotly_white', height=altura, separators=',.',
        font=dict(family=FUENTE, size=13, color='#0f172a'),
        margin=dict(l=10, r=10, t=36, b=10), hoverlabel=dict(font_family=FUENTE),
        legend=dict(orientation='h', y=-0.2, x=0),
    )
    fig.update_xaxes(gridcolor='#eef1f5', linecolor='#cbd5e1', zeroline=False)
    fig.update_yaxes(gridcolor='#eef1f5', linecolor='#cbd5e1', zeroline=False)
    return fig


def grafico_comparacion(barrido_a, barrido_b, escenario, total, pct_obedece):
    """% en riesgo por hora de alerta: cada uno por la más rápida contra las rutas del sistema."""
    inicio, fin = _hora_a_min(escenario.inicio), _hora_a_min(escenario.fin)
    fig = go.Figure()
    for serie, nombre, color, dash in ((barrido_a, 'Cada uno por la ruta más rápida', C_RI, 'dot'),
                                      (barrido_b, f'Rutas del sistema (las sigue el {pct(pct_obedece)})', C_NAVY, None)):
        fig.add_trace(go.Scatter(
            x=[h for h, _ in serie], y=[100 * r / total for _, r in serie], name=nombre,
            mode='lines+markers', line=dict(color=color, width=2.5, dash=dash), marker=dict(size=6, color=color),
            customdata=[[_min_a_hora(h), miles(r)] for h, r in serie],
            hovertemplate=f'{nombre}<br>Alerta a las %{{customdata[0]}}: <b>%{{y:.0f}} %</b> '
                          '(%{customdata[1]} personas)<extra></extra>'))
    fig.add_vline(x=_hora_a_min(escenario.hora_alerta), line_color=C_MUT, line_width=1, line_dash='dash')
    ticks = list(range(inicio, fin + 1, 10))
    fig.update_xaxes(title='Hora de emisión de la alerta', range=[inicio - 2, fin + 2],
                     tickvals=ticks, ticktext=[_min_a_hora(t) for t in ticks])
    fig.update_yaxes(title='Población en riesgo', range=[0, 100], ticksuffix=' %')
    return _estilo(fig, 380)


def encabezado(info, gemelo, escenario, campamentos=0):
    datos = ''
    if gemelo:
        puntos = sum(1 for d in gemelo['destinos'] if d.get('tipo') != 'sumidero')
        residentes = sum(s['poblacion'] for s in gemelo['sectores'])
        etiqueta_pob = 'Residentes (Censo 2017)'
        if campamentos:
            residentes += campamentos
            etiqueta_pob = f'Residentes (censo y {miles(campamentos)} en campamentos)'
        for etiqueta, valor in ((etiqueta_pob, miles(residentes)),
                                ('Sectores de evacuación', len(gemelo['sectores'])),
                                ('Puntos de encuentro', puntos),
                                (info['etiqueta_alerta'], escenario.hora_alerta)):
            datos += f'<div>{etiqueta}<b>{valor}</b></div>'
    st.markdown(
        f'<div class="cab"><span class="cab-tipo">{info["tipo"]}</span>'
        f'<h1>{info["titulo"]}</h1><p>{info["lugar"]}</p>'
        f'<div class="cab-datos">{datos}</div></div>', unsafe_allow_html=True)


def estado_inicial(gemelo, amenaza):
    st.markdown(
        '<div class="pasos">'
        '<div><span>Paso 1</span><b>Define el escenario</b>Elige el caso y ajusta los supuestos en el panel '
        'izquierdo: cómo reacciona la población, cuántos residentes están en casa y cuándo llega la amenaza.</div>'
        f'<div><span>Paso 2</span><b>Simula la evacuación</b>El modelo mueve a cada residente por la red de calles '
        f'real, hacia los puntos de encuentro, mientras {amenaza} avanza y cierra calles.</div>'
        '<div><span>Paso 3</span><b>Decide con los resultados</b>Cuánto mejoran las rutas del sistema la evacuación '
        'frente a que cada uno salga por su cuenta, qué ruta asignar a cada sector y el mensaje SAE listo.</div>'
        '</div>', unsafe_allow_html=True)
    if gemelo:
        st.markdown('<p class="intro">Área de estudio: sectores de evacuación y puntos de encuentro.</p>',
                    unsafe_allow_html=True)
        st_folium(mapa_area(gemelo), use_container_width=True, height=460, returned_objects=[], key='mapa_inicio')


def _riesgo(resultado):
    return sum(resultado.get('personas_en_riesgo_por_sector', {}).values())


def _total(resultado):
    return sum(resultado.get('balance_por_sector', {}).values()) or 1.0


def ruta_asignada_por_sector(resultado, modo='pie'):
    """{sector: ruta_id del catálogo} con la ruta de mayor fracción en el primer plan tras la alerta."""
    plan = next((h for h in resultado.get('convergencia', []) if h['t'] >= 0), None)
    asignacion = {}
    for clave, reparto in (plan or {}).get('asignacion', {}).items():
        sector, m = clave.split('|', 1)
        if m == modo and reparto:
            asignacion[sector] = max(reparto, key=reparto.get).split('@')[0]
    return asignacion, set((plan or {}).get('decision_humana', []))


def _tarjeta(etiqueta, valor, detalle, tono):
    return (f'<div class="kpi kpi-{tono}"><div class="kpi-label">{etiqueta}</div>'
            f'<div class="kpi-valor">{valor}</div><div class="kpi-detalle">{detalle}</div></div>')


def _peor_cola(res):
    return max((res.get('colas_por_tramo') or {}).values(), default=0)


def conclusion(resultado, comparacion, barrido, barrido_a, escenario, gemelo):
    """Lo que aportan las rutas del sistema frente a que cada uno salga por su cuenta."""
    total, riesgo = _total(resultado), _riesgo(resultado)
    hora = escenario.hora_alerta
    tarjetas = []
    if comparacion:
        sin = comparacion['a']
        r_sin, cola_sin, cola = _riesgo(sin), _peor_cola(sin), _peor_cola(resultado)
        menos = r_sin - riesgo
        frase = (f"Con la alerta de las <b>{hora}</b>, las rutas del sistema dejan a <b>{miles(abs(menos))} personas "
                 f"{'menos' if menos >= 0 else 'más'} en riesgo</b> que si cada uno sale por su cuenta "
                 f"({pct(r_sin / total)} → {pct(riesgo / total)} en riesgo)")
        if cola_sin > 0 and cola < cola_sin:
            frase += f" y bajan la peor cola en una calle de {miles(cola_sin)} a {miles(cola)} personas"
        frase += "."
        tarjetas += [
            _tarjeta(f"En riesgo si cada uno sale por su cuenta ({hora})", pct(r_sin / total),
                     f"{miles(r_sin)} de {miles(total)} personas", 'riesgo'),
            _tarjeta(f"En riesgo con las rutas del sistema ({hora})", pct(riesgo / total),
                     f"{miles(abs(menos))} personas {'menos' if menos >= 0 else 'más'}",
                     'bien' if menos > 0 else 'aviso'),
            _tarjeta("Peor cola en una calle", miles(cola),
                     (f"{pct(1 - cola / cola_sin)} menos que por su cuenta ({miles(cola_sin)})"
                      if cola_sin and cola < cola_sin else f"por su cuenta: {miles(cola_sin)}"),
                     'bien' if cola < cola_sin else 'aviso'),
        ]
    else:
        frase = f"Con la alerta de las <b>{hora}</b>, el <b>{pct(riesgo / total)}</b> de la población queda en riesgo."
    if barrido and barrido_a:
        # la hora en que las rutas más aportan frente a salir por su cuenta
        sin_por_hora = dict(barrido_a)
        h_mejor, r_mejor = max(((h, r) for h, r in barrido if h in sin_por_hora),
                               key=lambda x: (sin_por_hora[x[0]] - x[1], -x[0]))
        r_mejor_sin = sin_por_hora[h_mejor]
        if r_mejor_sin - r_mejor >= 0.01 * total:
            frase += (f" Con la alerta a las <b>{_min_a_hora(h_mejor)}</b>, las rutas bajan el riesgo de "
                      f"{pct(r_mejor_sin / total)} a <b>{pct(r_mejor / total)}</b>.")
            tarjetas.append(_tarjeta(f"Rutas del sistema y alerta a las {_min_a_hora(h_mejor)}",
                                     pct(r_mejor / total), f"por su cuenta: {pct(r_mejor_sin / total)}", 'bien'))
    if escenario.poblacion.get('campamentos_modelados'):
        en_camp = resultado.get('personas_en_riesgo_campamentos', 0)
        tarjetas.append(_tarjeta("En riesgo en campamentos", miles(en_camp),
                                 f"de {miles(riesgo)} personas en riesgo", 'riesgo' if en_camp else 'bien'))
    _, decision = ruta_asignada_por_sector(resultado)
    n_sin = sum(1 for s in gemelo['sectores'] if f"{s['id']}|pie" in decision)
    tarjetas.append(_tarjeta("Sectores sin ruta con margen seguro", f"{n_sin} de {len(gemelo['sectores'])}",
                             "requieren confirmar ruta o refugio" if n_sin else "todas las rutas con margen",
                             'aviso' if n_sin else 'bien'))
    st.markdown(f'<p class="lectura">{frase}</p><div class="kpis">{"".join(tarjetas)}</div>',
                unsafe_allow_html=True)


def tabla_sectores(resultado, gemelo, sin_rutas=None):
    nombres = {s['id']: s['nombre'] for s in gemelo['sectores']}
    balance = resultado.get('balance_por_sector', {})
    ri = resultado.get('personas_en_riesgo_por_sector', {})
    ri_sin = (sin_rutas or {}).get('personas_en_riesgo_por_sector', {})
    ids = [s['id'] for s in gemelo['sectores']] + [
        sid for sid in balance if sid not in nombres and sid.endswith('-campamento')]
    filas = []
    for sid in ids:
        n = balance.get(sid, 0) or 0
        nombre = nombres.get(sid) or f"{nombres.get(sid[:-len('-campamento')], sid)} (campamento)"
        fila = {'Sector': nombre, 'Personas': miles(n)}
        if sin_rutas:
            fila['En riesgo por su cuenta'] = 100 * ri_sin.get(sid, 0) / n if n else 0
        fila['En riesgo con rutas'] = 100 * ri.get(sid, 0) / n if n else 0
        if sin_rutas:
            fila['Personas que salvan las rutas'] = miles(ri_sin.get(sid, 0) - ri.get(sid, 0))
        filas.append(fila)
    barra = st.column_config.ProgressColumn(format='%.0f %%', min_value=0, max_value=100)
    st.dataframe(filas, hide_index=True, width='stretch',
                 column_config={'En riesgo por su cuenta': barra, 'En riesgo con rutas': barra})

def nombres_de_rutas(gemelo, catalogo):
    destinos = {d['id']: d['nombre'] for d in gemelo['destinos']}
    rutas = {r['id']: r for modo in catalogo.get('modos', {}).values() for r in modo}

    def nombre(rid):
        r = rutas.get(rid.split('@')[0])
        if not r:
            return rid
        tipo = '' if r.get('tipo') in (None, 'principal') else \
            ' (' + r['tipo'].replace('alternativa', 'alternativa ').strip() + ')'
        return destinos.get(r.get('destino'), r.get('destino')) + tipo
    return nombre, rutas


def _margen_txt(m):
    if m is None:
        return 'Sin cierre en la ruta'
    if m <= -9999:
        return 'Cortada'
    if m < 0:
        return f'Se corta {abs(m):.0f} min antes'
    return f'{m:.0f} min'


def tabla_plan(paso, gemelo, nombre_ruta, umbral):
    nombre_sector = {s['id']: s['nombre'] for s in gemelo['sectores']}
    filas = []
    for clave, reparto in paso.get('asignacion', {}).items():
        sector, modo = clave.split('|', 1)
        sin_margen = clave in paso.get('decision_humana', [])
        for rid, fraccion in (reparto or {}).items():
            m = paso.get('margenes', {}).get(rid)
            filas.append({'Sector': nombre_sector.get(sector, sector), 'Modo': MODO_TXT.get(modo, modo),
                          'Destino': nombre_ruta(rid), 'Reparto': f'{fraccion:.0%}', 'Margen al cierre': _margen_txt(m),
                          'Estado': 'Confirmar: bajo el margen mínimo' if sin_margen else 'Con margen'})
    for clave in paso.get('decision_humana', []):
        sector, modo = clave.split('|', 1)
        if not paso.get('asignacion', {}).get(clave):
            filas.append({'Sector': nombre_sector.get(sector, sector), 'Modo': MODO_TXT.get(modo, modo),
                          'Destino': '—', 'Reparto': '', 'Margen al cierre': '',
                          'Estado': 'Decisión humana: refugio o destino alternativo'})
    orden = list(nombre_sector.values())
    filas.sort(key=lambda f: (orden.index(f['Sector']) if f['Sector'] in orden else 99, f['Modo'] != 'A pie'))
    st.dataframe(filas, hide_index=True, width='stretch')
    st.caption(f"Margen al cierre: minutos entre que pasa el último evacuado y que la amenaza corta la ruta. "
               f"Mínimo exigido: {umbral} min.")


def mensajes_sae(resultado, gemelo, catalogo, rutas):
    asignacion, decision = ruta_asignada_por_sector(resultado)
    mensajes = mensajes_por_sector(gemelo, catalogo, asignacion)
    cols = st.columns(2)
    for i, s in enumerate(gemelo['sectores']):
        texto = mensajes.get(s['id'])
        ruta = rutas.get(asignacion.get(s['id'], ''))
        if not texto:
            etiqueta = '<span class="etiqueta riesgo">Decisión humana</span>'
            cuerpo = '<div class="sae-texto">Sin ruta disponible: definir refugio en el lugar u otro destino.</div>'
            pie = ''
        else:
            etiqueta = ('<span class="etiqueta aviso">Confirmar antes de enviar</span>'
                        if f"{s['id']}|pie" in decision else '<span class="etiqueta ok">Ruta con margen</span>')
            cuerpo = f'<div class="sae-texto">{escape(texto)}</div>'
            largo = f"Ruta a pie de {ruta['largo_m'] / 1000:.1f} km".replace('.', ',') if ruta and ruta.get('largo_m') else ''
            pie = f'<div class="sae-pie"><span>{largo}</span><span>{len(texto)} / 90 caracteres</span></div>'
        with cols[i % 2]:
            st.markdown(
                f'<div class="sae"><div class="sae-cab"><div><b>{escape(s["nombre"])}</b><br>'
                f'<span>{miles(s["poblacion"])} residentes</span></div>{etiqueta}</div>{cuerpo}{pie}</div>',
                unsafe_allow_html=True)


def tab_kpis(corrida, escenario, info, gemelo, catalogo):
    resultado = corrida['resultado']
    base = (corrida.get('comparacion') or {}).get('a')
    if base is None or not corrida.get('barrido_a'):
        st.info("Simula el escenario para calcular los KPIs.")
        return
    asignacion, decision = ruta_asignada_por_sector(resultado)
    sectores = gemelo['sectores']
    sin_ruta = sum(1 for s in sectores if f"{s['id']}|pie" in decision or s['id'] not in asignacion)
    mensajes = mensajes_por_sector(gemelo, catalogo, asignacion)
    largo_sae = {sid: (len(m) if m else 999) for sid, m in mensajes.items()}

    kpis = kpis_caso(resultado, base, corrida['barrido'], corrida['barrido_a'], escenario.hora_alerta,
                     pct_objetivo=escenario.pct_objetivo,
                     hora_deteccion=info.get('deteccion'),
                     segundos_corrida=corrida.get('segundos'),
                     sectores_sin_ruta=sin_ruta, n_sectores=len(sectores), largo_sae=largo_sae)

    k0 = next((k for k in kpis if k and k['id'] == 'K0'), None)
    if k0:
        st.markdown(f'<p class="lectura">{escape(k0["lectura"])}</p>', unsafe_allow_html=True)

    for dimension in ('Impacto', 'Decisión', 'Eficiencia', 'Operación'):
        filas = [k for k in kpis if k and k['dimension'] == dimension]
        if not filas:
            continue
        st.markdown(f'<p class="paso">{dimension}</p>', unsafe_allow_html=True)
        tabla = []
        for k in filas:
            valor = formatear(k['valor'], k['unidad'])
            if k['valor'] is not None:
                valor = f"{valor} {unidad_visible(k['unidad'])}".strip()
            tabla.append({'KPI': k['id'],
                          'Indicador': k['nombre'],
                          'Valor': valor,
                          'Línea base': formatear(k['base'], k['unidad_ref']),
                          'Sistema': formatear(k['sistema'], k['unidad_ref']),
                          '¿Aporta?': {True: 'Sí', False: 'No', None: '—'}[favorable(k)],
                          'Lectura': k['lectura']})
        st.dataframe(tabla, hide_index=True, width='stretch')

    st.caption("Línea base: cada persona sale por su ruta más rápida, sin plan. Cifras en personas en riesgo bajo los "
               "supuestos declarados, no vidas salvadas. La robustez entre perfiles de comportamiento (K17) se calcula "
               "con scripts/kpis.py.")
    st.download_button("Descargar KPIs (JSON)", json.dumps(kpis, ensure_ascii=False, indent=2),
                       file_name=f"kpis_{escenario.caso}.json", mime='application/json')


def limitaciones(escenario, corrida):
    items = ["Las cifras son personas en riesgo bajo los supuestos del escenario, no víctimas.",
             "Los valores de partida de los supuestos son una convención del equipo, no datos observados: "
             "conviene probar el rango."]
    if not escenario.poblacion.get('campamentos_modelados'):
        items.append(escenario.poblacion.get('aviso_campamentos', 'No incluye campamentos.'))
    if corrida:
        desbordes = corrida['resultado'].get('desbordes_por_tramo') or []
        if desbordes:
            items.append(f"En {len(desbordes)} tramos la cola supera lo que cabe en la calle. El modelo no propaga "
                         "colas hacia atrás, así que ahí subestima la congestión.")
        items.append(f"Simulación calculada en {corrida['segundos']:.0f} s "
                     f"({len(corrida['barrido'] or [])} horas de alerta evaluadas).")
    st.markdown('<div class="limites"><b>Alcance y limitaciones</b><ul>' +
                ''.join(f'<li>{escape(t)}</li>' for t in items) + '</ul></div>', unsafe_allow_html=True)


# ---------- Página ----------

SUPUESTOS = [
    # clave, etiqueta, mínimo, máximo, paso, ayuda
    ('pct_sale_antes_alerta', "Salen antes de la alerta", 0, 60, 5,
     "Se van por su cuenta cuando ven la amenaza cerca, sin esperar la alerta."),
    ('pct_no_sale', "No evacúan", 0, 40, 1, "Se quedan en su casa aunque llegue la alerta."),
    ('pct_obedece', "Siguen la ruta asignada", 0, 100, 5,
     "El resto toma la ruta más rápida desde su casa, sin mirar el plan."),
    ('proporcion_auto_pie', "Evacúan en auto", 0, 100, 5, "El resto evacúa a pie."),
]


def _restablecer_supuestos():
    for k in [k for k in st.session_state if str(k).startswith('sup_')]:
        del st.session_state[k]


def editar_supuestos(escenario):
    """Supuestos de comportamiento editables; parten de los valores base del equipo."""
    c = escenario.comportamiento
    valores = {}
    for clave, etiqueta, lo, hi, paso_, ayuda in SUPUESTOS:
        v = st.slider(etiqueta, lo, hi, int(round(c[clave] * 100)), step=paso_, format="%d %%",
                      help=ayuda, key=f'sup_{clave}')
        valores[clave] = v / 100
    t5, t95 = st.slider("Demoran en salir tras la alerta", 0, 120,
                        (int(c['tiempo_salida_t5_min']), int(c['tiempo_salida_t95_min'])), step=5, format="%d min",
                        help="Entre estos minutos sale el 90 % de quienes evacúan (del 5 % al 95 %).",
                        key='sup_demora')
    valores.update(tiempo_salida_t5_min=t5, tiempo_salida_t95_min=max(t95, t5 + 1))
    valores['distancia_salida_espontanea_m'] = st.slider(
        "Salen solos con la amenaza a", 250, 3000, int(c['distancia_salida_espontanea_m']), step=250,
        format="%d m", help="Quienes salen antes de la alerta lo hacen cuando la amenaza está a esta distancia "
                            "de su sector.", key='sup_distancia')
    with st.expander("Plan de rutas"):
        umbral = st.slider("Margen mínimo de una ruta", 0, 30,
                           int(escenario.convergencia.get('umbral_margen_min', 10)), step=1, format="%d min",
                           help="Minutos que deben sobrar entre que pasa el último evacuado y la amenaza corta "
                                "la ruta. Bajo este margen, el sector queda para decisión humana.",
                           key='sup_umbral')
        rutas_plan = st.slider("Rutas por sector", 1, 5, int(escenario.convergencia.get('rutas_plan', 3)),
                               help="Cuántas rutas puede repartir el sistema dentro de un mismo sector.",
                               key='sup_rutas_plan')
    escenario.comportamiento.update(valores)
    escenario.convergencia.update(umbral_margen_min=umbral, rutas_plan=rutas_plan)
    return {**valores, 'umbral_margen_min': umbral, 'rutas_plan': rutas_plan}


def main():
    st.set_page_config(page_title="Gemelo digital de evacuación", layout="wide",
                       initial_sidebar_state="expanded")
    st.html(f"<style>{ESTILO.read_text(encoding='utf-8')}</style>")

    with st.sidebar:
        st.markdown('<p class="marca">Gemelo digital de evacuación</p>'
                    '<p class="marca-sub">Apoyo a la decisión de alerta y rutas</p>', unsafe_allow_html=True)
        st.markdown('<p class="paso primero">1 · Caso</p>', unsafe_allow_html=True)
        escenario_nombre = st.selectbox("Caso", ESCENARIOS_DISPONIBLES, label_visibility='collapsed',
                                        format_func=lambda k: CASOS.get(k, {}).get('nombre', k))
        escenario = load_escenario(escenario_nombre)
        info = CASOS.get(escenario_nombre, {**CASOS['ejemplo_vina_2024'], 'titulo': escenario.caso})

        st.markdown('<p class="paso">2 · Supuestos</p>', unsafe_allow_html=True)
        escenario.aplicar_comportamiento('base')  # valores de partida
        supuestos = editar_supuestos(escenario)

        pct_presentes = st.slider(
            "Residentes en su vivienda", min_value=0, max_value=100, step=5, format="%d %%",
            value=int(round(escenario.poblacion.get("pct_presentes", 1.0) * 100)),
            help="El censo cuenta residentes, no presentes. 100 % es el peor caso.", key='sup_presentes')
        escenario.poblacion["pct_presentes"] = pct_presentes / 100

        adelantar = st.slider(
            "Llegada de la amenaza", min_value=-30, max_value=30, step=5, format="%+d min",
            value=max(-30, min(30, int(escenario.amenaza.get('adelantar_minutos', 0)))),
            help="Positivo: la amenaza llega antes de lo registrado. Negativo: llega después.", key='sup_adelantar')
        escenario.amenaza['adelantar_minutos'] = adelantar
        st.button("Restablecer valores", type='tertiary', on_click=_restablecer_supuestos)

        st.markdown('<p class="paso">3 · Simulación</p>', unsafe_allow_html=True)
        run = st.button("Simular escenario", type="primary", width='stretch')

        data_dir = REPO_ROOT / DATA_DIR_CASO.get(escenario.caso, 'data')
        path = ruta_cierres(escenario.caso, data_dir)
        cierres, notas_datos = [], []
        if path is not None and path.exists():
            try:
                cierres = preparar_cierres(cargar_cierres(path), escenario.amenaza['adelantar_minutos'],
                                           escenario.amenaza['confianza_minima'])
                notas_datos.append(f"Calles que cierra la amenaza: {miles(len(cierres))} tramos ({path.name}).")
            except Exception as e:
                st.error(f"Error cargando cierres: {e}")
        else:
            notas_datos.append("Sin cierres de calles para este caso: la amenaza no corta rutas.")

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
            notas_datos.append(f"Campamentos: {miles(modeladas)} personas, con el perfil "
                               f"{escenario.comportamiento.get('campamentos_comportamiento', 'pesimista')}.")
            if ignorados:
                notas_datos.append(f"Sectores de campamentos que no están en el gemelo: {', '.join(ignorados)}.")
            sin_dato = datos_campamentos.get('sin_dato') or []
            if sin_dato:
                notas_datos.append(f"{len(sin_dato)} campamentos sin dato de población quedan en 0.")

        parametros = escenario.parametros_simulacion(semilla=42)
        control = control_salida(parametros)
        if not control["cumple"]:
            st.warning(f"La mitad de quienes salen con la alerta lo hace a los {control['mediana_min']:.0f} min, "
                       f"sobre el límite de {control['limite_min']:.0f} min (Elejalde et al.). "
                       "La simulación corre igual.")
        else:
            notas_datos.append(f"Control de salida: mediana {control['mediana_min']:.0f} min "
                               f"(límite {control['limite_min']:.0f} min).")

    try:
        gemelo, catalogo, catalogo_sim, grafos = cargar_caso(str(data_dir))
    except FileNotFoundError:
        gemelo = catalogo = catalogo_sim = grafos = None
        st.error(f"Faltan los datos del caso en {data_dir}. Ver data/README.md.")
    except Exception as e:
        gemelo = catalogo = catalogo_sim = grafos = None
        st.error(f"Error cargando datos: {e}")

    # Campamentos como subsectores: las personas se modelan aparte y el padre no cambia
    if datos_campamentos is not None and gemelo is not None and catalogo_sim is not None:
        catalogo_sim, ignorados = agregar_campamentos(
            catalogo_sim, datos_campamentos.get('personas_por_sector') or {},
            gemelo.get('poblacion', {}).get('fuente'))
        escenario.poblacion['campamentos_modelados'] = True
        ids_nuevos = [sid for sid, s in catalogo_sim['sectores'].items()
                      if isinstance(s, dict) and s.get('campamento')]
        parametros = escenario.parametros_simulacion(subsectores_campamento=ids_nuevos)

    raster_path = ruta_llegada(escenario.caso, data_dir)
    horas = None
    if raster_path is not None and raster_path.exists() and gemelo is not None:
        try:
            horas = horas_llegada(str(raster_path), gemelo, escenario.caso,
                                  escenario.comportamiento['distancia_salida_espontanea_m'])
            notas_datos.append("Salida previa a la alerta: cuando la amenaza queda a "
                               f"{miles(escenario.comportamiento['distancia_salida_espontanea_m'])} m del sector.")
        except Exception as e:
            st.error(f"Error cargando el raster de llegada: {e}")
    if horas is not None:
        parametros['llegada_fuego_sector'] = minutos_desde_alerta(horas, escenario.hora_alerta)
    else:
        notas_datos.append("Sin raster de llegada: la salida previa a la alerta es aleatoria (−30 a −5 min).")

    with st.sidebar:
        with st.expander("Datos del caso"):
            for n in notas_datos:
                st.caption(n)

    campamentos = 0
    if datos_campamentos is not None and gemelo is not None:
        ids = {s['id'] for s in gemelo['sectores']}
        campamentos = sum(n for sid, n in (datos_campamentos.get('personas_por_sector') or {}).items()
                          if n > 0 and sid in ids)
    encabezado(info, gemelo, escenario, campamentos)

    firma = json.dumps([escenario_nombre, supuestos, pct_presentes, adelantar], sort_keys=True)
    if run and grafos:
        t0 = time.time()
        try:
            with st.status("Simulando la evacuación…", expanded=False) as estado:
                st.write(f"Evacuación con la alerta de las {escenario.hora_alerta}")
                resultado = simular_registrado(grafos, catalogo_sim, cierres, parametros, semilla=42)
                st.write("Riesgo para cada hora de alerta posible")
                parametros_barrido = {k: v for k, v in parametros.items() if k != 'llegada_fuego_sector'}
                horas_json = None if horas is None else json.dumps(
                    {s: (h.isoformat() if h else None) for s, h in horas.items()}, sort_keys=True)
                barrido = _barrido_cacheado(grafos, catalogo_sim, escenario.caso, json.dumps(cierres, sort_keys=True),
                                            json.dumps(parametros_barrido, sort_keys=True), horas_json,
                                            escenario.inicio, escenario.fin, _minutos(escenario.paso))
                st.write("Comparación con la ruta más rápida")
                barrido_a = _barrido_cacheado(grafos, catalogo_sim, escenario.caso, json.dumps(cierres, sort_keys=True),
                                              json.dumps({**parametros_barrido, 'pct_obedece': 0.0}, sort_keys=True),
                                              horas_json, escenario.inicio, escenario.fin, _minutos(escenario.paso))
                comparacion = comparar_escenarios(grafos, catalogo_sim, cierres, parametros, semilla=42)
                estado.update(label=f"Simulación lista ({time.time() - t0:.0f} s)", state='complete')
            st.session_state['corrida'] = dict(
                firma=firma, caso=escenario_nombre, resultado=resultado, parametros=parametros, horas=horas,
                barrido=barrido, barrido_a=barrido_a, comparacion=comparacion, cierres=cierres, segundos=time.time() - t0)
        except Exception as e:
            st.error(f"Error en la simulación: {e}")

    corrida = st.session_state.get('corrida')
    if corrida and corrida['caso'] != escenario_nombre:
        corrida = None
    if not corrida or not gemelo:
        estado_inicial(gemelo, info['amenaza'])
        limitaciones(escenario, None)
        return
    if corrida['firma'] != firma:
        st.markdown('<div class="aviso">Cambiaste los supuestos. Los resultados de abajo son de la simulación '
                    'anterior: presiona <b>Simular escenario</b> para actualizarlos.</div>', unsafe_allow_html=True)

    resultado, barrido, comparacion = corrida['resultado'], corrida['barrido'], corrida['comparacion']
    conclusion(resultado, comparacion, barrido, corrida.get('barrido_a'), escenario, gemelo)
    nombre_ruta, rutas = nombres_de_rutas(gemelo, catalogo)

    tab_anim, tab_comp, tab_rutas, tab_sae, tab_kpi = st.tabs([
        "Evacuación minuto a minuto", "Impacto de las rutas", "Rutas y congestión", "Mensajes SAE", "KPIs"],
        key='pestana', on_change='rerun')

    with tab_anim:
        st.markdown('<p class="intro">Qué le pasa a cada residente según la hora de la alerta y si sigue las rutas '
                    'del sistema. Presiona <b>Ver el relato</b> para recorrer los momentos clave, o mueve la línea '
                    'de tiempo.</p>', unsafe_allow_html=True)
        iso_path = REPO_ROOT / ISOCRONAS_CASO.get(escenario.caso, '')
        isocronas = (json.loads(iso_path.read_text(encoding='utf-8'))
                     if escenario.caso in ISOCRONAS_CASO and iso_path.exists() else {})
        llegada = (cargar_llegada(str(raster_path))
                   if raster_path is not None and raster_path.exists() else None)
        aluvion_visor = None
        if escenario.caso in TRAYECTORIA_CASO:
            contrato_path = ruta_cierres(escenario.caso, data_dir)
            velocidad = (json.loads(contrato_path.read_text(encoding='utf-8')).get('velocidad_ms', 3.0)
                         if contrato_path is not None and contrato_path.exists() else 3.0)
            aluvion_visor = aluvion_para_visor(REPO_ROOT / TRAYECTORIA_CASO[escenario.caso], velocidad,
                                               escenario.amenaza.get('adelantar_minutos', 0))

        hora_real = escenario.hora_alerta
        hora_mejor = _min_a_hora(min(barrido, key=lambda x: (x[1], x[0]))[0]) if barrido else None
        opciones = sorted({hora_real, *(_min_a_hora(h) for h, _ in (barrido or []))}, key=_hora_a_min)

        def etiqueta_hora(h):
            marcas = [info['etiqueta_alerta'].lower()] if h == hora_real else []
            if h == hora_mejor:
                marcas.append('menor riesgo')
            return f"{h} · {', '.join(marcas)}" if marcas else h

        variantes = st.session_state.setdefault('variantes', {})

        def resultado_de(hora, rutas):
            if hora == hora_real and rutas == 'sistema':
                return resultado
            clave = (corrida['firma'], hora, rutas)
            if clave not in variantes:
                with st.spinner(f"Simulando alerta {hora} · {RUTAS_VISOR[rutas].lower()}…"):
                    variantes[clave] = simular_variante(grafos, catalogo_sim, corrida['cierres'],
                                                        corrida['parametros'], corrida['horas'], hora, rutas)
            return variantes[clave]

        def control(clave, hora_def, rutas_def):
            c1, c2 = st.columns([1, 1.3])
            hora = c1.selectbox("Hora de la alerta", opciones, index=opciones.index(hora_def),
                                format_func=etiqueta_hora, key=f'{escenario_nombre}_{clave}_hora')
            rutas = c2.segmented_control("Rutas", list(RUTAS_VISOR), default=rutas_def, required=True,
                                         format_func=RUTAS_VISOR.get, key=f'{escenario_nombre}_{clave}_rutas')
            return hora, rutas

        def visor(hora, rutas, compacto=False, lado='uno'):
            datos = datos_visor(gemelo, grafos, resultado_de(hora, rutas), corrida['cierres'], isocronas, hora,
                                titulo=(f"Alerta {hora} · {RUTAS_VISOR[rutas].lower()}" if compacto else
                                        f"{info['titulo']} · alerta {hora} · {RUTAS_VISOR[rutas].lower()}"),
                                amenaza=info['amenaza'], data_dir=data_dir, llegada=llegada, aluvion=aluvion_visor)
            if compacto:
                datos.update(compacto=True, sync=f'{escenario_nombre}-lado-a-lado')
            # el alto real lo fija estilo.css (.st-key-visor-*): llena la ventana
            with st.container(key=f"visor-{'compacto' if compacto else 'completo'}-{lado}"):
                st.iframe(html_visor(datos), height=650 if compacto else 720)

        vista = st.segmented_control("Vista", ['Un mapa', 'Lado a lado'], default='Un mapa', required=True,
                                     key='vista_visor', label_visibility='collapsed')
        if vista == 'Un mapa':
            visor(*control('uno', hora_real, 'sistema'))
        else:
            st.caption('Los dos mapas avanzan con la misma hora del reloj y se mueven juntos.')
            izq, der = st.columns(2, gap='small')
            with izq:
                a = control('izq', hora_real, 'propia')
            with der:
                b = control('der', hora_mejor or hora_real, 'sistema')
            with izq:
                visor(*a, compacto=True, lado='izq')
            with der:
                visor(*b, compacto=True, lado='der')

    with tab_rutas:
        st.markdown('<p class="intro">El sistema reparte a cada sector entre las rutas que conservan margen antes '
                    'de que la amenaza las corte, y recalcula cada minuto. Avanza de un cambio al siguiente para ver '
                    'qué ruta reasigna y qué calles ya cortó la amenaza.</p>', unsafe_allow_html=True)
        hist = resultado.get('convergencia') or []
        cambios = _cambios_de_plan(hist)
        momentos = [0] + [int(t) for t, _ in cambios if int(t) > 0]
        clave_paso = f"paso_plan_{corrida['firma']}"
        i = min(st.session_state.get(clave_paso, 0), len(momentos) - 1)

        def mover(delta):
            st.session_state[clave_paso] = max(0, min(len(momentos) - 1, i + delta))

        c_ant, c_txt, c_sig = st.columns([1, 3, 1], vertical_alignment='center')
        c_ant.button("Cambio anterior", icon=":material/chevron_left:", on_click=mover, args=(-1,),
                     disabled=i == 0, width='stretch', key='plan_ant')
        c_sig.button("Cambio siguiente", icon=":material/chevron_right:", on_click=mover, args=(1,),
                     disabled=i == len(momentos) - 1, width='stretch', key='plan_sig')
        t_min = momentos[i]
        c_txt.markdown(f'<p style="text-align:center;margin:0"><b style="font-size:20px">'
                       f'{_min_a_hora(_hora_a_min(escenario.hora_alerta) + t_min)}</b><br>'
                       f'<span style="color:#64748b;font-size:13px">'
                       f'{"Plan inicial, al emitir la alerta" if i == 0 else f"Cambio {i} de {len(momentos) - 1} · {t_min} min después de la alerta"}'
                       f'</span></p>', unsafe_allow_html=True)
        hora_t = _min_a_hora(_hora_a_min(escenario.hora_alerta) + t_min)
        cierre_min = _minutos_cierre(corrida['cierres'], escenario.hora_alerta)
        cortadas = [e for e, m in cierre_min.items() if m <= t_min]
        cortos = [s['nombre'].split('·')[0].strip() for s in gemelo['sectores']]
        nombres_sector = {s['id']: (c if cortos.count(c) == 1 else
                                    f"{c} ({s['nombre'].split('salida por')[-1].strip()})")
                          for s, c in zip(gemelo['sectores'], cortos)}
        nombres_sector.update({f"{k}-campamento": f"{v} (campamento)" for k, v in nombres_sector.items()})
        aqui = next((difs for t, difs in cambios if int(t) == t_min), None)
        if aqui:
            lineas = []
            for clave, antes, ahora in aqui:
                sector, modo = clave.split('|', 1)
                de = ', '.join(nombre_ruta(r) for r in antes) or 'sin ruta'
                a = ', '.join(nombre_ruta(r) for r in ahora) or 'sin ruta: decisión humana'
                lineas.append(f"<li><b>{nombres_sector.get(sector, sector)} · {MODO_TXT.get(modo, modo).lower()}</b>: "
                              f"{escape(de)} → {escape(a)}</li>")
            st.markdown(f'<div class="aviso"><b>{hora_t}</b> · la amenaza ya cortó {miles(len(cortadas))} '
                        f'tramos y el sistema reasigna:<ul style="margin:4px 0 0">{"".join(lineas)}</ul></div>',
                        unsafe_allow_html=True)
        else:
            st.markdown(f'<p class="intro"><b>{hora_t}</b> · {miles(len(cortadas))} tramos ya cortados por la amenaza. '
                        'Así reparte el sistema a cada sector al emitir la alerta.</p>', unsafe_allow_html=True)
        st_folium(mapa_area(gemelo, resultado, grafos, t_min, nombre_ruta, cortadas), use_container_width=True,
                  height=500, returned_objects=[], key='mapa_rutas')
        leyenda_rutas()
        paso = _paso_convergencia(resultado, t_min)
        if paso:
            tabla_plan(paso, gemelo, nombre_ruta, escenario.convergencia.get('umbral_margen_min', 10))

    with tab_sae:
        st.markdown('<p class="intro">Mensaje para el Sistema de Alerta de Emergencia, armado con la ruta a pie '
                    'que el sistema asigna a cada sector al emitir la alerta. Máximo 90 caracteres, sin tildes. '
                    'Requiere validación antes del envío.</p>', unsafe_allow_html=True)
        mensajes_sae(resultado, gemelo, catalogo, rutas)

    with tab_comp:
        st.markdown('<p class="intro">Mismos supuestos; solo cambia si la población sigue la ruta que asigna el '
                    'sistema o cada uno toma la más rápida por su cuenta. El aporte de las rutas depende de la hora '
                    'de la alerta: cuanto antes se avisa, más gente salva el plan.</p>', unsafe_allow_html=True)
        barrido_a = corrida.get('barrido_a')
        if barrido and barrido_a:
            total_b = _total(resultado)
            dif = [(h, ra - rb) for (h, ra), (_, rb) in zip(barrido_a, barrido)]
            h_max, d_max = max(dif, key=lambda x: x[1])
            if d_max > 0:
                ra = dict(barrido_a)[h_max]
                rb = dict(barrido)[h_max]
                st.markdown(f'<p class="lectura">Con la alerta de las <b>{_min_a_hora(h_max)}</b>, las rutas del '
                            f'sistema bajan el riesgo de <b>{pct(ra / total_b)}</b> a <b>{pct(rb / total_b)}</b>: '
                            f'{miles(d_max)} personas menos.</p>', unsafe_allow_html=True)
            st.plotly_chart(grafico_comparacion(barrido_a, barrido, escenario, total_b,
                                                escenario.comportamiento['pct_obedece']),
                            width='stretch', config={'displayModeBar': False})
        if comparacion:
            st.markdown(f'<p class="intro">Resultado por sector con la alerta de las {escenario.hora_alerta}.</p>',
                        unsafe_allow_html=True)
            tabla_sectores(resultado, gemelo, comparacion['a'])
            st.markdown(f'<p class="intro">Evolución minuto a minuto con la alerta de las {escenario.hora_alerta}.</p>',
                        unsafe_allow_html=True)
            fig_a, fig_b = figuras_lado_a_lado(comparacion)
            total = _total(comparacion['a'])
            r_a, r_b = _riesgo(comparacion['a']), _riesgo(comparacion['b'])
            col_a, col_b = st.columns(2)
            for col, fig, titulo, r, detalle, tono in (
                    (col_a, fig_a, comparacion['titulos'][0], r_a, f"{miles(r_a)} personas", 'riesgo'),
                    (col_b, fig_b, comparacion['titulos'][1], r_b,
                     f"{miles(r_b)} personas · {miles(abs(r_a - r_b))} {'menos' if r_b <= r_a else 'más'} que por la más rápida",
                     'bien' if r_b < r_a else 'riesgo')):
                with col:
                    st.markdown(_tarjeta(titulo, f"{pct(r / total)} en riesgo", detalle, tono),
                                unsafe_allow_html=True)
                    fig.update_layout(title=None)
                    st.plotly_chart(_estilo(fig, 320), width='stretch', config={'displayModeBar': False})

    with tab_kpi:
        st.markdown('<p class="intro">Indicadores que muestran qué aporta el gemelo frente a que cada uno salga por su '
                    'cuenta, con la línea base al lado de cada uno.</p>', unsafe_allow_html=True)
        tab_kpis(corrida, escenario, info, gemelo, catalogo)

    limitaciones(escenario, corrida)


if __name__ == "__main__":
    main()
