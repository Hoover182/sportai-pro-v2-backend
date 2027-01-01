# Pre-registro: Elo NBA con descanso (back-to-back) para el ganador (01/01/2027)

Congelado en este commit, ANTES de correr la prueba. Pedido de Hoover 01/01: avanzar el NBA con el historial guardado, sin
créditos de The Odds API; regla 29/12: el modelo busca acertar (lo más probable), las cuotas son solo guía.
Sigue a `PREREGISTRO_elo_calibrado.md`, que NO se toca: su prueba hacia adelante (desde 14/12, formal a 600) sigue igual.

## Pregunta

El Elo actual no sabe si un equipo jugó la noche anterior. ¿Agregar el descanso mejora la probabilidad del ganador?

## Variantes (solo datos previos al partido; el Elo en sí no cambia, parámetros de `bt_elo.py`)

- d = elo_l + 100 − elo_v; P(local) = 1 / (1 + 10^(−s · d' / 400)).
- **E0**: d' = d (solo s).
- **E1 (principal)**: d' = d + R · (b2b_v − b2b_l); b2b = el equipo jugó el día anterior (fecha − 1).
- **E2 (secundaria)**: d' = d + Q · (min(desc_l, 3) − min(desc_v, 3)); desc = días sin jugar antes del partido
  (0 = back-to-back; primer partido de la temporada = 3).
- Grillas: s ∈ {0,50; 0,52; …; 1,20}; R ∈ {0; 5; …; 100}; Q ∈ {0; 2,5; …; 50}.

## Ajuste y evaluación

- Casos: los dos equipos con ≥ 10 partidos previos (cualquier temporada). 2021-22 queda solo para calentar el Elo.
- **Ajuste: 2022-23, 2023-24 y 2024-25** (s y R, o s y Q, juntos; menor Brier; empates → R o Q más chico, s más cerca de 1).
- **Evaluación: 2025-26 completa + 2026-27 hasta el último partido del CSV (30/12/2026).**
- E1 entra si cumple TODO en la evaluación:
  - C1: Brier E1 < E0 con IC 90 % bootstrap por partido (2000, semilla de bt_jugadores) de la mejora con límite inferior > 0.
  - C2: acierto del lado más probable E1 ≥ E0 − 0,005.
  - C3: tramos de 0,1 con n ≥ 100: gap máximo ≤ 0,05.
  - C4: R elegido no en el borde de la grilla.
- E2 solo se reporta como alternativa: entra en lugar de E1 únicamente si cumple C1-C4 (con Q) y además su Brier es menor
  que el de E1 con IC 90 % de la diferencia por encima de 0.
- Se reporta también el hándicap con las líneas sustitutas de `bt_equipo.casos` (margen ~ N(s_h · d' / 28, σ), s_h y σ
  ajustados igual): solo informativo, no decide.

## Si entra

Se propone a Hoover usar E1 como p_mod del ganador en `picks_nba.py` (el p_pick de equipo sigue siendo el mercado hasta que
él lo decida) y en el "más probable" de ganador. Nada a main, ni a la app, ni al canal.

## Resultado (01/01/2027, `bt_elo_descanso.py`, `resultados_elo_descanso.json`): NO ENTRA ninguna

- Casos: ajuste 3.959 (2022-25), evaluación 1.819 (2025-26 + 2026-27 hasta 30/12). Back-to-back en evaluación: local 289, visitante 315.
- E0 (s 0,74): Brier 0,21453, acierto 66,4 %. E1 (R 85): Brier 0,21496, mejora −0,00043, IC90 [−0,0017; +0,0009], acierto 66,1 %.
  E2 (Q 37,5): Brier 0,21511, mejora −0,00059, IC90 [−0,0016; +0,0005], acierto 66,9 %. C1 y C3 fallan en las dos.
- Por situación (evaluación): local en b2b 194 partidos, real 50,5 % (E0 59,1, E1 51,2); visitante en b2b 220, real 57,7 %
  (E0 59,6, E1 67,2). E1 corrige al local cansado pero exagera al visitante cansado: en la suma no mejora.
- Hándicap (informativo, líneas sustitutas): E0 0,24044, E1 0,24001, IC90 [−0,0007; +0,0016]. No decide.
- **Hallazgo (visto en los datos de evaluación, por eso no decide acá):** el Elo promete ~59,7 % al local en TODAS las
  temporadas y el local gana 54-55 % (2022-23: 58 %; 2026-27: 51 %). C3 falla también en E0 (gap máx. 0,13). Va a
  `PREREGISTRO_elo_localia.md`, con prueba hacia adelante.
