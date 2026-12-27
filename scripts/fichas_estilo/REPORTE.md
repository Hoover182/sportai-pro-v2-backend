# Fichas de estilo de juego por equipo (27/12/2026, rama feat/fichas-estilo)

**Actualización 27/12, cruce de estilos y últimos 5 partidos:**
- Cada ficha suma ahora cómo jugó el equipo en sus últimos 5 partidos: posesión, pases, remates y goles.
- **Probé con backtest si ese estilo reciente mejora las probabilidades. No mejora.**
  - Pre-registro `PREREGISTRO_estilo_reciente.md` en feat/tiros-prereg (3e34d5e), resultado en bbad2dd.
  - Muestra: más de 5.000 partidos de 2026.
  - Remates: sin efecto. Goles: sin efecto. Córners: empeora.
- **Cruce contra un rival de mucha posesión:**
  - El ajuste que ya pasó su backtest (posesión del rival en sus últimos 10 partidos) ya hace que un rival que tiene la pelota baje los remates, goles y córners del otro equipo.
  - El choque de los dos estilos (uno domina y el otro cede) se probó el 20/12 y tampoco mejoró.
- Ningún pick cambia.

**Resultado:**
- **1.050 equipos tienen ficha** de estilo. **545 son completas**: tienen remates, córners, tarjetas y posesión.
- **505 tienen ficha incompleta**, casi todos de ligas chicas donde api-football no trae estadísticas.
- **1.296 equipos no tienen ficha:** jugaron menos de 5 partidos en el último año (rivales de copa, selecciones, ascendidos recientes).

Todo sale de los datos que ya tenemos (api-football, vía el analista), sin video.
Datos hasta el 24/12/2026: el cron del analista no sube nada desde el 25/12.
No va a la app ni a main sin el sí de Hoover.

## Qué tiene cada ficha

- **Ventana:** los últimos 20 partidos del equipo en los últimos 12 meses.
- **A favor y en contra:**
  - goles, remates, al arco, remates desde adentro del área;
  - córners, tarjetas, faltas;
  - posesión, pases y precisión de pases;
  - xG (cuando hay).
- **Partido:**
  - formación más usada;
  - goles por tiempo;
  - local y visitante por separado (puntos por partido, goles, remates, posesión);
  - forma de los últimos 5, con su posesión, pases, remates y goles.
- **Etiquetas:** las pone el sistema comparando al equipo con la media de **su liga**.
  - Un rasgo cuenta si se aparta un 15 % o más; en posesión, si está en 55 % o más, o en 45 % o menos.
  - Ejemplos: "tiene la pelota", "remata mucho", "defensa sólida", "juega duro", "remata mucho de afuera", "mete más en el 2.º tiempo".

## Ejemplos

```
Barcelona (La Liga) · últimos 20 partidos (2026-09-13 a 2026-12-19)
Estilo: tiene la pelota (posesión alta), remata mucho, concede pocos remates, hace muchos goles, defensa sólida, saca muchos córners, juega limpio (pocas tarjetas), pase preciso (≥ 85 %)
Goles 3.6 a favor / 1.15 en contra · remates 19.55 / 8.7 · al arco 8 / 4.2
Córners 5.85 / 3.35 · tarjetas 1.25 · posesión 67.8 % · formación 4-3-3 (15 de 20)
Local: 10 PJ, 2.7 pts/PJ · Visitante: 10 PJ, 2.7 pts/PJ · Forma (últ. 5): GGGGG (18-2)
```

```
Arsenal (Premier League) · últimos 20 partidos (2026-09-12 a 2026-12-20)
Estilo: tiene la pelota (posesión alta), hace muchos goles, defensa sólida, remata desde adentro del área, pase preciso (≥ 85 %)
Goles 1.85 a favor / 1.2 en contra · remates 14.37 / 12.63 · al arco 5 / 3.63
Córners 5.05 / 4.26 · tarjetas 1.72 · posesión 58.32 % · formación 4-2-3-1 (19 de 20)
Local: 9 PJ, 2.22 pts/PJ · Visitante: 11 PJ, 1.82 pts/PJ · Forma (últ. 5): EEPGG (11-9)
```

```
Atletico Nacional (Liga Colombia) · últimos 20 partidos (2026-09-25 a 2026-12-10)
Estilo: tiene la pelota (posesión alta), remata mucho, concede pocos remates, hace muchos goles, defensa sólida, saca muchos córners, juega duro (muchas tarjetas), pase preciso (≥ 85 %)
Goles 1.7 a favor / 1.1 en contra · remates 16.35 / 9.71 · al arco 6.35 / 3.24
Córners 5.29 / 4.06 · tarjetas 3.35 · posesión 61.65 % · formación 4-2-3-1 (8 de 17)
Local: 13 PJ, 2.08 pts/PJ · Visitante: 7 PJ, 1 pts/PJ · Forma (últ. 5): GEEPE (7-7)
```

```
FC Porto (Primeira Liga) · últimos 20 partidos (2026-09-04 a 2026-12-21)
Estilo: remata mucho, hace muchos goles, defensa sólida, saca muchos córners, mete más en el 2.º tiempo
Goles 2.1 a favor / 1.05 en contra · remates 15.65 / 12.88 · al arco 5.71 / 4.41
Córners 5.82 / 3.71 · tarjetas 2.39 · posesión 51.41 % · formación 4-3-3 (17 de 17)
Local: 10 PJ, 2.2 pts/PJ · Visitante: 10 PJ, 2.5 pts/PJ · Forma (últ. 5): EGGGG (13-8)
```

## Cobertura en las ligas principales

| Liga | Con ficha | Completas |
|---|---|---|
| Premier League | 23 | 22 |
| La Liga | 23 | 20 |
| Serie A | 23 | 21 |
| Bundesliga | 21 | 19 |
| Ligue 1 | 20 | 19 |
| Primeira Liga | 21 | 18 |
| Eredivisie | 21 | 18 |
| Pro League Bélgica | 20 | 18 |
| Liga Colombia | 20 | 20 |
| Liga Profesional Argentina | 30 | 30 |
| Brasileirao | 20 | 20 |
| Liga MX | 20 | 18 |
| Premier League Egipto | 24 | 20 |

- En estas ligas, las incompletas son sobre todo equipos que bajaron o subieron: tienen partidos de otra categoría sin posesión.
- 16 de las 89 ligas tienen todas sus fichas completas.

## A cuáles les faltan datos

**Qué dato falta, en cuántas fichas:**

| Dato | Fichas |
|---|---|
| xG | 536 |
| posesión | 503 |
| pases | 447 |
| remates | 416 |
| córners | 409 |
| tarjetas | 402 |
| formación | 274 |

**Ligas con más fichas incompletas:**
- Serie D Brasil 96
- 2. Lig Turquía 46
- Primera Nacional Argentina 36
- Primera C Argentina 28
- Liga 3 Portugal 21
- Segunda de Arabia 18
- Liga de Expansión MX 14
- Primera Venezuela 14

En 273 fichas solo hay goles: api-football no trae estadísticas de esas ligas.

La lista completa está en `fichas_estilo.csv`, con columnas `completa` y `faltan`.

## Archivos

- `scripts/fichas_estilo/fichas_estilo.py`: se corre con `python scripts/fichas_estilo/fichas_estilo.py <futbol_partidos.csv>`.
- `fichas_estilo.csv`: una fila por equipo.
- `fichas_estilo.json`: incluye el texto de la ficha.
- `cobertura.json`.

## Qué no hace (todavía)

- Las fichas describen. **No cambian el modelo.** Lo que del estilo ya pasó backtest sigue igual:
  - el ajuste de posesión en remates, arco, goles y córners está en main;
  - el del favorito está en la rama feat/tiros-prereg.
- Sumar otra corrección por estilo al modelo pide su pre-registro y su backtest.
- Mostrar la ficha en la app o en el bot es un paso aparte, con el sí de Hoover.
