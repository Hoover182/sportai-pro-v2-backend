# Pre-registro: modelo de jugadores anclado al equipo (28/11/2026)

Congelado en este commit, ANTES de escribir el harness y de mirar ningún
resultado de jugadores. Diseño aprobado por el usuario el 28/11/2026. Nada de
lo que sigue se ajusta mirando resultados.

Los datos (CSV de partidos y de jugadores) se congelan con SHA-256 después de
mergear el backfill de jugadores que está corriendo, y antes de correr nada;
se anotan acá como enmienda, junto con la lista de ligas con 80% o más de
cobertura.

## Por qué

El usuario quiere pronósticos de jugador (marca, tiros) y combinadas equipo +
jugador para el contenido y para comparar con cuotas de Betano. El modelo de
jugadores de producción (`player_model.py`) **nunca se backtesteó**. Usa el
promedio de toda la temporada del jugador, sacado de archivos de julio y
agosto (`jugadores_data`), con Poisson puro. No mira al rival, ni cuántos goles
y tiros se espera que haga el equipo, ni cuántos minutos va a jugar. Tampoco
hay forma coherente de combinar jugador y equipo.

Con equipos aprendimos que los mercados que no se validan fallan (goles,
corners, tarjetas). **Nada de jugadores se muestra ni se recomienda como
pronóstico hasta pasar esto.**

## Lo que ya se miró antes de escribir esto

- Solo cobertura, sin resultados de ningún modelo. `jugadores_partidos.csv`
  (28/11): 255.025 filas de 8.226 partidos. Partidos terminados con jugadores:
  32% en ago-dic 2025, 55% en ene-jun 2026 y 47% en jul-nov 2026. En las ligas
  principales (LaLiga, Serie A, Brasileirao, Liga MX, MLS, Colombia, Argentina,
  Ecuador), entre 96% y 100% desde agosto.
- El backfill del 28/11 suma partidos y 26 columnas nuevas (faltas, pases,
  etc.). Las columnas nuevas **solo existen en partidos descargados desde el
  28/11**, así que acá no se evalúan mercados que dependan de ellas (faltas
  por jugador): quedan para un pre-registro posterior.
- Nunca se calculó una tasa de gol ni de tiros de jugador contra resultados.

## Modelo H-J (el que se evalúa)

Para cada partido y cada jugador **que fue titular** (ver "Alineación"):

1. **Equipo:** la distribución de goles y de tiros totales y al arco del
   equipo sale del modelo de producción (`main` congelado al momento de
   correr), con el harness point-in-time de siempre: reloj en inicio − 1 h y
   datos anteriores.
2. **Parte del jugador.** Su participación en lo que hace el equipo cuando
   está en cancha, con datos de los 365 días anteriores:
   - goles: s_g = goles del jugador / goles del equipo **en los partidos que
     jugó**, ponderado por minutos;
   - lo mismo para tiros totales (s_t) y tiros al arco (s_a).
   - **Encogimiento hacia su posición** (G, D, M, F, según la API):
     s = (x_jugador + k · s_posición · n_equipo) / (n_equipo_jugado + k · n_equipo),
     con *k* en "partidos equivalentes" (ver "Elección").
3. **Minutos esperados de un titular:** el promedio de minutos del jugador en
   sus últimas 10 titularidades (365 días), con tope de 90. Fracción f = m̂/90.
4. **Simulación conjunta:** en cada simulación del partido, cada gol (y cada
   tiro) del equipo se asigna al jugador con probabilidad s · f (Binomial sobre
   el total del equipo). Así jugador y equipo salen del **mismo** sorteo, y la
   combinada "gana el equipo y marca el jugador" sale directa, sin multiplicar.

**Requisito para entrar:** el jugador tiene que tener 5 o más titularidades en
los 365 días anteriores, y el equipo, 3 o más partidos con stats (el mismo
criterio de producción).

## Alineación

En la práctica el pick se arma con la alineación confirmada, que sale una hora
antes. En el backtest se usa la columna `titular` del partido, como si
se supiera la alineación: **solo se evalúan titulares.** Los suplentes quedan
afuera de este pre-registro.

## Mercados que se evalúan

| Serie | Evento | Por qué |
|---|---|---|
| J-gol | El jugador marca (1 gol o más) | El mercado de jugador más jugado |
| J-arco | 1 tiro al arco o más | Pick frecuente en combinadas |
| J-tiros2 | 2 tiros totales o más | Ídem |

Cada serie decide sola.

## Datos

- **CSV de partidos:** `futbol_partidos.csv` de `main` al congelar. **CSV de
  jugadores:** `jugadores_partidos.csv` de `main` después de mergear el
  backfill. Copias congeladas con SHA-256 anotado.
- **Ligas:** solo las que tienen 80% o más de cobertura de jugadores en el
  período (lista fijada al congelar, a partir de la cobertura, sin resultados).
- **Elección:** 01/08/2025 al 31/03/2026.
- **Evaluación:** 01/04/2026 al 28/11/2026.
- **Confirmación con datos nuevos:** 29/11/2026 al 06/03/2027, en la misma
  corrida única de marzo.

## Elección (01/08/2025 al 31/03/2026)

*k* ∈ {2; 5; 15} partidos equivalentes, uno solo para las tres series: el de
menor Brier promedio de J-gol, J-arco y J-tiros2. Redondeo a 4 decimales; si
hay empate, el *k* más grande (el más conservador).

## Referencias

- **R1, la tasa del propio jugador:** la fracción de sus titularidades de los
  365 días anteriores en las que pasó el evento, con encogimiento hacia la
  tasa de su posición con el mismo *k* elegido. Es la referencia "sin modelo"
  más honesta: lo que diría alguien que mira su historial.
- **R0, la tasa de la posición** en la liga (365 días): informativa.

## Criterios (evaluación)

Por serie:

- **C5 (contra la tasa del jugador):** el Brier de H-J mejora contra R1, con
  límite inferior del IC90 de la mejora > 0.
- **C4 (exceso de confianza):** en el 10% de pronósticos más altos de la serie,
  "real − prometido" no se pasa en más de 3 pt (límite superior del IC90
  ≥ −3 pt).

Una serie **pasa** si cumple C5 y C4.

**C6 (combinada equipo + jugador), solo para las series que pasan:**
"gana el equipo del jugador y pasa el evento" con la simulación conjunta, contra
el producto ingenuo de las dos probabilidades del modelo (P de que gane el
equipo, según el 1X2, por P del evento del jugador, según H-J), como si fueran
independientes. Pasa si el Brier
conjunto mejora contra el producto (límite inferior del IC90 > 0) y C4 (mismo
criterio) se cumple en la combinada.

## Qué pasa según el resultado

| Resultado | Qué se hace |
|---|---|
| La serie pasa C5 y C4 | Se puede mostrar en la app y usar en el guion y en los picks, con la alineación confirmada |
| La serie falla | No se muestra como pronóstico. Como dato curioso se puede dar el historial real del jugador (ej. "marcó en 6 de sus últimos 10") |
| Pasa la serie y además C6 | Se habilitan las combinadas equipo + jugador de esa serie |
| Pasa la serie pero falla C6 | La serie se muestra sola; no se arman combinadas con ella |

Nada se implementa sin OK del usuario. Si algo que pasó falla en la
confirmación de marzo (mismos criterios), se oculta y se charla.

## Bootstrap

2.000 remuestreos por bloques de semana ISO, percentiles 5 y 95, semilla
2026, mejora pareada por partido y jugador (`analizar.ic_bloques`).

## Verificación antes de correr

- El harness reproduce exactamente el modelo de equipo de producción en 30 o
  más partidos (como siempre).
- La suma, sobre los titulares, de los goles esperados de cada jugador no puede
  pasar los goles esperados del equipo. Es un control de que la asignación es
  coherente.
- Un jugador con 0 goles en su historial da probabilidad > 0, por el
  encogimiento.

## Informativo (no decide nada)

- Calibración por bandas de cada serie; sesgo por posición y por liga.
- Comparación con el `player_model.py` actual (promedio de temporada, Poisson),
  para saber cuánto mejora.
- Penales: cuántos goles de jugador son de penal. El modelo no distingue al
  pateador, y es una mejora candidata.
- Con cuotas de Betano (si hay histórico disponible): solo descriptivo.

## Fuera de este pre-registro

- Suplentes y "marca en cualquier momento" sin alineación confirmada.
- Faltas, tarjetas y pases por jugador (las columnas nuevas recién empiezan).
- Asistencias, "marca primero" y "marca 2 o más".
- Modelo en vivo.

## Enmienda 1 (28/11/2026, detalle de implementación, antes de mirar resultados)

- **Qué grilla de goles se usa.** Para "el jugador marca" se usa la grilla de
  goles del partido sin reescalar (la que usan los mercados de goles en
  producción). Para la combinada de C6 ("gana el equipo y pasa el evento") se
  usa la reescalada por Elo (`grid_handicap`), la misma con la que producción
  calcula el 1X2, para que "gana el equipo" coincida con la app.
- **Tiros.** La media y el *k* de tiros de cada equipo se toman tal como
  entran al muestreo de producción, con la corrección del local y los topes.
  Los tiros del jugador se reparten del total del equipo: si el total es
  Gamma-Poisson con media μ y *k*, la parte del jugador con probabilidad p es
  Gamma-Poisson con media p·μ y el mismo *k*. Es exacto, sin simulación. Lo
  mismo para los goles: Binomial sobre cada casilla de la grilla.
- **Verificación hecha (`harness_jugadores.py`).** 40 de 40 partidos
  próximos iguales a `main` sin parches (85816b8). En 5 partidos jugados, la
  grilla suma 1 y la grilla reescalada reproduce exactamente el 1X2 de
  producción.


## Enmienda 2 (28/11/2026, datos congelados, antes de correr)

- **CSV de partidos:** `futbol_partidos.csv` de `main` en 85816b8, copiado como
  `datos_jug_partidos_85816b8.csv` (SHA-256 empieza con 4a0158259f94e45b).
- **CSV de jugadores:** `jugadores_partidos.csv` de analista-futbol en 795b9b6
  (PR #19, backfill del 28/11: 10.511 partidos), copiado como
  `datos_jug_jugadores_795b9b6.csv` (SHA-256 empieza con 656af72cb958e570).
- **Ligas (80% o más de cobertura de jugadores en elección y en evaluación,
  con al menos 30 partidos terminados en cada período; contadas sin ningún
  resultado de modelo):** Brasileirao, Bundesliga, Division Profesional - Clausura, Eredivisie, La Liga, Liga Colombia, Liga MX, Liga Pro Ecuador, Liga Profesional Argentina, Ligue 1, MLS, Premier League, Premier League Egipto, Primeira Liga, Primera Division Chile, Primera Division Peru, Pro League Arabia, Pro League Belgica, Serie A, Serie B Italia, Super Lig Turquia.
  Son 21 ligas: 4.023 partidos con jugadores en la elección y 4.237 en la
  evaluación.

## Enmienda 3 (28/11/2026, cómo se calcula la parte del jugador, antes de mirar resultados)

- **Exposición.** Cada partido del historial (365 días, cualquier competencia
  de `jugadores_partidos.csv`, titular o no, con minutos > 0) aporta una
  exposición e = total del equipo en ese partido × minutos / 90. Hay una
  exposición para goles, otra para tiros totales y otra para tiros al arco.
- **Participación cruda:** Σ evento del jugador / Σ e.
- **Encogimiento en "partidos equivalentes":**
  s = (Σ evento + k · s_pos · T̄) / (Σ e + k · T̄), donde T̄ es el total medio
  del equipo por partido en ese historial y s_pos es la participación de la
  posición: la misma cuenta con todos los jugadores de esa posición, en los
  365 días anteriores al primer día del mes del partido.
- **Tasas de referencia R1:** sobre las titularidades del historial,
  (casos + k · r_pos) / (n_titular + k), con r_pos la tasa de la posición por
  titularidad (misma ventana mensual) y el mismo *k* elegido.
- **Probabilidad del jugador:** p = min(s · f, 0,95). Goles: Binomial sobre
  cada cantidad de goles del equipo según la grilla. Tiros: Gamma-Poisson con
  media p·μ y el *k* del equipo (Poisson si el equipo no tiene *k*).
- **Gana el equipo (C6):** goles en los 90 minutos (`goles_90_*` si están, si
  no `goles_*`).
- **Filtro de partidos:** sin error del harness, 5 o más previos por equipo y
  `datos_ok` de los dos equipos (el filtro de producción).

## Enmienda 4 (28/11/2026, nulos de la API, antes de mirar resultados)

La prueba de humo, con 4 partidos de la elección, mostrando solo
probabilidades y sin resultados, dio casi todo vacío. Causa: api-football
manda `null` y no 0 cuando el jugador no hizo goles o no tiró. Regla:
- **Goles:** null = 0.
- **Tiros totales y al arco:** null = 0 si en ese partido algún jugador tiene
  el dato registrado. Si ninguno lo tiene, el partido no tiene ese dato: no
  cuenta ni para la historia ni como resultado de la serie.

## Enmienda 5 (28/11/2026, control de coherencia, antes de mirar resultados)

En la prueba de humo, la suma de las partes de goles de los titulares de un
equipo dio 1,07 (el control del pre-registro pide 1 o menos). Arreglo: por
partido, equipo y serie, si la suma de las partes de los titulares evaluables
pasa de 1, se multiplican todas por 1 / suma.
- (Agregado a la enmienda 5, después de un corte del script y sin haber visto
  ningún resultado.) Si el equipo no tuvo goles o tiros en todo el historial
  del jugador (denominador 0), la participación es la de su posición.
