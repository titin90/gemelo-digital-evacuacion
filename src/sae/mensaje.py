"""Mensaje SAE por sector, armado con la ruta asignada.

El SAE no admite tildes y el texto útil es corto: se apunta a 90 caracteres.
"""
import re
import unicodedata

LARGO_MAX = 90

ABREVIATURAS = [
    (r'\bAVENIDA\b', 'AV'),
    (r'\bPASAJE\b', 'PJE'),
    (r'\bPOBLACION\b', 'POB'),
    (r'\bCAMINO\b', 'CAM'),
    (r'\bPRESIDENTE\b', 'PDTE'),
    (r'\bGENERAL\b', 'GRAL'),
]


def normalizar(texto):
    """Mayúsculas, sin tildes ni signos que el SAE no muestra bien."""
    sin_tildes = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode()
    limpio = re.sub(r'[^A-Za-z0-9 \-]', ' ', sin_tildes)
    return re.sub(r'\s+', ' ', limpio).strip().upper()


def abreviar(texto):
    for patron, corto in ABREVIATURAS:
        texto = re.sub(patron, corto, texto)
    return texto


def nombre_sector(sector, completo=False):
    """'Nordeste · salida por Millaray' → 'NORDESTE'; con `completo`, 'NORDESTE MILLARAY'
    (para distinguir sectores con el mismo rumbo)."""
    nombre = sector.get('nombre') or sector.get('id', '')
    corto = normalizar(nombre.split('·')[0])
    if completo and '·' in nombre:
        salida = re.sub(r'(?i)^\s*salida por\s+', '', nombre.split('·', 1)[1])
        return f'{corto} {normalizar(salida)}'
    return corto


def nombre_destino(destino):
    """Los sumideros se nombran por la vía de salida: 'Sumidero norte (Las Azucenas)' → 'LAS AZUCENAS'."""
    nombre = destino.get('nombre') or destino.get('id', '')
    if destino.get('tipo') == 'sumidero':
        m = re.search(r'\(([^)]+)\)', nombre)
        if m:
            nombre = m.group(1)
    return normalizar(nombre)


def calles_principales(ruta, maximo=2):
    """Calles con más metros en la ruta, en el orden en que se recorren."""
    metros = {}
    orden = []
    for tramo in ruta.get('tramos', []):
        if not isinstance(tramo, dict):
            continue
        nombre = tramo.get('nombre')
        if isinstance(nombre, list):  # OSMnx junta tramos con nombres distintos
            nombre = nombre[0] if nombre else None
        if not nombre:
            continue
        nombre = normalizar(nombre)
        if nombre not in metros:
            orden.append(nombre)
        metros[nombre] = metros.get(nombre, 0.0) + float(tramo.get('largo_m', 0) or 0)
    top = sorted(metros, key=lambda n: -metros[n])[:maximo]
    return [n for n in orden if n in top]


def _armar(sector, calles, destino):
    texto = f'EVACUAR SECTOR {sector}'
    if calles:
        texto += ' POR ' + ' Y '.join(calles)
    return texto + f' HACIA {destino}'


def mensaje_sae(sector, ruta, destino, largo_max=LARGO_MAX, nombre_completo=False):
    """Texto de hasta `largo_max` caracteres; se acorta de a poco hasta que cabe."""
    s = nombre_sector(sector, nombre_completo)
    d = abreviar(nombre_destino(destino))
    calles = [abreviar(c) for c in calles_principales(ruta)]

    for cc in (calles, calles[:1]):
        texto = _armar(s, cc, d)
        if len(texto) <= largo_max:
            return texto
    return texto[:largo_max].rstrip()


def mensajes_por_sector(gemelo, catalogo, asignacion=None, modo='a_pie'):
    """{sector_id: mensaje o None}. None = sin ruta: el sector queda para decisión humana.

    `asignacion` es {sector_id: ruta_id} (la que entregue la convergencia). Sin ella se usa
    la primera ruta del sector en `modo`, que es la que hoy asigna el simulador.
    """
    rutas = {r['id']: r for m in catalogo.get('modos', {}).values() for r in m if not r.get('error')}
    destinos = {d['id']: d for d in gemelo.get('destinos', [])}
    asignacion = asignacion or {}

    cortos = [nombre_sector(s) for s in gemelo.get('sectores', [])]
    mensajes = {}
    for sector in gemelo.get('sectores', []):
        sid = sector['id']
        ruta = rutas.get(asignacion.get(sid)) if sid in asignacion else next(
            (r for r in catalogo.get('modos', {}).get(modo, [])
             if r.get('sector') == sid and not r.get('error')), None)
        destino = destinos.get(ruta.get('destino')) if ruta else None
        repetido = cortos.count(nombre_sector(sector)) > 1
        mensajes[sid] = mensaje_sae(sector, ruta, destino, nombre_completo=repetido) if ruta and destino else None
    return mensajes
