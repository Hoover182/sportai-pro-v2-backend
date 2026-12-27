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

## Datos usados (27/12, antes de correr)

- football-data.co.uk está bloqueado por el proveedor de internet ("CONTENIDO BLOQUEADO"). Hoover eligió una copia de GitHub.
- **Copia principal:** Char2mant/futbol-veri-aynasi, 72 archivos.
- **Control:** oguzkazankaya/mactahmin-data, 42 archivos en común. 14.440 partidos cruzados y 140.422 valores comparados.
  - 2021-22 a 2025-26: 0 diferencias.
  - Las 1.074 diferencias son todas de 2026-27, en cuotas previas que se vuelven a bajar. Esa temporada no tiene Pinnacle.
- **Resultados:** Premier 2025-26, 334 de 334 iguales a nuestro historial.
- **Pinnacle no está en todas las temporadas:**
  - 2025-26 trae Pinnacle en ~1.800 de 3.997 partidos;
  - 2026-27 no trae ninguno, así que no aporta filas (se descarta por falta de cuota, como dice el pre-registro).

## Reporte de desarrollo (2021-22 a 2024-25, `resultados_pin_hist_desarrollo.json`)

- **B365:** 16.357 partidos y solo **116 picks** (0,7 % de los partidos). Bet365 casi nunca paga más que el Pinnacle justo previo en estas ligas.
  - Acierto 50 %, cuota media 1,95.
  - **ROI −3,0 %**, IC 90 % [−19,3 %; +12,4 %].
  - **CLV −0,1 %**, IC 90 % [−1,2 %; +1,1 %].
  - Por temporada: 60, 42, 13 y 1 picks; cada vez hay menos.
  - Por mercado: menos 2,5 (63 picks) ROI −14,8 %; más 2,5 (42 picks) +3,4 %; 1 y 2 suman 11 picks.
- **AVG** (promedio de mercado): 13 picks, CLV −7,1 %.
- **Lectura de desarrollo:** sin ventaja medible. El CLV queda centrado en 0.

## Prueba final (2025-26 y 2026-27, `resultados_pin_hist_final.json`), mirada una sola vez

- **B365:** 5.785 partidos y **11 picks**.
  - Acierto 55 %, ROI −2,6 %, CLV +2,1 %.
  - Con menos de 30 picks no hay IC.
- **AVG:** 4 picks.
- **Criterio: NO SE DEMUESTRA.** No hay muestra para el IC del CLV, así que no se puede decir que gana ni que pierde.
- **Conclusión del conjunto:**
  - En ligas grandes de Europa, la regla casi nunca se activa: 127 picks en 22.000 partidos.
  - Cuando se activa, no le gana al cierre de Pinnacle (desarrollo: CLV −0,1 % [−1,2; +1,1]).
  - El historial europeo no sirve para adelantar el veredicto de la lista. Si la lista tiene valor, viene de ligas y mercados menos eficientes (córners, hándicaps, ligas chicas), y eso solo lo mide la prueba en curso.
