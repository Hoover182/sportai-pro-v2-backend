# Pre-registro: modelo de jugador por minutos y lesiones (MIN)

Fecha: 23/12/2026, antes de escribir el código del backtest y de correr nada. Paso 5 del plan NBA.

## Hipótesis

La media de CAL (M2) usa los minutos de los últimos 10 partidos jugados por el jugador. No sabe:
1. **quién falta hoy en su equipo** (si falta un compañero que jugaba mucho, quedan minutos y tiros libres para el resto);
2. **quién vuelve** (si vuelve un compañero que faltaba en la ventana, se lleva minutos de vuelta);
3. **si el propio jugador vuelve de una ausencia** (primer partido tras faltar: suele tener minutos limitados).

## Datos y definiciones (fijas)

Solo box scores oficiales (`app/services/nba_jugadores/*.csv`). Todo con información anterior al partido g, salvo
**quién juega g**, que se toma del box score de g. Hacia adelante eso equivale al parte oficial de lesionados (Out)
previo al partido; las bajas de último momento quedan como ruido a favor del backtest (se dice en el resultado).

Para el jugador p del equipo T en el partido g:
- **Compañero relevante k:** jugó para T en al menos 3 de los últimos 15 partidos de T antes de g, con minutos medios
  ≥ 20 en los partidos que jugó (de esos 15), y su último partido registrado antes de g fue con T.
- **Δ (minutos que se liberan):** Δ = Σ_k min_k · (frac_k − presente_k), donde min_k = minutos medios de k cuando jugó
  (últimos 15 de T), frac_k = proporción de los últimos 10 partidos jugados por p en los que k también jugó, y
  presente_k = 1 si k está en el box score de g. Δ > 0: faltan compañeros que estaban en la ventana; Δ < 0: vuelven.
- **Vuelve de ausencia:** p no jugó ninguno de los últimos 3 partidos de T inmediatamente antes de g.

## Variante MIN

- minutos: f_min = (1 + β · Δ / 240) · (ρ si vuelve de ausencia, si no 1), con f_min recortado a [0,5; 1,5];
- tasa por minuto: f_tasa = 1 + γ_m · Δ / 240, recortado a [0,7; 1,5];
- media_MIN = media_M2 · f_min · f_tasa; desvío σ = a_m · √media_MIN con los a_m de CAL **congelados** (no se re-ajustan).

β = 1 es el reparto proporcional puro (los minutos libres se reparten según los minutos de cada uno).

## Ajuste (temporada 2024-25, una sola vez)

- Casos: los mismos de `bt_reciente_jugador` / `bt_sueltos_nb` (≥ 20 partidos previos, minutos medios ≥ 20 en los
  últimos 10); línea sustituta = piso(media de los últimos 20) + 0,5. Mercados: PTS, REB, AST, PRA, P+R, P+A, R+A.
- Grillas: β ∈ {0; 0,25; …; 2,0}, ρ ∈ {0,70; 0,75; …; 1,00}, γ_m ∈ {0; 0,25; …; 1,5}.
- Primero (β, ρ) **comunes a todos los mercados**, con γ = 0: menor Brier medio de los 7 mercados (empate → β más cerca
  de 0 y ρ más cerca de 1). Después γ_m **por mercado** con (β, ρ) fijos (empate → γ más chico).
- Se reporta si algún parámetro queda en el borde de su grilla y cuántos casos tienen Δ ≠ 0 o vuelven de ausencia.
- El script se niega a re-ajustar si ya existe `parametros_minutos_jugador.json`.

## Evaluación (hacia adelante)

Partidos de la temporada 2026-27 **desde el 24/12/2026** (ya no queda temporada de jugador sin mirar). Formal cuando un
mercado junta ≥ 20 fechas y ≥ 3.000 casos, o el 15/03/2027 con lo que haya. Antes: solo avance, no se decide nada.

Por mercado, **pasa** si cumple todos:
- C0: Brier MIN < Brier de la probabilidad fija (frecuencia de over de 2024-25), IC 90 % bootstrap por partido de la
  mejora con límite inferior > 0;
- C2: en cada tramo de 0,1 con n ≥ 200, |observada − predicha| ≤ 0,05;
- C3: picks con lado ≥ 0,60: acierto ≥ 0,524 y ≥ probabilidad media del lado − 0,03;
- C4: Brier MIN < Brier CAL con IC 90 % de la mejora con límite inferior > 0 (tiene que agregar algo sobre CAL).

Informativo (no decide): el mismo Brier solo en casos con Δ ≠ 0 y en los que vuelven de ausencia; y MIN contra las
líneas reales de PRA, P+A y R+A (`filas_forward_odds.csv`) frente a CAL y al mercado.

## Lo que no se hace

- No se cambian las definiciones (3 de 15, 20 minutos, 3 partidos de ausencia) ni las grillas después de ver resultados.
- No se usan los datos hacia adelante para ajustar.
- Si pasa, **no va al vivo**: hace falta bajar el parte oficial de lesionados antes de cada partido (hoy el pipeline no
  lo hace). Eso, y conectar MIN a la app, se decide con Hoover.

## Anexo 1 (23/12/2026, antes de correr el ajuste y sin mirar ningún Brier)

Al armar los casos de 2026-27 para revisar que el código funciona (solo Δ, sin resultados), salió que un jugador que
cambió de equipo tiene sus últimos 10 partidos con otro plantel: frac_k = 0 para todos sus compañeros nuevos y Δ llega a
−250. Es un error de la definición, no del dato. Se corrige así, antes del ajuste:
- frac_k se calcula solo sobre los partidos de la ventana de p jugados **con T**; si menos de 5 de sus últimos 10 fueron
  con T, Δ = 0 (el caso se mantiene, sin ajuste de compañeros).
- "Vuelve de ausencia" exige además que el último partido de p antes de g haya sido con T (un recién llegado no "vuelve").
- Los "últimos 15 de T" y la ventana de p cuentan solo partidos **de la misma temporada** que g (en el arranque de
  temporada los que se fueron en el receso aparecían como bajas). Con menos de 5 partidos de la ventana en la
  temporada, Δ = 0.
Nada más cambia.
