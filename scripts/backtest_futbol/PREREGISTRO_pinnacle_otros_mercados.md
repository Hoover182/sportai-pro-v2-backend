# Pre-registro: regla de Pinnacle en corners, goles por equipo, tarjetas y handicap (21/12/2026)

Hoover ("Si, pruebala", 21/12), tras la simulacion 14-20/12 (sim_semana_1412/RESULTADO.md), donde la idea salio de mirar
resultados: por eso NO cuenta como prueba y se mide solo con partidos nuevos. Escrito antes de ver ningun dato nuevo.

## Regla en prueba (P10)
En corners (total y por equipo), goles por equipo, tarjetas y handicap asiatico: el pick pasaria solo si la cuota de la casa
(Betano, si no Bet365) es mayor que la cuota justa de Pinnacle a la hora del analisis (misma linea, o derivada de su 1X2 +
goles). Sin Pinnacle en ese mercado: "sin dato" (no pasa ni falla; se cuenta aparte).
Mientras dure la prueba NO filtra: el barrido la muestra en columna P10_pinnacle_prueba y registra los casos.

## Muestras (desde el analisis del 22/12, partidos no empezados al correr el barrido)
- Principal: picks que pasan TODOS los filtros vigentes (F1-F10) en esos mercados.
- Secundaria (mas grande): filas de esos mercados con F1, F2, F3, F5, F6, F7 en verdadero.
Registro: analisis_probabilidades/prueba_p10.csv (una fila por pick y dia; si se repite el mismo pick, cuenta el primero).

## Medidas
- CLV de cierre: cuota tomada x Pinnacle justo de cierre (cierres/extra del cron) - 1, grupo pasa vs falla.
- ROI a stake fijo y acierto, grupo pasa vs falla, con IC90 bootstrap (2.000, semilla 2026) de la diferencia.

## Decision (una sola evaluacion)
- Se evalua cuando la secundaria tenga >= 150 casos con resultado y la principal >= 30, o el 28/02/2027 lo que llegue
  primero; antes de eso solo se informan conteos, sin concluir.
- ENTRA como filtro obligatorio si: CLV de cierre medio del grupo "pasa" > 0 y mayor que el de "falla" (IC90 de la
  diferencia > 0) en la secundaria, y en la principal el ROI de "pasa" no es peor que el de "falla".
- Si no, no entra y se dice tal cual. La decision final de aplicarla es de Hoover.
