# Pre-registro: estilo de juego en goles y corners por equipo (05/12/2026)

Congelado en este commit, ANTES de correr la evaluación. El usuario aprobó
armarlo el 05/12/2026 ("Si hazlo"). Nada de lo que sigue se ajusta mirando
resultados.

## Por qué

Idea del usuario (05/12/2026): registrar cómo juega cada equipo (pases,
tiros por zona, formación, minutos de gol) y usarlo para mejorar el sistema.
Datos agregados en analista-futbol #25 (código) y #26 (backfill ago-2025 en
adelante, 901 pedidos, 18.011 partidos).

## Lo que ya se miró (exploratorio, fuera de la evaluación)

Script `estilo/evaluar_estilo.py ... explora`: entrena ago-2025 a feb-2026,
prueba mar-2026 a jul-2026 (5.133 actuaciones de equipo en corners, 5.502 en
goles). Mejora del Brier medio al sumar estilo:

| Mercado | Mejora | IC95 de la dif. por partido |
|---|---|---|
| Corners del equipo (3,5 / 4,5 / 5,5) | +0,65% | [-0,0062; +0,0002] cruza 0 |
| Tiros del equipo (9,5 / 11,5 / 13,5) | -0,34% | [-0,0011; +0,0040] cruza 0 |
| Goles del equipo (0,5 / 1,5) | +0,81% | [-0,0056; -0,0013] no cruza 0 |

Tiros queda AFUERA de la evaluación (no mostró nada, igual que la posesión el
14/11). Del período de evaluación solo se miró la cobertura de pases por mes
(50-64% en ago-dic 2026), sin ningún resultado.

**Expectativa:** mejoras chicas (<1% del Brier). Goles probablemente pasa;
corners es una moneda al aire.

## Modelo

Regresión lineal por mercado, mismo código que el exploratorio:

- **SIN estilo:** constante + media de los últimos 10 partidos del equipo en
  ese mercado + media de lo que concedió el rival en sus últimos 10 + local.
- **CON estilo:** lo anterior + medias de los últimos 10 de cada equipo en:
  cuota de pases (pases propios / pases de los dos), precisión de pase,
  % de tiros desde dentro del área, fueras de juego y % de tiros del rival
  desde dentro del área (10 variables: 5 propias y 5 del rival).
- Medias con mínimo 5 partidos; solo filas donde ambos equipos tienen 5 o más
  de sus últimos 10 con datos de estilo (las dos versiones se evalúan sobre
  exactamente las mismas filas).
- Probabilidad de cada línea: Poisson con la media predicha (piso 0,05).
- Goles a 90' (`goles_90_*` si existe; si no, goles).

## Evaluación (UNA sola corrida)

`python estilo/evaluar_estilo.py futbol_partidos.csv evalua`

- **Datos:** `futbol_partidos.csv` de analista-futbol en cb8ae60.
- **Entrena:** partidos de 2025-08-01 a 2026-07-31.
- **Evalúa:** partidos de 2026-08-01 a 2026-12-05 inclusive.
- **Líneas:** goles 0,5 y 1,5; corners 3,5, 4,5 y 5,5.

## Criterio (por mercado, por separado)

**PASA** si se cumplen las dos:
1. El Brier medio (promedio de las líneas) CON estilo es menor que SIN estilo.
2. El IC95 bootstrap (2.000 remuestreos por partido, semilla 0) de la
   diferencia de Brier por partido queda entero debajo de 0.

Si no, **NO PASA** y ese mercado sigue sin estilo.

## Qué pasa después

- **Pasa:** el estilo se suma al modelo real de producción (futbol_service)
  para ese mercado, con un chequeo de que la mejora se mantiene contra el
  modelo real antes de usarlo en picks. Partidos sin datos de estilo usan el
  modelo actual.
- **No pasa:** los datos de estilo quedan solo para fichas y guiones de
  TikTok. Se puede re-probar en marzo de 2027 con datos nuevos y un
  pre-registro nuevo.

## Resultado

Corrida única del 05/12/2026 sobre el commit f11a766 (pre-registro
congelado) con el CSV de analista cb8ae60. Entrenamiento 10.978 filas.

| Mercado | Filas prueba | Brier SIN | Brier CON | Mejora | IC95 dif. por partido | Veredicto |
|---|---|---|---|---|---|---|
| Corners del equipo | 6.082 | 0,2260 | 0,2241 | +0,85% | [-0,0065; -0,0011] | **PASA** |
| Goles del equipo | 6.380 | 0,2082 | 0,2059 | +1,11% | [-0,0064; -0,0028] | **PASA** |

Acierto por línea (SIN → CON): corners 3,5 65,4 → 65,6%; 4,5 58,7 → 60,3%;
5,5 64,9 → 65,5%. Goles 0,5 74,8 → 75,0%; 1,5 60,8 → 62,1%.

Siguiente paso según lo de arriba: sumarlo al modelo real y chequear que la
mejora se mantiene contra él antes de usarlo en picks.
