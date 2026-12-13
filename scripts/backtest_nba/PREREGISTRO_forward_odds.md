# Pre-registro: prueba hacia adelante del modelo de jugador NBA contra líneas reales (13/12/2026)

Congelado en este commit, ANTES de tener una sola línea real. Lo fijó Claude con la regla de autonomía del usuario
(el usuario eligió The Odds API gratis el 13/12/2026).

## Qué se compara

- **Modelo:** `nba_jugador.analizar_jugador(..., variante="CAL")` en este commit, solo mercados validados
  (PRA, P+A, R+A), calculado con partidos anteriores a la fecha del partido.
- **Mercado:** snapshots diarios de `scripts/odds_nba.py` (`app/services/nba_odds/*.csv`), casas de la región `us`.
  Por jugador, mercado, partido y línea: probabilidad sin margen de cada casa
  = (1/over) / (1/over + 1/under), y después la mediana entre casas. Cuota usada para el pick: la mediana entre casas
  de la cuota del lado elegido (no se elige la mejor casa: el usuario apuesta en Betano, que no está en la API).
- **Resultado:** estadística real de `nba_jugadores/*.csv`. Si el jugador no jugó, la línea se anula (como en las
  casas). Push imposible: las líneas son x,5; si llega una línea entera y sale exacta, se anula.
- Cruce de nombres: sin tildes, minúsculas, sin puntos ni sufijos (Jr, Sr, II, III); si un nombre no se encuentra o
  coincide con más de un jugador, la línea se descarta y se cuenta.

## Regla de pick

Lado (over o under) con probabilidad del modelo ≥ 0,55 Y al menos 0,05 por encima de la probabilidad sin margen del
mercado para ese lado. Una unidad por pick a la cuota mediana.

## Métricas y criterio

- Brier del modelo vs Brier del mercado sin margen, sobre TODAS las líneas con resultado.
- Picks: cantidad, % de acierto, ROI y su IC 90 % bootstrap (remuestreo por fecha, 2.000, semilla 2026).
- **Evaluación formal:** cuando haya 300 picks o el 15/03/2027, lo que pase primero. Antes de eso, los números se
  reportan como avance y NO se usan para decidir nada.
- **El modelo sirve para publicar picks de jugador NBA** si en la evaluación formal se cumple al menos una:
  - Brier del modelo < Brier del mercado, con IC 90 % de la mejora con límite inferior > 0; o
  - ROI con IC 90 % con límite inferior > 0.

  Si no se cumple ninguna, el modelo no le gana al mercado y no se publica como pick (se puede usar como dato).
