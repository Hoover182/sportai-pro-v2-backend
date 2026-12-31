# Pre-registro: calibración por mercado encima de B2 (31/12/2026, antes de correr)

Plan de pendientes, punto 1b: calibrar con los barridos liquidados por mercado, sobre todo donde el Top3 casi no tiene
casos (córners contra la línea de la casa, goles por equipo, tarjetas). Hoy p_pick = B2 (modelo + Pinnacle justo, coeficientes
ajustados con 14-21/12). Donde no hay Pinnacle, B2 deja el p base (M3s + tope por historial), sin corrección por mercado.

## Datos
- Todas las líneas de los barridos del 14/12 al 31/12 (`bt_filtros.cargar` más las carpetas `2026-12-3*`), sin copas,
  liquidadas a 90' con `sim_liquidar` (sin devoluciones). El p base se calcula igual que en `bt_calibracion_barridos.py`.
- **M0 = B2 con los coeficientes congelados** (modelo −0,130, Pinnacle 1,136, constante −0,008; sin Pinnacle, p base).
- **Ajuste de los offsets: días 22-28/12** (fuera del ajuste de B2). **Validación: días 29-31/12** (una sola corrida).

## Familias (6)
goles (totales), goles_equipo, resultado (1X2, doble oportunidad, empate no va, hándicap, 1.er y 2.º tiempo), ambos,
tarjetas, córners. Sentido: más / menos / sin sentido.

## Métodos
- **M0:** B2 actual.
- **M1:** M0 + offset en logit por familia × sentido, encogido con 20 pseudo-casos (como B1 del 28/12).
- **M2:** M0 + offset en logit por grupo fino (columna `grupo` de B1: mercado × sentido, hándicap en 3 tramos), encogido con 20.
- **M3:** M1, pero aplicado solo en líneas SIN Pinnacle (donde M0 es el p base); con Pinnacle queda M0.

## Criterio
- Brier en validación. Un método entra si la diferencia contra M0 tiene IC 90 % (bootstrap por partido, 2.000 remuestreos,
  semilla 20261231) con extremo superior < 0. Si entran varios, el de menor Brier; con empate (< 0,0005), el más simple:
  M3, después M1, después M2.
- Mínimo para decidir: 25 partidos y 2.000 líneas en validación; si no se llega, SIN DECIDIR.
- Se informa además Brier por familia y calibración por tramo (prometido vs real) en validación.

## Si entra
Se agrega a `picks_probables.py` de la rama como columna aparte (p_b2m); con `P_PICK_B2M=1` p_pick pasa a usarla. La vuelta
diaria y la app no se tocan sin el sí de Hoover.
