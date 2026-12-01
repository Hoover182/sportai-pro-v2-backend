# Pre-registro: tres sesgos del modelo frente al mercado (28/11/2026)

Congelado en este commit, ANTES de escribir el código de las variantes y de
correr nada. Aprobado por el usuario el 28/11/2026 ("concentrémonos acá"):
las tres partes tal como están; corners queda para después. Nada de lo que
sigue se ajusta mirando resultados.

## Por qué

El 28/11/2026 se compararon todos los mercados de Betano con el modelo, en 28
partidos: 25 del sábado con el 1X2, y 3 del domingo con todos los mercados y
con jugadores. El modelo se aparta de la casa siempre en la misma dirección
en tres lugares:

1. **Favoritos fuertes (1X2).** Cuando la casa da al favorito más de 60%, el
   modelo le da entre 11 y 35 pt menos (Real Madrid 67 contra 82; PSG 45
   contra 80). Con partidos parejos coincide dentro de unos 5 pt.
2. **Tarjetas.** El modelo espera muchas menos (Porto–Sporting: unas 5 contra
   unas 7 de la casa). En los tres partidos del domingo da 75–96% al "menos"
   donde la casa da 47–79%.
3. **Rematadores grandes (jugadores).** Haaland 2+ tiros: 65% contra 82%;
   Luis Suárez: 61% contra 88%.

La casa no es la verdad, pero un desvío tan sistemático y siempre para el
mismo lado apunta a un error del modelo. **Lo que decide es el resultado real
de los partidos, no la casa:** la comparación con cuotas solo motivó las
hipótesis.

## Lo que ya se vio (escrito antes de correr)

- **1X2:** el retrospectivo (`PREREGISTRO.md`, `resultados_retro.json`) ya
  evaluó 2026: C1 pasa contra la tasa de la liga y las probabilidades de 70% o
  más no pasaron en goles. La calibración del 1X2 por bandas en 2026 está en
  ese informativo.
- **Tarjetas:** `PREREGISTRO_multiplicador_tarjetas.md` evaluó 2026; hoy en
  producción f = 0,5 y el O/U está oculto, porque no le gana a la tasa de la
  liga.
- **Jugadores:** en la evaluación de `PREREGISTRO_jugadores.md` (abril a
  noviembre de 2026), el 10% de pronósticos más altos de 2+ tiros prometió 57,7%
  y salió 60,5% (+2,9 pt), y en tiro al arco −0,8 pt. **Esta hipótesis sale de
  ese dato.**

Por eso, en las tres partes **la evaluación en 2026 no es independiente** de
la hipótesis. Igual que en corners y en la localía, se evalúa en 2026
dejándolo escrito. **La prueba limpia es la confirmación de marzo**, con
partidos del 29/11/2026 al 06/03/2027.

## Cada parte decide sola

### Parte A — 1X2 (favoritos)

**Hipótesis H-A.** El 1X2 está "aplastado" hacia el centro. Se estira con un
exponente γ sobre las probabilidades de producción, ya con el Elo:

    p_i' = p_i^γ / Σ_j p_j^γ ,   γ ∈ {1; 1,15; 1,3; 1,5}   (γ = 1 es hoy)

- **Datos:** el mismo harness y las mismas predicciones del retrospectivo
  (`main` congelado, reloj en inicio − 1 h). Elección: jul a dic de 2025.
  Evaluación: 01/01 al 28/10/2026.
- **Elección:** el γ con menor log loss del 1X2 en la elección (4 decimales;
  si empatan, el más chico).
- **Entra si,** en la evaluación, con el γ elegido:
  1. el log loss del 1X2 mejora contra el actual (IC90 inferior > 0); y
  2. **C4 por favorito:** en los pronósticos del favorito de 60% o más,
     "real − prometido" queda dentro de ±3 pt (IC90 que corta el intervalo
     [−3; +3]) y no empeora contra el actual; y
  3. el Brier del empate no empeora de forma demostrada (IC90 superior de la
     mejora ≥ 0).
- **Si entra:** se aplica a 1X2, doble oportunidad y handicaps (salen del
  1X2). El C1 contra la tasa de la liga se reverifica con el γ elegido.

### Parte B — Tarjetas

**Hipótesis H-B.** La proyección de tarjetas se queda corta. A la media del
total del partido se le suma c · b̂, con b̂ = media de (real − proyección) en
la elección y c ∈ {0; 0,5; 1}. El reparto entre equipos no cambia.

- **Elección:** jul a dic de 2025. b̂ con IC90 por bloques; si el IC90 incluye
  0, no hay corrección. *c* con menor Brier de más de 4,5 tarjetas (línea
  central de `PREREGISTRO_multiplicador_tarjetas.md`); si empatan, el más chico.
- **Evaluación (01/01 al 28/10/2026):**
  1. **Entra** si el Brier de más de 4,5 mejora contra el modelo actual
     (IC90 inferior > 0).
  2. **Vuelve a la app** solo si además pasa **C5** (Brier de más de 4,5
     contra la tasa de la liga, IC90 inferior > 0) y **C4** (probabilidades
     de 70% o más, más y menos, en 3,5, 4,5 y 5,5: IC90 superior de "real −
     prometido" ≥ −3 pt).
  3. Si entra pero no pasa C5 y C4, la corrección se usa solo en los
     guiones, y la app sigue con el promedio de la liga.
- **Informativo:** clásicos y derbis (los cruces con más tarjetas en el
  historial) contra el resto; árbitro (ya descargado) como posible variable
  futura.

### Parte C — Rematadores (modelo de jugadores)

**Hipótesis H-C.** El modelo de jugadores se queda corto con los jugadores de
mucho volumen. Se estiran los log-odds de las probabilidades de tiros:

    logit(p') = a · logit(p),   a ∈ {1; 1,1; 1,2; 1,35}   (a = 1 es hoy)

por separado para J-arco y J-tiros2. J-gol no se toca (su C4 dio −2,1 pt,
sin señal de quedarse corto).

- **Datos:** los congelados de `PREREGISTRO_jugadores.md` (enmienda 2) y las
  mismas filas. Elección: 01/08/2025 al 31/03/2026. Evaluación: 01/04 al
  28/11/2026, **ya vista** para esta hipótesis.
- **Elección:** *a* con menor Brier en la elección; si empatan, el más chico.
- **Entra si,** en la evaluación, el Brier mejora contra el H-J actual (IC90
  inferior > 0) y C4 (10% superior) sigue cumpliéndose.
- **Informativo:** el 5% de mayor volumen (los "Haaland") contra el resto.

## Bootstrap

2.000 remuestreos por bloques de semana ISO, percentiles 5 y 95, semilla
2026, mejora pareada (`analizar.ic_bloques`).

## Qué pasa según el resultado

| Resultado | Qué se hace |
|---|---|
| La parte entra | Se propone aplicarla en producción (con OK del usuario) y en los guiones |
| La parte no entra | Nada cambia; en los guiones se sigue mirando la casa en ese mercado |
| Tarjetas entra y pasa C5 y C4 | Se propone volver a mostrar tarjetas en la app |
| Falla en la confirmación de marzo | Se vuelve atrás y se charla |

## Informativo con cuotas (no decide nada)

Con las cuotas guardadas en `cuotas_cache.json` (pocas, desde octubre) y las
que se vayan guardando: distancia modelo–casa antes y después de cada
corrección.

## Fuera de este pre-registro

- Corners: también tienen diferencias con la casa, pero menores y sin un
  sentido claro.
- Modelo en vivo.
- Cualquier corrección por liga o por equipo.

## Enmienda 1 (28/11/2026, implementación, antes de correr)

- **Parte A, datos:** las predicciones del 1X2 de `main` en eea826c ya
  corridas (`pred_ti_2025h2.csv`, `pred_ti_2026a/b.csv`; mismo harness
  point-in-time, mismo CSV congelado `datos_tiros_eea826c.csv`). El 1X2 no
  cambió desde entonces (#126 solo oculta salidas; con el #130 se verificó
  1X2 idéntico en 600 partidos). Son los partidos con stats y 5 o más previos
  por equipo (el filtro de `analizar_tiros.preparar`). Resultado a los 90
  minutos (`goles_90_*` si están, si no `goles_*`).
- **Parte A, C4 del favorito:** sobre los partidos con favorito de 60% o más
  (según cada versión), d = media de (gana el favorito − probabilidad del
  favorito). Pasa si |d| ≤ 3 pt, si el IC90 de d corta el intervalo
  [−3; +3] pt y si |d| no crece contra el modelo actual (γ = 1).
- **Parte C, datos:** las mismas filas de `analizar_jugadores.py` (cache de
  filas, *k* = 5, con la escala de coherencia de la enmienda 5). Se estira la
  probabilidad final de cada serie.
- **Parte B:** necesita la media y el *k* de tarjetas de cada partido, así
  que va con un harness propio; se anota en una enmienda aparte antes de
  correrla.

## Decisión del usuario (28/11/2026, después de ver los resultados)

La parte A no entró: log loss +0,0013, IC90 [−0,0013; +0,0038], aunque
calibra bien al favorito (de +7,6 pt a −1,4 pt). **El usuario decidió
aplicarla igual en producción (γ = 1,3)**, con una condición para los
guiones: todo pick de favorito lleva tres revisiones (modelo, casa y
contexto), y si falla alguna se cambia de mercado. Queda marcado como **no
validado**: si la confirmación de marzo no lo respalda (mismos criterios),
se apaga (`GAMMA_1X2 = 1.0`).


## Enmienda 2 (29/11/2026, implementación de la parte B, antes de correrla)

- **Harness:** `harness_tarjetas.py`, con la maquinaria de `harness_tiros.py`
  (reloj en inicio − 1 h). Guarda por partido la media final de tarjetas del
  total (`tarjetas_totales_proj`, ya con el multiplicador f = 0,5) y el *k*
  de tarjetas, que es exactamente lo que usa producción para muestrear el O/U.
  Mismos partidos que `pred_ti_*` (CSV `datos_tiros_eea826c.csv`, código de
  `main` 85816b8; las tarjetas no cambiaron desde eea826c).
- **Probabilidades:** el O/U sale exacto de la Gamma-Poisson (binomial
  negativa) con esa media y ese *k*, para el modelo actual (c = 0) y para cada
  c, en lugar de las 10.000 muestras de producción. Así la comparación entre
  versiones no tiene ruido de simulación.
- **Resultado:** tarjetas del partido = `tarjetas_local + tarjetas_visitante`
  (nulo = 0), y R1 es la tasa de más de 4,5 de la liga, como en
  `analizar_tarjetas.py`.
- **Verificación antes de correr:** en 30 partidos próximos, la media y el *k*
  capturados reproducen el O/U de producción (diferencia ≤ 2 pt, por el
  muestreo de 10.000) y el harness da lo mismo que `main` sin parches.


## Enmienda 3 (29/11/2026, parte B, antes de correr el análisis)

Se usan los mismos filtros de `analizar_tarjetas.py` (el pre-registro de
tarjetas anterior): partidos con stats, 5 o más previos por equipo, y **sin
los meses con datos de tarjetas defectuosos ya excluidos allí**
(2026-03, 2026-04, 2026-05 y 2026-09). R1 es la misma `TasaLiga` (más de 4,5,
liga, 365 días, mínimo 50).

## Decisión del 01/12/2026: gamma revertida

La parte A no pasó (log loss +0,0013, IC90 [−0,0013; +0,0038]) y se había
aplicado el 28/11 por decisión del usuario. Se revierte (GAMMA_1X2 = 1.0)
porque solo se publica lo que pasó su criterio y porque el tracking Top3
mezclaba dos modelos (gamma 1,3 en los commits aea1202, 0bdc8b1 y cf63c52).
Se re-prueba γ = 1,3, sin volver a elegirlo, en la confirmación de marzo de
2027, con el mismo criterio de la parte A.
