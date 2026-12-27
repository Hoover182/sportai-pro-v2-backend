# Pre-registro: regla de la lista Pinnacle en temporadas pasadas (football-data.co.uk), 27/12/2026

Pedido de Hoover del 27/12 ("Hazlo"): probar la regla de la lista Pinnacle con temporadas pasadas para no esperar hasta marzo.
Se commitea ANTES de bajar los datos y de mirar un solo resultado. Solo análisis: nada a main, app ni canal.

## Datos (fijos)

- CSV gratis de football-data.co.uk (`mmz4281/<temporada>/<liga>.csv`), temporadas 2021-22 a 2026-27 (la última, lo que haya al 27/12/2026).
- Ligas: E0, E1, SP1, D1, I1, F1, N1, P1, B1, T1, G1, SC0 (todas las de primera división que trae el sitio más la Championship).
- Columnas por mercado:
  - 1X2. Pinnacle previo PSH/PSD/PSA, Pinnacle cierre PSCH/PSCD/PSCA. Casa blanda previa B365H/D/A. Promedio previo AvgH/D/A.
  - Más/menos 2,5. Pinnacle previo P>2.5/P<2.5, cierre PC>2.5/PC<2.5. Bet365 B365>2.5/B365<2.5. Promedio Avg>2.5/Avg<2.5.
- Las cuotas "previas" de football-data se toman el viernes (partidos de fin de semana) o el martes (entre semana): equivalen a nuestra hora de pick, no al cierre.
- Resultado: FTHG/FTAG (90').
- Se descarta una fila si le falta alguna de las cuotas que usa esa versión.

## Regla (la de `lista_pinnacle` del barrido, sin F2 copa ni F7 historial, que no aplican)

- Probabilidad justa de Pinnacle = normalización multiplicativa de su cuota PREVIA (la que se conoce a la hora del pick). Es la misma que usa el sistema.
- Pick si:
  - cuota de la casa entre 1,50 y 3,00;
  - prob. justa de Pinnacle ≥ 0,45;
  - cuota de la casa > 1 / prob. justa (ventaja > 0).
- Se toman todas las selecciones que cumplan: 1, X, 2, más 2,5 y menos 2,5.
- Stake plano 1 u, a la cuota de la casa.
- **Versión principal (B365):** "casa" = Bet365 previa, la más parecida a Betano (casa blanda, se juega en la misma ventana).
- **Versión secundaria (AVG):** "casa" = promedio de mercado previo. Es más conservadora: nadie cobra el promedio, pero no depende de una casa.
- Marcas informativas (no cambian el pick): ventaja ≥ 2 %.

## Qué se mide

- Por versión, por temporada, por liga y por rango de cuota (1,50-1,79 / 1,80-2,19 / 2,20-3,00):
  - picks, acierto, ROI;
  - **CLV** = cuota × prob. justa de Pinnacle al CIERRE − 1;
  - IC 90 % bootstrap del ROI y del CLV (2.000 remuestreos por fecha de partido, semilla 20261227).

## Partición (fija)

- **Desarrollo:** 2021-22 a 2024-25. Se mira libremente.
- **Prueba final aparte:** 2025-26 y 2026-27 (desde jul-2025). Se mira una sola vez, después de escribir el reporte de desarrollo en este archivo.

## Criterio (fijo, se aplica a la prueba final, versión principal)

- **La regla "gana"** si se cumplen las dos:
  - el CLV medio > 0 con límite inferior del IC 90 % > 0;
  - el ROI tiene límite inferior del IC 90 % > −5 %.
  - El ROI solo se mide con IC: con cientos de picks a cuota ~2 el ruido es de ±5-8 %.
- **"Pierde"** si el límite superior del IC 90 % del CLV es < 0.
- Cualquier otro caso: "no se demuestra".
- La versión AVG y los cortes por liga, rango y ventaja ≥ 2 % son informativos. No se elige la mejor liga o corte después de mirar.

## En qué se parece y en qué no a Betano

- **Se parece:**
  - Bet365 es una casa blanda con margen parecido;
  - la cuota se toma a la hora del pick y se compara contra el Pinnacle de esa misma hora, como en la lista;
  - el CLV se mide contra el mismo cierre.
- **No se parece:**
  - las ligas son grandes de Europa (más eficientes que las de nuestra lista);
  - solo entran 1X2 y goles 2,5, no hándicaps, córners ni ambos marcan;
  - la hora de la cuota previa es fija (vie/mar), no la nuestra;
  - Bet365 no es Betano: su margen y su lentitud para mover líneas pueden ser distintos.

## Lo que no se hace

- No se cambian ligas, temporadas, rangos ni umbrales después de ver resultados.
- No se publica nada ni se recomienda apostar.
