# Pre-registro: picks "obvios" que el modelo no marcó (29/12/2026)

Escrito ANTES de mirar resultados. Pregunta de Hoover: ¿hubo picks obvios en los últimos días que el sistema no marcó?

## Datos
- Todos los `barrido.csv` guardados en `analisis_probabilidades/2026-12-2*` (raíz y subcarpetas), cada partido una sola vez
  (la primera carpeta en orden alfabético, como `bt_desacuerdo.py`). Solo lectura.
- Mercados: 1X2, doble oportunidad, empate no va, goles totales, ambos marcan y goles por equipo (los que se pueden
  contar con goles). Cuota Betano/B365 del barrido ≥ 1,25. Sin copas (F2). Sin córners ni tarjetas.
- p_pick = la misma reconstrucción B2 de `bt_desacuerdo.py`.

## Definición de "obvio" (independiente del modelo)
Para cada apuesta, la **racha** = con los partidos terminados antes del inicio, en `futbol_partidos.csv`:
- local en sus últimos 8 partidos de local, y visitante en sus últimos 8 de visitante (mínimo 6 cada uno);
- se cuenta en cuántos se dio la apuesta mirada desde ese equipo (ej. "local marca" = el local marcó; "más de 2,5" = el
  partido tuvo 3+; "doble oportunidad local/empate" = el local no perdió / el visitante no ganó).
- **Obvio** = la apuesta se dio en ≥ 80 % de los dos lados (los dos equipos la cumplen).
- **No marcado** = no es el pick que el sistema eligió en ese partido (el de p_pick más alto, como en "actual").

## Medida
- Q1: en las obvias no marcadas, real − p_pick (bootstrap por partido, 2.000, semilla 20261229).
  - Si real − p_pick > 0 con IC90 inferior > 0 y hay ≥ 30 partidos: la racha trae información que el sistema no ve →
    se agrega una **alerta "obvio no marcado"** al barrido de la rama (no cambia p_pick ni lo que se publica).
  - Si no: se anota "la racha no le gana al sistema"; si hay < 30 partidos, "sin decidir".
- Q2 (descriptivo): las obvias contra los picks elegidos del mismo partido (prometido y real), y la lista de las obvias
  no marcadas con su resultado, para mostrarle a Hoover.
