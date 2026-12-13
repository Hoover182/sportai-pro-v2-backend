# Pre-registro: calibración v2 del modelo de jugador NBA (13/12/2026)

Congelado en este commit, ANTES de correr. Lo fijó Claude con la regla de autonomía del usuario; se le informa después.
Sigue a `PREREGISTRO_calibracion.md` (resultados en commit de `resultados_calibracion.json`): con solo ensanchar el desvío,
ningún mercado pasó C2 y en PRA, P+R y P+A el parámetro quedó en el borde de la grilla. Hipótesis nueva: además del
desvío, la media de M2 reacciona de más a los últimos partidos; se la acerca a la línea (media de los últimos 20, que
es información previa al partido).

## Temporadas

- **Ajuste:** 2024-25.
- **Evaluación: 2023-24.** Es la única temporada con datos de jugadores que ningún backtest de jugador miró
  (2024-25 se usó para ajustar, 2025-26 y 2026-27 ya se vieron). Todos los casos usan solo partidos anteriores.
- Casos, línea y mercados: iguales que en `PREREGISTRO_jugadores.md`.

## Variante

- media' = λ · media_M2 + (1 − λ) · línea, con λ ∈ {0,0; 0,1; …; 1,0}
- σ = a · √(max(media', 0)), con a ∈ {0,5; 0,6; …; 6,0}, mínimo 1
- Por mercado se elige el par (λ, a) de menor Brier en 2024-25 (empate → el λ más grande y después el a más chico).
  Se reporta si queda en el borde de la grilla.

## Criterios por mercado, en 2023-24

Iguales que en `PREREGISTRO_calibracion.md`, con el tamaño de tramo de C2 de `PREREGISTRO_jugadores.md` (la muestra
es grande):
- C0: Brier < el de la probabilidad fija (frecuencia de over de 2024-25), IC 90 % bootstrap por partido con límite
  inferior > 0.
- C1: Brier < el de M2 sin calibrar.
- C2: en cada tramo de 0,1 con n ≥ 200, |observada − predicha| ≤ 0,05.
- C3: picks con lado ≥ 0,60; acierto ≥ 0,524 y ≥ probabilidad media del lado − 0,03; sin picks no se cumple.

Pasa si cumple los cuatro. Aun así no se publica sin líneas reales de las casas.
