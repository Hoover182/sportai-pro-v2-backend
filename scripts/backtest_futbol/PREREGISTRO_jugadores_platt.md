# Pre-registro: corrección logística del modelo de jugadores H-J (17/12/2026)

Congelado en este commit, ANTES de escribir el código y de mirar ningún resultado de esta variante. Pedido de Hoover
(17/12): llevar a fútbol lo que funcionó en el modelo de jugadores de NBA, empezando por remates a puerta y goleador.

## Por qué

En NBA, la normal calibrada de PTS/REB/AST/P+R tenía un sesgo de nivel hacia el "over". Una recalibración logística de
dos parámetros (Platt), ajustada en una temporada, lo corrige sin tocar el modelo de fondo
(`backend` feat/nba-base, `PREREGISTRO_sueltos_platt.md`). En fútbol, H-J (`PREREGISTRO_jugadores.md`, k = 5) ya pasó
C5 y C4 en goleador y al arco, pero su calibración por bandas muestra desvíos chicos de nivel y de pendiente. Se prueba
si la misma corrección mejora.

## Lo que ya se vio (escrito antes de correr)

- La evaluación de H-J (01/04 al 28/11/2026) **ya se miró** para jugadores, incluidas sus bandas de calibración. La
  evaluación de acá no es independiente: **la prueba limpia es la confirmación de marzo** (29/11/2026 al 06/03/2027),
  en la corrida única de marzo, con estos mismos criterios.
- No se miró nada de la confirmación.

## Series

- **J-gol** (el jugador marca, 1 o más goles a los 90').
- **J-arco** (1 o más remates a puerta).
- J-tiros2 (remates totales) queda afuera: Betano no ofrece remates totales (aviso de Hoover del 16/12).

## Variante PLATT-HJ

- p_HJ = la probabilidad de H-J con k = 5, tal cual `analizar_jugadores.tabla` (titulares, 21 ligas, datos congelados
  de la enmienda 2, filas en `resultados_jugadores.json.filas.pkl`).
- p = σ(α + β · logit(p_HJ)), con p_HJ recortada a [0,005; 0,995].
- (α, β) por serie, por máxima verosimilitud sin penalización, en la **elección** (01/08/2025 al 31/03/2026).

## Criterios (evaluación 01/04 al 28/11/2026), por serie

1. **Mejora:** el Brier de PLATT-HJ mejora contra H-J, con límite inferior del IC90 de la mejora > 0.
2. **C5 sigue:** le gana a la tasa del propio jugador (R1), límite inferior del IC90 > 0.
3. **C4 sigue:** en el 10 % de pronósticos más altos, "real − prometido" no se pasa en más de 3 pt (límite superior del
   IC90 ≥ −3 pt).

Una serie **entra** si cumple los tres. Bootstrap: 2.000 remuestreos por bloques de semana ISO, percentiles 5 y 95,
semilla 2026 (`analizar.ic_bloques`).

## Qué pasa según el resultado

| Resultado | Qué se hace |
|---|---|
| Entra | Se usa en guiones/picks con H-J corregido; en marzo se confirma o se vuelve atrás |
| No entra | Se sigue con H-J tal cual |

Nada va a `main` ni a la app sin OK de Hoover.

## Informativo

- Calibración por bandas antes y después.
- Comparación diaria contra cuotas reales de jugadores (anotado, sin implementar): Betano no tiene API; The Odds API
  tiene props de fútbol solo en algunas ligas y casas, y gasta los mismos créditos que NBA (quedan 455). No se gasta
  nada sin el sí de Hoover.

## Fuera de este pre-registro

Racha reciente (borrador `PREREGISTRO_racha_jugadores.md`, sin aprobar), dispersión propia de cada jugador, suplentes,
asistencias y tarjetas por jugador.
