# Diagnóstico pre-registrado: MIN (minutos y lesiones) en el historial guardado (28/12/2026, antes de correr)

Pedido de Hoover 28/12 noche: medir con el historial NBA ya guardado si el modelo de minutos con lesiones mejora
puntos, rebotes y asistencias por jugador contra el mercado. Sin descargas nuevas ni créditos.
**Es diagnóstico: no reemplaza ni adelanta las evaluaciones formales de PREREGISTRO_minutos_jugador.md ni de
PREREGISTRO_min_vivo_lineas.md** (siguen como están). Parámetros congelados de `parametros_minutos_jugador.json`, sin re-ajuste.

## D1: contra el mercado (líneas reales guardadas)
- `filas_forward_odds.csv` / snapshots de The Odds API ya bajados: todas las fechas (13/12 en adelante). Solo hay PRA, P+A y R+A
  (puntos, rebotes y asistencias sueltos no se bajaron: no hay mercado para ellos).
- MIN-oráculo: Δ y "vuelve" con quién jugó de verdad (box score) = el mejor parte de lesiones posible. Es el techo de lo que
  puede dar el parte real. CAL y mercado sobre las mismas líneas.
- Se informa Brier de MIN, CAL y mercado; IC 90 % bootstrap por fecha (2000, semilla 2026) de MIN−mercado y MIN−CAL;
  lo mismo solo en líneas con Δ ≠ 0; y la mezcla ya pre-registrada no se toca.
- Lectura fijada antes: si MIN-oráculo no le gana al mercado (IC de la mejora con límite inferior > 0), el parte de lesiones
  no alcanza para ganarle al mercado en jugador, y el jugador sigue con la probabilidad del mercado.

## D2: puntos, rebotes y asistencias sin mercado (línea sustituta)
- Temporada 2025-26 completa (fuera de la muestra de ajuste 2024-25 de MIN) y 2026-27 hasta hoy, con los casos y la línea
  sustituta del pre-registro MIN (piso de la media de 20 + 0,5). Mercados PTS, REB, AST (y los combinados, informativo).
- Se informa Brier MIN vs CAL con IC 90 % bootstrap por partido de MIN.evaluar, y solo casos con Δ ≠ 0 o que vuelven.

## Resultado (28/12, una corrida, `resultados_min_historial.json`)
**D1, contra el mercado (5.042 líneas reales, 10 fechas, PRA/P+A/R+A):**
- Brier: MIN-oráculo **0,25069**, CAL 0,24949, mercado **0,24464**.
- MIN − mercado, IC 90 % [−0,0124; +0,0001]. MIN − CAL, IC [−0,0047; +0,0018].
- **Ni con el parte perfecto le gana al mercado, y tampoco le gana a CAL.**
- Cuando faltan compañeros (Δ > 0, 2.891 líneas): MIN 0,2484 contra CAL 0,2491. Mejora un poco, pero sigue debajo del mercado (0,2460).
- Cuando vuelven compañeros (Δ < 0, 2.030 líneas): MIN 0,2544, CAL 0,2503, mercado 0,2430. Es donde más pierde.
- Por mercado, R+A empeora con IC entero < 0; PRA y P+A empatan con CAL.

**D2, línea sustituta (sin mercado):**
- MIN le gana a CAL con IC > 0 en los 7 mercados, en 2025-26 (17.098 casos) y en 2026-27 (6.091).
- PTS: 0,2435 contra 0,2468 (2025-26) y 0,2439 contra 0,2463 (2026-27).
- AST: 0,2436 contra 0,2449, y 0,2428 contra 0,2442.
- REB: 0,2465 contra 0,2471 (IC [0,0000; 0,0013]), y 0,2454 contra 0,2464.

**Lectura (fijada antes):**
- El modelo de minutos sí mejora al promedio del jugador.
- Contra la línea de la casa no suma nada: el mercado ya descuenta quién juega y cuántos minutos.
- El jugador sigue con la probabilidad del mercado. MIN queda como dato para puntos, rebotes y asistencias cuando no hay línea.
- H1 y la evaluación formal de MIN siguen igual, hacia adelante.
