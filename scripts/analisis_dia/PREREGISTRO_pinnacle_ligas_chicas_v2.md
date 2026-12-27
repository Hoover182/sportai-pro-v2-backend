# Pre-registro: regla Pinnacle liga por liga en "otras ligas", con más datos (27/12/2026)

Pedido de Hoover del 27/12: completar la prueba de `1891daf`. Faltaron Argentina y México, y Noruega, Suecia, Brasil, Japón y MLS tenían muy pocos picks.
Se commitea ANTES de correr la prueba. Solo análisis, en la rama `feat/tiros-prereg`: nada a main ni a la app.

## Por qué hubo pocos picks en la v1

- La versión principal usaba Bet365 al cierre, que football-data trae recién desde mediados de 2025.
- Para entonces ya está dejando de traer Pinnacle: en 2026 no trae ninguna fila con Pinnacle.
- Bet365 y Pinnacle juntos solo existen en parte de 2025.
- La otra casa que sí tiene historia larga en estos archivos es **la mejor cuota del mercado al cierre** (MaxC) y **Betfair Exchange al cierre** (BFEC).

## Datos

Todo de copias de GitHub de football-data.co.uk (bloqueado por el proveedor), archivos "new leagues" de cierre.

- **Fuentes:**
  - **Brasil, Dinamarca, Finlandia, Japón, Noruega, Suecia y MLS:** `huhao930422-debug/football-odds-mirror` (todas las temporadas), ya bajado en `fd_o`.
  - **Argentina y México:** `Patzaza81/archetype-foot`, con una foto por temporada de 2021 a 2025 (`snapshots/<temp>/nouvelles_ligues/raw`) y 2026 (`raw/2627`). Va en `fd_o2`.
- **Controles:**
  - `ramazanardic/futbol-dehasi` (2024-2026, las 9 ligas);
  - `emoore0/football-analysis` (2024, 7 ligas);
  - nuestro historial `futbol_partidos.csv` para resultados.
- Se informa cuántos valores coinciden. Una liga con más de 1 % de diferencias en resultados o en Pinnacle se excluye.
- **Mercado:** solo 1X2 (estos archivos no traen goles).
- **Temporadas:** 2016 a 2025 donde existan. Pinnacle al cierre falta en 2026 y en parte de 2025: esas filas no entran.

## Regla (la de la lista Pinnacle, a la hora del cierre)

- Prob. justa de Pinnacle al cierre = normalización multiplicativa de PSCH/PSCD/PSCA.
- Pick si:
  - cuota de la otra casa entre 1,50 y 3,00;
  - prob. ≥ 0,45;
  - cuota × prob. > 1.
- Stake 1 u.
- **Versiones:**
  - **Principal MAX:** la mejor cuota al cierre (MaxCH/D/A).
    - Si la mejor cuota fuera la de Pinnacle, nunca pasaría la regla, porque la cuota de Pinnacle × su justa < 1. Así que todo pick MAX lo paga otra casa.
    - Limitación: es la mejor de muchas casas (algunas no están en Colombia) y puede tener cuotas viejas o erróneas.
  - **Secundaria BFE:** Betfair Exchange al cierre, con 2 % de comisión sobre la ganancia neta: cuota efectiva = 1 + (cuota − 1)·0,98.
  - **Secundaria B365:** Bet365 al cierre. Solo 2025, informativa.
- Como todo es al cierre, el CLV es la ventaja misma. **La medida es el ROI.**

## Partición y criterio (fijos, por liga)

- **Desarrollo:** temporadas hasta 2023. **Prueba final:** 2024 y 2025. Se mira una vez, después de anotar el desarrollo.
- **Una liga "pasa"** en la versión principal si cumple todo esto:
  - ≥ 30 picks en desarrollo y ≥ 30 en prueba final;
  - ROI de desarrollo > 0;
  - ROI de prueba final con límite inferior del IC 90 % > 0 (bootstrap por fecha, 2.000 remuestreos, semilla 20261227).
- **"Pierde"** si el límite superior del IC 90 % del ROI de la prueba final es < 0. Si no, "no se demuestra".
- Con 9 ligas, se espera que alguna salga bien por azar. Por eso se pide la réplica en desarrollo y final, y además se informa el total de las 9 juntas con su IC.

## Si alguna liga pasa

- Se propone en la rama una marca "liga con ventaja" en la lista Pinnacle (sin cambiar qué entra).
- Hay que advertir que MAX no es Betano. Hace falta que Betano en esa liga se comporte igual, y eso se mide con nuestros datos desde el 14/12.

## Lo que no se hace

- No se cambian ligas, temporadas, umbrales ni criterio después de ver resultados.
- No se publica nada ni se recomienda apostar.

## Datos conseguidos y verificados (27/12, antes de correr)

| Liga | Temporadas con Pinnacle al cierre | Fuente | Control |
|---|---|---|---|
| Argentina (Liga Profesional + Copa de la Liga) | 2021-2025 (2026 sin Pinnacle) | Patzaza81 | 1.328 + 426 partidos cruzados, 0 valores distintos |
| México (Liga MX) | 2021-2025 (2026 sin Pinnacle) | Patzaza81 | 843 + 80 cruzados, 0 distintos |
| Brasil, Noruega, Suecia, Japón | 2016-2025 | huhao | ramazanardic y emoore0, 0 distintos |
| MLS, Finlandia | 2016-2025 | huhao | ramazanardic, 0 distintos |
| Dinamarca | 2016-2025 | huhao | ramazanardic y emoore0, 0 distintos |

- **Resultados contra nuestro historial (2025):** Argentina 271 de 271 iguales; México 34 de 34 iguales.
- **Lo que no se consiguió:**
  - Argentina y México antes de 2021: ninguna copia lo trae.
  - Cualquier liga con Pinnacle en 2026: football-data dejó de traerlo.
  - Goles y hándicaps: estos archivos no los traen.
  - Colombia, Chile y Perú: football-data no los cubre.
- **Betfair al cierre** solo existe desde 2024, así que BFE no tiene desarrollo. **Bet365 al cierre** solo existe en 2025.

## Reporte de desarrollo (2016-2023; Argentina y México 2021-2023; `resultados_pin_ligas_v2_desarrollo.json`)

- **MAX, total 9 ligas:** 18.673 partidos y **3.457 picks** (18,5 % de los partidos).
  - Ventaja media 2,9 %.
  - **ROI +3,2 %, IC 90 % [+0,5 %; +5,9 %]:** coincide con la ventaja esperada.
- **Por liga** (ROI de desarrollo):
  - mayor que 0: México +9,7 % (165 picks), Dinamarca +9,3 % (329), MLS +5,8 % (777), Japón +5,1 % (445), Brasil +3,1 % (563);
  - menor que 0: Argentina −5,2 % (284), Finlandia −1,3 %, Noruega −0,8 %, Suecia −0,4 %.
- **BFE y B365:** sin filas en desarrollo.
- Por criterio, pueden pasar en la prueba final solo las ligas con ROI de desarrollo > 0 y ≥ 30 picks: **MEX, DNK, USA, JPN, BRA**.

## Prueba final (2024-2025, `resultados_pin_ligas_v2_final.json`), mirada una sola vez

| Liga | Picks | ROI | IC 90 % | Veredicto |
|---|---|---|---|---|
| México | 47 | +0,6 % | [−22 %; +26 %] | no se demuestra |
| Dinamarca | 30 | +24 % | [−5 %; +51 %] | no se demuestra |
| MLS | 115 | −9,0 % | [−22 %; +4 %] | no se demuestra |
| Japón | 59 | −12,4 % | [−32 %; +5 %] | no se demuestra |
| Brasil | 72 | +8,6 % | [−12 %; +30 %] | no se demuestra |
| Argentina | 167 | +3,0 % | [−10 %; +16 %] | no elegible (desarrollo < 0) |
| Suecia | 53 | +28,7 % | [+7 %; +49 %] | no elegible (desarrollo −0,4 %): no replica |
| Noruega | 36 | −4,9 % | [−31 %; +23 %] | no elegible |
| Finlandia | 18 | +50 % | — | menos de 30 picks |
| **Total MAX** | **597** | **+3,9 %** | **[−2,6 %; +10,4 %]** | informativo |

- **Ninguna liga pasa.** Suecia es la única con IC > 0 en la prueba final, pero no replica: en desarrollo dio −0,4 % con 345 picks. Es el tipo de resultado que el criterio frena.
- **El total de las 9 ligas con la mejor cuota da lo mismo en desarrollo y en final:** +3,2 % [+0,5; +5,9] y +3,9 % [−2,6; +10,4]. Cuando alguna casa paga más que el Pinnacle justo, se gana más o menos lo que dice la ventaja (~3 %). Pero es la mejor cuota de muchas casas, no Betano.
- **Betfair Exchange (con 2 % de comisión) pierde:** 388 picks, ROI −10 %, IC [−19 %; −2,5 %]. Es secundario. Una sola casa "más dura" con ventaja chica no alcanza.
- **Bet365 (2025):** 41 picks, ROI 0 %. No alcanza.
- **Qué falta para usarlo:** ver si Betano en estas ligas se parece a MAX (paga sobre Pinnacle ~18 % de las veces) o a Bet365/Betfair (2-10 %). Eso solo sale de nuestros datos desde el 14/12. No se mete nada al sistema.
