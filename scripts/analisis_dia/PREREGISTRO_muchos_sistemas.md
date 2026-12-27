# Pre-registro: muchos sistemas de filtros, elegidos a ciegas (27/12/2026)

Pedido de Hoover (llamada del 27/12): crear muchos sistemas, probarlos con las últimas semanas y quedarse con el mejor.
Escrito y commiteado ANTES de correr nada.

## Por qué no se puede usar "antes del 29/11"

- El barrido con todas las herramientas se guarda recién desde el 14/12.
- Los cierres de Pinnacle y Betano arrancan el 29/11.
- Antes de esas fechas no hay con qué armar ni medir un sistema de filtros.

## División a ciegas

- **Elección:** días del 14 al 18/12 (Bogotá). La grilla se ordena solo con estos días.
- **Prueba:** del 19/12 en adelante, con todos los que tengan resultado. Se mide una sola vez y no se vuelve a elegir.
- **Datos:** los mismos barridos y la misma liquidación que `bt_filtros.py` (PREREGISTRO_revision_filtros.md).

## Grilla (2.592 sistemas)

Siempre se exigen F2 (sin copa), F3 (mercado usable) y cuota de 1,50 a 3,00.

| Parámetro | Valores |
|---|---|
| Herramientas mínimas que votan | 1, 2, 3 |
| Prob mínima (la menor de las herramientas) | 0,50; 0,55; 0,60 |
| Diferencia máxima entre herramientas | 0,12; 0,20; sin tope |
| Valor (p × cuota) | 0,93; 0,97; 1,00; no se mira |
| F7 historial | sí; no |
| Pinnacle | como hoy (F10 solo donde el modelo no vota); en todo mercado con Pinnacle; no se mira |
| Ventaja mínima sobre Pinnacle cuando se mira | 0; 2 % |
| Córners | entran; no entran |

Se suman F8 y F9 como hoy: en la parte 1 no sacaron ningún pick.

## Cómo se elige

- Se toma el **CLV medio contra el cierre de Pinnacle** en los días de elección.
- Cuenta solo si el sistema tiene ≥ 15 picks con cierre y ≥ 1 pick por día.
- Si hay empate, gana el que tiene más picks.
- Pasan a la prueba los **5 mejores** más el sistema actual (V0).

## Qué se reporta en la prueba

- Picks por día, acierto, unidades, ROI y CLV medio.
- Calibración de la probabilidad usada (Brier de la menor de las herramientas contra el resultado).
- Diferencia de CLV y de ROI contra V0, con IC 90 % por bootstrap sobre días (2.000 remuestreos, semilla 2026).
- **"Supera el azar"** solo si el extremo bajo del IC 90 % de la diferencia de CLV es > 0.

Nada cambia en el canal ni en la app sin el sí de Hoover. Lo que él apruebe entra como lista EN PRUEBA.
