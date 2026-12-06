# Propuesta de UX para la app

**Para:** flujo A (dueño de `app/main.py`). Es una propuesta: se aplica cuando A1 esté listo, para no pelear con el barrido. **Piezas listas para importar:** `src/sae/` y `src/comparacion/` (abajo).

## Qué falla hoy

1. Nada dice qué pregunta responde la app. Se llega a un gráfico vacío con eje −1…4.
2. Hay que apretar «Ejecutar simulación» al fondo de la barra lateral, y no se nota qué cambió.
3. La barra lateral mezcla supuestos del modelo con controles de exploración; los parámetros van en un caption denso.
4. El slider «Hora simulada» no hace nada.
5. El mapa no muestra rutas, fuego, cierres ni congestión; no tiene leyenda; el cerro es un rectángulo y los sumideros salen como banderas lejos de la zona.
6. La cifra clave (personas en riesgo) es un caption chico.
7. Los nombres del selector (`incendio_2024`, `aluvión_2026`) no son los archivos de `scenarios/`, así que se cargan valores por defecto sin aviso. El aluvión muestra el mapa de Viña.

## Propuesta

```
┌──────────────────────────────────────────────────────────────────────┐
│ Gemelo digital de evacuación · El Olivar, 2 feb 2024                 │
│ ¿Cuándo alertar y por dónde evacuar cada sector?                     │
├──────────────┬──────────────┬──────────────┬─────────────────────────┤
│ En riesgo con│ En riesgo con│ Última hora  │ Población modelada      │
│ alerta real  │ alerta 18:00 │ para 90 %    │ 11.676 (Censo 2017)     │
│ 10.329       │ 9.218 (−11 %)│ HH:MM        │                         │
├──────────────┴──────────────┴──────────────┴─────────────────────────┤
│ [Reloj de decisión] [Mapa] [Mensaje SAE] [Comparar escenarios]       │
```

### Encabezado
- Una frase con la pregunta y el caso. Debajo, 3 o 4 `st.metric`: riesgo con la alerta real, riesgo con la hora elegida (con delta contra la real), hora más tardía para el % objetivo, y población y fuente.
- Los números se muestran como «personas en riesgo bajo los supuestos», nunca «vidas salvadas» (`producto.md`).

### Barra lateral, en dos bloques
1. **Caso y alerta** (abierto): caso (solo los que tienen datos; el resto deshabilitado con «faltan datos»), hora de la alerta (slider 17:40–18:40, con 18:37 marcado).
2. **Supuestos** (`st.expander`, cerrado): comportamiento predefinido, % presentes, y una tabla chica con los valores en vez del caption. El control de Elejalde va como ícono ✓/⚠ con tooltip.

### Sin botón
Cada corrida tarda ~0,1 s: correr al cambiar cualquier control, con `st.cache_data` por (caso, parámetros). El barrido completo (13 horas cada 5 min) toma ~1,5 s y también se cachea.

### Reloj de decisión (pestaña principal)
- Barrido real; mostrar «con alerta a las HH:MM quedan N en riesgo» al lado del gráfico.
- Las líneas de 18:00/18:15/18:37 están bien; agregar un punto en la hora elegida en la barra lateral.
- Debajo, la tabla por sector: hora más tardía para el 90 % (puntos de activación).
- Antes de correr, nada de ejes vacíos: el gráfico siempre se muestra.

### Mapa
- El slider de minutos vive **en la pestaña del mapa**, no en la barra lateral (es para explorar, no un supuesto).
- Capas: polígono real de la zona (`insumos/zona_evacuacion.geojson`), sectores coloreados con su población, rutas asignadas encima, tramos cerrados en gris hasta el minuto elegido, cola por tramo de verde a rojo.
- Destinos: los físicos como banderas; los sumideros como flechas chicas en el borde o en una capa desactivable.
- Leyenda fija (abajo a la izquierda) y `fit_bounds` al bbox del gemelo.
- Al lado: top 3 tramos más congestionados y sectores sin ruta (decisión humana).

### Mensaje SAE
- Una tarjeta por sector con el texto, el contador `NN/90` y la ruta que lo generó.
- Un sector sin ruta se muestra en rojo: «sin ruta abierta: decidir refugio u otro destino».
- Rótulo: «esto llegaría al celular si SENAPRED lo confirma».

### Comparar escenarios
- Por defecto A = todos por la ruta más rápida, B = rutas del sistema. Un selector permite cambiar B (otra hora de alerta, otro % que obedece).
- Dos curvas con los mismos ejes y, arriba de cada una, el riesgo total con la diferencia.

## Piezas listas

```python
from src.sae import mensajes_por_sector
mensajes = mensajes_por_sector(gemelo, catalogo, asignacion)  # {sector: texto | None}
# asignacion = {sector_id: ruta_id} de la convergencia (A0); sin ella usa la primera ruta a pie

from src.comparacion import comparar_escenarios, figuras_lado_a_lado, simular_con_serie
comp = comparar_escenarios(grafos, catalogo_sim, cierres, parametros, semilla=42)
fig_a, fig_b = figuras_lado_a_lado(comp)  # mismos ejes
# cambios_b={'hora_alerta': '18:00'} para comparar otra cosa
```

`simular_con_serie` registra el % evacuado y en riesgo por minuto con una subclase de `Simulador`, sin tocar `simulador.py`. Depende de `_inicializar_grupos` y `_mover_grupo`: si cambian de firma, avisar. Si el simulador agrega la serie a su resultado, esta subclase sobra.

## Observaciones del motor (para A)

Con la población real (11.676 personas, sectores N, N2, NE y SO), pendiente del DEM, sin sumideros en la zona quemada y con los cierres GOES:

| Alerta | En riesgo | Evacuadas |
| --- | --- | --- |
| 17:40 | 7.928 | 3.164 |
| 18:00 | 9.218 | 1.874 |
| 18:37 | 10.329 | 764 |

- Con alerta a las 17:40 igual queda 68 % en riesgo. La razón principal son los cierres: `cierres_vina_2024.json` (GOES, píxel de ~2 km) cierra casi todo el cerro de golpe hacia las 18:20, mientras que las isócronas de C1 muestran el frente entrando a la zona entre 18:40 y 19:00 desde el sur. Propuesta: que A2 genere los cierres desde las isócronas (ver `flujo-C.md`, C1).
- Los sumideros del sur (Ruta 64, Camino Troncal, Camino El Olivar, Los Carrera) quedaban en el borde de la zona quemada: ahora el gemelo los descarta (perímetro + 100 m). Quedan 4, al norte y al poniente.
- `tiempo_evacuacion` queda fijo en 61 min desde 18:00.
- Hoy la ruta «del sistema» es `rutas[0]` del sector: la comparación sale peor que «todos por la más rápida» hasta que entre la convergencia (A0).
- El aluvión ya tiene datos en `data/aluvion_2026/` (2 sectores, 534 cierres entre 16:50 y 17:01). Con alerta a las 16:40 quedan ~2.850 en riesgo.
