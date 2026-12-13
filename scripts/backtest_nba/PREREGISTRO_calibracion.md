# Pre-registro: calibración del desvío del modelo de jugador NBA (13/12/2026)

Congelado en este commit, ANTES de correr. Lo fijó Claude con la regla de autonomía del usuario; se le informa después.
Sigue a `PREREGISTRO_jugadores.md` (resultados en `resultados_jugadores.json`, commit 9b7bc28): M2 mejoró a M0 pero
quedó descalibrado (prometía ~68 % en los picks y acertaba 57-59 %). Hipótesis: el desvío de los últimos 10 es muy
chico. Acá solo se cambia el desvío; la media es la de M2.

## Datos

- Igual que en `PREREGISTRO_jugadores.md`: casos = jugador en partido jugado, ≥ 20 partidos previos jugados
  (cruzando temporadas), minutos medios de los últimos 10 ≥ 20; línea = piso(media de los últimos 20) + 0,5;
  mercados PTS, REB, AST, PRA, P+R, P+A, R+A.
- **Ajuste:** 2024-25. **Evaluación: 2026-27** (bajada hoy, commit a0b49e2, nadie la miró). 2025-26 no se usa:
  ya se vio en el backtest anterior.

## Variantes de desvío (media = M2)

- **A (escala):** σ = k × desvío de los últimos 10 (mínimo 1), k ∈ {1,00; 1,05; …; 3,00}.
- **B (agrupado):** σ = a × √(media de M2), a ∈ {0,50; 0,55; …; 3,00}, mínimo 1.

Por mercado se elige, en 2024-25, la combinación familia + parámetro de menor Brier (empate → la familia A y el
parámetro más chico).

## Criterios por mercado, en 2026-27

- **C0 (le gana a no saber nada):** Brier menor que el de una probabilidad fija igual a la frecuencia de over de ese
  mercado en 2024-25, con IC 90 % bootstrap de la mejora con límite inferior > 0 (bootstrap por partido, 2.000
  remuestreos, percentiles 5 y 95, semilla 2026).
- **C1 (le gana a M2 sin calibrar):** Brier menor que el de M2 con el desvío original.
- **C2 (calibración):** en cada tramo de 0,1 de probabilidad predicha con n ≥ 100, |observada − predicha| ≤ 0,05.
- **C3 (picks):** lado con probabilidad ≥ 0,60; acierto ≥ 0,524 y ≥ probabilidad media predicha del lado − 0,03.
  Si no hay ningún pick (el modelo calibrado puede no dar nunca 60 %), C3 no se cumple y se reporta.

Un mercado **pasa** si cumple C0, C1, C2 y C3. Si pasa, sigue sin publicarse: la línea es un sustituto y antes hay que
comparar contra líneas reales de las casas. Se reporta todo, pase o no.
