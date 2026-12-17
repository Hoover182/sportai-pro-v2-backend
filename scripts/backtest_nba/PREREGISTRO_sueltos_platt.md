# Pre-registro: PTS, REB, AST y P+R con recalibración logística (17/12/2026)

Congelado en este commit, ANTES de ajustar o evaluar nada. Lo fijó Claude con la regla de autonomía del usuario; se le
informa después. Sigue a `PREREGISTRO_sueltos_nb.md`.

## Por qué

En el ajuste de la binomial negativa (16/12) quedaron a la vista dos defectos que comparten la normal CAL y la NB:
la frecuencia real de over está en 0,45-0,47 (no en 0,50) y las probabilidades de las puntas se exageran (donde se dice
0,27 sale 0,36; donde se dice 0,63 sale 0,57). Eso es un sesgo de nivel más un exceso de confianza, y es justo lo que
corrige una recalibración logística (Platt) con dos parámetros.

## Variante PLATT

- p_CAL = la probabilidad actual de `nba_jugador` (normal, σ = a·√media, `CALIBRACION_A`, sin tocar).
- p = σ(α + β · logit(p_CAL)), con p_CAL recortada a [0,01; 0,99].
- (α, β) por mercado, por máxima verosimilitud (regresión logística sin penalización) en **2024-25**. Los parámetros
  se commitean antes del primer partido evaluado.
- Casos, línea sustituta y mercados: iguales que en `PREREGISTRO_sueltos_nb.md`.

## Evaluación: hacia adelante

Solo con partidos de 2026-27 desde el **17/12/2026** (fecha de Nueva York). Formal: ≥ 20 fechas y ≥ 3.000 casos por
mercado, o el 15/03/2027. Antes, solo avance.

Criterios C0-C3 iguales a `PREREGISTRO_sueltos_nb.md`, y C4: Brier < el de p_CAL sin recalibrar. Pasa si cumple los
cinco.

Hay dos variantes en prueba sobre los mismos partidos (NB y PLATT). Para no ganar por cantidad de intentos: si las dos
pasan, entra la de menor Brier; y no se agrega una tercera variante sobre estos partidos.

No se publica sin líneas reales (costo anotado en `PREREGISTRO_sueltos_nb.md`; no se cambia el presupuesto sin avisarle a
Hoover).
