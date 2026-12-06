# Modelo matemático de la evacuación

Estado al 2026-12-06. Describe el modelo **después de A0** (`tareas/A0-convergencia.md`): flujo con tiempo de viaje y capacidad compartida (A0c), y convergencia con reparto (A0a y A0b). Cuando el código y este documento no coinciden, manda este documento y se corrige el código.

El modelo tiene cuatro partes, que se ejecutan juntas en cada paso de tiempo:

| Parte | Pregunta que responde | Sección |
| --- | --- | --- |
| Demanda | ¿Cuántas personas salen, de dónde, cuándo y en qué modo? | 2 |
| Flujo | ¿Cómo avanzan por las calles y dónde se forman colas? | 3 |
| Amenaza | ¿Cuándo se cierra cada tramo, cuándo lo alcanza el fuego y quién queda en riesgo? | 4 |
| Convergencia | ¿Por qué rutas se manda a cada sector y en qué proporción? | 5 |

---

## 1. Conjuntos, tiempo y parámetros

### Conjuntos

| Símbolo | Qué es |
| --- | --- |
| $\mathcal{S}$ | Sectores del cerro (4 en la hackatón) |
| $\mathcal{M} = \{\text{auto}, \text{pie}\}$ | Modos de viaje |
| $G_m = (V_m, E_m)$ | Grafo dirigido de la red del modo $m$. Cada tramo $e = (u, v) \in E_m$ |
| $\mathcal{R}_{s,m}$ | Rutas del catálogo para el sector $s$ y el modo $m$. Una ruta es una secuencia de tramos $r = (e_1, \dots, e_{n_r})$ |
| $\mathcal{D}_{s,m}$ | Nodos de destino: el nodo final de cada ruta de $\mathcal{R}_{s,m}$ |
| $\mathcal{G}$ | Grupos de personas (sección 2) |

### Tiempo

El tiempo $t$ se mide en minutos **desde la alerta** ($t = 0$). La simulación avanza en pasos $t_k = t_0 + k\,\Delta$, con $\Delta = 1$ min y $t_0 = \min(0, \lfloor \min_g \tau_g \rfloor)$: empieza antes de la alerta si alguien sale antes. El paso $k$ cubre el intervalo $I_k = [t_k, t_k + \Delta)$.

### Parámetros

| Símbolo | Qué es | Valor base | Código / supuesto |
| --- | --- | --- | --- |
| $P_s$ | Residentes del sector $s$ | Censo 2024 | `sectores[*].poblacion` |
| $\pi$ | Fracción de residentes presentes | 1,0 | `pct_presentes` |
| $a$ | Fracción que evacúa en auto | 0,30 | `proporcion_auto_pie` |
| $p_{\text{pre}}$ | Fracción que sale antes de la alerta | 0,20 | `pct_sale_antes` (P5) |
| $p_{\text{no}}$ | Fracción que no sale | 0,05 | `pct_no_sale` (P5) |
| $p_{\text{ob}}$ | Fracción que sigue la ruta asignada | 0,70 | `pct_obedece` (P5) |
| $t_5,\ t_{95}$ | Minutos en que salió el 5 % y el 95 % de quienes salen con la alerta | 15, 50 | `tiempo_salida` (P5) |
| $n_c$ | Cohortes de salida por grupo | 10 | `cohortes_salida` |
| $L_e$ | Largo del tramo | OSM | `length` |
| $T_e$ | Tiempo de viaje a flujo libre del tramo (min) | $\max(0{,}1,\ L_e / v_e)$ | `time` / `_tiempo_tramo` |
| $C_e$ | Capacidad de salida del tramo (personas/min) | tabla × pistas | `_capacidad` |
| $c_e$ | Minuto de cierre del tramo | contrato de cierres | `closes_at` |
| $\theta$ | Umbral de margen | 10 min | `umbral_margen` |
| $K$ | Máximo de rutas por sector, y de opciones por sector en la búsqueda | 3 | `rutas_plan` |
| $\Delta_c$ | Cada cuántos minutos se revisa el plan | 1 | `cada_min` |

En auto, $C_e$ se expresa en **personas**/min, con la ocupación de los vehículos incluida en la tabla.

---

## 2. Demanda

**(D1) Población presente por sector y modo**

$$N_{s,\text{auto}} = \pi\,P_s\,a, \qquad N_{s,\text{pie}} = \pi\,P_s\,(1 - a)$$

**(D2) Momento de salida.** Cada $N_{s,m}$ se divide en tres partes:

$$N^{\text{pre}}_{s,m} = p_{\text{pre}}\,N_{s,m}, \qquad
N^{\text{al}}_{s,m} = (1 - p_{\text{pre}} - p_{\text{no}})\,N_{s,m}, \qquad
N^{\text{no}}_{s,m} = p_{\text{no}}\,N_{s,m}$$

con la restricción $p_{\text{pre}} + p_{\text{no}} \le 1$.

**(D3) Obediencia, solo entre quienes salen con la alerta.** Antes de la alerta no hay ruta asignada, y quien no sale no elige ruta. Por eso $p_{\text{ob}}$ se aplica solo a $N^{\text{al}}$:

$$N^{\text{al}}_{s,m,1} = p_{\text{ob}}\,N^{\text{al}}_{s,m}, \qquad N^{\text{al}}_{s,m,0} = (1 - p_{\text{ob}})\,N^{\text{al}}_{s,m}$$

Los grupos que resultan, cada uno con tamaño $N_g$, minuto de salida $\tau_g$ y ruta:

| Grupo | Tamaño | Minuto de salida $\tau_g$ | Ruta |
| --- | --- | --- | --- |
| Sale antes de la alerta | $N^{\text{pre}}_{s,m}$ | Con raster de llegada (T07): el minuto en que el fuego queda a $d_{\text{esp}}$ = 1 km del sector, si es antes de la alerta; si no, esa población sale con la alerta, pero cada cohorte suya sale en $\min(\tau_k, t_F)$, con $t_F$ el minuto en que el fuego queda a $d_{\text{esp}}$. Sin raster: $-U(5, 30)$ | La más rápida del catálogo |
| Sale con la alerta y obedece: cohorte $i = 0, \dots, n_c - 1$ | $N^{\text{al}}_{s,m,1} / n_c$ | $F^{-1}\!\left(\frac{i + u_i}{n_c}\right)$, con $u_i \sim U(0, 1)$ | La del plan (M8) |
| Sale con la alerta y no obedece: cohorte $i$ | $N^{\text{al}}_{s,m,0} / n_c$ | ídem | La más rápida del catálogo |
| No sale | $N^{\text{no}}_{s,m}$ | $\infty$ | — |

Del total presente, la fracción que sigue la ruta asignada es $p_{\text{ob}}\,(1 - p_{\text{pre}} - p_{\text{no}})$: 0,70 × 0,75 = 52,5 % con los valores base.

**(D4) Curva de salida Weibull**

$$F(t) = 1 - e^{-(t/\lambda)^{\kappa}}, \qquad
\kappa = \frac{\ln\!\big(\ln 0{,}05 / \ln 0{,}95\big)}{\ln(t_{95} / t_5)}, \qquad
\lambda = \frac{t_5}{(-\ln 0{,}95)^{1/\kappa}}$$

Así $F(t_5) = 0{,}05$ y $F(t_{95}) = 0{,}95$, con $0 < t_5 < t_{95}$. La cohorte $i$ se toma de la franja de probabilidad $[i/n_c, (i+1)/n_c)$ (muestreo estratificado), de modo que pocas cohortes representan bien la curva.

**(D5) Control de la curva** (no bloquea la corrida)

$$F^{-1}(0{,}5) < 75 \text{ min}$$

---

## 3. Flujo: modelo de cola puntual por tramo

La gente viaja en **paquetes**: porciones de un grupo que van juntas. Un paquete $j$ tiene:

| Variable | Qué es |
| --- | --- |
| $g_j$ | Grupo al que pertenece (de ahí su sector $s_j$ y su modo $m_j$) |
| $q_j$ | Personas |
| $\rho_j = (e^1_j, e^2_j, \dots)$ | Camino que le falta; $e^1_j$ es el tramo donde está |
| $\alpha_j$ | Minuto en que entró a $e^1_j$ |
| $\ell_j = \alpha_j + T_{e^1_j}$ | Minuto en que **puede** salir del tramo (llegó a su final) |
| $x_j$ | Minuto en que **sale** del tramo |

Variables por tramo:

| Variable | Qué es |
| --- | --- |
| $n_e(t)$ | Personas en el tramo $e$ (viajando o en cola) |
| $y_{e,k}$ | Personas que salen de $e$ durante el paso $k$ |

### Ecuaciones e inecuaciones

**(F1) Tiempo de viaje.** Nadie sale de un tramo antes de recorrerlo:

$$x_j \ge \ell_j = \alpha_j + T_{e^1_j}$$

**(F2) Paso de tiempo.** Si el paquete sale durante el paso $k$:

$$x_j = \max(\ell_j, t_k), \qquad \ell_j < t_k + \Delta$$

**(F3) Capacidad compartida.** Lo que sale de un tramo en un paso no supera su capacidad, **sumando todos los grupos y sectores** que lo usan:

$$y_{e,k} = \sum_{j \text{ sale de } e \text{ en } k} q_j \;\le\; C_e\,\Delta$$

**(F4) Orden de llegada (FIFO) y sin capacidad ociosa.** Los paquetes salen de $e$ en orden de $\ell_j$ (y de creación en empate). Si queda capacidad y hay alguien listo, sale:

$$y_{e,k} = \min\Big(C_e\,\Delta,\ \sum_{j \in e,\ \ell_j < t_k + \Delta} q_j\Big)$$

Un paquete que sale solo en parte se divide: lo que no cupo se queda en $e$ con el mismo $\ell_j$.

**(F5) Enlace entre tramos.** Quien sale de un tramo entra al siguiente en ese mismo minuto, y puede recorrer varios tramos cortos en un paso:

$$\alpha_{j'} = x_j, \qquad \rho_{j'} = (e^2_j, e^3_j, \dots)$$

**(F6) Llegada.** Si $e^1_j$ era el último tramo, las $q_j$ personas llegan al destino en $x_j$.

**(F7) Conservación por tramo**

$$n_e(t_{k+1}) = n_e(t_k) + \text{entradas}_{e,k} - y_{e,k} - \text{en riesgo}_{e,k}$$

**Sin restricción de almacenamiento.** $n_e$ no tiene límite: la cola es «puntual» y no ocupa espacio, así que nunca bloquea el tramo anterior.

**(F8) Diagnóstico de cola desbordada.** No cambia el flujo; marca dónde el supuesto anterior falla. El almacenamiento del tramo es

$$S_e = \frac{L_e \cdot \text{pistas}_e}{\delta_m}$$

con $\delta_m$ los metros de tramo por persona en cola (auto 3,0: 7,5 m por vehículo con 2,5 personas; pie 0,25: 4 personas/m² en 1 m de ancho; ambos a calibrar). Sea $n^{\text{cola}}_e(t)$ la gente **en cola** en el tramo al final del paso: la que ya lo recorrió ($\ell_j < t_k + \Delta$) pero no salió por falta de capacidad. Quien va pasando no cuenta, porque circula a densidad libre. Si $\max_t n^{\text{cola}}_e(t) > S_e$, el tramo se reporta como **cola desbordada**: ahí el modelo subestima la congestión.

---

## 4. Amenaza y riesgo

El contrato de cierres da $c_e$ para algunos tramos. El cierre vale en **ambos sentidos**, y si un par tiene varios cierres gana el más temprano:

$$c_{uv} = c_{vu} = \min\{\text{cierres de } (u,v) \text{ o } (v,u)\}, \qquad c_e = \infty \text{ si no hay cierre}$$

Un tramo está **cerrado preventivamente** en $t$ si $t \ge c_e$. El contrato calcula $c_e$ con un margen ($m$ = 100 m): el cierre llega antes que el fuego.

Cada tramo tiene además su **alcance** $a_e$, el minuto en que el fuego llega al tramo mismo (`reaches_at`, calculado desde el raster de llegada con el radio de una celda). Vale en ambos sentidos como el cierre, y:

$$a_e = \begin{cases} \texttt{reaches\_at} & \text{si el contrato lo trae} \\ \infty & \text{si trae } \texttt{reaches\_at = null} \text{ (el fuego nunca llega)} \\ c_e + N & \text{si no trae la clave } (N = 5 \text{ min, a calibrar}) \end{cases}$$

El cierre preventivo sirve para **definir rutas** (salida, convergencia y reruteo de quien no ha salido). El alcance decide **quién queda en riesgo**. Si la ruta ya está definida, se sigue.

**(R1) Atrapados por el fuego.** Al inicio del paso $k$, quien está en un tramo alcanzado queda en riesgo:

$$t_k \ge a_e \;\Rightarrow\; R \mathrel{+}= n_e(t_k), \quad n_e(t_k) = 0$$

**(R2) Entrada a un camino.**

- *Al salir del origen*, ningún tramo del camino puede estar cerrado preventivamente: $\forall e \in \rho_j:\ t_k < c_e$.
- *En camino*, al pasar al tramo siguiente, ningún tramo del camino que falta puede estar alcanzado: $\forall e \in \rho_j:\ t_k < a_e$. Los tramos cerrados preventivamente se pueden seguir usando.

Si no se cumple, el paquete se reruta desde el nodo donde está (R3), evitando los tramos cerrados (al salir) o alcanzados (en camino).

**(R3) Reruteo**, en este orden:
1. el resto de una ruta del catálogo de su sector y modo que pase por ese nodo y no tenga tramos bloqueados (la más rápida);
2. el camino más rápido en $G_m$ sin tramos bloqueados hasta un destino de $\mathcal{D}_{s,m}$;
3. si no hay ninguno, el paquete queda atrapado y en riesgo.

---

## 5. Convergencia: margen, reparto y plan

Cada $\Delta_c$ minutos, desde $t = 0$, el sistema recalcula el plan con estos datos:

| Dato | Definición |
| --- | --- |
| $d_{s,m}(t)$ | Personas que aún no salen: $\sum N_g$ sobre los grupos de $(s, m)$ que no han salido y tienen $\tau_g < \infty$ |
| $\bar\tau_{s,m}(t)$ | Salida del último de ellos: $\max \tau_g$ sobre esos grupos ($t$ si no queda ninguno) |
| $Q_r(t)$ | Mayor ocupación actual en los tramos de la ruta, solo del modo de la ruta: $\max_{e \in r} n_{e,m}(t)$ |
| $C_r$ | Capacidad del cuello de la ruta: $\min_{e \in r} C_e$ |

**(M1) Margen de la ruta $r$ si recibe la fracción $f$ de la demanda de su sector**

$$M_r(f, t) = \min_{i = 1..n_r} \Big[\, c_{e_i} - \Big(\bar\tau_{s,m} + \sum_{l < i} T_{e_l} + \frac{f\,d_{s,m} + Q_r}{C_r}\Big) \Big]$$

En palabras: la hora de cierre de cada tramo menos la hora en que pasaría por él el último evacuado, es decir, su salida, más el viaje hasta ese tramo, más la espera en el cuello. El margen de la ruta es el de su peor tramo.

**(M2) Descarte.** Una ruta sobrevive si sirve aunque no se le mande a nadie más:

$$M_r(0, t) \ge \theta$$

**(M3) Reparto proporcional a la capacidad** dentro del conjunto $A \subseteq \mathcal{R}_{s,m}$ de rutas asignadas al sector:

$$f_r = \frac{C_r}{\sum_{r' \in A} C_{r'}}, \qquad \sum_{r \in A} f_r = 1$$

Con este reparto, la espera por la demanda nueva es **igual en todas las rutas del conjunto**: $f_r\,d / C_r = d / \sum_{A} C$. Es más corta que mandar a todos por una sola ruta: $d/\sum_A C < d/C_r$.

**(M3b) Tiempo estimado de evacuación del conjunto.** Repartir acorta la espera, pero puede mandar gente por rutas más largas. El conjunto se evalúa por el momento en que termina su ruta más tardía:

$$E(A, t) = \max_{r \in A} \Big[\, T_r + \frac{f_r\,d_{s,m} + Q_r}{C_r} \Big], \qquad T_r = \sum_{e \in r} T_e$$

Con poca demanda gana la ruta más rápida sola; con mucha, conviene repartir, porque la espera baja más de lo que sube el viaje. Así el reparto es **adaptativo**.

**(M4) Factibilidad.** Un conjunto es factible si todas sus rutas cumplen el umbral con su fracción:

$$\mathrm{M}(A, t) = \min_{r \in A} M_r(f_r, t) \;\ge\; \theta$$

**(M5) Plan del cerro.** Para cada modo, se elige un conjunto $A_s$ por sector entre sus opciones $\mathcal{O}_s$: las $K$ mejores combinaciones factibles de sus $K$ rutas sobrevivientes de mayor margen. Gana el plan que maximiza, **en este orden**:

$$\Big(\ \big\lfloor \min_s \mathrm{M}(A_s) \big\rfloor,\quad -X(A),\quad -\sum_s E(A_s)\ \Big)$$

donde $X(A)$ cuenta los tramos (como pares sin sentido) que aparecen en rutas de dos o más sectores distintos. Es decir: primero el peor margen del cerro, en minutos enteros; luego, los menos cruces entre sectores; luego, el menor tiempo estimado de evacuación (M3b). Las opciones de cada sector se ordenan igual: margen, tiempo estimado y menos rutas.

**(M6) Histéresis.** Si el conjunto vigente $A_s(t - \Delta_c)$ sigue siendo factible, se mantiene.

**(M7) Decisión humana.** Si $\mathcal{O}_s = \varnothing$, el sector se marca para decisión humana (refugio en el lugar o destino alternativo) y, mientras tanto, recibe la ruta de mayor margen $\arg\max_r m_r(0)$ sin garantía de umbral. Dejarlo sin ruta hacía que, con datos reales, ningún sector recibiera plan: el margen se mide para el último en salir y el fuego cruza el cerro mismo.

**(M8) Aplicación.** Un grupo que obedece y sale en $\tau_g \ge 0$ se divide entre las rutas del plan vigente:

$$q_{g,r} = f_r\,N_g \quad \forall r \in A_{s,m}(\tau_g)$$

Quienes no obedecen y quienes salen antes de la alerta salen por la ruta más rápida del catálogo (D3).

---

## 6. Conservación e indicadores

**(C1) Balance por sector.** En todo momento:

$$\sum_{m} \big(A_{s,m} + R_{s,m} + W_{s,m} + U_{s,m}\big) = \pi\,P_s$$

con $A$ las personas que llegaron, $R$ las que están en riesgo, $W$ las que están en la red y $U$ las que no han salido (incluidas las que no salen).

**(C2) Monotonía.** $A_{s,m}(t)$ y $R_{s,m}(t)$ nunca bajan.

Indicadores que entrega la simulación:
- personas en riesgo, evacuadas, pendientes y que no salieron, por sector;
- tiempo de evacuación: el mayor $x_j$ de llegada;
- colas: $\max_t n_e(t)$ por tramo;
- historial del plan ($A_{s,m}$, fracciones, márgenes, descartes y decisiones humanas por minuto);
- **reloj de decisión**: el riesgo total $\sum_s R_s$ en función de la hora de alerta $h$, repitiendo la simulación para cada $h$ (A1).

---

## 7. En qué está basado

| Parte | Base | Qué tomamos y qué no |
| --- | --- | --- |
| Flujo (sección 3) | **Modelo de cuello de botella / cola puntual** de Vickrey (1969); **modelo de colas** de Gawron (1998), base de la simulación de tráfico MATSim (Cetin, Burri y Nagel, 2003) | Cada tramo tiene tiempo libre, capacidad de salida y orden FIFO, como en el modelo de colas. **No** tomamos su capacidad de almacenamiento (*spillback*). |
| Evacuación con ese modelo | Lämmel, Grether y Nagel (2010): evacuación de Padang ante tsunami con MATSim | Muestra que el modelo de colas sirve para evacuaciones a escala de ciudad. |
| Flujo en el tiempo con capacidad | Flujos dinámicos en redes (Ford y Fulkerson, 1958); revisión de modelos de evacuación de Hamacher y Tjandra (2002); planificación de rutas con capacidad, CCRP (Lu, George y Shekhar, 2005) | Marco conceptual. Nuestra convergencia es una **heurística**: no busca el óptimo global de esos modelos, sino un plan explicable que se recalcula cada minuto. |
| Reparto (M3) | Primer principio de Wardrop (1952): en equilibrio, las rutas usadas tienen el mismo costo | Repartir en proporción a la capacidad iguala la **espera en el cuello** entre las rutas del sector. No iguala el tiempo de viaje total. |
| Curva de salida (D4) | Curvas de respuesta en «S» de la literatura de evacuación (revisión de Pel, Bliemer y Hoogendoorn, 2012) | La forma Weibull, parametrizada por $t_5$ y $t_{95}$, es una elección del equipo (punto 5 de `conclusiones-datos.md`). El control de la mediana a 75 min viene de Elejalde et al. (2025, arXiv 2503.21497). |
| Cohortes (D3) | Muestreo estratificado por la inversa de la distribución, como el hipercubo latino (McKay, Beckman y Conover, 1979) | Una muestra por franja de igual probabilidad. |
| Capacidades y velocidades | Tablas del código por tipo de vía | **A calibrar.** Son supuestos del equipo, no valores tomados de una norma. Referencias para calibrarlas: HCM (autos) y Weidmann (1993) o Fruin (1971) (peatones). |
| Margen, umbral, plan e histéresis (sección 5) | Diseño propio (`docs/producto.md`, componente 4) | El margen sigue la idea de «tiempo disponible menos tiempo requerido» de la ingeniería de evacuación. La histéresis evita que la orden cambie cada minuto. |

---

## 8. Supuestos y límites

1. **Sin *spillback*.** Una cola larga no bloquea los tramos de atrás. Esto subestima el colapso donde la cola llega a un cruce, al tronco común de un reparto o a pasajes estrechos. La marca de cola desbordada (F8) muestra dónde pasa. Modelarlo (restricción $n_e \le S_e$, entrada condicionada a espacio, espera en el origen y una regla anti-bloqueo, como en MATSim o en el modelo de transmisión por celdas de Daganzo, 1994) queda como **feature opcional A6**, una vez que el modelo base funcione.
2. **Modos separados.** Autos y peatones usan grafos distintos y no se estorban entre sí.
3. **Pronóstico perfecto.** La convergencia conoce el contrato de cierres completo desde el minuto 0. La incertidumbre entra por el umbral $\theta$ y por adelantar o atrasar los cierres (A1).
4. **Margen conservador.** Se calcula para el último en salir del sector.
5. **Demanda por sector.** El margen de una ruta solo cuenta la demanda de su sector, más la gente que ya está en sus tramos. Los cruces entre sectores se penalizan en el plan (M5), no en el margen.
6. **Destinos sin capacidad.** Un destino recibe a todos los que llegan. Un destino queda «cerrado» solo cuando se cierran los tramos que llegan a él.
7. **Reruteo informado.** Quien encuentra su camino cerrado conoce los cierres vigentes, pero no los futuros.
8. **Comportamiento homogéneo por sector** hasta A5.
9. **Espera como si toda la demanda llegara a la vez.** M1 y M3b usan $d / \sum C$ aunque las salidas se reparten en el tiempo. Sobrevalora repartir por rutas más largas cuando la demanda es alta (con ×10 población, 99 min con convergencia contra 90 sin ella). Mejoras anotadas en A0d (`tareas/flujo-A.md`): espera $\max(0,\ t + d/\sum C - \bar\tau)$ y/o reportar la corrida con y sin convergencia.

---

## Referencias

- Cetin, N., Burri, A. y Nagel, K. (2003). *A large-scale agent-based traffic microsimulation based on queue model*. Swiss Transport Research Conference.
- Daganzo, C. F. (1994). The cell transmission model. *Transportation Research Part B*, 28(4).
- Elejalde, E. et al. (2025). arXiv:2503.21497.
- Ford, L. R. y Fulkerson, D. R. (1958). Constructing maximal dynamic flows from static flows. *Operations Research*, 6(3).
- Fruin, J. J. (1971). *Pedestrian Planning and Design*.
- Gawron, C. (1998). An iterative algorithm to determine the dynamic user equilibrium in a traffic simulation model. *International Journal of Modern Physics C*, 9(3).
- Hamacher, H. W. y Tjandra, S. A. (2002). Mathematical modelling of evacuation problems: a state of the art. En *Pedestrian and Evacuation Dynamics*.
- Lämmel, G., Grether, D. y Nagel, K. (2010). The representation and implementation of time-dependent inundation in large-scale microscopic evacuation simulations. *Transportation Research Part C*, 18(1).
- Lu, Q., George, B. y Shekhar, S. (2005). Capacity constrained routing algorithms for evacuation planning: a summary of results. *SSTD 2005*.
- McKay, M. D., Beckman, R. J. y Conover, W. J. (1979). A comparison of three methods for selecting values of input variables in the analysis of output from a computer code. *Technometrics*, 21(2).
- Pel, A. J., Bliemer, M. C. J. y Hoogendoorn, S. P. (2012). A review on travel behaviour modelling in dynamic traffic simulation models for evacuations. *Transportation*, 39(1).
- Vickrey, W. S. (1969). Congestion theory and transport investment. *American Economic Review*, 59(2).
- Wardrop, J. G. (1952). Some theoretical aspects of road traffic research. *Proceedings of the Institution of Civil Engineers*, 1(3).
- Weidmann, U. (1993). *Transporttechnik der Fussgänger*. ETH Zürich.
