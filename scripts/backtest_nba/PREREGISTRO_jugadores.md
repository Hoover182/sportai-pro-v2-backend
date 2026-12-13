# Pre-registro: backtest del modelo de jugador NBA (13/12/2026)

Congelado en este commit, ANTES de correr el backtest. Los criterios los fijó Claude el 13/12/2026 con la regla de
autonomía del usuario ("hacer y avisar"), sin aprobación previa de los números: se le informan después. Nada de lo que
sigue se ajusta mirando resultados. Si no pasa, no se publica y se charla con el usuario.

## Modelo

`app/services/nba_jugador.py` en este commit: port de `C:\Users\hoove\NBA PAR.JUGA.py` (`analizar_jugador`,
`predecir_minutos`, `detectar_tendencia`, `prediccion_machine_learning`, `monte_carlo_jugador`), leyendo los CSV de
`app/services/nba_jugadores/` en vez de nba_api y usando solo partidos ANTERIORES a la fecha.

Cambios respecto del original (sin efecto buscado en el resultado):
- Monte Carlo de 10.000 normales reemplazado por la CDF normal exacta (misma cuenta, sin ruido de simulación).
- Los "últimos 10" son los últimos 10 partidos JUGADOS por el jugador (cruzando temporadas si hace falta), igual
  que el game log de nba_api, que solo trae partidos jugados.
- El Random Forest se mantiene tal cual (200 árboles, random_state=42, X = MIN, PTS, REB, AST de los últimos 10,
  predice la fila del último partido). OJO, anotado antes de correr: X contiene las mismas columnas con las que se
  arma la estadística (fuga), así que la "predicción ML" es casi el valor del último partido. Por eso se compara
  contra la variante sin RF.

Tres variantes:
- **M0 (referencia ingenua):** normal(media de los últimos 10, desvío de los últimos 10 con mínimo 1).
- **M1 (original):** pred = (estadística por minuto × minutos ponderados 10..1 + RF) / 2 × tendencia
  (1,08 si los últimos 3 superan en más de 10 % a los últimos 10, 0,92 si están más de 10 % abajo);
  media = (pred + media de los últimos 10) / 2; normal(media, desvío de los últimos 10 con mínimo 1).
- **M2 (original sin RF):** igual que M1 con pred = estadística por minuto × minutos ponderados × tendencia.

## Datos y casos

- `app/services/nba_jugadores/*.csv` (cdn.nba.com, validados contra stats.nba.com con diferencias de 1-2 por
  correcciones oficiales).
- **Ajuste:** 2024-25. **Evaluación:** 2025-26. Entran todos los tipos de partido del CSV.
- Caso = jugador en un partido que jugó, con al menos 20 partidos jugados antes (para la línea) y promedio de
  minutos de los últimos 10 ≥ 20 (jugadores de rotación, los que tienen props).
- Mercados: PTS, REB, AST, PRA, P+R, P+A, R+A.
- **Línea (sustituto de la casa, no hay líneas históricas):** piso(media de los últimos 20 partidos jugados) + 0,5.
  Resultado: over si la estadística real > línea.
- M0 y M2 se corren en todos los casos. M1 (el RF es lento) se corre en una muestra al azar de 1.500 casos por
  mercado y temporada (semilla 2026); en esa misma muestra se reportan también M0 y M2.

## Métricas

- Brier del over (principal) y log loss.
- Calibración: 10 tramos de probabilidad predicha de 0,1 de ancho; en cada tramo con n ≥ 200, |frecuencia
  observada − probabilidad media predicha|.
- Picks: lado con probabilidad ≥ 0,60 (over si p ≥ 0,60, under si p ≤ 0,40). % de acierto y probabilidad media
  predicha del lado elegido.

## Selección y criterios

1. **Elección M1 vs M2:** en 2024-25, sobre la muestra, la de menor Brier promedio de los 7 mercados (empate → M2,
   la más simple). Si se elige M1, los criterios de 2025-26 se miden en la muestra; si M2, en todos los casos.
2. Un mercado **pasa** si en 2025-26 cumple las tres:
   - **C1 mejora:** Brier del modelo elegido < Brier de M0, con IC 90 % bootstrap de la mejora por caso
     (Brier M0 − Brier modelo) con límite inferior > 0. Bootstrap por partido (se remuestrean game_id con todos sus
     casos), 2.000 remuestreos, percentiles 5 y 95, semilla 2026.
   - **C2 calibración:** en todos los tramos con n ≥ 200, |observada − predicha| ≤ 0,05.
   - **C3 picks:** acierto de los picks ≥ 0,524 (cuota 1,91 sin ganancia ni pérdida) y ≥ probabilidad media
     predicha del lado elegido − 0,03 (que no prometa de más).
3. Se reporta todo, pase o no. Aunque un mercado pase, la línea es un sustituto: pasar NO prueba que el modelo le gane
   a la línea real de la casa. Antes de publicar picks de jugadores NBA hace falta comparar contra cuotas reales.
