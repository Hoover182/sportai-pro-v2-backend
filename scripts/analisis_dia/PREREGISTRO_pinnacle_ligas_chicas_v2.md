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
