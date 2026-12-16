# Pre-registro: prueba hacia adelante de mercados de equipo NBA contra líneas reales (16/12/2026)

Congelado en este commit, ~3 h ANTES de que empiece el primer partido con línea real de equipo (17/12 00:10 UTC).
Lo fijó Claude con la regla de autonomía del usuario; se le informa después. Ningún parámetro se ajusta con estos datos.

## Modelos (fijos, ya ajustados en 2024-25)

- **Ganador:** Elo calibrado (`PREREGISTRO_elo_calibrado.md`): P(local) = 1 / (1 + 10^(−0,74·d/400)),
  d = elo_l + 100 − elo_v, Elo previo de `bt_elo.elo_previo`.
- **Hándicap:** Elo calibrado: margen local ~ N(1,2·d/28, 22). P(local cubre) = P(margen > −punto_local).
- **Total:** modelo de partido actual (`nba_model.analizar_partido`, ventaja local 1,5) con desvío × 1,3
  (`PREREGISTRO_equipo.md`, el único de equipo que pasó, débil).

## Mercado

- Snapshots diarios de `scripts/odds_nba.py` (`app/services/nba_odds/equipo/*.csv`, región `us`, todas las casas).
- Ganador: probabilidad sin margen por casa = (1/c_local) / (1/c_local + 1/c_visit), mediana entre casas.
- Hándicap y total: **línea principal** = la línea (punto del local / total) que ofrecen más casas; empate → la más
  cercana a la mediana de las líneas. Probabilidad sin margen por casa en esa línea y mediana entre casas.
- Cuota del pick: mediana entre casas de la cuota del lado elegido en esa línea.
- Cruce con `nba_partidos.csv`: fecha del partido en hora de Nueva York + apodo (última palabra del nombre) del local y
  del visitante. Si no cruza, se descarta y se cuenta. Push (margen o total exacto en línea entera): se anula.
- Si un partido aparece en más de un snapshot, se usa el snapshot más cercano al inicio del partido.
- Solo partidos en los que los dos equipos tienen ≥ 10 partidos previos (como en los backtests).

## Regla de pick (igual a jugador)

Lado con probabilidad del modelo ≥ 0,55 Y al menos 0,05 por encima de la probabilidad sin margen del mercado para ese
lado. Una unidad por pick a la cuota mediana.

## Métricas y criterio (por mercado, por separado)

- Brier modelo vs Brier mercado sobre todos los partidos con línea y resultado; IC 90 % bootstrap de la mejora
  (Brier mercado − Brier modelo), remuestreo por fecha, 2.000, semilla 2026.
- Picks: cantidad, % de acierto, ROI e IC 90 % bootstrap (mismo remuestreo).
- **Evaluación formal:** 300 partidos con línea y resultado en ese mercado Y al menos 20 fechas, o el 15/03/2027.
  Antes, solo avance (no decide nada).
- **Un mercado sirve para publicar** si en la evaluación formal: IC 90 % de la mejora de Brier con límite inferior > 0,
  o IC 90 % del ROI con límite inferior > 0. Si no, no le gana al mercado y no se publica como pick.
- Con 13 partidos por snapshot y ~11 por día de NBA, 300 partidos llegan hacia mediados de enero si el portátil corre
  el colector todos los días.
