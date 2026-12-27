# Pre-registro: revisión de los filtros F1-F10 (aflojar, bajar o quitar), 27/12/2026

Pedido de Hoover (llamada del 27/12): "qué herramientas vale la pena aflojarlas o hasta quitarlas... cómo es posible que te pida cuotas y nunca me dé nada porque ninguna pasó". Probarlo con los fines de semana guardados.
Escrito y commiteado ANTES de escribir el script y de liquidar nada. Solo análisis: nada a main, app ni canal.

## Datos

1. **Barrido real del sistema** (todas las cuotas con cada filtro ya calculado): `barrido.csv` de las corridas del 14 al 26/12.
   - `sim_semana_1412/2026-12-14..20`: re-corrida de la semana 14-20/12 hecha el 20/12.
   - Las corridas en vivo del 20/12 (tarde), 23, 24, 25 y 26/12 (finde).
   - Se excluyen las corridas sin `mercado_api`/`seleccion` (no se pueden liquidar) y la carpeta `viejo`.
   - Una fila por (partido, mercado, selección): la de la corrida más nueva.
   - Resultado con `sim_liquidar.liquidar` (goles a 90'; hándicap con devoluciones). CLV contra el cierre justo de Pinnacle con `registro_unico.justa`, donde haya cierre.
   - Los partidos del 27 y 28/12 todavía no tienen resultado: se cuentan aparte, solo como picks que saldrían.
2. **Fines de semana del 29/11 al 21/12, solo cuotas de cierre de Betano y Pinnacle** (`analista-finde/cierres`). No hay corrida del modelo esos días, así que ahí solo se puede probar la regla Pinnacle (P) y se aclara.

## Variantes (fijas)

- **V0 actual:** F1-F10 como hoy.
- **Quitar uno por vez:** D4, D5, D6, D7, D8, D9, D10. F1 (cuota 1,50-3,00), F2 (sin copa ni instancia final) y F3 (mercado NO USAR) quedan siempre: son reglas, no herramientas.
- **A4, F4 más flojo:** ≥ 2 herramientas (en vez de 3), mínima ≥ 0,55, diferencia entre herramientas ≤ 0,15 (en vez de 0,12).
- **A6, F5 y F6 sin la casa:** p_sin = mínima de las herramientas propias (TRK si el modelo vota, MCF, MCX), sin MKT (la probabilidad sin margen de la misma casa). F5: p_sin ≥ 0,55. F6: p_sin × cuota ≥ 1,00.
  - Motivo, visto antes de escribir esto en el barrido del 26/12: en el 52 % de las filas con MKT, p_cons = MKT. Con MKT · cuota ≈ 1/(1 + margen), F6 casi nunca pasa.
- **P, Pinnacle como regla principal:** F1 + F2 + F3 + F7 + Pinnacle justo disponible ≥ 0,45 + cuota > 1/Pinnacle (F10 aplicado a todo mercado con Pinnacle).
- **C, propuesta combinada:** F1 + F2 + F3 + F7 + F8 + F9 + F10 + A4 + A6.

## Métricas por variante

- Picks, días, picks por día.
- Acierto, unidades a 1 u, ROI con IC 90 % bootstrap por día (2.000 remuestreos, semilla 2026).
- CLV medio contra el cierre de Pinnacle y cantidad de picks con cierre.
- Desglose por fin de semana (vie-lun): 19-21/12 y 26/12, más los días de semana aparte.

## Criterio (fijo)

- **Con estas muestras no se puede decidir sobre ROI.** Con menos de 100 picks, un ROI se mueve ±20 puntos por azar.
- **El número que manda es el CLV contra Pinnacle:** es el que menos depende de la suerte.
- **Una variante queda como "candidata a probar en vivo, EN PRUEBA y con stake chico"** si cumple las tres:
  - ≥ 30 picks;
  - CLV medio ≥ 0 sobre ≥ 20 picks con cierre;
  - ROI no peor que −10 %.
- **Un filtro "solo quita picks sin mejorar"** si al sacarlo (Dk) suben los picks y el CLV medio no baja más de 1 punto frente a V0. Si al sacarlo el CLV baja más de 1 punto, el filtro "aporta".
- Nada cambia en el barrido del canal sin el sí de Hoover. Lo que él apruebe entra primero como lista EN PRUEBA, como la 80-20.
