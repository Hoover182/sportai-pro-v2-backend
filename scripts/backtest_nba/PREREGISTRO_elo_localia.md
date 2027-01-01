# Pre-registro: localía del Elo NBA (01/01/2027)

Congelado en este commit, ANTES de calcular nada con la localía ajustada. Sale del hallazgo de `PREREGISTRO_elo_descanso.md`:
el Elo (HCA 100 de FiveThirtyEight) promete ~59,7 % al local y el local gana 54-55 % en casi todas las temporadas. Como eso
se vio en los datos de la evaluación retro, **la decisión es con partidos nuevos**.

## Variante

- **E3**: P(local) = 1 / (1 + 10^(−s · (elo_l + h − elo_v) / 400)), h ∈ {0; 5; …; 150}, s ∈ {0,50; 0,52; …; 1,20}.
  El Elo en sí (las actualizaciones) no cambia. Referencia **E0** = Elo calibrado vigente (h 100, s 0,74).
- Ajuste: todos los partidos con fecha ≤ 2026-12-31 desde 2022-23 (los dos equipos con ≥ 10 previos); menor Brier;
  empates → h más cerca de 100, s más cerca de 1. Se congela h y s en `resultados_elo_localia.json` al primer corrida.
- Se reporta también el número retro 2025-26 + 2026-27 (contaminado, solo informativo).

## Evaluación hacia adelante

- Partidos con fecha ≥ 2027-01-01, los dos equipos con ≥ 10 previos. **Formal con 300 partidos** (~mediados de febrero).
- Entra si: C1 Brier E3 < E0 con IC 90 % bootstrap por partido (2000) de la mejora con límite inferior > 0; C2 acierto del
  lado más probable E3 ≥ E0 − 0,005; C3 en tramos de 0,1 con n ≥ 60, gap máximo de E3 ≤ 0,06 y no peor que el de E0.
- Antes de 300: solo avance, no decide. La prueba de `PREREGISTRO_elo_calibrado.md` (desde 14/12, formal a 600) sigue igual.

## Si entra

Se propone a Hoover usar E3 como p_mod del ganador en `picks_nba.py` y en el "más probable" de ganador (p_pick de equipo
sigue siendo el mercado hasta que él decida). Nada a main, app ni canal.
