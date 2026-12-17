# Pre-registro: puntos por equipo NBA (17/12/2026)

Congelado en este commit, ANTES de ajustar o evaluar nada. Lo fijó Claude con la regla de autonomía del usuario; se le
informa después. Es el mercado "total del equipo" (team total) de las casas.

## Modelo

El mismo de `PREREGISTRO_equipo.md`: `app/services/nba_model.py` con `Params(ventaja_local=1.5)`. Para cada partido hay
dos casos, uno por equipo:
- puntos del equipo ~ N(proy_equipo, k · σ_equipo), con proy_local / proy_visitante de `analizar_partido` y σ_equipo =
  desvío de los puntos del equipo en sus últimos 10 (mínimo `STD_MIN`).
- k se ajusta en **2024-25**, k ∈ {0,50; 0,55; …; 3,00}, el de menor Brier (empate → el más cercano a 1). Se reporta si
  queda en el borde.

No se toca el total del partido (k = 1,3 en prueba) ni el Elo calibrado.

## Línea sustituta

piso(media de los puntos del equipo en sus últimos 10) + 0,5, solo con partidos anteriores. Evento: puntos reales del
equipo > línea (prórroga incluida, como liquidan las casas). Entran los partidos donde los dos equipos tienen ≥ 10
partidos previos.

## Evaluación: hacia adelante

La temporada 2026-27 ya se miró para los mercados de equipo, así que la decisión se toma **solo con partidos de
2026-27 desde el 17/12/2026 (fecha de Nueva York)**, que hoy no se jugaron. Formal: **≥ 20 fechas y ≥ 600 casos
(300 partidos)**, o el **15/03/2027**, lo que pase primero; antes, solo avance.

Informativo, sin peso en la decisión: se reporta también 2026-27 hasta el 16/12.

## Criterios

- C0: Brier < el de la probabilidad fija (frecuencia de over de 2024-25), IC 90 % bootstrap por partido (2.000
  remuestreos, semilla 2026) con límite inferior > 0.
- C1: Brier < el de k = 1 (el modelo sin ajustar).
- C2: en cada tramo de 0,1 con n ≥ 100, |observada − predicha| ≤ 0,05; sin tramos con n ≥ 100 no se cumple.
- C3: picks con lado ≥ 0,60: acierto ≥ 0,524 y ≥ probabilidad media del lado − 0,03; sin picks no se cumple.

Pasa si cumple los cuatro. No se publica sin compararlo contra líneas reales.

## Líneas reales (para la vuelta de las 12:47, sin gastar créditos acá)

En The Odds API el total por equipo es el mercado `team_totals`, que se pide por partido (endpoint de evento): sumarlo al
snapshot de jugador cuesta +1 crédito por partido (~5 por día; de 18 a ~23). **No se cambia el presupuesto sin avisarle a
Hoover.**
