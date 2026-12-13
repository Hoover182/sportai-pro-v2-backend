# Pre-registro: Elo NBA calibrado, prueba hacia adelante (13/12/2026)

Congelado en este commit, ANTES de que se juegue un solo partido de la evaluación. Lo fijó Claude con la regla de
autonomía del usuario; se le informa después. Sigue a `PREREGISTRO_elo.md` (resultados en `resultados_elo.json`):
el Elo elige bien (66,4 % > mejor récord) pero promete de más.

## Calibración (se ajusta SOLO con 2024-25)

- Ganador: P(local) = 1 / (1 + 10^(−s · d / 400)), d = elo_l + 100 − elo_v; s ∈ {0,50; 0,52; …; 1,20}.
- Hándicap: margen ~ N(s_h · d / 28, σ); s_h ∈ {0,50; 0,55; …; 1,20}, σ ∈ {8; 8,5; …; 30}.
- Se elige el de menor Brier en 2024-25 (empates → s más cercano a 1, después σ más chico). El Elo en sí no cambia
  (parámetros de FiveThirtyEight, `bt_elo.py`). Si el elegido queda en el borde de la grilla, se reporta.

## Evaluación hacia adelante

- Partidos de 2026-27 con fecha **≥ 2026-12-14** (ninguno jugado al congelar), los dos equipos con ≥ 10 previos.
- Líneas sustitutas y criterios C0, C1 (solo ganador), C2 (tramos n ≥ 100, gap ≤ 0,05) y C3 iguales a
  `PREREGISTRO_elo.md`; la probabilidad fija y la frecuencia salen de 2024-25; el mejor récord, de 2026-27.
- **Evaluación formal: con 600 partidos evaluables.** Antes, solo avance (no decide nada).
- Si pasa el ganador, se propone al usuario reemplazar el modelo de partido actual en la app (no se hace sin su visto
  bueno). El hándicap, aunque pase, espera líneas reales.
