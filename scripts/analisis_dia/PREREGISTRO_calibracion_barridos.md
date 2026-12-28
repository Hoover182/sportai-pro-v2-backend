# Pre-registro: calibrar con los barridos liquidados (28/12/2026, antes de correr)

Plan de pendientes, punto 1. El Top3 solo tiene los 3 picks más probables por partido; los barridos tienen todas las líneas de
la casa (córners, goles por equipo, handicaps). Disparador: en la lista A (1,50-1,60) el modelo calibrado prometía 75 % y pasó 51 %,
mientras el mercado decía 63 %.

## Datos
- Todas las líneas de los barridos 14-28/12 (`bt_filtros.cargar`), liquidadas a 90' con `sim_liquidar` (sin devoluciones), sin copas.
- **Ajuste: días <= 2026-12-21. Validación: días 22-28/12** (una sola corrida).
- p base = p_pick como en `picks_probables` (M3s sobre MOD + tope por historial + coherencia de líneas).

## Métodos (todos ajustados solo con días de ajuste)
- **B0**: p base (lo actual).
- **B1**: B0 + offset en logit por grupo (mercado y sentido), encogido con 20 pseudo-casos.
- **B2**: regresión logística global: logit(p) = a·logit(p base) + b·logit(Pinnacle justo) + c. Si falta Pinnacle, B0.
- **B3**: igual que B2 pero con a, b, c por familia (goles, goles por equipo, 1X2/doble/handicap, ambos marcan, tarjetas, córners);
  familia con < 150 líneas de ajuste usa los coeficientes globales.

## Criterio
- Brier en validación. **Entra** el método con menor Brier si la diferencia contra B0 tiene IC 90 % (bootstrap por día, 2000)
  con extremo superior < 0. Si entran varios, el de menor Brier; empate (< 0,0005) → el más simple.
- Se informa además: calibración por tramo (prometido vs real) en validación y la lista A recalculada con el método que entre.
- Si entra, se pasa a `picks_probables.py` de la rama (columna p_pick); el barrido diario de producción no se toca sin Hoover.

## Resultado (28/12, una corrida, `resultados_calibracion_barridos.json`)
- Ajuste 8.865 líneas (14-21/12), validación 3.305 líneas en 4 días con partidos (22-28/12), 1.926 con Pinnacle.
- Brier validación: **B0 0,15605 · B1 0,15589 · B2 0,14920 · B3 0,14971.** B2 − B0, IC 90 % [-0,0138; -0,0033] → **entra B2**.
  B1 no entra (IC [-0,0011; +0,0002]).
- Coeficientes B2: modelo **-0,13**, Pinnacle **1,14**, constante -0,01. En las líneas con Pinnacle, B2 (0,15926) ≈ Pinnacle solo (0,15947):
  el modelo no le suma al mercado; la probabilidad buena es la del mercado.
- Por familia mejora goles (0,110→0,097), goles por equipo (0,125→0,110), córners y 1X2/handicap; empeora ambos marcan (64 líneas) y tarjetas (198).
- Con B2, la lista A (1,50-1,60 y >= 70 %) queda vacía en validación: a esa cuota nada llega a 70 %. Con B0 tenía 12 picks y acertó 41,7 %.
- Aplicado: `picks_probables.py` calcula siempre la columna `p_b2`; con `P_PICK_B2=1` (rama) p_pick pasa a ser B2.
  La vuelta diaria sigue con p_pick M3s hasta que Hoover diga. Aviso: solo 4 días de validación.
