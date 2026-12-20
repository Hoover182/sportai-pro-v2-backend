# Pre-registro: el modelo contra el cierre de Pinnacle (CLV), 20/12/2026

Pedido de Hoover ("Si, que empiece"), tras el Informe de modelos SportAI: medir si nuestras probabilidades le ganan
a la cuota de cierre sin margen. Escrito y commiteado ANTES de generar predicciones o mirar ningun numero de esta prueba.

## Datos
- Cierres: `analista-futbol/cierres/*.csv.gz` (cron diario, api-football; ultima cuota ~1 h antes del inicio),
  partidos del 29/11/2026 al 19/12/2026. Pinnacle trae solo 1X2 y goles mas/menos; ambos marcan solo 1xBet/Bet365/Betano.
  Corners, remates y tarjetas NO tienen cierre guardado: no se miden aqui (queda dicho, no se infiere nada).
  football-data.co.uk (cierre de Pinnacle historico) esta bloqueado desde esta red: no se usa.
- Modelo: el de produccion actual (main 4ff32fc, con estilo de juego), corrido point-in-time con `harness.py`
  (datos < inicio - 1 h, Elo y reloj congelados) sobre esos partidos. Sin re-ajustar nada.
- Sin margen: Pinnacle por normalizacion proporcional (1/cuota / suma). Ambos marcan: mediana de las casas disponibles,
  cada una normalizada.

## Mercados y referencia
- M1 1X2 vs Pinnacle (Brier de 3 resultados).
- M2 mas/menos 2,5 goles vs Pinnacle (p_over25 del modelo).
- M3 ambos marcan vs consenso de casas (referencia secundaria: no es Pinnacle).

## Medidas
- Brier y log loss del modelo y de la referencia, por partido; diferencia con IC90 bootstrap por partido (2.000, semilla 2026).
- Mezcla de Benter p = expit(w*logit(modelo) + (1-w)*logit(ref) + c), w y c por maxima verosimilitud (en muestra;
  para 1X2: w y c sobre logit(local) y logit(visitante) en forma multinomial simple: se mezclan logs y se renormaliza).
  IC90 de w por bootstrap.
- Informativo: calibracion del modelo por tramos (>=70 % sobre todo); acierto necesario segun cuota (1/cuota);
  CLV de los picks de historial_picks.csv que caigan en estos mercados y fechas (cuota tomada vs cierre justo).

## Decision (una sola corrida)
- "El modelo agrega informacion" en un mercado si el limite inferior del IC90 de w es > 0.
- Si ademas Brier(modelo) <= Brier(referencia): MANTENER en el barrido como herramienta.
- Si w no es > 0: el modelo no sabe nada que el cierre no sepa; en el barrido ese mercado deja de contar al modelo como
  voto independiente (F4) y se propone a Hoover sacarlo de los picks, salvo valor contra el cierre.
- Cuota minima: se informa que acierto exige cada cuota y cuanto acierta el modelo en ese tramo; si en ningun mercado el
  modelo calibra por encima de 1/1,30 = 77 % donde dice 77 %+, se propone subir el minimo. La decision es de Hoover.
- Nada va a la app ni a main sin su si. Muestra chica (~700 partidos, 3 semanas): se dice tal cual.
