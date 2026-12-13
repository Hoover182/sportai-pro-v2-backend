# Pre-registro: Elo NBA para ganador y hándicap (13/12/2026)

Congelado en este commit, ANTES de correr. Lo fijó Claude con la regla de autonomía del usuario; se le informa después.
Motivo: el modelo de partido (últimos 10 + H2H) no le gana a la regla del mejor récord ni sirve para el hándicap
(`resultados_equipo.json`). En fútbol el Elo dio la fuerza de los equipos; acá se prueba lo mismo.

## Modelo (parámetros de la literatura, NO se ajustan con nuestros datos)

Elo de FiveThirtyEight para la NBA:
- Arranque 1500 en 2021-22 (esa temporada solo calienta). Entre temporadas: elo = 0,75 · elo + 0,25 · 1505.
- Ventaja de local: 100 puntos de Elo. P(local) = 1 / (1 + 10^(−(elo_l + 100 − elo_v) / 400)).
- Actualización con K = 20 y multiplicador por margen: ((|margen| + 3)^0,8) / (7,5 + 0,006 · dif), con dif = diferencia de
  Elo del ganador menos el perdedor (incluida la localía).
- Margen esperado del local = (elo_l + 100 − elo_v) / 28.
- Todo con partidos anteriores al día del partido (los del mismo día no se ven entre sí).

Único parámetro ajustado: σ del margen para el hándicap, margen ~ N(margen esperado, σ), σ ∈ {8; 8,5; …; 18}, el de
menor Brier en 2024-25.

## Evaluación

- Temporadas: **2025-26 y 2026-27 juntas** (hasta el último partido bajado). El Elo no eligió nada con ellas.
- Mercados y líneas sustitutas como en `PREREGISTRO_equipo.md`: ganador (gana el local) y hándicap (margen real >
  piso((dif. media de los últimos 10 del local − la del visitante) / 2) + 0,5). Los dos equipos con ≥ 10 partidos previos.
- Criterios, los mismos de `PREREGISTRO_equipo.md`: C0 (Brier < probabilidad fija = frecuencia de 2024-25, IC 90 %
  bootstrap por partido > 0), C1 solo ganador (acierto ≥ regla de mejor récord en esas mismas temporadas), C2 (tramos
  de 0,1 con n ≥ 100, gap ≤ 0,05), C3 (picks ≥ 0,60: acierto ≥ 0,524 y ≥ prob. media − 0,03).
- Se reporta también el modelo de partido actual (k = 1) en las mismas filas, como comparación.
