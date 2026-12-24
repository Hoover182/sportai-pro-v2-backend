# Pre-registro: corrección del sesgo de córners (24/12/2026)

Se congela en este commit, ANTES de escribir el análisis y de correr nada.
Pedido de Hoover (24/12/2026): "en los córners hemos perdido mucho". El plan que aprobó dice: "corregir el sesgo de córners y probarlo con backtest; mientras tanto, córners en alerta".

## Por qué

- **Picks reales:** córners "más de X" van 4 de 8 (50 %) contra 64,6 % prometido, −3,25 u. En el registro único desde el 14/12 van 0 de 2.
- **Backtest del 08/11** (`PREREGISTRO_multiplicador_corners.md`, `resultados_corners.json`):
  - con probabilidades de 70 % o más, el Over/Under 9,5 prometía 73,5 % y salía 60,1 % (falla C4);
  - no le ganaba a la tasa de la liga (C5);
  - por eso el O/U de córners está oculto en la app desde el 08/11.
- **El problema:** el pipeline de picks (`analisis_completo_casa.py`, `barrido.py`) siguió usando la probabilidad cruda del modelo, sin esa conclusión. Este pre-registro prueba si una corrección simple arregla las probabilidades.

**Datos ya vistos, dicho de antemano:** la elección y la evaluación usan los mismos archivos del 08/11. Ya se sabía que el modelo promete de más arriba del 70 %. La hipótesis "las probabilidades son demasiado extremas" sale de ese dato, así que **no es independiente**. La prueba limpia es la confirmación con datos nuevos (abajo).

## Datos

Predicciones point-in-time ya guardadas, con el modelo de producción (multiplicador f = 1):
- **Elección:** `backend-futbol-bt/pred_co_2025h2.csv`, julio a diciembre de 2025.
- **Evaluación:** `backend-futbol-bt/pred_co_2026.csv`, del 01/01 al 28/10/2026.

Mismos filtros que `analizar_corners.py`:
- sin error;
- 5 previos o más por equipo;
- terminado (FT, AET o PEN);
- córners totales > 0.

**Resultados:** `corners_local` y `corners_visitante` del CSV de resultados que usa `analizar.cargar_resultados()`.

**Familias:**
- **TOTAL:** Over 7,5 / 8,5 / 9,5 / 10,5 / 11,5 del partido (`o<l>_f1`).
- **EQUIPO:** Over 2,5 a 6,5 del local (`l<l>_f1`) y del visitante (`v<l>_f1`).

## Candidatos (cada familia por separado)

- **K0:** el modelo actual (`p`).
- **K1, Platt:** `p' = expit(a + b·logit(p))`, con `p` recortada a [0,001; 0,999].
  - Un par (a, b) por familia, con todas sus líneas juntas.
  - Se ajusta por máxima verosimilitud (regresión logística) en la elección.
- **K2, mezcla con la tasa de la liga:** `p' = w·p + (1 − w)·R1`.
  - R1 es la tasa de esa misma línea en la liga, en los 365 días anteriores al partido. Se toman partidos con stats, datos hasta 1 hora antes, y con menos de 50 se usa la global (igual que `TasaLiga`, pero para cada línea).
  - En EQUIPO, R1 es la tasa del lado (local o visitante) en la liga.
  - w ∈ {0; 0,1; …; 1}.

## Elección (julio a diciembre de 2025)

- Por familia, gana el candidato con menor Brier medio de todas las líneas juntas: K1 contra K2 con su mejor w.
- Si K2 da w = 1, K2 es igual a K0.
- Con 4 decimales; si empatan, el más simple (K2 antes que K1).
- Los parámetros quedan fijos para la evaluación.

## Criterios (evaluación 2026, cada familia decide sola)

Bootstrap de 2.000 remuestreos por bloques de semana ISO, percentiles 5 y 95, semilla 2026 (`analizar.ic_bloques`).
Mejora = Brier de referencia − Brier de la variante, pareada por fila.

| Criterio | Qué pide |
|---|---|
| E1 | El elegido mejora el Brier contra K0 en todas las líneas de la familia juntas **y** en la línea central (O9,5 en TOTAL; O4,5 en EQUIPO, local y visitante juntos). Límite inferior del IC90 > 0 en las dos |
| E2 (C4) | Las probabilidades del elegido de 70 % o más, de Over y de Under en todas las líneas de la familia, no se pasan en más de 3 pts. Límite superior del IC90 de "real − prometido" ≥ −3 pts |
| E3 (C5) | El elegido le gana a R1 en la línea central. Límite inferior del IC90 de la mejora > 0 |

## Qué pasa según el resultado

- **Pasan E1, E2 y E3:**
  - el pipeline de picks pasa a usar la probabilidad corregida en esa familia, como MOD de córners en `barrido.py`;
  - **la alerta a mano de córners la levanta solo Hoover** al ver este resultado;
  - la app no se toca sin su sí.
- **Pasan E1 y E2, pero no E3:** la corrección mejora, pero el modelo no le gana a la tasa de la liga.
  - En picks se usa la corregida, pero los córners **siguen en alerta**: no se recomiendan, solo se informan.
  - En la app sigue oculto, como está.
- **Falla E1 o E2:** no entra nada y los córners siguen en alerta.

**MCF y MCX** de córners (Monte Carlo de `dossier.py`) no tienen predicciones guardadas y no se prueban acá. Con cualquier resultado, mientras no tengan su propia prueba, no alcanzan para levantar la alerta.

## Confirmación con datos nuevos

- **Partidos:** del 29/10/2026 al 06/03/2027.
- **Cuándo:** en la misma corrida única de `PREREGISTRO_capa_liga.md`, después del 08/03/2027.
- **Criterios:** E1 y E2 con los parámetros congelados acá. Si falla, se vuelve atrás y se charla con Hoover.

## Informativo (no decide)

- Calibración por bandas de O9,5, antes y después.
- Brier de cada línea.
- Los picks de córners reales del historial con la probabilidad corregida.
