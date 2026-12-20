# Pre-registro: estilo y posesión del rival en remates y tiros al arco por equipo — 19/12/2026

Pedido de Hoover (19/12): "Posesión, tiro, pases, cómo juega de local, cómo juega de visitante. Todo eso son las
variables que hay que tener en cuenta". Disparador: Barcelona–Real Sociedad (el modelo daba 67 % a Real Sociedad más de
7,5 remates; el Barça en casa dejó al rival por encima de 7,5 en 6 de 12 con 68 % de posesión).
Rama feat/tiros-prereg. Congelado ANTES de calcular nada de esta hipótesis.

## Qué variables hay (inventario 19/12, futbol_partidos.csv)

- Posesión: ~20 % de los partidos hasta jul-2026; ~65 % desde ago-2026.
- **Pases totales y precisos: ~70 % desde ago-2025** (antes ~1 %). La proporción de pases de un equipo en el partido es
  un buen sustituto de la posesión y permite elegir con 2025 y evaluar con 2026.
- Remates, tiros al arco y córners: ~70-85 % desde 2025. xG: 25-60 %. Formación: desde ago-2025.

## Hipótesis H-E (una por familia, sin variantes)

- **Dominio del rival** D_B: promedio de la proporción de pases del rival B (pases_B / (pases_B + pases_rival)) en sus
  últimos 10 partidos **en la misma condición** que juega este partido (si B es local, sus partidos de local), anteriores
  a la fecha, con al menos 5 partidos con pases. x = (D_B − 0,5) × 10 (cada 10 puntos de posesión).
- **Ajuste:** la proyección del equipo A se multiplica por e^(γ·x). La probabilidad en la línea L pasa a ser la del
  modelo en la línea L·e^(−γ·x) (interpolación lineal entre las líneas guardadas; fuera de rango, la línea extrema).
- **Dos familias, un γ cada una:** remates por equipo (L-tiros y V-tiros, líneas 9.5 a 13.5) y tiros al arco por
  equipo (L-arco y V-arco, líneas 2.5 a 4.5).
- **Elección:** `pred_loc_2025h2_c1.csv` (jul-dic 2025), filtros comunes de `analizar_tiros.preparar`, filas con D_B.
  γ por mínimo Brier sumado en esas líneas. **Se cierra sin evaluar** si γ ≥ 0 o |γ| < 0,01 (se espera γ < 0: rival
  que tiene la pelota → menos remates).
- **Evaluación (una corrida):** `pred_loc_2026.csv` (ene-oct 2026), mismos filtros y líneas. Mejora de Brier por partido,
  IC 90 % bootstrap por partido (2.000, semilla 20261219). **Entra** si la mejora media > 0, el límite inferior del IC > 0
  y hay al menos 1.000 partidos con D_B.
- Informativo (no decide): la misma cuenta solo en partidos donde |x| ≥ 1 (rivales muy dominantes o muy replegados).

## Si entra / si no

- Si entra: la corrección pasa a `tiros_equipo.py` y al barrido (remates y tiros al arco por equipo) en la rama; a producción
  solo con visto bueno de Hoover.
- Si no: queda el chequeo de estilo del barrido (F8, sin prueba, como control de sentido común), que no cambia
  probabilidades, solo marca o excluye.

## Pendiente

Córners por equipo con la misma variable: las predicciones guardadas de córners no tienen las líneas por equipo; se
arma aparte. Posesión real (no pases) cuando haya un año completo (ago-2027).

## Enmienda 1 (19/12/2026, antes de ver ningún resultado de γ)

La foto de datos del harness (`datos_tiros_eea826c.csv`) tiene pases en solo 79 partidos: es anterior al backfill de
pases. La variable D_B se calcula con los pases de `futbol_partidos.csv` del analista (worktree analista-finde,
origin/main 2bc4996), que los tiene en ~70 % desde ago-2025. Resultados, filtros y predicciones siguen saliendo del harness
como estaba escrito. La primera corrida (con la foto vieja) dio 0 partidos con D_B y no estimó nada.
