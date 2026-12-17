# Pre-registro: PTS, REB, AST y P+R con distribución de conteos (16/12/2026)

Congelado en este commit, ANTES de ajustar o evaluar nada. Lo fijó Claude con la regla de autonomía del usuario; se le
informa después. Sigue a `PREREGISTRO_calibracion_v2.md`.

## Por qué

En la calibración v2, PTS, AST y P+R fallaron C2 y REB falló C0. El patrón es el mismo en los cuatro: en los tramos
0,4-0,6 el modelo promete 3 a 5 puntos más de "over" de lo que sale (por ejemplo, REB 0,5-0,6: predice 0,539, sale 0,489).
Hipótesis: la normal simétrica no sirve para conteos sesgados a la derecha (la mediana queda debajo de la media), y la
media de M2 queda algo alta. Variante nueva: binomial negativa con media escalada.

No se tocan los modelos que ya están en prueba (CAL de PRA/P+A/R+A, Elo calibrado, total k=1,3).

## Variante NB

- μ = c · media_M2, con c ∈ {0,80; 0,81; …; 1,10}.
- X ~ binomial negativa con media μ y varianza φ · μ, con φ ∈ {1,00; 1,25; …; 30,00} (φ = 1 → Poisson).
- P(over) = P(X ≥ ⌊línea⌋ + 1).
- Por mercado se elige el par (c, φ) de menor Brier en **2024-25** (empate → c más cercano a 1, después φ más chico).
  Se reporta si queda en el borde de la grilla. Los parámetros se commitean antes del primer partido evaluado.

## Casos y mercados

- Mercados: PTS, REB, AST y P+R.
- Casos como en `PREREGISTRO_jugadores.md`: jugador con ≥ 20 partidos previos y media de minutos ≥ 20 en sus últimos 10;
  línea sustituta = ⌊media de los últimos 20⌋ + 0,5; solo partidos anteriores.

## Evaluación: hacia adelante

Ya no queda temporada de jugador sin mirar, así que se evalúa **solo con partidos de 2026-27 jugados desde el 17/12/2026
(fecha de Nueva York)**, que hoy no existen.

- Evaluación formal: cuando haya **≥ 20 fechas con casos y ≥ 3.000 casos por mercado**, o el **15/03/2027**, lo que
  pase primero. Antes de eso los informes son solo de avance: no se decide nada.
- Criterios por mercado (los de la calibración v2 más uno):
  - C0: Brier < el de la probabilidad fija (frecuencia de over de 2024-25), IC 90 % bootstrap por partido con límite
    inferior > 0.
  - C1: Brier < el de M2 sin calibrar.
  - C2: en cada tramo de 0,1 con n ≥ 200, |observada − predicha| ≤ 0,05.
  - C3: picks con lado ≥ 0,60; acierto ≥ 0,524 y ≥ probabilidad media del lado − 0,03; sin picks no se cumple.
  - **C4 (nuevo): Brier < el de la variante CAL actual (normal, σ = a·√media, `CALIBRACION_A`).** Si NB no le gana a
    lo que ya hay, no entra.
- Pasa si cumple los cinco. Aun así no se publica sin líneas reales de las casas.

## Lo que no se hace

- No se re-ajusta (c, φ) mirando partidos de evaluación ni se cambia la grilla después de ver resultados.
- Si NB no pasa, no se prueba otra familia sobre estos mismos partidos sin un pre-registro nuevo con evaluación en
  partidos posteriores a ese pre-registro.

## Líneas reales (anotado para la vuelta de las 12:47, sin gastar créditos acá)

Pedir player_points, player_rebounds, player_assists y player_points_rebounds suma 4 mercados por partido: el snapshot
de jugador pasaría de 3 a 7 créditos por partido (~35 por día con 5 partidos, contra 18 hoy). Con 467 créditos alcanzaría
para ~13 días. **No se cambia el presupuesto sin avisarle a Hoover.**
