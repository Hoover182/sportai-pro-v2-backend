# Dónde quedó el NBA (actualizar en cada vuelta)

Carpeta propia del NBA desde el 20/12/2026: `C:\Users\hoove\sportai-pro-v2\wt-nba` (worktree, rama `feat/nba-base`).
`C:\Users\hoove\sportai-pro-v2\backend` es del fútbol (HEAD desacoplado): no trabajar NBA ahí ni cambiarle la rama.
Mismo Python y dependencias que el backend; ODDS_API_KEY es variable de usuario de Windows (nunca imprimirla ni commitearla).
Se copiaron los ignorados `analista_futbol.db` y `app/services/cache_jugadores/`.

## Vuelta del 24/12 (12:47, segunda pasada del día)
- La de la mañana (06:42) ya había hecho sync y líneas: hoy no hay partidos nuevos (sin NBA el 23 a la noche) y la foto de
  líneas del 24 ya estaba (Spurs @ Knicks). **Quedan 110 créditos** (no se gastó nada). La vuelta de mañana a las 12:47
  llega después del primer partido de Navidad (12:00 Bogotá), pero antes de los otros 4.
- Sueltos (los que faltaron a la mañana), 716 casos, 7 fechas: Platt mejora a CAL en PTS, REB, AST y P+R; PTS cumple
  C0-C4 en avance. NB no le gana a CAL (como se esperaba). Nada decide.
- **Paso 5: parte oficial de lesiones** (`scripts/parte_lesiones_nba.py`, test en tests/test_parte_lesiones_nba.py).
  Baja el PDF oficial (ak-static.cms.nba.com) y deja `app/services/nba_lesiones/<fecha>_<hora>.csv` con jugador,
  equipo, estado y motivo. Probado con el parte del 23/12 05:00 PM: 154 jugadores; los conteos por estado cuadran con el PDF
  (110 Out, 29 Questionable, 11 Available, 3 Probable, 1 Doubtful). Equipo: 126 de 2026-27, 18 de 2025-26 (bajas largas)
  y 10 sin box (novatos o two-way). El parte de Navidad (24/12 01:15 PM) todavía tiene los 10 equipos sin enviar.
  Es el dato que falta para usar el modelo MIN en vivo; no cambia ningún modelo. Requiere pypdf.

## Vuelta del 24/12 (a mano, con atraso)
- Sync: 15 partidos nuevos. Líneas: 1 partido jugador + 1 equipo (Navidad: solo Spurs @ Knicks en ventana). **Quedan 110 créditos.**
- Jugador vs líneas (8 fechas, 1.140 líneas): Brier modelo 0,2522 vs mercado 0,2491 (empeoró); 367 picks 50 %, ROI −6,8 %.
- Mezcla provisional w 0,20, c −0,09 (bajando: el mercado manda). Equipo (7 fechas): ganador, hándicap y total pierden.
- Elo ganador 83/600 (picks 55, 65 %); puntos por equipo 114 casos, 40 picks 65 %. MIN forward: sin partidos todavía.
- Sueltos (NB/Platt) no se corrieron hoy (tiempo). Sigue pendiente aclarar los ~255 créditos gastados 21-23/12.

## Vuelta del 23/12 (a mano, PC apagada 22-23 hasta la tarde)
- Sync: 13 partidos nuevos. Líneas: 4 partidos jugador + 15 equipo. **Quedan 116 créditos** (el 21/12 quedaban 386 y hoy
  arrancó con ~131: se gastaron ~255 fuera de las vueltas registradas; no hay rastro local de quién. Revisar con Hoover).
  Con 116, ~6 días a 18/día; bajo 60 -> solo --solo-equipo.
- Jugador vs líneas (7 fechas, 961 líneas): Brier modelo 0,2502 vs mercado 0,2491; 311 picks 53 %, ROI −0,7 %.
- Mezcla provisional w 0,40, c −0,06. Equipo (6 fechas): ganador empata, hándicap y total pierden. Elo ganador 68/600.
- **Paso 5 HECHO: modelo MIN (minutos y lesiones).** PREREGISTRO_minutos_jugador.md (032c35a) + anexo 1 (7fe079b, antes
  del ajuste: ventana solo con el equipo y misma temporada). Ajuste 2024-25: β 1,25, ρ 0,70 (EN BORDE), γ PTS 0,5,
  P+A 0,25, resto 0. Brier medio en ajuste 0,2429 vs CAL 0,2462 (en muestra, la mejora más grande hasta ahora; no decide).
  Evaluación hacia adelante desde 24/12: `python scripts/backtest_nba/bt_minutos_jugador.py forward` en cada vuelta.
  Ojo: usa quién jugó (box score) = parte de lesionados; para usarlo en vivo hace falta bajar el parte oficial.
- La vuelta de las 12:47 ahora corre como cron de la sesión Remote Control (la tarea remota dispara en la sesión vieja apagada).

## Vuelta del 21/12 (a mano, pedido de Hoover)
- Sync: 10 partidos nuevos. Líneas: 5 partidos jugador + 10 equipo. **Quedan 386 créditos.**
- Jugador vs líneas (6 fechas, 817 líneas): Brier modelo 0,2503 vs mercado 0,2495; 280 picks 53 %, ROI −0,5 %.
- Mezcla provisional: w 0,42, c −0,06 (en ajuste 0,2485 vs mercado 0,2495; no decide). Congelar antes del 11/01/2027.
- Equipo (5 fechas): ganador 0,2230 vs 0,2207 (empata); hándicap pierde (0,2614 vs 0,2506); total empata.
- Elo ganador 55/600 (picks 38, 68 %); puntos por equipo 58 casos, 20 picks 75 %; sueltos y DEC sin decisión.
- Paso 5 (siguiente del plan) NO se hizo hoy: queda el modelo de jugador por minutos/lesiones con pre-registro.

## Vuelta del 20/12 (completa)
- Sync: 4 partidos nuevos. Líneas: 5 partidos jugador + 10 equipo. **Quedan 404 créditos.**
- Jugador vs líneas reales (5 fechas, línea principal): Brier modelo 0,2499 vs mercado 0,2495; 238 picks 53 %, ROI 0.
- Equipo (4 fechas): ganador empata con mercado; hándicap y total pierden.
- Elo ganador 45/600 (64 %); puntos por equipo 38 casos, 13 picks 77 %; sueltos y DEC sin decisión.
- **Mezcla modelo + mercado:** `bt_mezcla_mercado_jugador.py` ya está escrito y corrido. Ajuste PROVISIONAL w = 0,47, c = −0,05
  (Brier en ajuste 0,2484 vs mercado 0,2495: en muestra, no decide). Correrlo cada vuelta después de `forward_odds.py`.
  **Antes del 11/01/2027:** anexo con fecha en `PREREGISTRO_mezcla_mercado_jugador.md` con w y c congelados; desde ahí, evaluación.

## Tareas programadas
- 12:47 Bogotá `trig_01UJZ6HB7AfTpXakp86PjDAH` (activa) y 20:17 `trig_01TohT3CMMoboxvmedixKcJD` (pausada): los prompts ya dicen trabajar en esta carpeta.
  Todavía disparan en la sesión vieja (session_011hm8AwJ5293a6Qogu52Cn2, la del fútbol). Para que disparen en la sesión nueva del NBA,
  esa sesión tiene que reasignarlas (update_trigger no cambia la sesión destino; hay que crear una nueva apuntando a su id y pausar la vieja).
