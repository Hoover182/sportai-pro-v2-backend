# Pre-registro: tres ideas del sistema de fútbol llevadas a NBA (17/12/2026)

Congelado en este commit, ANTES de escribir el código y de correr nada. Pedido de Hoover (17/12): "los simuladores
tipo Monte Carlo como segunda opinión; más peso a los partidos recientes; y la regla de las lecturas: solo dar un pick
cuando el modelo, los simuladores y el mercado coinciden".

No se tocan los modelos en prueba hacia adelante (Elo calibrado, total k = 1,3, CAL de PRA/P+A/R+A, NB y PLATT de
sueltos, puntos por equipo).

## Lo que ya se probó (escrito antes de correr)

- **Peso a lo reciente en equipo ya se probó y NO entró** (`PREREGISTRO_ventana.md`, decaimiento 0,5^(i/H), H de 10 a
  80, 29/10). No se repite.
- Todas las temporadas de equipo desde 2022-23 ya se usaron para evaluar algo. **2021-22 solo se usó como historial
  previo** (ningún resultado de 2021-22 se puntuó): es la única evaluación limpia de equipo que queda.
- No queda temporada de jugador sin mirar.

## Parte A: SIM-P, simulador de ritmo y eficiencia (segunda opinión de equipo)

El modelo actual proyecta puntos con promedios de puntos. SIM-P usa otra información: **posesiones y puntos por
posesión**, con los datos oficiales del CSV.

- Posesiones de un equipo en un partido: FGA − OREB + pérdidas + 0,44 · FTA. Posesiones del partido = promedio de los
  dos equipos.
- Para cada equipo, últimos 10 partidos (cruzando temporadas): ritmo (posesiones del partido), eficiencia ofensiva
  (puntos / posesiones propias) y defensiva (puntos del rival / posesiones del rival).
- Referencia de liga: promedios de los últimos 60 días de todos los partidos anteriores.
- Ritmo esperado = ritmo_L · ritmo_V / ritmo_liga. Eficiencia esperada del local = ofe_L · def_V / eficiencia_liga, y
  la del visitante igual; localía: +0,75 puntos al local y −0,75 al visitante (h = 1,5 aprobada).
- Monte Carlo, 20.000 partidos, semilla 2026: posesiones ~ N(ritmo esperado, desvío del ritmo en los 20 partidos
  previos de los dos equipos); puntos de cada equipo | posesiones ~ N(posesiones · eficiencia, c · √(posesiones ·
  eficiencia)).
- **c** se ajusta en **2024-25**, c ∈ {0,5; 0,6; …; 4,0}, el de menor Brier promedio de total y puntos por equipo con
  las líneas sustitutas de siempre (empate → el más chico).

**Evaluación limpia: 2021-22** (partidos con los dos equipos con ≥ 10 previos en el CSV). Mercados: total del partido,
puntos por equipo, ganador. Criterios por mercado:
- C0: Brier < probabilidad fija (frecuencia de 2024-25), IC 90 % bootstrap por partido con límite inferior > 0.
- C2: en cada tramo de 0,1 con n ≥ 100, |observada − predicha| ≤ 0,05.

Un mercado de SIM-P **sirve como segunda opinión** si cumple C0 y C2. No tiene que ganarle al modelo: la idea es que
sea distinto. Se reporta (informativo) el Brier del modelo actual en 2021-22 y la correlación entre los dos.

## Parte B: la regla de las lecturas (consenso)

Pick de consenso en un mercado (total, puntos por equipo, ganador), hacia un lado:
- el **modelo** da ≥ 0,55 a ese lado;
- **SIM-P** da ≥ 0,55 al mismo lado;
- y (solo con líneas reales) el **mercado** sin margen da ≥ 0,50 a ese lado y el modelo le saca ≥ 0,03.

B1, con líneas sustitutas en **2021-22** (sin mercado), solo para los mercados donde SIM-P sirve: los picks de consenso
(modelo y SIM-P) contra los picks del modelo solo (≥ 0,55). **Entra** si el acierto de consenso ≥ 0,524, es mayor que el
del modelo solo, y el IC 90 % bootstrap (por partido) de la diferencia de acierto tiene límite inferior > −0,01. Se
reporta cuántos picks se pierden.

B2, **hacia adelante** con líneas reales (snapshots de `nba_odds/equipo/`, desde 17/12/2026, ganador y total; puntos por
equipo solo si algún día se piden `team_totals`): acierto y ROI de consenso contra los picks de `forward_equipo.py`.
Formal: ≥ 150 picks de consenso y ≥ 20 fechas, o el 15/03/2027. Antes, solo avance.

## Parte C: más memoria o menos en jugadores (decaimiento)

M2 usa solo los últimos 10. Variante DEC: media = promedio ponderado de los últimos 40 partidos jugados con
peso 0,5^(i/H) (i = 0 el más reciente); desvío como CAL, a · √media, con `CALIBRACION_A`.
- H ∈ {3; 5; 10; 20; 40}, **un solo H** para los 7 mercados: el de menor Brier promedio en **2024-25** (empate → el H
  más grande).
- Evaluación **hacia adelante** desde el 18/12/2026, con los casos y criterios de `PREREGISTRO_sueltos_nb.md` (C0-C3) y
  C4' = Brier < CAL. Formal: ≥ 20 fechas y ≥ 3.000 casos por mercado, o 15/03/2027.
- Con H chico gana lo reciente; con H grande, lo largo. Cualquiera de los dos resultados vale.

## Lo que no se hace

No se re-ajustan c ni H mirando evaluación; no se agregan variantes sobre estos mismos partidos. Nada a `main` ni al
vivo sin el sí de Hoover.

## Enmienda 1 (17/12/2026, detalles de implementación, antes de escribir el código y de correr)

- **Referencia de liga al arranque de temporada:** si en los 60 días anteriores hay menos de 100 partidos (pretemporada),
  se usan los últimos 300 partidos anteriores.
- **"El modelo" en B1 (2021-22):** el modelo de equipo actual con los k ya congelados en `resultados_equipo.json` y
  `parametros_puntos_equipo.json`: total k = 1,3, ganador k = 0,7, puntos por equipo k = 1,15. (El Elo no sirve en
  2021-22: esa temporada solo lo calienta.)
- **Líneas sustitutas:** las de `bt_equipo.casos` (total) y `bt_puntos_equipo.casos` (puntos por equipo).
- **IC de B1:** 2.000 remuestreos de partidos con reposición, semilla 2026; en cada uno se recalculan los dos aciertos.
