"""Adapter: convierte el gemelo + catálogo al formato esperado por el simulador."""
import json
from copy import deepcopy
from pathlib import Path

from shapely.geometry import Point

from src.gemelo.grafo import cargar_grafo

DATA_DIR_CASO = {
    'vina_2024': 'data',
    'incendio_2024': 'data',
    'aluvion_2026': 'data/aluvion_2026',
}

CASO_A_RASTER = {
    'vina_2024': 'llegada_vina_2024.npz',
    'incendio_2024': 'llegada_vina_2024.npz',
}

CASO_A_CAMPAMENTOS = {
    'vina_2024': 'campamentos_por_sector.json',
    'incendio_2024': 'campamentos_por_sector.json',
}


def ruta_llegada(caso, data_dir='data'):
    """Path del raster de llegada del caso, o None si el caso no tiene raster en el mapa."""
    archivo = CASO_A_RASTER.get(caso)
    if archivo is None:
        return None
    return Path(data_dir) / archivo


def ruta_campamentos(caso, data_dir='data'):
    """Path del archivo de C4 del caso, o None si el caso no tiene campamentos."""
    archivo = CASO_A_CAMPAMENTOS.get(caso)
    if archivo is None:
        return None
    return Path(data_dir) / archivo


def agregar_campamentos(catalogo_sim, personas_por_sector, fuente_poblacion):
    """Devuelve (catalogo_nuevo, ignorados). No modifica catalogo_sim.

    Cada sector con personas en campamentos gana un subsector '<id>-campamento' que
    usa las rutas del padre (rutas_de) y el comportamiento pesimista por defecto.
    Si la población base es de huellas de edificios, las personas ya están contadas:
    se restan del padre. Con cualquier otra fuente, se suman.
    """
    catalogo_nuevo = deepcopy(catalogo_sim)
    ignorados = []
    sectores = catalogo_nuevo.get('sectores', {})
    for sector_id, personas in personas_por_sector.items():
        if personas <= 0:
            continue
        sector = sectores.get(sector_id)
        if sector is None:
            ignorados.append(sector_id)
            continue
        nombre = sector.get('nombre', sector_id)
        if fuente_poblacion == 'huellas':
            poblacion = sector.get('poblacion', 0)
            n = min(personas, poblacion)
            sector['poblacion'] = poblacion - n
        else:
            n = personas
        sectores[f'{sector_id}-campamento'] = {
            'id': f'{sector_id}-campamento',
            'nombre': f'{nombre} (campamento)',
            'poblacion': n,
            'rutas_de': sector_id,
            'campamento': True,
        }
    return catalogo_nuevo, ignorados


def llegada_por_sector(gemelo, llegada, radio_m):
    """{sector_id: datetime | None}: hora en que el fuego queda a radio_m del centro del sector."""
    horas = {}
    for s in gemelo.get('sectores', []):
        centro = s.get('centro')
        if not centro:
            horas[s['id']] = None
            continue
        lat, lon = centro[0], centro[1]
        hora, _ = llegada.minima_cerca(Point(lon, lat), radio_m)
        horas[s['id']] = hora
    return horas


def minutos_desde_alerta(horas_por_sector, hora_alerta):
    """Convierte {sector: datetime | None} a {sector: minutos desde la alerta | None}.
    hora_alerta es 'HH:MM' y se interpreta en la fecha y la zona horaria de cada datetime."""
    hh, mm = str(hora_alerta).split(':')
    resultado = {}
    for sector, dt in horas_por_sector.items():
        if dt is None:
            resultado[sector] = None
            continue
        alert = dt.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
        resultado[sector] = (dt - alert).total_seconds() / 60.0
    return resultado


def cargar_gemelo(data_dir='data'):
    data_dir = Path(data_dir)
    with open(data_dir / 'gemelo.json') as f:
        gemelo = json.load(f)
    G_autos = cargar_grafo(data_dir / 'grafo_autos.graphml', 'autos')
    G_pie = cargar_grafo(data_dir / 'grafo_a_pie.graphml', 'a_pie')
    return gemelo, G_autos, G_pie


def cargar_catalogo(data_dir='data'):
    data_dir = Path(data_dir)
    with open(data_dir / 'catalogo_rutas.json') as f:
        return json.load(f)


def catalogo_para_simulador(catalogo_generador, modo=None):
    """Convierte el catálogo del generador al formato que espera el simulador.

    El simulador espera: {'rutas': [...], 'sectores': {sector_id: {poblacion, ...}}}
    Carga ambos modos (autos y a_pie) si modo es None.

    El generador nombra las rutas sin el modo, así que el id pasa a ser
    f'{id}@{modo}' (modo normalizado) y se guarda el original en 'id_catalogo'.
    """
    modos = [modo] if modo else ['autos', 'a_pie']
    rutas_norm = []
    for m in modos:
        modo_norm = 'auto' if m == 'autos' else ('pie' if m == 'a_pie' else m)
        for r in catalogo_generador.get('modos', {}).get(m, []):
            if r.get('error'):
                continue
            rutas_norm.append({
                'id': f"{r['id']}@{modo_norm}",
                'id_catalogo': r['id'],
                'modo': r.get('modo', modo),
                'sector': r.get('sector'),
                'destino': r.get('destino'),
                'tipo': r.get('tipo', 'principal'),
                'tramos': r.get('tramos', []),
                'largo_m': r.get('largo_m', 0),
                'tiempo_libre_s': r.get('tiempo_libre_s', 0),
                'capacidad_cuello': r.get('capacidad_cuello', 0),
            })
    return {'rutas': rutas_norm}


def sectores_para_simulador(gemelo):
    """Convierte la lista de sectores del gemelo al dict que espera el simulador."""
    sectores = {}
    for s in gemelo.get('sectores', []):
        sectores[s['id']] = {
            'id': s['id'],
            'nombre': s.get('nombre', s['id']),
            'centro': s.get('centro'),
            'poblacion': s.get('poblacion', 0),
            'bbox': s.get('bbox'),
        }
    return sectores


def construir_catalogo_simulador(gemelo, catalogo_generador, modo=None):
    """Arma el catálogo completo para el simulador."""
    cat = catalogo_para_simulador(catalogo_generador, modo)
    cat['sectores'] = sectores_para_simulador(gemelo)
    return cat


def ejecutar_simulacion(data_dir='data', modo=None, parametros=None, cierres=None, semilla=42):
    """Carga gemelo + catálogo y ejecuta la simulación."""
    from src.simulacion.simulador import simular

    gemelo, G_autos, G_pie = cargar_gemelo(data_dir)
    catalogo = cargar_catalogo(data_dir)
    catalogo_sim = construir_catalogo_simulador(gemelo, catalogo, modo)
    grafos = {'auto': G_autos, 'pie': G_pie}

    return simular(grafos, catalogo_sim, cierres or [], parametros or {}, semilla)
