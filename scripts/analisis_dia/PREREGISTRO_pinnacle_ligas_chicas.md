# Pre-registro: regla de la lista Pinnacle en ligas chicas (27/12/2026)

Pedido de Hoover del 27/12: "hay que mirar el otro lado de la moneda, la liga chica".
Sigue a `PREREGISTRO_pinnacle_historico.md` (ligas grandes: no se demuestra, 127 picks en 22.000 partidos).
Se commitea ANTES de bajar los datos nuevos y de mirar un solo resultado. Solo análisis: nada a main, app ni canal.

## Grupos y datos (fijos)

Fuente: copias de GitHub de football-data.co.uk. El sitio está bloqueado por el proveedor; se verifican cruzando dos copias cuando existan.

- **Grupo S, segundas y terceras divisiones europeas:**
  - E2, E3, D2, I2, SP2, F2;
  - copia `maparan1903-bit/futbol-veri-deposu` (`data/fd/<temp>/<liga>.csv`);
  - control `oguzkazankaya/mactahmin-data` en las que tenga.
  - Mismo formato que las grandes: Pinnacle previo y de cierre, Bet365 previo, promedio previo, 1X2 y goles 2,5.
- **Grupo O, otras ligas:**
  - Brasil, Dinamarca, Finlandia, Japón, Noruega, Suecia y EE. UU.;
  - copia `huhao930422-debug/football-odds-mirror` (`data/<pais>/all-seasons.csv`).
  - **Solo trae cuotas de CIERRE y solo 1X2:** PSCH/D/A, B365CH/D/A, AvgCH/D/A. No hay Pinnacle previo ni goles. Argentina y México no están en ninguna copia.
- **Grupo N, nuestras cuotas guardadas:** los picks de la regla P ya calculados del 29/11 al 26/12 (`filtros_picks.csv` y `filtros_cierres_picks.csv`), separados por liga. Es solo informativo: son pocos y ya se miraron.

## Regla (la de la lista Pinnacle)

- Pick si:
  - cuota de la casa entre 1,50 y 3,00;
  - prob. justa de Pinnacle (normalización multiplicativa) ≥ 0,45;
  - cuota de la casa × prob. justa > 1.
- Stake plano 1 u.
- **Grupo S:** decisión con cuotas PREVIAS (Pinnacle previo y Bet365 previo) y CLV contra el cierre de Pinnacle. Es igual que en las grandes, con `bt_pinnacle_historico.py`. Versión secundaria: promedio previo.
- **Grupo O:** decisión con cuotas de CIERRE: Bet365 al cierre contra Pinnacle justo al cierre.
  - Ahí el CLV es la ventaja misma (> 0 por construcción), así que **la medida es el ROI**.
  - Versión secundaria: promedio al cierre.
  - Si la temporada no trae Bet365 al cierre, esa fila no entra en la versión principal.

## Partición (fija)

- **S:** desarrollo 2021-22 a 2024-25; prueba final 2025-26 y 2026-27.
- **O** (ligas de año calendario): desarrollo 2021 a 2024; prueba final 2025 y 2026.
- La prueba final se corre una sola vez, después de anotar el desarrollo en este archivo.

## Criterio (fijo)

- **Grupo S "gana"** si, en la prueba final con la versión principal:
  - el CLV medio tiene límite inferior del IC 90 % > 0;
  - y el ROI tiene límite inferior del IC 90 % > −5 %.
  - "Pierde" si el límite superior del IC del CLV es < 0. Si no, "no se demuestra".
- **Grupo O "gana"** si, en la prueba final con la versión principal, el ROI tiene límite inferior del IC 90 % > 0. "Pierde" si el límite superior es < 0. Si no, "no se demuestra".
- **Una liga sola pasa** solo si cumple el criterio de su grupo en el desarrollo Y en la prueba final, con ≥ 30 picks en cada uno. Es una réplica: así no se elige la mejor liga mirando.
- IC 90 %: bootstrap por fecha, 2.000 remuestreos, semilla 20261227.
- Se informa también:
  - en qué ligas la casa supera a Pinnacle más seguido (% de partidos con pick);
  - los cortes por rango de cuota y por mercado.

## Si algo pasa

Se propone cómo meterlo al sistema en una rama: por ejemplo, una marca "liga con ventaja" en la lista Pinnacle. No se toca main sin el visto bueno de Hoover.

## Lo que no se hace

- No se cambian ligas, temporadas, umbrales ni criterio después de ver resultados.
- No se publica nada ni se recomienda apostar.

## Datos bajados y verificados (27/12, antes de correr)

- **S:**
  - 36 archivos;
  - control con la otra copia: 7.868 partidos cruzados y 41.510 valores de 2021-22 a 2025-26 comparados, **0 distintos**;
  - Pinnacle previo en ~30 % de 2025-26 y en nada de 2026-27.
- **O:**
  - 7 países;
  - resultados de Brasil 2025: 141 de 141 iguales a nuestro historial.
  - Pinnacle al cierre: 100 % hasta 2024 y ~40-97 % en 2025.
- **Hecho que limita a O:**
  - Bet365 al cierre (B365C) solo existe desde 2025, así que la versión principal de O no tiene desarrollo y su prueba final es solo 2025 (donde hay Bet365 y Pinnacle).
  - Se corre tal cual está escrito; el promedio al cierre (secundaria) se informa para todos los años.

## Reporte de desarrollo (`resultados_pin_chicas_desarrollo.json`)

- **S, versión B365:** 10.453 partidos y **125 picks** (1,2 %; las grandes daban 0,7 %).
  - Acierto 41 %, cuota media 1,96.
  - **CLV +1,3 %, IC 90 % [+0,4 %; +2,2 %]:** Bet365 pagó más que el cierre de Pinnacle.
  - **ROI −21 %, IC 90 % [−36 %; −6 %]:** en plata perdió, con poco acierto.
  - Por liga: E2 (47 picks, 2,1 % de los partidos) y E3 (44, 2,0 %) concentran casi todo; el resto tiene menos de 15 picks.
- **S, versión AVG:** 0 picks. El promedio de mercado nunca pagó más que el Pinnacle justo; verificado a mano en E2 2023-24.
- **O, versión B365:** sin filas, porque no hay Bet365 al cierre antes de 2025 (ver datos).
- **O, versión AVG:** 8.274 partidos y 13 picks (0,2 %). ROI +39 %, sin IC.
- **Lectura de desarrollo:**
  - En las segundas inglesas la regla aparece el doble de seguido y le gana al cierre por poco.
  - El resultado en plata fue malo y sale del IC esperado para ese CLV: puede ser mala suerte, o que la cuota previa de Bet365 de football-data no se podía cobrar.
  - No decide nada: decide la prueba final.

## Prueba final (`resultados_pin_chicas_final.json`), mirada una sola vez

- **S, versión B365:** 3.695 partidos y 13 picks.
  - CLV +1,0 %, ROI −23 %.
  - Menos de 30 picks: **NO SE DEMUESTRA**.
- **O, versión B365 al cierre (solo 2025):** 4.027 partidos y **30 picks**.
  - Acierto 57 %, cuota 1,93.
  - **ROI +10 %, IC 90 % [−23 %; +39 %]: NO SE DEMUESTRA.** El intervalo incluye el 0.
  - Noruega (11,9 % de partidos con pick) y Suecia (11,1 %) son donde Bet365 al cierre supera más seguido al Pinnacle justo, pero con 8 picks cada una no se puede concluir.
- **Ninguna liga pasa la réplica:** ninguna llega a 30 picks en desarrollo y final.
- **Grupo N** (nuestros 249 picks de la regla P, del 29/11 al 26/12, por liga): ninguna liga pasa de 21 picks. Es informativo y no decide.
- **Conclusión:**
  - En los datos públicos la regla aparece poco en todos lados: 0,2 % a 2 % de los partidos.
  - Donde aparece más seguido, en las segundas inglesas y en Escandinavia al cierre, hay indicios de CLV positivo, pero el ROI no lo acompaña o la muestra no alcanza.
  - Nada para meter al sistema. La lista en prueba sigue siendo la única forma de medirlo.
