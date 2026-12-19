# Pre-registro: remates (tiros totales) — modelo vs mercado de Bet365, solo "más"

Fecha: 19/12/2026. Rama: feat/tiros-prereg. Pedido de Hoover (19/12, por la sesión de chat): "Tiros normales tiene. Son remates" y "¿el modelo sí está cogiendo todas las cuotas posibles que hay?".
Nada a main, producción ni picks publicados hasta que esto pase.

## Antecedentes (no son evaluación)

- Backtest con partidos jugados (resultados_tiros_localia.json): remates del partido (T-tiros, línea 24.5) PASA C5 (+0,0037, IC90 [0,0011; 0,0064]); remates del visitante (V-tiros) PASA. Eso compara contra la tasa base de la liga, no contra la casa.
- Tracking Top3: "más" de remates del partido, 224 picks, prometido 73 %, real 85 %; "más" por equipo, 297, prometido 74 %, real 82 %. Los "menos" salen peor de lo prometido (por eso solo "más").
- 19/12: api-football trae de Bet365 "Total Shots" (remates del partido) y "Away Player Shots Total" (por las líneas, parece remates del visitante) en ~17-23 partidos por fin de semana, solo Premier, LaLiga, Serie A y Bundesliga. Ningún dato de esos partidos se usó para elegir nada de lo que sigue.

## Paso 0 (antes de la hipótesis): qué es "Away Player Shots Total"

Con los primeros 30 partidos liquidados de la muestra: si la línea central de Bet365 (la de cuotas más parejas) correlaciona con los remates reales del visitante (Spearman ≥ 0,3) más que con los del local, se trata como remates del visitante. Si no, ese mercado sale de la prueba y queda solo "Total Shots". Esos 30 partidos siguen contando para la hipótesis (el paso 0 no mira al modelo).

## Muestra

- Cada día que corre el análisis se guardan las cuotas de Bet365 (`<dia>/dom_odds.json`, ya se bajan para el barrido; cuestan pedidos de api-football, no de The Odds API) y `remates_bet365.py` deja `<dia>/remates_bet365.csv`.
- Partidos con fecha de inicio **posterior al commit de este archivo**, con estadísticas de los dos equipos en las últimas 12 meses ≥ 5 (como `remates_bet365.py`) y estado final FT. Sin copas (regex de `tiros_equipo.py`).
- **Una fila por partido y mercado:** la línea cuyas dos cuotas estén más parejas (mínima |cuota_más − cuota_menos|; empate → la más baja). Si el mismo partido aparece en dos días, vale la descarga más cercana al inicio.
- Resultado: remates reales de api-football en `futbol_partidos.csv` (local + visitante, o visitante). Sin estadística del partido → se excluye (no se imputa).

## Hipótesis H-R (una sola)

Para el evento "más de la línea":
- p_mod = probabilidad del modelo (`sim["tiros_total_ou"]` o `sim["tiros_total_ou_visitante"]`) con la corrección del tracking de barrido.py (solo baja; hoy no toca los "más").
- q = probabilidad de Bet365 sin margen (normalización multiplicativa del par más/menos).
- Métrica: diferencia de Brier, D = Brier(q) − Brier(p_mod), por fila; IC90 por bootstrap **por partido** (10.000 remuestreos, semilla 20261219).
- **Pasa si** la media de D > 0 **y** el límite inferior del IC90 > 0, con al menos **300 partidos** liquidados. La evaluación corre **una vez**, al llegar a 300 partidos o el **31/05/2027**, lo que pase primero; si a esa fecha hay menos de 150 partidos, no se evalúa y se informa.

## Si pasa: prueba de valor (después, aparte)

Solo con partidos posteriores a la evaluación de H-R: 300 apuestas "más" con p_mod × cuota ≥ 1,05 y cuota 1,30-3,00, stake fijo. Pasa si el retorno medio tiene IC90 (bootstrap por partido) con límite inferior > 0. Recién ahí los remates "más" pueden pasar F4 del barrido con dos herramientas (modelo y mercado) y entrar en picks publicados.

## Si no pasa

Los remates siguen en el barrido como información (hoy no pasan F4 porque solo los ven una o dos herramientas) y no se publican.

## Qué no se toca durante la prueba

Parámetros del modelo de tiros (CORRECCION_LOCAL_TIROS_TOTAL = 0,58, k_tiros) y la corrección del tracking tal como está el 19/12. Si producción cambia algo de eso, se anota acá con fecha y se evalúa con la versión congelada (la de este commit).
