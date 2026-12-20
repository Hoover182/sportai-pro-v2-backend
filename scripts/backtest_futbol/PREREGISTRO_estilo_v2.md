# Pre-registro: estilo v2 — pases propios, splits local/visitante, goles y córners por equipo (20/12/2026)

Pedido de Hoover (20/12, por la sesión de chat): "Lo quiero para todos los equipos ... posesión, pases y todo eso"; probar
meter pases y los splits local/visitante en remates, córners y goles por equipo; entra solo lo que pase la prueba.
Rama feat/tiros-prereg. Congelado ANTES de calcular nada de estas hipótesis. Base: PREREGISTRO_estilo_posesion.md (entró
el 19/12: dominio del rival en remates γ = −0,0511 y tiros al arco γ = −0,0469).

## Variables (todas con partidos ANTERIORES a la fecha, de futbol_partidos.csv del analista, como la enmienda 1 de v1)

- **x_rival:** (proporción de pases media del rival en sus últimos 10 partidos en la condición que juega hoy − 0,5) × 10;
  mínimo 5 partidos con pases. Igual que v1.
- **x_propio:** lo mismo para el propio equipo en su condición de hoy.
- **s_split (remates):** log(remates medios del equipo en sus últimos 10 partidos en la condición de hoy / remates medios
  en sus últimos 20 partidos en cualquier condición); mínimo 5 y 10 partidos.

## Hipótesis (cada una un parámetro, ajuste en la elección, una corrida de evaluación)

| Id | Mercado (predicciones guardadas) | Ajuste | Base contra la que compite | Signo esperado |
|---|---|---|---|---|
| E2 | Remates por equipo (pred_loc: L/V-tiros, líneas 9.5-13.5) | proy × e^(γ2·x_propio), además de la corrección de rival v1 | modelo + rival v1 | γ2 > 0 |
| E3 | Remates por equipo (mismas líneas) | proy × e^(δ·s_split), además de rival v1 | modelo + rival v1 | δ > 0 |
| E4 | Goles por equipo (pred_ga: mu_local/mu_visitante, Poisson, líneas 0.5, 1.5, 2.5) | mu × e^(γ4·x_rival) | modelo | γ4 < 0 |
| E5 | Córners por equipo (pred_co variante f1: l/v 2.5-6.5) | proy × e^(γ5·x_rival) | modelo | γ5 < 0 |
| E6 | Córners por equipo (mismas líneas) | proy × e^(γ6·x_propio), además de E5 si E5 entra | modelo (+E5 si entra) | γ6 > 0 |

- Probabilidad ajustada en la línea L: la del modelo en L·e^(−ajuste) por interpolación lineal entre líneas guardadas
  (remates y córners) o Poisson con el mu ajustado (goles).
- **Elección:** archivos 2025h2 (pred_loc_2025h2_c1, pred_ga_2025h2, pred_co_2025h2). **Evaluación:** 2026 (pred_loc_2026,
  pred_ga_2026, pred_co_2026). Filtros: los de `analizar_tiros.preparar` para remates; error vacío y resultado a 90' para
  goles y córners (córners > 0).
- Ajuste: mínimo Brier sumado en las líneas de la tabla. **Se cierra sin evaluar** si el signo es el contrario o |parámetro| < 0,01.
- **Entra** si mejora media de Brier por partido > 0 con IC 90 % (bootstrap por partido, 2.000, semilla 20261220) con
  límite inferior > 0 y al menos 1.000 partidos con la variable en la evaluación. Si hay menos de 1.000, no se decide y
  se informa cuándo alcanza (a ~250 partidos nuevos con pases por semana).

## Si entra

Se agrega a `analisis_probabilidades/estilo.py` (análisis del día, rama aparte). Producción solo con el sí de Hoover.
