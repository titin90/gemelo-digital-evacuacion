"""Escenarios lado a lado: curvas de % evacuado y en riesgo en el tiempo.

El simulador del flujo A solo entrega totales al final; aquí se registra la serie
por minuto con una subclase, sin tocar `simulador.py`. Si A agrega la serie al
resultado, `simular_con_serie` puede pasar a usarla directo.
"""
import plotly.graph_objects as go

from src.simulacion.simulador import Simulador


class _SimuladorConSerie(Simulador):
    def _inicializar_grupos(self, rng):
        self._grupos = super()._inicializar_grupos(rng)
        self.serie = []
        return self._grupos

    def _mover_grupo(self, g, cerrados, t, paso):
        super()._mover_grupo(g, cerrados, t, paso)
        if g is self._grupos[-1]:
            total = sum(x.tamano for x in self._grupos) or 1.0
            evacuados = sum(x.at_destino for x in self._grupos)
            en_riesgo = sum(x.at_risk for x in self._grupos)
            self.serie.append({
                't': t + paso,
                'evacuados': evacuados,
                'en_riesgo': en_riesgo,
                'pct_evacuado': 100.0 * evacuados / total,
                'pct_en_riesgo': 100.0 * en_riesgo / total,
            })


def simular_con_serie(grafos, catalogo, cierres, parametros, semilla=None):
    """Igual que `simular`, más `serie`: una fila por paso, con t en minutos desde la alerta."""
    sim = _SimuladorConSerie(grafos, catalogo, cierres, parametros)
    resultado = sim.simular(semilla)
    resultado['serie'] = sim.serie
    return resultado


def comparar_escenarios(grafos, catalogo, cierres, parametros, semilla=None, cambios_b=None):
    """Comparación base de `producto.md`: A = todos por la ruta más rápida, B = rutas del sistema.

    `cambios_b` permite comparar otra cosa (hora de alerta, % que obedece, una intervención):
    se aplica sobre `parametros` para B y A queda con `parametros` tal cual.
    """
    if cambios_b is None:
        params_a = {**parametros, 'pct_obedece': 0.0}
        params_b = parametros
        titulos = ('Todos por la ruta más rápida', 'Rutas repartidas por el sistema')
    else:
        params_a = parametros
        params_b = {**parametros, **cambios_b}
        titulos = ('Escenario A', 'Escenario B')
    return {
        'a': simular_con_serie(grafos, catalogo, cierres, params_a, semilla),
        'b': simular_con_serie(grafos, catalogo, cierres, params_b, semilla),
        'titulos': titulos,
    }


def resumen(resultado):
    total = sum(resultado['personas_en_riesgo_por_sector'].values())
    evac = sum(resultado['personas_evacuadas_por_sector'].values())
    return {'en_riesgo': total, 'evacuados': evac}


def figura_curvas(resultado, titulo, t_max=None, altura=320):
    """% evacuado y % en riesgo; con el mismo `t_max` dos figuras quedan comparables."""
    serie = resultado.get('serie', [])
    t = [p['t'] for p in serie]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=[p['pct_evacuado'] for p in serie], name='% evacuado',
                             line=dict(color='#2ca02c', width=2)))
    fig.add_trace(go.Scatter(x=t, y=[p['pct_en_riesgo'] for p in serie], name='% en riesgo',
                             line=dict(color='#d62728', width=2)))
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=14)),
        xaxis=dict(title='Minutos desde la alerta', range=[0, t_max or (t[-1] if t else 1)]),
        yaxis=dict(title='% de la población', range=[0, 100]),
        template='plotly_white', height=altura,
        legend=dict(orientation='h', y=-0.25),
        margin=dict(t=40, b=10),
    )
    return fig


def figuras_lado_a_lado(comparacion, altura=320):
    """Dos figuras con los mismos ejes, para mostrar en dos columnas."""
    a, b = comparacion['a'], comparacion['b']
    t_max = max([p['t'] for p in a.get('serie', []) + b.get('serie', [])] or [1])
    ta, tb = comparacion['titulos']
    return figura_curvas(a, ta, t_max, altura), figura_curvas(b, tb, t_max, altura)
