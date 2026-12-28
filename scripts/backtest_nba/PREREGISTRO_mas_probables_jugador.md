# Pre-registro: jugador NBA, "lo más probable" con contexto (28/12/2026, escrito ANTES de correr)

Pedido de Hoover 28/12: lo que falta en la NBA es jugadores; usar el historial guardado (no gastar créditos);
idea principal = predecir lo más probable; cuotas solo como guía.

## Datos
- `filas_forward_odds.csv` (líneas reales PRA, P+A, R+A con resultado, 10 fechas 13/12-27/12) + box scores `nba_jugadores/*.csv`
  y `nba_partidos.csv` (solo información anterior a cada fecha).
- Ajuste: fechas ≤ 20/12. Validación: 21/12-27/12 (4 fechas). Unidad: todas las líneas; el IC se hace por fecha (bootstrap 2000, semilla 2026).

## Probabilidades que se comparan (P(over))
- **MKT**: mercado sin margen (mediana entre casas).
- **MOD**: modelo CAL actual.
- **MEZ**: logística y ~ lg(MKT) + lg(MOD) (L2 suave, C=1).
- **CTX**: MEZ + contexto: back-to-back del equipo, días de descanso (tope 3), defensa del rival (PRA permitido por partido en
  sus últimos 15, en z de la liga), ritmo del rival (puntos totales de sus últimos 15 partidos, z), tendencia de minutos
  (media últimos 3 − últimos 10), titular en el último partido, (línea − media de los últimos 10)/desvío, y mercado (PRA/P+A/R+A).

## Criterio (fijo)
- Un método "le agrega al mercado" si su Brier de validación es menor que MKT con IC 90 % de la diferencia entero < 0.
- Lista de más probables (informativa, no decide): lado con probabilidad ≥ 0,70 y cuota mediana ≥ 1,25; prometido vs acertado por método.
- Si ninguno gana: el mercado sigue siendo la mejor probabilidad de jugador y la lista "más probables" de NBA se arma con MKT
  (el modelo queda como dato), a confirmar hacia adelante con las vueltas diarias.

## Resultado 28/12: NO le gana nadie al mercado
- Validación 21-27/12 (2.138 líneas): Brier MKT 0,24623; MOD 0,25595 (IC90 dif [0,0050; 0,0147]); MEZ 0,24949 ([0,0003; 0,0065]);
  CTX 0,24974 ([-0,0016; 0,0096]). El contexto (back-to-back, descanso, rival, minutos) pesa poco: solo descanso (+0,15) y defensa rival (−0,11).
- Lista ≥ 70 % y cuota ≥ 1,25: MOD promete 80 % y acierta 57,5 % (40 líneas): **el modelo de jugador promete de más**.
  MEZ 74 % → 68 % (41), CTX 73 % → 65 % (92), MKT casi no llega a 70 % en estas líneas (4).
- Decisión según el pre-registro: la probabilidad de jugador sale del mercado; el modelo queda como dato. Sigue la medición hacia adelante.
