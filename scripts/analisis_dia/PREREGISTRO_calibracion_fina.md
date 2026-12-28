# Pre-registro: calibración fina sobre M3s (28/12/2026, escrito ANTES de correr)

Pedido de Hoover (28/12): seguir el plan; idea principal = predecir lo más probable, cuotas solo como guía.
Problema: con M3s todavía hay grupos que en el historial prometían de más (goles menos 70-80 %, tarjetas más 80-90 %,
córners por equipo más 80-90 %, atajadas por equipo menos, doble oportunidad X2 70-80 %).

## Datos y partición (igual que PREREGISTRO_calibracion_rango.md)
- Registro Top3 (sin commits gamma, con resultado). Ajuste: partidos < 01/12/2026. Validación: 01/12-27/12/2026.
- Aviso honesto: diciembre ya se usó para elegir M3s; no se usó para estos métodos nuevos.

## Métodos (todos encima de M3s ajustado solo con el tramo de ajuste)
- **Base M3s.**
- **F1 línea:** segundo corrimiento en logit por (grupo, línea) con 5 casos ficticios al nivel de M3s; solo claves con ≥ 30 casos.
- **F2 local/visitante:** igual, por (grupo, ámbito local/visitante/total).
- **F3 mercado:** por grupo con ≥ 150 casos con cuota, regresión logística y ~ logit(M3s) + logit(1/cuota) (L2 suave, C=1);
  el resto queda en M3s. La cuota entra como dato, no como filtro.

## Criterio (fijo)
- Un método entra solo si el Brier de validación es menor que M3s y el IC 90 % (bootstrap por partido, 2000) de la diferencia queda todo < 0.
- Si entran varios, se queda el de menor Brier. Si ninguno, M3s sigue y se informa qué grupos siguen prometiendo de más.
- Además se informa, por grupo marcado arriba, prometido vs real en validación (sin decidir con eso).

## Anexo 28/12 (escrito después de la corrida A y ANTES de la B)
- Corrida A (diciembre): F1 y F2 pierden contra M3s (IC90 de la diferencia > 0); F3 no se pudo medir.
  Causa: desde diciembre el Top3 solo registra doble oportunidad, 1X2 y tiros (sin cuota). Los grupos que prometen de más no están en diciembre.
- **Corrida B:** misma regla y mismos métodos, con ajuste < 01/11/2026 y validación 01/11-30/11/2026 (diciembre no se usa).
  Se decide con el mismo criterio. Si un método gana en B pero perdió en A, entra solo para los grupos que A no cubría
  (goles, tarjetas, córners, atajadas), y se avisa que falta confirmarlo hacia adelante.

## Resultado 28/12: NO ENTRA ninguno; sigue M3s
- A (dic, 1.589 picks): M3s 0,17752; F1 0,17828 (IC90 dif [0,00011; 0,00147]); F2 0,17850 ([0,00011; 0,00187]); F3 sin datos.
- B (nov, 2.024 picks): M3s 0,18429; F1 0,18469 ([-0,00026; 0,00101]); F2 0,18515 ([0,00002; 0,00164]); F3 sin datos (los grupos con ≥150 cuotas no están en noviembre).
- Con M3s, en noviembre: tarjetas más 80-90 queda calibrado (dice 77,8 %, pasa 78,3 %); siguen prometiendo de más córners por equipo más 80-90 (dice 72 %, pasa 44 %, 16 casos) y atajadas por equipo menos 70-80 (57 % contra 20 %, 10 casos): pocos casos, quedan como alerta, no como cambio.
