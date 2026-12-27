# Revisión del sistema de filtros: qué aflojar, qué quitar (27/12/2026)

## Recomendación (para leer en la llamada)

1. **No conviene aflojar las herramientas del modelo.** Si se saca el F4 (acuerdo entre herramientas) o el F6 (valor), salen muchos más picks, pero en el cierre Pinnacle los paga peor que la casa:
   - sin F4: de 8 a 148 picks, CLV −8,8 % y ROI −19 %;
   - sin F6: 23 picks, CLV −3,3 % y ROI −23 %.
   Esos filtros son los que evitan perder plata.
2. **Tres filtros no hacen nada hoy y se pueden sacar sin cambiar ningún resultado:** F5 (probabilidad), F8 (estilo) y F9 (discrepancia). En dos semanas no frenaron ningún pick que los demás dejaran pasar.
3. **F10, la regla de Pinnacle, sí aporta y se queda.** Sacarla deja pasar picks con peor CLV (−2,2 % contra −0,9 %).
4. **La forma de tener picks casi todos los días es una lista aparte, "regla Pinnacle", EN PRUEBA y con stake chico.** Es la única variante con CLV positivo:
   - la regla: cuota de 1,50 a 3,00, sin copa, mercado usable, sin alerta de historial, y la casa paga más que el precio justo de Pinnacle;
   - resultado: 13 picks por día, 57 % de acierto, +6 u, ROI +4,5 % y CLV +0,8 % en 94 picks con cierre.
   - Con ventaja de 2 % o más (corte exploratorio, no estaba pre-registrado): 54 picks, ROI +20 %, CLV +3,0 %.
5. **La muestra no alcanza para decir que gana plata.** La misma regla, probada con los cierres de los fines de semana del 29/11 al 24/12, dio 115 picks con ROI −8 %. El IC 90 % va de −22 % a +4 %.
   - Lo que sí se repite es el CLV positivo.
   - Para saber si el ROI es real hacen falta unos 500 picks, alrededor de 6 semanas.
6. **De los 2.592 sistemas probados a ciegas, ninguno le gana al actual por más de lo que da el azar.** Los cinco mejores tuvieron CLV negativo en la prueba ciega (−1,2 % a −1,5 %). El ROI les dio positivo, +7 % a +17 % en unos 25 picks, pero eso es suerte de la semana.
7. **El cron del analista falló el 25 y el 26/12 por el plan gratis.** Como no había partidos nuevos, la corrida quedaba en rojo a propósito. Con el Pro renovado, la corrida de hoy a las 12:11 de Bogotá debería andar.

**Decisión que te toca:**
- ¿Arrancamos la lista "regla Pinnacle" EN PRUEBA? Si querés, solo con ventaja ≥ 2 % y sin córners.
- ¿Sacamos F5, F8 y F9 para simplificar?

Nada cambió en el canal ni en la app.

## 1. Filtro por filtro (barridos reales del 14 al 28/12, 19.143 cuotas)

Pre-registro: `PREREGISTRO_revision_filtros.md` (2fd1ed9). Script: `bt_filtros.py`.

| Variante | Picks (por día) | Con resultado | Acierto | Unidades | ROI [IC 90 %] | CLV (n con cierre) | Lectura |
|---|---|---|---|---|---|---|---|
| **Actual (V0)** | 8 (1,6) | 8 | 50 % | −1,32 | −17 % [−67; +18] | −0,9 % (8) | casi nunca da nada |
| sin F4 acuerdo | 148 (13,5) | 130 | 47 % | −24,3 | −19 % [−31; −10] | −8,8 % (36) | **F4 aporta** |
| sin F5 prob | 8 | 8 | igual | igual | igual | igual | **no hace nada** |
| sin F6 valor | 23 (3,3) | 23 | 48 % | −5,4 | −23 % [−45; −9] | −3,3 % (23) | **F6 aporta** |
| sin F7 historial | 12 (2,0) | 11 | 36 % | −4,3 | −39 % | −0,7 % (11) | neutro, muestra chica |
| sin F8 estilo | 8 | 8 | igual | igual | igual | igual | **no hace nada** |
| sin F9 discrepancia | 8 | 8 | igual | igual | igual | igual | **no hace nada** |
| sin F10 Pinnacle | 26 (2,4) | 22 | 73 % | +4,3 | +19 % [0; +39] | −2,2 % (17) | ganó por suerte; F10 aporta por CLV |
| F4 flojo (2 herramientas, 0,15) | 69 (6,3) | 63 | 46 % | −14,4 | −23 % | −8,4 % (35) | no |
| F5/F6 sin la cuota de la casa | 6 | 6 | 50 % | −1,1 | −18 % | −1,9 % | no |
| **P: regla Pinnacle principal** | **145 (13,2)** | 134 | **57 %** | **+6,0** | **+4,5 % [−12; +18]** | **+0,8 % (94)** | **única candidata** |
| combinada (F4 y F6 flojos + F10) | 112 (10,2) | 102 | 43 % | −26,8 | −26 % | −11,6 % (50) | la peor |

Por qué el sistema actual casi nunca da nada:
- **F4** pide 3 herramientas de acuerdo, y solo el 17 % de las cuotas tiene 3 o más.
- **F6** usa la probabilidad más baja de las herramientas, que en la mitad de los casos es la de la propia casa sin margen, así que casi nunca da valor.

### Regla Pinnacle por fin de semana (barridos)

| Período | Picks | Acierto | Unidades | ROI | CLV |
|---|---|---|---|---|---|
| Entre semana 14-18/12 | 49 | 67 % | +10,8 | +22 % | −0,4 % (34) |
| Finde 12-14/12 (lunes 14) | 11 | 30 % | −4,1 | −41 % | −6,0 % (4) |
| Finde 19-21/12 | 75 | 55 % | +0,3 | 0 % | +2,0 % (55) |
| Finde 26-28/12 | 10 (1 con resultado) | — | — | — | +2,1 % (1) |

En el mismo período, el sistema actual dio 4 picks entre semana (−0,78 u) y 4 en el finde 19/12 (−0,54 u).

Desglose de la regla Pinnacle (exploratorio):
- sin córners: 93 picks, +1,8 u, CLV −1,0 %;
- solo córners: 52 picks, +4,2 u, CLV +2,3 %. Los córners siguen en alerta por decisión del 24/12.

Picks de la regla Pinnacle para el 27-28/12 (sin resultado todavía, solo informativo, **no recomendados**):
- 27/12: Enppi-NBE hándicap NBE 0, Gent gana, Arsenal 1er tiempo, Mechelen-Zulte menos de 2,5, Arsenal −1.
- 28/12: Porto-Nacional ambos marcan NO, Marítimo +1 y +1,5.
- En Porto-Nacional, la línea de gol por equipo de Pinnacle da un justo de alrededor de 1,67, mayor que el 1,62 de Betano. Ese pick sigue sin valor.

## 2. Cierres de los 4 fines de semana anteriores (29/11-24/12, solo la regla Pinnacle)

Script: `bt_filtros_cierres.py`.
- La regla: cuota de cierre de Betano de 1,50 a 3,00, por encima del justo de cierre de Pinnacle, con Pinnacle ≥ 0,45.
- Mercados: 1X2, doble oportunidad y goles.
- Esos días no hay corrida del modelo, así que solo se puede probar esta regla.
- Betano no tiene cierres guardados del 16 al 22/12.

| Semana | Picks | Acierto | Unidades | ROI | Ventaja media sobre Pinnacle |
|---|---|---|---|---|---|
| 29/11 | 8 | 50 % | −0,1 | −1 % | +1,8 % |
| 30/11-06/12 | 53 | 42 % | −9,8 | −18 % | +5,0 % |
| 07-13/12 | 44 | 50 % | −1,0 | −2 % | +2,1 % |
| 14-20/12 | 4 | 0 % | −3,0 | −75 % | +0,5 % |
| 21-24/12 | 6 | 100 % | +4,7 | +79 % | +3,4 % |
| **Total** | **115 (6,1 por día)** | **47 %** | **−9,2** | **−8 % [−22; +4]** | +3,4 % |

Por mercado:
- goles: 73 picks, −4,5 %;
- 1X2: 28 picks, −11,5 %;
- doble oportunidad: 14 picks, −18,6 %.

Con 115 picks, que un ROI esperado de +3 % salga −8 % entra dentro del azar. Esto ni confirma ni descarta la regla.

## 3. Muchos sistemas, prueba ciega

Pre-registro: `PREREGISTRO_muchos_sistemas.md` (d54f84d). Script: `bt_muchos_sistemas.py`.
- Se armaron 2.592 combinaciones de: herramientas mínimas, probabilidad mínima, diferencia máxima, valor, F7, modo de Pinnacle, ventaja mínima y córners.
- **No había datos antes del 29/11** para elegir: el barrido se guarda desde el 14/12. Por eso se eligió con los días 14-18/12 y se midió una sola vez con los días 19-28/12.
- Hubo 898 sistemas elegibles.
- **El mejor de los días de elección ya tenía CLV negativo (−2,1 %).** Ningún sistema le ganó a Pinnacle en esos días.

| Sistema | Prueba: picks/día | Acierto | Unidades | ROI | CLV | Brier | Diferencia de CLV vs actual [IC 90 %] |
|---|---|---|---|---|---|---|---|
| Actual | 0,6 | 50 % | −0,5 | −14 % | +1,2 % (4) | 0,270 | — |
| 1: 3 herramientas, prob ≥ 0,50, sin tope de diferencia, valor 0,97, sin F7 ni Pinnacle | 4,7 | 68 % | +4,4 | +17 % | −1,5 % (18) | 0,240 | [−5,9; −2,0] |
| 3: igual, con diferencia ≤ 0,20 | 4,4 | 67 % | +3,6 | +15 % | −1,4 % (17) | 0,241 | [−5,9; −1,8] |
| 5: igual, con diferencia ≤ 0,12 | 3,9 | 62 % | +1,5 | +7 % | −1,2 % (14) | 0,250 | [−5,9; −1,2] |

Los sistemas 2 y 4 son iguales al 1 y al 3: la ventaja mínima no cambia nada si no se mira Pinnacle.

**Ninguno supera el azar en CLV.** Todos tienen CLV peor que el actual, y su ROI positivo sale de unos 25 picks.
- La probabilidad que usan está algo mejor calibrada (Brier 0,24 contra 0,27), pero con estos tamaños la diferencia no se puede separar del azar.
- No se probaron variantes del modelo (pesos, ajustes de posesión). Esas ya tienen sus backtests con 2025-26 (estilo, cruce, reciente) y no mejoraron.

## 4. Datos y cron

- **Cron "Cron de datos" del analista:**
  - 23 y 24/12: bien.
  - 25 y 26/12: en rojo, con el aviso "futbol_partidos.csv sin cambios: revisar plan o cuota de api-football". Fue el plan gratis.
  - Las cuotas de cierre sí se siguieron bajando (25 y 26/12).
  - Con el Pro renovado el 27/12, la próxima corrida es hoy a las 12:11 de Bogotá. No la disparé a mano.
- **Herramientas que más votan:**
  - MKT, la probabilidad sin margen de la casa, está en el 66 % de las cuotas;
  - MCF y MCX, menos;
  - el modelo no vota en 1X2, doble oportunidad, goles ni ambos marcan desde el 20/12.
- **Historial por mercado (F7):** en dos semanas frenó solo 4 picks que el resto dejaba pasar, y esos picks perdieron. Es neutro con muestra chica.

Archivos: `resultados_filtros.json`, `filtros_picks.csv`, `resultados_filtros_cierres.json`, `filtros_cierres_picks.csv`, `resultados_muchos_sistemas.json`.
