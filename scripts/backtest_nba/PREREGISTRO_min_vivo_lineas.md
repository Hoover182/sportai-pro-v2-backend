# Pre-registro: MIN en vivo contra líneas reales y regla "solo unders" (25/12/2026)

Fecha: 25/12/2026, antes de escribir el código de la evaluación y antes de cruzar un solo resultado de Navidad. Paso 5 del plan NBA.

## Por qué

Se hizo un diagnóstico del modelo de jugador (CAL) contra líneas reales, con todo lo que había hasta el 23/12. Está en NOTA_VUELTA_NBA.md, "24/12 noche".
- **Pierde con los overs:** 200 picks, 42,5 % de acierto, ROI −20 %.
- **Gana con los unders:** 163 picks, 57,1 % de acierto, ROI +6 %.
- **Lectura:** el mercado ya descuenta minutos y roles que el promedio del jugador no ve.

Ese diagnóstico ya miró los datos hasta el 23/12. Por eso las dos hipótesis de abajo se evalúan **solo con líneas de partidos desde el 25/12/2026**. Nada anterior cuenta.

## H1: MIN en vivo mejora al modelo contra líneas reales

- **Modelo MIN-vivo:** la variante MIN de `PREREGISTRO_minutos_jugador.md`, con sus parámetros congelados en `parametros_minutos_jugador.json` (β 1,25, ρ 0,70, γ por mercado). Hay una sola diferencia:
  - Δ y "vuelve de ausencia" salen de `app/services/nba_lesiones/min_vivo_<fecha>.csv`, armado con `min_en_vivo.py armar` desde el parte oficial de lesiones **antes** del partido.
  - Out y Doubtful cuentan como que no juegan. Questionable cuenta como que juega.
  - Los jugadores que no están en ese archivo quedan con Δ = 0 y sin ausencia, o sea igual que CAL.
- **Qué partidos entran:** solo los que tienen un `min_vivo_<fecha>.csv` cuyo parte (columna `parte`) es anterior al inicio del partido.
  - Los partidos que ya habían empezado cuando se bajó el parte no entran. El 25/12 sale del parte de las 13:45 ET, así que el primer partido (12:00 ET) queda afuera.
- **Mercados y líneas:** los de `PREREGISTRO_forward_odds.md` (PRA, P+A, R+A). Se usan las mismas reglas de cruce, anulación y probabilidad sin margen (mediana entre casas).
- **Comparación:** sobre las mismas líneas,
  - Brier de MIN-vivo contra Brier de CAL;
  - Brier de MIN-vivo contra Brier del mercado.
- **Evaluación formal:** cuando se junten ≥ 15 fechas y ≥ 1.500 líneas con resultado, o el 15/03/2027, lo que pase primero. Antes, solo avance.
- **Pasa** si se cumplen las dos:
  - **C1:** Brier MIN-vivo < Brier CAL, con IC 90 % bootstrap por fecha de la mejora (2.000 remuestreos, semilla 2026) con límite inferior > 0.
  - **C2:** picks de MIN-vivo con la regla de pick de forward_odds (lado ≥ 0,55 y ≥ 0,05 sobre el mercado). Del lado over, el ROI tiene que ser ≥ el ROI de los overs de CAL **en las mismas fechas**. Esto ataca el problema concreto: que deje de perder en los overs.
- **Informativo, no decide:**
  - el mismo Brier solo en jugadores con Δ ≠ 0;
  - Brier MIN-vivo contra el mercado;
  - acierto y ROI total de los picks.

## H2: regla "solo unders" con CAL

- **Regla:** con CAL, picks solo del lado under; mismos umbrales que forward_odds (≥ 0,55 y ≥ 0,05 sobre el mercado); una unidad a la cuota mediana.
- **Muestra:** líneas desde el 25/12/2026, mercados PRA, P+A y R+A.
- **Evaluación formal:** con ≥ 200 picks, o el 15/03/2027.
- **Pasa** si:
  - acierto ≥ 0,524;
  - y el IC 90 % bootstrap por fecha del ROI tiene límite inferior > −0,02;
  - y el ROI medio es > 0.
- Si pasa, solo habilita proponerle a Hoover publicar unders de jugador NBA. No va a la app sin su visto bueno.

## Lo que no se hace

- No se cambian β, ρ, γ, umbrales ni mercados después de ver resultados.
- No se suma ningún mercado (PTS, REB y AST quedan afuera: no tienen evaluación de CAL contra líneas).
- No se gastan créditos extra de The Odds API: se usan solo los snapshots diarios que ya se bajan.
- **Requisito operativo:** cada día con partidos, `parte_lesiones_nba.py` y `min_en_vivo.py armar <fecha>` antes del primer partido. Los días que no se arme a tiempo, esos partidos no entran (no se rellenan después).
