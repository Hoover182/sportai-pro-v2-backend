# Pre-registro: descuento por bajas (idea del código viejo `C:\Users\hoove\nba.py`)

Fecha: 17/12/2026, antes de escribir el código y de correr nada.

## De dónde sale

`nba.py` (24/04/2026, código de Hoover) pide a mano los jugadores fuera de un partido y le resta a su equipo el 65 % de
los puntos que esos jugadores promediaban en sus últimos 10 (`FACTOR_ABSORCION = 0.65`: el resto lo absorben los
compañeros). Es la única idea del código viejo que el modelo de `feat/nba-base` no tiene y que nunca se probó
(H2H, minutos ponderados, tendencia, RF, cuartos y Monte Carlo ya se portaron y se backtestearon desde octubre).

## Qué es una baja (definición fija)

Para el equipo T en el partido g, un jugador es **baja** si:
- jugó para T en al menos 7 de los últimos 10 partidos de T antes de g, con minutos medios ≥ 20 en esos partidos;
- no aparece en el box score de g;
- y su siguiente partido registrado (si existe) es también con T (si no, es un traspaso y no cuenta).

Descuento de T = 0,65 · Σ (puntos medios de cada baja en sus últimos 10 partidos jugados). **0,65 queda fijo** (el valor
del código viejo): no se ajusta nada.

## Variante

Sobre el modelo de equipo actual (`nba_model`, localía 1,5, k congelados: total 1,3, ganador 0,7, puntos por equipo
1,15): proy_T −= descuento_T; total −= descuento_L + descuento_V; margen local −= descuento_L − descuento_V. Desvíos sin
cambio. Mismas líneas sustitutas de `bt_equipo.casos` y `bt_puntos_equipo.casos`.

## Evaluación

Temporada **2025-26 completa** (la variante nunca se miró en ninguna temporada; el modelo base sí se evaluó en 2025-26,
pero no se ajusta nada acá). Mercados: total, puntos por equipo y ganador. Base = modelo actual sin descuento.

**Entra** en un mercado si:
- C1: Brier de la variante < Brier base, con IC 90 % bootstrap por partido (2.000 remuestreos, semilla 2026) de la
  mejora con límite inferior > 0;
- C2: en cada tramo de 0,1 con n ≥ 100, |observada − predicha| ≤ 0,05.

Se reporta además: cuántos partidos tienen al menos una baja, el descuento medio y el resultado en los partidos con
bajas solamente (informativo, no decide).

## Lo que no se hace

- No se prueban otros factores (0,5, 0,8...) ni otros umbrales de minutos. Si 0,65 no entra, la idea queda así.
- Si entra, **no va al vivo**: para usarlo hacia adelante hace falta el parte de lesionados antes del partido (hoy el
  pipeline no lo baja). Eso se decide con Hoover.
- Del código viejo NO se pre-registran el ajuste por récord (8 %) ni el de playoffs (−6 %): el récord ya está dentro de
  la fuerza de los equipos (Elo y últimos 10) y no hay playoffs en curso hasta abril.
