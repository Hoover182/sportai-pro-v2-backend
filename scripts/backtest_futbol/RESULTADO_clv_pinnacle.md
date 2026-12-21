# Resultado: modelo vs cierre sin margen (20/12/2026)

Pre-registro: PREREGISTRO_clv_pinnacle.md (0ccfb21). Una corrida. Modelo de produccion (main 4ff32fc, con estilo)
point-in-time sobre 820 partidos del 29/11 al 19/12. Detalle: resultados_clv_pinnacle.json.

| Mercado | n | Brier modelo | Brier cierre | dif (IC90) | w Benter (IC90) | Decision |
|---|---|---|---|---|---|---|
| 1X2 vs Pinnacle | 715 | 0,6086 | 0,5531 | +0,056 [0,042; 0,069] | -0,22 [-0,44; -0,03] | NO agrega info |
| Mas/menos 2,5 vs Pinnacle | 681 | 0,2408 | 0,2324 | +0,008 [0,003; 0,014] | 0,11 [-0,26; 0,50] | NO agrega info |
| Ambos marcan vs consenso | 728 | 0,2488 | 0,2422 | +0,007 [0,001; 0,012] | 0,15 [-0,18; 0,48] | NO agrega info |

- En los tres mercados el cierre es mejor (Brier y log loss) y el IC90 de w no queda por encima de 0.
  Regla pre-registrada: el modelo deja de contar como voto independiente (F4) en 1X2/doble oportunidad, goles 2,5 y
  ambos marcan; se propone a Hoover sacar esos mercados de los picks salvo que la cuota de la casa supere al cierre justo.
- 1X2: el modelo es demasiado plano (dice 38 % en el tramo bajo y pasa 48 %); casi nunca dice 70 %+ (9 de 715).
- Cuota minima: el modelo casi nunca dice 77 %+ en estos mercados (1X2: 1 caso; goles: 2), asi que no hay evidencia de que
  calibre donde 1,30 lo exige. Por la regla se propone subir el minimo. Donde si calibra (60-70 %: dice 64, pasa 62-69 %)
  la cuota justa es ~1,50-1,60.
- CLV de picks del historial (8 con cierre): los de modelo/video perdieron contra el cierre (-3 % a -14 %); los dos con
  CLV positivo fueron de picks v2 (Betano vs Pinnacle). Muestra minima.
- No medido: corners, remates, tarjetas, jugadores (no hay cierres guardados). Muestra de 3 semanas, incluye copas y
  ligas chicas tal como se pre-registro.

## Backtest de los 3 cambios aprobados (PREREGISTRO_cambios_pinnacle.md, b19bb4e)
1X2, doble oportunidad, goles 2,5 y ambos marcan, 29/11-19/12, cuotas de cierre de Betano (Bet365 si no hay).

| Regla | n | acierto | cuota media | ROI (IC90) | CLV vs Pinnacle |
|---|---|---|---|---|---|
| A0 hoy | 161 | 60,2 % | 1,54 | -8,4 % [-18,1; +1,2] | -1,2 % |
| A1 sin voto del modelo | 640 | 63,3 % | 1,52 | -4,4 % [-9,2; +0,2] | -0,9 % |
| A2 + casa paga mas que Pinnacle | 21 | 47,6 % | 1,65 | -23,6 % [-53; +5,5] | +3,4 % |
| A3 + minimo 1,50 | 97 | 57,7 % | 1,63 | -6,8 % [-20,2; +7,1] | -0,9 % |
| A123 todo junto | 93 | 58,1 % | 1,66 | -3,9 % [-17,7; +10,2] | +2,4 % |

- Lo unico que pasa a CLV positivo es exigir que la casa pague mas que Pinnacle (A2, A123): es la medida que importa a
  largo plazo. El ROI de 3 semanas es ruido (IC90 de +-14 pts); no prueba ganancia ni perdida.
- Sacar el voto del modelo no empeora (mejora ROI y CLV un poco) y deja pasar mas candidatos para los otros filtros.
- Limitacion: cuotas de cierre en los dos lados; en uso real Pinnacle se mira a la hora del analisis.
