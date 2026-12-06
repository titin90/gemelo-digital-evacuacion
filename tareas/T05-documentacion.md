# T05 · Documentación al día con las conclusiones de datos

**Flujo:** C (C2) · **Depende de:** nada (solo documentos) · **Tamaño:** chico

## Contexto

`docs/conclusiones-datos.md` registra las decisiones sobre los datos de entrada (puntos 2 a 8) y cierra con la tabla **Supuestos y métodos**, que hay que trasladar a la documentación general. Hoy `docs/producto.md` y `docs/lo-que-falta.md` todavía dicen lo contrario en varios puntos: FIRMS, Censo 2024, edificios × 3,5, salida uniforme de 15 a 50 min, ignorar la pendiente.

## Archivos

- Modificar: `docs/producto.md`, `docs/lo-que-falta.md`
- Solo lectura: `docs/conclusiones-datos.md`, `docs/decisiones-2026-12-06.md`

## Qué hacer

### `docs/producto.md`

1. **Nueva sección** `## Supuestos y métodos de los datos`, justo después de la tabla de `## Supuestos de trabajo` y antes de `## Plan de trabajo`:
   - Un párrafo de una o dos frases: la tabla viene de `conclusiones-datos.md`; los IDs `P<n>-M` son métodos, `P<n>-S` supuestos y `P<n>-L` límites; cada valor es editable por escenario salvo que se diga otra cosa.
   - La tabla **copiada tal cual** de `docs/conclusiones-datos.md` (sección «Supuestos y métodos»), con todas sus filas, de P2-M1 a P8-L1. No resumas ni cambies textos.
2. **Tabla `## Datos a conseguir`**: actualiza estas filas para que coincidan con las conclusiones:
   - Elevación: fuente «Copernicus GLO-30 (bucket público de AWS)»; plan B «SRTM 30 m; si nada funciona en 20 min, ignorar la pendiente y declararlo».
   - Avance del fuego: fuente «Detecciones GOES-16 ABI-L2-FDCF cada 10 min (horas) y zona quemada en Sentinel-2 (borde); cronología de prensa para contraste. FIRMS descartado: VIIRS no pasa entre 17:30 y 19:30»; plan B «Isócronas aproximadas a mano desde la cronología».
   - Población: fuente «Censo 2017 por manzana (el Censo 2024 se levantó después del incendio)»; plan B «Huellas de edificios de Google o Microsoft × 3,1 personas».
   - Curvas de salida: plan B «Supuestos declarados con control de 75 min (punto 5)».
   - Destinos: fuente «3 puntos físicos con capacidad (área útil / 2 m² por persona) + salidas del área del grafo como sumideros».
   - Aluvión: plan B «Trayectoria dibujada desde la boca de Quebrada Honda a 3 m/s desde las 16:50 + calles de prensa + tramos a menos de 50 m del cauce».
   - Campamentos: fuente «Catastro Minvu o TECHO (máximo 15 min)»; plan B «Polígonos dibujados sobre imagen satelital; si no, límite declarado en la app».
3. **`### 1. Gemelo de la red vial`**: cambia la viñeta **Población** por: «Censo 2017 por manzana (refleja el cerro antes del incendio). Si no se descarga en 15 minutos, huellas de edificios de Google o Microsoft × 3,1 personas. Factor de % de residentes presentes, 100 % por defecto. La fuente usada se declara.» Cambia la viñeta **Sectores** para decir que se arman de forma automática según la salida del cerro por la que pasa la ruta más corta de cada manzana, con ajuste manual. Cambia **Destinos** para agregar los sumideros.
4. **`### 5. Simulación de evacuación`**, tabla de parámetros:
   - % que sale antes de la alerta: «20 % (base); sale cuando el fuego queda a menos de 1 km».
   - % que no sale: «5 % (base)».
   - Tiempo de salida tras la alerta: «Curva en S (Weibull) con t₅ = 15 y t₉₅ = 50 min; mediana ≈ 32 min». En «Por qué existe» agrega: «Control: la mitad debe salir antes de 75 min».
   - Agrega una fila: «Escenario de comportamiento | pesimista, base u optimista (`scenarios/comportamiento/`) | Muestra el rango sin mover cada variable a mano».
   - Reemplaza el texto «Los valores "a calibrar" se ajustan con las curvas publicadas de Elejalde et al. y se declaran como supuestos.» por: «No hay curvas publicadas confirmadas: los valores son supuestos declarados (P5-S1) con un control contra el dato de Elejalde et al. (P5-M3).»
5. **`### 7. Configuración de escenarios`**, tabla: en «Población y destinos» cambia «Fuente de población (Censo 2024, Censo 2017 o edificios)» por «Fuente de población (Censo 2017 o huellas de edificios), % de residentes presentes». En «Comportamiento» agrega «escenario predefinido (pesimista, base, optimista), t₅ y t₉₅ de la curva de salida, distancia que dispara la salida espontánea».
6. **Pendientes** (al final): marca como hecho `[x]` «Fijar valores de partida para el % que sale antes de la alerta y el % que no sale» y agrega al final de esa línea « → punto 5 de conclusiones-datos.md».
7. **`## Límites y riesgos`**: en la viñeta «El comportamiento no se valida con datos públicos», cambia «se calibra la salida de la gente con las curvas publicadas» por «la salida de la gente usa supuestos declarados con un control de 75 min».
8. **Mermaid**: en el nodo `CENSO` cambia la etiqueta a `"Censo 2017 o huellas de edificios<br/>personas por sector"`.

### `docs/lo-que-falta.md`

1. Debajo del título agrega este bloque:
   > **Superado.** Las decisiones de este archivo se revisaron el 2026-12-06 y las vigentes están en `conclusiones-datos.md` y `decisiones-2026-12-06.md`. Se conserva como registro de lo que se verificó en las fuentes.
2. En cada sección cuya línea **Decisión (2026-12-06)** cambió, agrega debajo una línea `**Reemplazada:** ver conclusiones-datos.md, punto N.` Corresponde a las secciones 2 (FIRMS), 3 (Censo 2024), 6 (aluvión), 7 (ignorar pendiente) y 8 (campamentos solo como límite). Agrega la misma línea en la 4, después de la «Recomendación», y en la 5, después de la «Decisión».
3. No borres contenido de este archivo.

## Criterios de aceptación

- [ ] `docs/producto.md` contiene las 48 filas de la tabla de supuestos, de P2-M1 a P8-L1, idénticas a las de `conclusiones-datos.md`. Compruébalo con `grep -c "^| P[0-9]-" docs/producto.md`, que debe dar 48.
- [ ] `grep -n "FIRMS" docs/producto.md` solo muestra menciones como descartado.
- [ ] `grep -n "3,5\|Censo 2024" docs/producto.md` no muestra a ninguno como fuente vigente.
- [ ] `docs/lo-que-falta.md` empieza con el aviso de «Superado» y no perdió líneas (`git diff --stat` solo muestra inserciones).

## Comando de prueba

```bash
grep -c "^| P[0-9]-" docs/producto.md
grep -c "^| P[0-9]-" docs/conclusiones-datos.md
git diff --stat docs/
```
