"""Adapter: convierte el gemelo + catálogo al formato esperado por el simulador."""
import json
from pathlib import Path

from src.gemelo.grafo import cargar_grafo

DATA_DIR_CASO = {
    'vina_2024': 'data',
    'incendio_2024': 'data',
    'aluvion_2026': 'data/aluvion_2026',
}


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
