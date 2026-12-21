# Pre-registro: backtest de los 3 cambios aprobados tras la medicion CLV (20/12/2026)

Hoover aprobo (llamada, 20/12): (1) en 1X2, doble oportunidad, goles 2,5 y ambos marcan el modelo deja de ser voto
propio; (2) en esos mercados solo se recomienda si la casa paga mas que la cuota justa de Pinnacle; (3) cuota minima 1,50.
Los cambios YA estan decididos; este backtest mide su efecto, cada uno por separado y juntos. Escrito antes de correrlo.

## Datos
- Partidos 29/11-19/12 con prediccion point-in-time (pred_clv_1129_1219.csv, modelo de main 4ff32fc) y cierres
  (analista-futbol/cierres). Cuota de la casa: Betano si la hay, si no Bet365 (api-football casi no trae Betano desde dic).
- Pinnacle justo: referencia.precios_por_nivel (nivel "pinnacle"; si no, "pinnacle_marcador" para doble oportunidad y
  ambos marcan). MKT = mejor nivel disponible (pinnacle > pinnacle_marcador > consenso).
- Mercados: 1X2 (los 3), doble oportunidad 1X/X2, mas/menos 2,5 goles, ambos marcan si/no. Una apuesta por seleccion.
- Limitacion: la cuota de la casa y la de Pinnacle son de cierre (misma hora). En uso real se compara con Pinnacle a la
  hora del analisis: el cambio 2 aqui es optimista. MCF/MCX no existen historicos: F4 se aproxima con MOD y MKT.

## Reglas
- A0 (hoy): cuota 1,30-3,00; MOD y MKT >= 0,55 y a <= 12 pts; p_cons = min(MOD, MKT) >= 0,55; p_cons x cuota >= 0,97.
- A1 (cambio 1): igual pero sin MOD: MKT >= 0,55 y MKT x cuota >= 0,97.
- A2 (cambio 2): A0 + cuota > 1 / Pinnacle justo (sin Pinnacle, no pasa).
- A3 (cambio 3): A0 con cuota 1,50-3,00.
- A123: A1 + cambio 2 + cuota 1,50-3,00 (lo que queda en el sistema).
## Medidas
n, acierto, ROI a stake fijo con IC90 bootstrap (2.000, semilla 2026), CLV medio = cuota x Pinnacle justo - 1.
## Lectura
No hay umbral de aprobacion (ya estan aprobados). Si A123 da CLV medio <= 0 y ROI con IC90 entero < 0, se avisa a
Hoover que el sistema casi no encontrara picks en estos mercados (lo esperable con margen de Bet365) y se dice tal cual.
