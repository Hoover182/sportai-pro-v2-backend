# Pre-registro: top 10 por partido sobre el historial guardado (Hoover 27/12, llamada)

Escrito ANTES de liquidar. Repite la prueba del Palace-Arsenal (palace_arsenal_top10.csv) en todos los partidos con
barrido guardado y ya jugados.

Datos: barridos guardados (bt_filtros.cargar: carpetas 2026-12-2x y sim_semana_1412), tiros_equipo.csv y
remates_bet365.csv de las mismas carpetas. Por partido se usa solo el archivo mas nuevo generado ANTES del inicio
(fecha de modificacion < hora del partido); sim_semana_1412 (repeticion armada el 20/12 para 14-20/12) se reporta aparte.

Regla (igual que Palace-Arsenal):
- barrido: cuota Betano 1,25-3,00, sin copa (F2), mercado usable (F3), sin alerta de historial (F7), estilo no
  contradice fuerte (F8), valor p x cuota >= 0,97. p = calibracion M3 ajustada SOLO con picks de antes del 01/12
  (1X2, doble, goles, ambos: Pinnacle sin margen, como el sistema).
- remates con cuota real Bet365: p corregida >= 0,60 y valor >= 0,97.
- tiros sin cuota: p corregida 0,65-0,80, sin copa, cuota = minima (1/p).
- orden: cuota >= 1,30 primero, despues p; una apuesta por equipo/mercado/sentido; 10 por partido.
Medidas: aciertos de 10 por partido, por mercado (mas vs menos de tiros aparte), ganancia stake 1 SOLO con cuota real
(cuota minima no da ganancia: por construccion seria ~0). Picks reales y minimos se reportan por separado.
Solo informativo: no cambia el sistema.
