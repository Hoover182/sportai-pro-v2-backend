# Dónde quedó el NBA (actualizar en cada vuelta)

Carpeta propia del NBA desde el 20/12/2026: `C:\Users\hoove\sportai-pro-v2\wt-nba` (worktree, rama `feat/nba-base`).
`C:\Users\hoove\sportai-pro-v2\backend` es del fútbol (HEAD desacoplado): no trabajar NBA ahí ni cambiarle la rama.
Mismo Python y dependencias que el backend; ODDS_API_KEY es variable de usuario de Windows (nunca imprimirla ni commitearla).
Se copiaron los ignorados `analista_futbol.db` y `app/services/cache_jugadores/`.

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
