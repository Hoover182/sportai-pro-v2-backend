# Pre-registro: ¿el mercado sobreestima a los favoritos fuertes en ganador NBA?

Escrito el 31/12/2026, antes de correr ningún análisis nuevo sobre esto. Solo datos hacia adelante: no hay
historial de líneas de equipo anterior al 13/12/2026.

## Por qué
En `registro_picks_nba.csv` (picks_nba, p_pick = probabilidad sin margen del mercado), el ganador en el tramo
70-80 % promete 74,1 % y da 66,7 % (n 21 al 31/12). Con todos los ganadores de p_pick ≥ 0,70 liquidados hay 43.
Puede ser ruido: con n 21 el error típico es de unos 10 puntos. Esto fija cómo se decide, antes de seguir mirando.

## Muestra
- Filas de `registro_picks_nba.csv` con tipo = equipo, mercado = ganador, apta, resultado en {0, 1}.
- Lado elegido con p_pick ≥ 0,70 (un pick por partido: el lado favorito).
- Se cuentan solo filas con snapshot ≥ 2026-12-31 (las anteriores ya se miraron y no entran en la evaluación).

## Hipótesis y criterio (se evalúa una sola vez)
- Evaluación formal cuando haya **≥ 120 picks** en la muestra.
- **H1:** diferencia media real − p_pick < 0.
  - C1: IC90 bootstrap por fecha (2.000 remuestreos, semilla 20261231) de real − p_pick entero por debajo de 0.
  - C2: la diferencia media es ≤ −0,03.
- Si C1 y C2: se ajusta k en p' = 0,5 + k·(p − 0,5) por máxima verosimilitud con los primeros 120 picks, y el k
  queda congelado en un anexo con fecha. Luego se valida con los **siguientes 120**: entra solo si el Brier de p'
  es menor que el de p con IC90 por fecha por debajo de 0.
- Si no se cumple C1 o C2: el ganador sigue con p_pick = mercado sin cambios, y esto se cierra.

## Lo que no se hace
- No se cambia p_pick ni el top diario antes de la evaluación formal.
- No se mira el tramo 60-70 ni hándicap/total con este criterio (si aparece algo ahí, pre-registro aparte).
- No se gasta ningún crédito extra de The Odds API: usa las líneas de equipo que ya baja `odds_nba.py`.
