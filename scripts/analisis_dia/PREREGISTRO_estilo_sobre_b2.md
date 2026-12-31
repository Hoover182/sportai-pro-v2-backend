# Pre-registro: ¿la capa de estilos local contra visitante suma encima de B2? (31/12/2026, antes de correr)

## Por qué
El choque de estilos entró contra el modelo solo (goles por equipo H2 +0,0098; hándicap ±1,5 O2 +0,0073). Pero desde el
30/12 p_pick = B2, que pesa al modelo con −0,13 y a Pinnacle con 1,14. En goles por equipo y hándicap ±1,5 casi siempre
hay Pinnacle, así que el corrimiento de estilo que entra en el modelo casi no llega a p_pick. Tarjetas por equipo no tiene
Pinnacle (allí B2 = modelo y el estilo ya llega): no se prueba acá.

## Muestra
- Barridos del 14/12 al 31/12 (mismos datos y liquidación que PREREGISTRO_calibracion_mercado_b2.md), sin copas.
- Líneas CON Pinnacle de goles por equipo (Total - Home / Total - Away, más y menos) y de hándicap asiático ±1,5.
- Solo partidos con el corrimiento calculable con `estilo.py`: dominio del rival (E4) y celda del choque (H2) con datos
  anteriores al inicio (`futbol_partidos.csv` con `estilo.con_extra`, como el barrido de la rama).
- **Evaluación: días 22-31/12** (fuera del ajuste de B2 y del ajuste del estilo, que es 2025h2).

## Corrimiento
- a_lado = −0,1185 · x_rival + θ_goles[lado][celda] (E4 + H2, como `estilo.ajustar_sim`).
- Goles por equipo: μ implícito de Poisson que reproduce p_B2 en esa línea; delta = P(μ·e^a) − P(μ) en el lado de la línea.
- Hándicap ±1,5: μ de cada equipo implícito de su línea 0,5 de goles por equipo (B2, más de 0,5) en el mismo partido;
  delta = P(dif ≥ 2) con μ·e^a menos P(dif ≥ 2) con μ, como `_handicap_15`. Si falta alguno, la línea queda en E0.

## Métodos
- **E0:** B2 (lo actual).
- **E1:** p_B2 + delta (sin ningún parámetro ajustado con los barridos).
- **E2:** p_B2 + γ · delta, con γ por mínimos cuadrados en días 14-21/12, recortado a [0; 2]; se evalúa en 22-31/12.

## Criterio
- Brier en 22-31/12. Entra un método si la diferencia contra E0 tiene IC 90 % (bootstrap por partido, 2.000, semilla
  20261231) con extremo superior < 0; si entran los dos, el de menor Brier, y con empate (< 0,0005), E1.
- Mínimo para decidir: 40 partidos y 400 líneas en evaluación; si no, SIN DECIDIR.
- Se informa además por mercado (goles por equipo más / menos, hándicap ±1,5).

## Si entra
`picks_probables.py` de la rama aplica el delta sobre p_b2 en esos mercados (columna p_b2e, `P_PICK_B2E=1`). La vuelta
diaria y la app no se tocan sin el sí de Hoover. Si no entra: el estilo sigue en el modelo (y así en las líneas sin Pinnacle),
pero no se lo suma a B2.

## Resultado (31/12, una corrida, `resultados_estilo_sobre_b2.json`)
- Evaluación 22-31/12: 1.088 líneas en 53 partidos (goles por equipo 1.026, hándicap ±1,5 62). Corrimiento medio 3,1 pts.
- Brier: **E0 0,11992 · E1 0,12042 · E2 0,11966** (γ = 0,24 ajustado en 14-21/12). Diferencia contra E0, IC 90 %:
  E1 [−0,0043; +0,0055], E2 [−0,0014; +0,0009]. **NO ENTRA.**
- Por mercado: en goles por equipo E1 empeora (0,1114 → 0,1123) y E2 queda igual; en hándicap ±1,5 E1 mejora
  (0,2618 → 0,2555), pero son 62 líneas en 31 partidos.
- Lectura: el estilo mejora al modelo solo, pero Pinnacle ya tiene esa información; sumarlo entero encima de B2 empeora,
  y el γ que ajusta los datos es chico (0,24). Queda como está: el estilo sigue en el modelo (y llega a p_pick donde no
  hay Pinnacle: tarjetas por equipo, córners, remates); no se suma a B2. Hándicap ±1,5 solo: idea para un pre-registro aparte
  cuando haya ≥ 150 líneas.
