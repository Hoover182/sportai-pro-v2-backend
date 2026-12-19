# Pre-registro: mezcla modelo + mercado para jugador NBA (19/12/2026)

Congelado en este commit, ANTES de escribir el script y de correr cualquier cálculo de la mezcla.

## Por qué

Avance de `forward_odds.py` al 19/12 (4 fechas, línea principal; NO es evaluación): Brier modelo 0,2517 vs mercado
0,2493; 208 picks, 51 %, ROI −4,5 %. El mercado viene adelante. En fútbol, el informe de apostadores profesionales
(05/12) recomendó la mezcla de Benter: no reemplazar al mercado, sino ver si el modelo le agrega información.
Esta prueba corre en paralelo a la de `PREREGISTRO_forward_odds.md` y no cambia nada de ella.

## Qué se compara

- **Datos:** las mismas filas de línea principal de `forward_odds.py` (CAL, mercados PRA, P+A, R+A), con las mismas
  reglas de nombres, anulaciones y probabilidad sin margen q (mediana entre casas).
- **Mezcla:** p = expit(w · logit(p_mod) + (1 − w) · logit(q) + c).
- **Ajuste de w y c:** máxima verosimilitud (log-loss) con TODAS las filas de línea principal cuyo partido sea
  **anterior al 11/01/2027** (incluye las 4 fechas ya vistas: es el conjunto de ajuste, no de evaluación).
  Si w ≤ 0,02, el modelo no agrega nada sobre el mercado: se cierra sin evaluar.
- **Evaluación:** filas de partidos **desde el 11/01/2027**, con w y c congelados (se anotan en un anexo con fecha antes
  de la primera fecha de evaluación).

## Criterio (una sola corrida)

- Corre cuando haya **20 fechas y 1.000 filas** de evaluación, o el **15/03/2027**, lo que pase primero
  (si a esa fecha hay menos de 10 fechas, no se evalúa y se informa).
- **Pasa si** Brier(mezcla) < Brier(q), con IC 90 % de la mejora (bootstrap por fecha, 2.000, semilla 2026) con límite
  inferior > 0.
- Informativo, no decide: picks con p ≥ 0,55 y p − q ≥ 0,03, acierto y ROI a la cuota mediana.

## Si pasa / si no

- Si pasa: la probabilidad publicada para jugador NBA sería la mezcla (no el modelo solo), y los picks salen de ella;
  igual hace falta el visto bueno de Hoover antes de llevar algo a producción.
- Si no pasa: el modelo de jugador queda como dato, sin picks.

## Qué no se toca

CAL, los parámetros de `nba_jugador` y la regla de línea principal tal como están en este commit.
