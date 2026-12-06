"""Cierres de la amenaza: contrato de cierres por tramo (docs/producto.md, sección 3)."""
import json
from datetime import datetime, timedelta
from pathlib import Path

CASO_A_ARCHIVO = {
    'vina_2024': 'cierres_vina_2024.json',
    'incendio_2024': 'cierres_vina_2024.json',
    'aluvion_2026': 'cierres_aluvion_2026.json',
    'aluvión_2026': 'cierres_aluvion_2026.json',
}


def ruta_cierres(caso, data_dir='data'):
    """Ruta del archivo de cierres del caso; None si el caso no está en el mapa."""
    archivo = CASO_A_ARCHIVO.get(caso)
    if archivo is None:
        return None
    return Path(data_dir) / archivo


def cargar_cierres(path):
    """Lee el JSON del contrato; lanza FileNotFoundError si el archivo no existe."""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def preparar_cierres(contrato, adelantar_minutos=0, confianza_minima=0.0):
    """Aplica confianza mínima y adelanto/atraso a los cierres del contrato.

    Devuelve una lista nueva de dicts {'edge', 'closes_at', 'confidence'};
    conserva 'reaches_at' (si existe en la entrada) con el mismo adelanto.
    No modifica el contrato original.
    """
    resultado = []
    for c in contrato.get('closures', []):
        if not isinstance(c, dict):
            continue
        edge = c.get('edge')
        closes_at = c.get('closes_at')
        if edge is None or closes_at is None:
            continue
        confidence = c.get('confidence', 1.0)
        try:
            confidence = float(confidence)
        except (TypeError, ValueError):
            confidence = 1.0
        if confidence < confianza_minima:
            continue
        item = {
            'edge': edge,
            'closes_at': _adelantar(closes_at, adelantar_minutos),
            'confidence': confidence,
        }
        if 'reaches_at' in c:
            reaches_at = c['reaches_at']
            item['reaches_at'] = _adelantar(reaches_at, adelantar_minutos) if reaches_at is not None else None
        resultado.append(item)
    return resultado


def _adelantar(closes_at, minutos):
    """Desplaza closes_at por 'minutos' (positivo: antes). ISO → ISO, número → número."""
    if isinstance(closes_at, (int, float)):
        return closes_at - minutos
    dt = datetime.fromisoformat(str(closes_at).replace('Z', '+00:00'))
    dt = dt - timedelta(minutes=minutos)
    return dt.isoformat()
