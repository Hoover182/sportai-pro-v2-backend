# Dónde quedó el NBA (actualizar en cada vuelta)

Carpeta propia del NBA desde el 20/12/2026: `C:\Users\hoove\sportai-pro-v2\wt-nba` (worktree, rama `feat/nba-base`).
`C:\Users\hoove\sportai-pro-v2\backend` es del fútbol (HEAD desacoplado): no trabajar NBA ahí ni cambiarle la rama.
Mismo Python y dependencias que el backend; ODDS_API_KEY es variable de usuario de Windows (nunca imprimirla ni commitearla).
Se copiaron los ignorados `analista_futbol.db` y `app/services/cache_jugadores/`.

## 01/01/2027: Elo con descanso y localía (pedido de Hoover: avanzar con el historial, sin créditos)
- **Descanso (back-to-back) NO entra** (`PREREGISTRO_elo_descanso.md` 3b6f390 antes de correr, resultado 9095075).
  Ajuste 2022-25 (3.959), evaluación 2025-26 + 2026-27 (1.819): E0 0,21453 / 66,4 %; E1 (b2b, R 85) 0,21496, IC90 de la mejora
  [−0,0017; +0,0009]; E2 (días de descanso) 0,21511. Corrige al local cansado (real 50,5 %) pero exagera al visitante cansado.
- **Hallazgo: la localía del Elo está inflada.** Promete ~59,7 % al local en todas las temporadas; el local gana 54-55 %
  (2026-27: 51 %). Como se vio en la evaluación, va con prueba hacia adelante: `PREREGISTRO_elo_localia.md` +
  `bt_elo_localia.py`. Congelado h 45, s 0,90 (HCA vigente 100, s 0,74). Retro contaminado (solo informativo): Brier
  0,21453 → 0,21066 (IC90 [+0,0020; +0,0058]), acierto 66,4 → 67,6 %, gap máx. de calibración 0,13 → 0,06, el más probable
  ≥ 0,60: 72,1 → 72,7 % (1.238 picks). **Formal con 300 partidos desde el 01/01** (~mediados de febrero).
- **Paso nuevo de cada vuelta:** `python scripts/backtest_nba/bt_elo_localia.py` después del sync (reporta avance; no
  reajusta: lee h y s del json).

## Vuelta del 31/12 (relevo a mano; el cron quedó pendiente en la sesión apagada)
- Sync: 6 partidos nuevos. Líneas: solo `--solo-equipo` (8 partidos, 432 líneas). **Quedan 38 créditos** (jugador frenado).
- picks_nba: 48 líneas de equipo del 31/12 registradas antes de los partidos; 32 de 36 del 30/12 liquidadas. Top 30/12:
  Pistons ✅, Rockets ❌, Raptors ✅. Hoy ningún ganador ≥ 0,70 (el más probable: Nets ganan en Sacramento, 1,51, 64 %).
  `picks_nba.py calibracion` hay que correrlo aparte (liquidar no reescribe resultados_picks_nba.json).
- Calibración equipo: ganador 70-80 promete 74,1 y da 66,7 (n 21); el más probable de ganador 64,3 → 60,8 (n 79).
- **Paso 5: `PREREGISTRO_ganador_favoritos.md`** (fbee3ed, antes de evaluar) + `bt_ganador_favoritos.py`. ¿El mercado
  sobreestima a los favoritos ≥ 0,70? Solo snapshots desde 31/12, formal con 120 picks (a ~1-2 por día, fines de febrero).
  Hoy 0 en la muestra. Lo anterior (22 partidos, 73,9 → 68,2) ya se miró y no entra.
- Jugador vs líneas (12 fechas, principales 1.684): modelo 0,2551 vs mercado 0,2491; ROI −12,2 %. Mezcla w 0,00, c −0,09.
- Equipo forward (103 partidos): total pierde con el mercado (−0,0141, IC90 [−0,022; −0,005]); ganador y hándicap empatan.
  Elo ganador 127/600, 87 picks 70,1 %; puntos por equipo 202 casos, 75 picks 68 %.
- Sueltos: Platt pasa C0-C4 como avance en PTS y AST (REB falla C0, P+R falla C3). NB no.
- MIN en vivo medido 30/12: parte acierta 91 %, 8 que jugaban según el parte no jugaron, corr Δ 0,55 (peor que 29/12, 0,80).
  Armado 31/12 (13:45 ET): 138 regulares, 22 fuera.
- Tests: 70 pasan.

## Vuelta del 30/12 (relevo a mano; el cron quedó pendiente en la sesión apagada)
- Sync: 9 partidos nuevos. Líneas: solo `--solo-equipo` (6 partidos, 324 líneas). **Quedan 41 créditos** (jugador frenado hasta que se renueve).
- picks_nba: 36 líneas de equipo del 30/12 registradas antes de los partidos; liquidados 12.474 de 12.970 (12 fechas). Jugador sigue
  calibrado (R+A 60-70: 64,0 → 63,7, n 556; PRA 60-70: 61,7 → 61,6, n 404). Equipo: ganador 70-80 promete 74,0 y da 66,7 (n 18);
  el más probable de ganador 63,9 → 59,5 (n 74); hándicap más probable 50,5 → 33,3 (n 15). Top del día: Pistons (1,25, 77 %),
  Rockets (1,31, 73 %), Raptors (1,32, 73 %) ganan.
- Jugador vs líneas (12 fechas, todas las líneas 5.959): modelo 0,2505 vs mercado 0,2446; ROI −8,8 %. Mezcla w 0,00, c −0,09.
- Equipo forward: total pierde con el mercado (−0,0133, IC90 [−0,021; −0,003]). Elo ganador 121/600, 83 picks 68,7 %;
  puntos por equipo 190 casos, 72 picks 66,7 %. Sueltos: Platt pasa C0-C4 como avance en PTS, AST y P+R (REB falla C0).
- MIN en vivo: medido 29/12 corr del delta 0,80 (bien). **El raro del 28/12 no es fallo de datos**: los box están
  completos; faltaron Curry, Green, Melton (GSW) y Kuminga, Hyland, Shannon (MIN) que el parte de las 13:15 ET daba jugando
  (bajas de último momento). Lección: re-armar MIN en vivo lo más cerca posible del primer partido. Armado 30/12 (13:45 ET): 90 regulares, 14 fuera.
- Tests: 70 pasan.

## Vuelta del 29/12 (12:50)
- Sync: 4 partidos nuevos. Líneas: 5 partidos jugador (1.131) + 9 equipo (486). **Quedan 44 créditos: desde mañana solo `--solo-equipo`** (3/día) hasta que se renueve The Odds API.
- picks_nba: 1.128 picks del 29/12 registrados antes de los partidos; liquidados 11.346 de 12.934 (11 fechas). Jugador sigue bien calibrado
  (R+A 60-70: 63,9 prometido / 63,8 real, n 503; PRA 60-70: 61,7 / 60,2). Equipo: ganador 70-80 promete 73,6 y da 60 (n 15); el más probable
  de ganador 63,8 → 57,6 (n 66). Top del día: Pacers, 76ers y Blazers ganan (1,25-1,28, ~75-77 %), R+A menos de Naji Marshall (70,6 %, 1,36).
- Jugador vs líneas (11 fechas, 1.532): Brier modelo 0,2547 vs mercado 0,2493; 494 picks 47,6 %, ROI −11 % [−20, −1]. Mezcla w 0,00, c −0,07 (el modelo no agrega).
- Elo ganador 112/600, 76 picks 65,8 %; puntos por equipo forward 172 casos, 62 picks 66 %. MIN forward (348): mejora a CAL solo en PTS, AST y P+R, por poco.
- MIN en vivo medido 28/12: acierta quién juega 87 % (8 que daba jugando no jugaron), corr del delta −0,31: raro; puede que falten partidos del 28 en el sync. Mirar mañana. Armado 29/12 (139 regulares, 20 fuera).
- Tests: 70 pasan. Sueltos y reciente no se corrieron (tiempo).

## Vuelta del 01/01 (12:50)
- **The Odds API renovado: quedan 482 créditos** (el 01/01 el saldo pasó de 38 a 500). Se vuelve a la foto completa (18/día).
- Sync: 9 partidos nuevos. Líneas: equipo 6 partidos (se tomó primero `--solo-equipo` antes de ver la renovación) + jugador 5 partidos (910).
- picks_nba: 36 de equipo registrados con `registrar`; los 848 de jugador se AGREGARON a mano el mismo día antes de los partidos
  (registrar se niega si el día ya existe; no se tocó ninguna fila previa). Liquidados 12.554 de 13.054 (14 fechas).
  Más probable por jugador/partido: R+A 64,2 → 64,5 (473), PRA 59,4 → 61,2 (103); ganador 63,8 → 60,7 (84).
- Jugador vs líneas (12 fechas, 1.684): Brier modelo 0,2551 vs mercado 0,2491; 547 picks 47 %, ROI −12 % [−21, −3]. Mezcla w 0, c −0,09.
- Elo ganador 136/600: 93 picks 71 %, mejora vs fija IC90 [+0,019; +0,058]; hándicap 54 picks 67 %. Puntos por equipo 220 casos, 84 picks 69 %.
- MIN forward (640): solo mejora a CAL en PTS y P+R. Localía Elo forward: 0 de 300. Parte 01/01 12:45 PM y MIN en vivo armado (102, 19 fuera).
- Tests: 70 pasan. Sueltos y reciente no se corrieron.

## Vuelta del 02/01 (12:50)
- Sync: 6 partidos nuevos. Líneas: jugador 5 partidos (1.139) + equipo 10 (534). **Quedan 464 créditos.**
- picks_nba: 1.140 registrados antes de los partidos; liquidados 12.586 de 14.194 (15 fechas; faltan stats de jugador del 01/01).
  Top del día: Lakers ganan (1,34, 72 %), Warriors ganan (1,35, 71 %), Pelle Larsson R+A menos de 6,5 (1,34, 72 %).
- MIN en vivo medido 01/01: acierta quién juega 86 %, corr del delta 0,74 (bien). Armado 02/01 (149 regulares, 20 fuera).
- Jugador vs líneas (13 fechas, 1.800): Brier 0,2547 vs mercado 0,2491; 595 picks 47 %, ROI −12 % [−20, −4]. Mezcla: el modelo no agrega.
- Elo ganador 142/600: 99 picks 71,7 %, mejora vs fija IC90 [+0,023; +0,061]; hándicap 57 picks 67 %. Puntos por equipo 232 casos, 91 picks 68 %.
  Localía Elo forward 6 de 300. Tests: 70 pasan. Sueltos y reciente no se corrieron.

## REGLA de Hoover 29/12: NBA con las reglas del fútbol (lo más probable para acertar; cuotas solo guía) — PASO FIJO DE CADA VUELTA
- Después de `odds_nba.py` y ANTES de los partidos: `python scripts/backtest_nba/picks_nba.py registrar` (guarda TODAS las líneas del
  día por los dos lados, con p_mod, p_mkt, p_pick y cuota, en `registro_picks_nba.csv`; nunca reescribe un día).
- Después de `sync_nba.py`: `python scripts/backtest_nba/picks_nba.py liquidar` y `... calibracion` (% prometido vs % real por mercado y
  tramo, y el más probable de cada jugador/partido; cuota mínima 1,25). En el resumen: los 10 más probables del día y la calibración.
- p_pick jugador = mezcla provisional (hoy ≈ mercado, w 0,003); equipo = mercado. Nada se publica en el canal: NBA al canal solo cuando
  el modelo esté completo y Hoover lo diga. Sin créditos extra: usa las líneas que ya baja la vuelta.
- Arranque 29/12: 12 fechas reconstruidas desde los snapshots (tomados antes de los partidos), 10.562 líneas liquidadas.
  Jugador bien calibrado: P+A 50-60 promete 53,9 % y acierta 54,3 %; PRA 60-70 61,7 → 60,9; R+A 60-70 64,0 → 64,0.
  Equipo con pocos casos (ganador 70-80: 73 % prometido, 54 % real, n 13). Casi no hay picks de jugador por encima de 70 %:
  con las líneas principales la cuota más baja ronda 1,35-1,45.

## Vuelta del 28/12 (13:05, relevo del cron)
- Sync: 0 partidos nuevos; líneas del día ya estaban (no se gastó nada): **quedan 62 créditos**. Mañana, con <60 tras la foto completa,
  pasar a `--solo-equipo` si hace falta. Evaluaciones sin correr: no hay datos nuevos desde la mañana (darían lo mismo).
- Parte 28/12 01:15 PM ET y `min_en_vivo.py armar 2026-12-28` re-armado (62 regulares, 3 fuera). Medir el 29/12 después del sync.

## 28/12 tarde: jugador "lo más probable" con contexto (pedido de Hoover: lo que falta es jugadores)
- `bt_mas_probables_jugador.py` (pre-registrado): con 5.042 líneas guardadas, nada le gana al mercado en validación 21-27/12
  (MKT 0,2462; MOD 0,2560; mezcla 0,2495; con contexto b2b/descanso/rival/minutos 0,2497). A ≥ 70 % el modelo promete 80 % y acierta 57,5 %.
  La probabilidad de jugador sale del mercado; el modelo queda como dato. Sin créditos gastados.

## Vuelta del 28/12 (a mano, pedido de Hoover)
- Sync: 12 partidos nuevos (total 7.082). Líneas: 4 partidos jugador (778) + 4 equipo (168). **Quedan 62 créditos**
  (15 gastados). Mañana, si hay 5 partidos, la foto completa dejaría <60: pasar a `--solo-equipo` salvo que Hoover diga otra cosa.
- Parte 28/12 09:45 AM ET (22 equipos sin enviar todavía) y `min_en_vivo.py armar 2026-12-28` (62 regulares, 2 fuera):
  conviene re-armarlo cerca de las 19:00 Bogotá. Medición del 27/12: el parte acierta quién juega 92,8 % (12 que figuraban
  jugando no jugaron), correlación del delta 0,70.
- Jugador vs líneas (10 fechas, 1.413 líneas principales): Brier modelo 0,2542 vs mercado 0,2492; 460 picks 48 %,
  ROI −10,1 % (IC90 −20 % a +1 %). **Mezcla: w cae a 0,003** -> en lo provisional el modelo no le agrega nada al mercado.
- MIN en vivo vs líneas (2 fechas, 870): peor que CAL (0,2744 vs 0,2609, IC90 entero <0); solo unders 149 picks 40 %, ROI −24 %.
- Equipo (9 fechas, 84 partidos): el mercado gana en ganador, hándicap y total. Elo ganador 108/600 (72 picks, 65 %).
  Puntos por equipo 164 casos, 59 picks 68 % (lo único que sigue en pie). Sueltos 1.013 casos: Platt > CAL en los 4
  (PTS, AST, P+R cumplen C0-C4 en avance); NB no le gana a CAL. Nada es evaluación formal.

## Vuelta del 25/12 (12:47, Navidad)
- Sync: 0 partidos nuevos (Spurs @ Knicks todavía no figura terminado). Líneas: 4 partidos jugador (883) + 4 equipo (210):
  Heat @ Celtics, 76ers @ Lakers, Thunder @ Wolves, Nuggets @ Warriors. **Quedan 95 créditos** (~5 días a 18/día; bajo 60 -> solo --solo-equipo).
- Parte de lesiones 25/12 01:00 PM bajado; `min_en_vivo.py armar 2026-12-25` hecho (73 regulares, 9 fuera).
  **26/12 después del sync:** `min_en_vivo.py medir 2026-12-25`.
- Evaluaciones: forward_odds, mezcla (w 0,20, c −0,09, igual que ayer) y forward_equipo sin cambios (sin partidos nuevos);
  Elo y el resto quedaron cortados por tiempo: no hay datos nuevos, dan lo mismo que el 24/12. Tests: 70 pasan.

## 24/12 noche (pedido de Hoover: avanzar NBA)
- **MIN en vivo** (`scripts/backtest_nba/min_en_vivo.py`): el "quién juega hoy" del modelo MIN sale del parte oficial
  (no juegan Out/Doubtful; Questionable cuenta como que juega). `armar <fecha ET>` antes de los partidos y `medir <fecha ET>`
  después del sync. Medido con el 23/12 (parte 05:00 PM, 232 jugadores habituales): el parte acierta quién juega 96,6 %;
  0 "Out" que jugaron; 8 que el parte daba jugando y no jugaron (6 eran Questionable: jugaron 12 de 18); el delta de minutos
  coincide con el real en 87 % de los que jugaron (error medio 4,4; correlación 0,81). No cambia la evaluación de MIN.
- **Navidad (25/12):** en la vuelta de mañana correr `python scripts/parte_lesiones_nba.py` (último parte) y
  `python scripts/backtest_nba/min_en_vivo.py armar 2026-12-25` antes de los partidos que falten; el 26/12, después del sync,
  `min_en_vivo.py medir 2026-12-25`.
- **Por qué bajó el jugador contra líneas reales** (línea principal, 363 picks, 49 %, ROI −8,3 %; con todas las líneas 806
  picks 53 %, ROI −0,1 %): el problema son los OVER. Over 200 picks 42,5 %, ROI −20 %; under 163 picks 57,1 %, ROI +6 %.
  Cuando el modelo está 3-10 puntos por encima del mercado, el over sale 45,5 % (el mercado decía 49 %, el modelo 55 %);
  cuando está 10+ puntos por debajo, el over sale 39 % (el modelo 34 %, el mercado 50 %): el modelo acierta más bajando que
  subiendo. Lectura: el mercado ya descuenta minutos y roles que el promedio no ve (justo lo que apunta MIN). Además la
  muestra es chica y correlacionada (198 jugador-fecha; PRA, P+A y R+A del mismo jugador van juntos) y las fechas van de
  36 % a 76 %. NO se cambia nada: "solo unders" o "MIN en los overs" piden pre-registro nuevo y partidos posteriores.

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

## Vuelta del 25/12 (12:47, relevo a mano)
- Líneas de Navidad ya bajadas a las 13:04 (ec1db8a): 4 partidos jugador + equipo. **Quedan 95 créditos.**
- Sync: 0 partidos nuevos (el 24/12 no hubo NBA; Navidad todavía sin terminar). Evaluaciones del paso 4 NO se re-corrieron: con los mismos datos dan lo mismo que el 24/12 (forward_odds y forward_equipo sí se corrieron a las 13:09).
- MIN en vivo de Navidad: parte 13:45 ET, 73 regulares, 9 fuera (de9f07d). Pisó el armado de las 13:00; los dos son anteriores al segundo partido (14:30 ET).
- **Paso 5: pre-registro `PREREGISTRO_min_vivo_lineas.md`** (antes de mirar resultados de Navidad). H1: MIN-vivo vs CAL contra líneas reales (formal con ≥15 fechas y ≥1.500 líneas; C1 Brier con IC, C2 ROI de overs ≥ CAL). H2: "solo unders" con CAL (formal con ≥200 picks). Solo líneas desde el 25/12.
- Requisito diario nuevo: `parte_lesiones_nba.py` + `min_en_vivo.py armar <fecha>` antes del primer partido.
- Siguiente: 26/12 sync de Navidad, `min_en_vivo.py medir 2026-12-25` y escribir el evaluador de H1/H2 (`bt_min_vivo_lineas.py`).

## Vuelta del 27/12 (relevo; la del 26/12 se perdió: la sesión estuvo frenada ~38 h)
- Sync: 13 partidos nuevos (Navidad + 26/12). Líneas 27/12: 5 partidos jugador + 12 equipo. **Quedan 77 créditos.**
- Parte de lesiones 27/12 09:00 ET y MIN en vivo armado (180 regulares, 20 fuera). El 26/12 no se armó: esos partidos no entran en H1 (como dice el pre-registro).
- MIN en vivo medido en Navidad: acierta quién juega 95,9 %, 0 "Out" que jugaron, corr Δ 0,84.
- Jugador vs líneas (9 fechas, 1.284 líneas principales): Brier modelo 0,2530 vs mercado 0,2491; 429 picks 49 %, ROI −7,9 %. **Empeora.**
- Mezcla provisional cae a w 0,12 (antes 0,40-0,47): el mercado se come al modelo. Congelar antes del 11/01/2027.
- Equipo (8 fechas): ganador, hándicap y total pierden contra el mercado. Elo ganador 96 evaluables, 62,5 %.
- Sueltos: Platt pasa C0-C4 como avance en PTS y AST. MIN (box) mejora a CAL en 6 de 7 mercados con 160 casos.
- **Paso 5: `bt_min_vivo_lineas.py`** (evaluador de PREREGISTRO_min_vivo_lineas.md). Navidad (1 fecha, 409 líneas): MIN-vivo 0,2810 vs CAL 0,2594 vs mercado 0,2443; solo unders 96 picks 41,7 %. Una fecha: no decide.

## Vuelta del 27/12 12:47 (relevo, segunda pasada)
- Sync: 0 partidos nuevos; las líneas de hoy ya estaban bajadas a la mañana (no se gastó nada). **Quedan 77 créditos.**
- Parte de lesiones 13:15 ET y MIN en vivo re-armado antes del primer partido (15:40 ET): 180 regulares, **32 fuera** (a la mañana 20).
- Evaluaciones no se re-corrieron: sin partidos nuevos dan lo mismo que a la mañana.

## 28/12 noche: MIN con lesiones en el historial (diagnóstico, PREREGISTRO_min_historial.md)
- **Contra el mercado** (5.042 líneas, 10 fechas):
  - MIN con quién jugó de verdad da 0,2507, CAL 0,2495 y el mercado 0,2446. **Ni con el parte perfecto le gana al mercado.**
  - Donde más pierde es cuando vuelven compañeros (Δ < 0).
- **Sin mercado** (línea sustituta): MIN le gana a CAL en puntos, rebotes, asistencias y combinados, en 2025-26 y en 2026-27, con IC > 0.
- **Decisión que no cambia:** la probabilidad de jugador sale del mercado. MIN queda como dato. H1 sigue hacia adelante.
- Sin descargas ni créditos (quedan 62).
- Complemento 01/01 (13:40, sin créditos): sueltos y reciente forward (1.356 casos, 14 fechas). Platt le gana a CAL en PTS/REB/AST/P+R
  (C0-C4 casi todos verdes, REB falla C0, P+R falla C3); NB solo le gana a CAL en PTS. Reciente (DEC) no mejora a CAL salvo R+A. Avance, no se decide nada.
- Complemento 02/01 (13:30, sin créditos):
  - **Fallo de datos arreglado en `picks_nba.py liquidar`:** los picks de equipo quedaban sin liquidar cuando dos partidos del mismo día
    tenían la misma línea y el mismo p_mkt (0,5 en total/hándicap), porque se emparejaba solo por p_mkt. Ahora desempata por los equipos del registro.
    32 filas nuevas liquidadas (28 total, 4 hándicap; 16 pares sí/no consistentes), verificadas contra nba_partidos.csv; 0 filas previas cambiadas.
    Quedan 2 sin liquidar (empates exactos con la línea: push, correcto).
  - Jugador: los 434 pendientes de 13-27/12 NO son fallo: 23 jugadores que no jugaron ese partido (el partido sí tiene stats). Anulados, como en las casas.
  - Sueltos/reciente forward (1.425 casos, 15 fechas): Platt sigue adelante de CAL en PTS, REB, AST y P+R; NB solo en REB; reciente no mejora. Avance.
