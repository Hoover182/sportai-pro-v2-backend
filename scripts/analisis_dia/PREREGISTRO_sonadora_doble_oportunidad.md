# Pre-registro: soñadora solo con doble oportunidad vs soñadora de mercados mezclados (27/12/2026)

Pedido de Hoover del 27/12: "Sí, que lo pruebe". La pregunta es si la doble oportunidad (1X / X2) es el mejor mercado para una soñadora. Él acertó una de 6 piernas el 26/12.
Este documento se commitea ANTES de escribir el script y de mirar un solo resultado. Solo análisis: nada a main, app ni canal.

## Datos (fijos)

- **Cuotas de cierre del cron del analista:** `analista-finde/cierres/*.csv.gz`, del 29/11 al 24/12/2026, todo lo que haya. De ahí salen Betano (cuota que se cobra) y Pinnacle (probabilidad justa del sistema).
- **Resultado:** goles a 90' de `analista-finde/futbol_partidos.csv`, solo partidos FT/AET/PEN. Lo que falte se baja de api-football con `sim_liquidar.faltantes` (cache `resultados_api.csv`).
- **Sin copas** (F2: misma regex de copa del bot) ni partidos sin cuota de Betano y de Pinnacle.
- **Probabilidad del sistema de cada pierna:** la de Pinnacle sin margen (normalización multiplicativa).
  - 1X2: directa.
  - Doble oportunidad: suma de las dos justas del 1X2.
  - Goles más/menos x,5: directa en la misma línea.
  - Es la regla del barrido: en 1X2, doble y goles el modelo NO vota y manda Pinnacle (F10).
- **Ambos marcan no entra:** Pinnacle no lo cotiza directo (regla de la línea directa).
- **Córners, tiros y jugadores no entran:** no hay corridas históricas del modelo para esos días ni Pinnacle en esos mercados. Es una limitación y se dice en el resultado.

## Cómo se arma la soñadora de cada día (hora de Bogotá del inicio)

- **Tipo DO:** piernas solo de doble oportunidad 1X o X2 de Betano, con cuota entre 1,20 y 4,00 (como la de Hoover, que tenía piernas de 1,22 a 2,57).
- **Tipo MIX:** piernas de 1X2, doble oportunidad (1X/X2) y goles más/menos, con cuota de Betano entre 1,50 y 4,00 (como las soñadoras que veníamos armando).
- **Regla de armado, igual para los dos tipos:**
  - Por partido, la pierna elegible con mayor probabilidad del sistema.
  - De esas, las **6** de mayor probabilidad del día.
  - Si el día no junta 6 piernas, no hay soñadora ese día.
- **Variantes secundarias:**
  - **DO-150:** tipo DO con la misma cuota mínima que MIX (1,50), para separar el efecto del mercado del efecto de la cuota.
  - **+F10:** cada tipo exigiendo que Betano pague más que la cuota justa de Pinnacle en cada pierna.
- **Stake:** 0,1 u por soñadora, a la cuota producto de Betano.

## Qué se mide, por tipo

- Cantidad de soñadoras.
- Acierto de la combinada (observado) y acierto esperado (producto de las probabilidades de Pinnacle).
- Cuota media.
- Acierto por pierna (observado y esperado).
- ROI y unidades a 0,1 u.
- **EV estimado** de cada soñadora: Π(p_Pinnacle · cuota_Betano) − 1. Este es el número que menos depende de la suerte con pocas combinadas.
- Margen medio de Betano por pierna.

## Criterio (fijo)

- **Con lo que hay (~25 días) no se puede concluir sobre acierto ni ROI observado.** Una combinada de 6 que paga 10-15 veces entra 1 de cada 10-15. Para leer el ROI observado hacen falta cientos de soñadoras, así que se reporta como informativo.
- **La comparación que decide es el EV estimado:** DO "es mejor que MIX para la soñadora" si la media de EV(DO) − EV(MIX), pareada por día, es > 0 y su IC 90 % bootstrap por día (2.000 remuestreos, semilla 2026) tiene límite inferior > 0. Si el intervalo incluye el 0, no hay diferencia demostrada.
- **Aunque DO gane, si su EV medio es negativo, la conclusión es "la soñadora pierde plata en promedio, solo menos".** No se recomienda jugarla como inversión.
- **Historial por mercado (F7):** se informa el estado de alerta de la doble oportunidad en `historial.py`. No cambia el armado.

## Lo que no se hace

- No se cambian tipos, rangos de cuota, la cantidad de piernas (6) ni la regla de armado después de ver resultados.
- No se publica nada ni se recomienda apostar.

## Resultado (27/12/2026, `bt_sonadora_do.py`; datos en `resultados_sonadora_do.json`)

Muestra: 555 partidos con Betano y Pinnacle, 21 días (del 29/11 al 24/12). 18 días juntaron 6 piernas.

| Tipo | Soñadoras | Acierto (esperado) | Cuota media (mediana) | Acierto por pierna (esperado) | Unidades a 0,1 u | ROI | EV medio [IC 90 %] |
|---|---|---|---|---|---|---|---|
| DO (1,20-4,00) | 18 | 7 = 38,9 % (19,3 %) | 8,77 (4,36) | 78,7 % (74,8 %) | +1,06 | +59 % | −16,9 % [−19,1; −14,8] |
| MIX (1,50-4,00) | 18 | 1 = 5,6 % (6,8 %) | 13,08 (12,33) | 68,5 % (63,8 %) | −0,57 | −32 % | −11,9 % [−16,4; −6,0] |
| DO-150 | 18 | 2 = 11,1 % (4,4 %) | 25,46 (17,61) | 61,1 % (58,6 %) | +1,46 | +81 % | −18,4 % [−23,0; −12,5] |
| MIX+F10 | 6 | 0 (3,4 %) | 83,56 (31,77) | 44,4 % (55,4 %) | −0,60 | −100 % | +16,3 % [+6,0; +32,3] |
| DO+F10 | 0 | — | — | — | — | — | Betano nunca pagó más que Pinnacle justo en 6 dobles de un mismo día |

- **Criterio:** EV(DO) − EV(MIX) pareado por día = −5,0 %, IC 90 % [−10,6 %; −0,7 %]. **DO NO es mejor que MIX. Es peor, y el intervalo no cruza el 0.**
- **Los dos tipos tienen EV negativo:** la soñadora pierde plata en promedio. La de DO pierde más (~17 % de lo apostado contra ~12 %).
- **Por qué:** al elegir las dobles más probables, las piernas quedan en 1,20-1,37. Contra Pinnacle, cada una de esas piernas cuesta ~3,0 %; las piernas elegidas en MIX (≥ 1,50) cuestan ~2,1 %. En 6 piernas eso se multiplica: 0,970⁶ ≈ 0,83 contra 0,979⁶ ≈ 0,88.
- **El ROI observado de DO (+59 %) es suerte:** acertó 7 de 18 con 3,5 esperadas. Con 18 soñadoras, el ROI observado no dice nada (ver criterio).
- **Costo medio contra Pinnacle de todas las piernas candidatas** (1 − p·cuota): DO 4,9 %, 1X2 5,9 %, goles 6,1 %. Las elegidas cuestan menos que el promedio.
- **Historial por mercado (F7):** doble oportunidad en **ALERTA**. Lleva 7 picks, 3 acertados (43 %) contra 70 % prometido; −2,30 u.
- **MIX+F10** (todas las piernas con valor contra Pinnacle) es el único con EV positivo, pero sale pocas veces (6 de 21 días) y con cuotas muy altas. Con 6 soñadoras no se concluye nada.
- **Limitación:** sin córners, tiros, jugadores ni ambos marcan (no hay Pinnacle directo ni corridas históricas del modelo).
