# Pre-registro: qué hacer cuando las herramientas no coinciden (modelo vs Monte Carlo)

Fecha: 29/12/2026. Pedido de Hoover (después de Casa Pia menos 1,5 del 29/12: modelo 75 %, Monte Carlo 59-61 %, terminó
2-2): "cuando las herramientas no coinciden (ej. modelo vs Monte Carlo con más de 10 puntos de diferencia), probar contra
lo actual: (a) usar la probabilidad más baja y exigir 65 % o más; (b) pasar a la línea más segura del mismo partido donde
sí coinciden; (c) saltar el partido. Medir prometido vs real con cuota de 1,25 o más." Escrito ANTES de calcular nada.

## Datos
- Todos los `barrido.csv` guardados en `analisis_probabilidades/2026-12-*/<carpeta>/` (19/12 a 29/12). Un partido cuenta
  una sola vez: el de la primera carpeta (orden por nombre). Liquidación con `sim_liquidar` (api-football), solo
  partidos terminados.
- Candidatas del partido: filas con MOD, cuota Betano/Bet365 ≥ 1,25, sin copa, sin córners ni tarjetas (en alerta, como
  el paso 8b). Tiros no entran (no tienen Monte Carlo).
- p_pick ("lo actual") = el de `picks_probables.py` reconstruido: TRK (o M3s sobre MOD si falta), tope por historial del
  mercado (calib_historial_mercados.csv de hoy; tiene algo de mirar hacia atrás, igual para todas las opciones) y B2 con
  Pinnacle donde hay PIN.
- Desacuerdo de una fila: max(|MOD − MCF|, |MOD − MCX|) > 0,10. Sin Monte Carlo no se marca desacuerdo (se informa cuántas).

## Opciones (un pick por partido, el de mayor puntaje)
- **Actual:** puntaje = p_pick. Prometido = p_pick.
- **(a) la más baja ≥ 65 %:** si la fila tiene desacuerdo, puntaje = mínimo de (p_pick, MOD, MCF, MCX, PIN disponibles) y
  la fila solo sirve si ese mínimo ≥ 0,65. Sin desacuerdo, puntaje = p_pick. Prometido = puntaje.
- **(b) línea donde coinciden:** si el pick actual del partido tiene desacuerdo, se toma la fila de mayor p_pick del
  mismo partido con Monte Carlo y SIN desacuerdo; si no hay, se salta. Prometido = p_pick.
- **(c) saltar:** si el pick actual tiene desacuerdo, no hay pick en ese partido.

## Qué se mide y cómo se decide
Por opción: picks, % prometido medio, % real, real − prometido (IC90 bootstrap por partido, 2.000, semilla 20261229) y
Brier; también solo en los partidos donde el pick actual tenía desacuerdo.
- **Gana** la opción de mayor % real entre las que cumplen real ≥ prometido − 3 pts; si dos quedan a menos de 1 pt de % real,
  gana la que da más picks. Con menos de 30 partidos con desacuerdo: "sin decidir" (se informa y se re-mide con más días).
- Lo que gane va a la vuelta diaria de la rama (picks_probables / paso 8b) solo si Hoover dice que sí. Nada a la app.

## Enmienda 1 (29/12, antes de mirar ninguna diferencia entre opciones)
La primera corrida dio 0 partidos con desacuerdo y las cuatro opciones idénticas (42 picks, 77,6 % prometido, 76,2 %
real): `barrido.csv` casi no trae MCF/MCX (559 de 2.271 candidatas; en goles por equipo, ninguna). El Monte Carlo de los
mercados principales está en `dossier_tabla.csv` de la misma carpeta (mcf, mcx). Cambio: cuando el barrido no trae
MCF/MCX, se toman del dossier (1/X/2, doble oportunidad, goles totales 1,5/2,5/3,5, ambos marcan, goles por equipo 0,5 y
1,5; el lado contrario es 1 − p). Control: Casa Pia menos 1,5 del 29/12 tiene mod 0,7486 en los dos archivos. Todo lo
demás queda igual.

---
## Resultado (29/12, con la enmienda 1; agregado después)
`bt_desacuerdo.py` → `bloque_2912_desacuerdo/resultados_desacuerdo.json`. 13 carpetas (19-29/12), 46 partidos, 42 liquidados.
Solo 5 partidos tenían desacuerdo en el pick actual → **SIN DECIDIR** (< 30). Descriptivo, sin valor de prueba:

| Opción | Picks | Prometido | Real | En los 5 con desacuerdo |
|---|---|---|---|---|
| Actual | 42 | 77,6 % | 76,2 % | 5 de 5 (todos "goles de X: menos de 1,5", Pinnacle por encima del modelo) |
| (a) la más baja ≥ 65 % | 42 | 77,2 % | 73,8 % | 4 de 5 |
| (b) línea donde coinciden | 42 | 76,5 % | 71,4 % | 3 de 5 |
| (c) saltar | 37 | 77,7 % | 73,0 % | (salta 5 que ganaron) |

Ritmo: ~1 partido con desacuerdo cada 8 → 30 casos en ~3-4 semanas de vuelta diaria. Se re-mide con el mismo script
(sin cambiar nada) cuando haya 30; hasta entonces sigue lo actual.
