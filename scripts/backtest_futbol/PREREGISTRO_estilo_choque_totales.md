# Pre-registro: choque de estilos local × visitante en goles totales y "ambos marcan"

Fecha: 29/12/2026. Pedido de Hoover: "prueba el mismo choque de estilos local × visitante en goles totales y 'ambos
marcan', con pre-registro nuevo y backtest igual que el anterior". Escrito y commiteado ANTES de calcular nada.

## Qué se usa (todo congelado, nada se re-ajusta)
- Tipos, estandarización y theta por celda de goles por equipo: los de `resultados_estilo_choque.json` (H2, ajustados
  con 2025h2, PREREGISTRO_estilo_choque.md). E4: −0,1185 · x_rival.
- mu' de cada lado = mu × e^(−0,1185·x_rival + theta_celda_lado), lo mismo que ya aplica `estilo.py` a goles por equipo.
- Como no hay parámetro nuevo, se evalúa solo en 2026 (pred_ga_2026), con los mismos filtros que H2 (sin error, mu
  cargado, goles a 90'), y solo partidos con x de los dos lados y celda definida.

## Variante y referencia
Probabilidad ajustada = la del modelo + (Poisson independiente con mu'_l, mu'_v − Poisson con mu_l, mu_v), recortada a
[0,001; 0,999]. Es el mismo corrimiento que `estilo._goles_ou` hace en goles por equipo.
- Referencia: el modelo actual (o15_s1, o25_s1, o35_s1; ambos_s1, que es lo que queda con H-A en a = 0).

| Id | Mercado | Líneas |
|---|---|---|
| T1 | Goles totales más/menos | 1,5 / 2,5 / 3,5 (Brier sumado por partido) |
| T2 | Ambos marcan | sí/no |

## Reglas
- Entra si la mejora media de Brier por partido > 0 y el extremo bajo del IC90 (bootstrap por partido, 2.000, semilla
  20261229) > 0, con ≥ 1.000 partidos. Con menos: "sin decidir". Dos pruebas, sin corrección.
- Se informa aparte (descriptivo, no decide): la misma variante con solo E4 (sin choque), para ver cuánto pone el choque,
  y la calibración del lado más probable con p ≥ 0,70, con y sin la capa.
- Si entra: `estilo.py` de la rama corre también goles totales y ambos marcan del análisis del día. Si no entra: queda
  anotado y cerrado hasta nuevo pre-registro. Nada a la app sin el sí de Hoover.

---
## Resultado (29/12/2026, corrida única; agregado después, no cambia lo de arriba)
`bt_estilo_choque_totales.py` → `resultados_estilo_choque_totales.json`, 4.084 partidos de 2026.

| Id | Mejora Brier | IC90 | Estado |
|---|---|---|---|
| T1 goles totales (E4 + choque) | −0,0038 | [−0,0059; −0,0019] | NO ENTRA |
| T2 ambos marcan (E4 + choque) | −0,0016 | [−0,0025; −0,0009] | NO ENTRA |

Descriptivo: solo E4 empeora también (totales −0,0048, ambos −0,0008). El choque sobre E4 da totales +0,0010
(IC90 [−0,0008; 0,0028], no significativo) y ambos −0,0008. Lado más probable p ≥ 0,70 en totales: promete 77,9 %
→ 78,2 % y acierta 76,8 % → 76,5 %.
Lectura: el estilo mejora goles POR EQUIPO pero, pasado a totales y ambos marcan, empeora; esos mercados quedan como están.
`estilo.py` ya solo toca goles por equipo, así que no hay nada que sacar. Cerrado hasta nuevo pre-registro.
