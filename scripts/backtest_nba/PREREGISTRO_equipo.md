# Pre-registro: mercados de equipo NBA, total, hándicap y ganador (13/12/2026)

Congelado en este commit, ANTES de correr. Lo fijó Claude con la regla de autonomía del usuario; se le informa después.

## Modelo

`app/services/nba_model.py` en este commit con `Params(ventaja_local=1.5)` (la localía entró en el backtest del 24/10,
`PREREGISTRO.md`). Se usan `proy_local`, `proy_visitante` y los desvíos de los últimos 10 de cada equipo
(`std_puntos`, mínimo 5) que da `estadisticas_equipo`. En vez del Monte Carlo se usa la normal exacta:
- total ~ N(proy_local + proy_visitante, k · √(σ_l² + σ_v²))
- margen del local ~ N(proy_local − proy_visitante, k · √(σ_l² + σ_v²))
- ganador: P(local) = P(margen > 0) con la misma σ.

Con k = 1 es el modelo actual (el Monte Carlo da lo mismo, salvo ruido). k se ajusta POR MERCADO en 2024-25,
k ∈ {0,50; 0,55; …; 3,00}, el de menor Brier (empate → el más cercano a 1).

## Datos y líneas

- `app/services/nba_partidos.csv`. **Ajuste:** 2024-25. **Evaluación:** 2026-27 (commit a0b49e2, no mirada). Entran
  los partidos donde los dos equipos tienen ≥ 10 partidos previos (cruzando temporadas).
- No hay líneas históricas de casas. Líneas sustitutas, con datos anteriores al partido:
  - **Total:** piso(promedio de los puntos totales de los últimos 10 partidos del local y de los últimos 10 del
    visitante, los 20 juntos) + 0,5. Evento: total real > línea.
  - **Hándicap:** piso((diferencia media de los últimos 10 del local − diferencia media de los últimos 10 del
    visitante) / 2) + 0,5. Evento: margen real del local > línea.
  - **Ganador:** evento: gana el local (prórroga incluida).

## Criterios por mercado, en 2026-27

- **C0:** Brier menor que una probabilidad fija igual a la frecuencia del evento en 2024-25, con IC 90 % bootstrap de
  la mejora con límite inferior > 0 (bootstrap por partido, 2.000 remuestreos, semilla 2026).
- **C1 (solo ganador):** acierto (P ≥ 0,5 → local) ≥ acierto de la regla de mejor récord en 2026-27 (como en
  `PREREGISTRO.md`).
- **C2:** en cada tramo de 0,1 de probabilidad predicha con n ≥ 100, |observada − predicha| ≤ 0,05. Si ningún tramo
  llega a n ≥ 100, C2 queda "sin datos suficientes" y no se cumple.
- **C3:** picks con lado ≥ 0,60: acierto ≥ 0,524 y ≥ probabilidad media del lado − 0,03; sin picks no se cumple.

Un mercado pasa si cumple todos los que le tocan. Aunque pase, la línea es sustituta: total y hándicap NO se publican
sin comparar contra líneas reales. Se reporta también k = 1 (el modelo actual) en 2026-27.
