# Pre-registro: estilo reciente (últimos 5 partidos) sobre el ajuste de posesión que ya entró

Fecha: 27/12/2026. Escrito y commiteado ANTES de escribir el script y de correr nada.

## Pedido de Hoover (llamada del 27/12)

Que cada equipo tenga su estilo según "cómo han jugado los últimos 5 o 3 partidos", que eso "afecte las probabilidades" y que "cuando se enfrenten contra uno que tenga mucha la posesión", cuenten esas variables.

## Lo que ya está (no se toca)

- `x` = (proporción de pases media de los últimos 10 partidos en la condición de hoy, mínimo 5, − 0,5) · 10.
- Los términos que ya entraron:
  - remates por equipo −0,0511·xr + 0,0207·xo;
  - goles −0,1185·xr;
  - córners −0,1148·xr.
- Que el rival tenga mucha posesión **ya cuenta** a través de xr.
- El cruce xo·xr ya se probó (PREREGISTRO_estilo_cruce.md, 20/12) y NO entró en remates, goles ni córners: queda cerrado.

## Variable nueva

- **R = xr5 − xr10:** cuánto se apartó el rival en sus últimos 5 partidos de su estilo de 10. Es la parte "reciente" que xr10 no ve.
- xr5 se calcula como x, pero con los últimos 5 partidos (mínimo 3).
- Si falta xr5 o xr10, el partido queda afuera, igual que en los tests anteriores.

## Pruebas (una por mercado, base = los términos que ya entraron)

- R1: remates por equipo, líneas 9,5-13,5.
- R2: goles por equipo, líneas 0,5-2,5 (Poisson sobre mu).
- R3: córners por equipo, líneas 2,5-6,5.

En cada una se estima un solo parámetro θ para R.

## Reglas (iguales a estilo_cruce)

- Ajuste en jul-dic 2025 y evaluación en 2026, con los mismos archivos de backend-futbol-bt y los pases de `futbol_partidos.csv` del analista.
- Signo libre. Se cierra sin evaluar si |θ| < 0,005.
- **Entra** solo si la mejora de Brier media por partido es > 0 y el extremo bajo del IC 90 % (bootstrap 2.000, semilla 20261227) es > 0, con ≥ 1.000 partidos de evaluación. Con menos partidos, queda "sin decidir".
- Se reportan las tres pruebas, sin corrección. Lo que no pase queda cerrado hasta un nuevo pre-registro.
- Lo que entre va al análisis del día, en la rama. Nada a la app sin el sí de Hoover.
- No se prueba la ventana de 3 aparte: si la de 5 no agrega nada, con 3 hay todavía más ruido. Se dice en el resultado.

## Resultado (27/12/2026, `bt_estilo_reciente.py` → `resultados_estilo_reciente.json`)

| Prueba | Partidos (ajuste / evaluación) | θ | Mejora de Brier [IC 90 %] | Estado |
|---|---|---|---|---|
| R1 remates | 685 / 5.306 | +0,0013 | — | cerrada sin evaluar (\|θ\| < 0,005) |
| R2 goles | 708 / 5.508 | −0,0219 | −0,00001 [−0,00019; +0,00016] | NO ENTRA |
| R3 córners | 681 / 5.264 | +0,0817 | −0,00241 [−0,00400; −0,00085] | NO ENTRA (empeora) |

**Ninguna entra.**
- El estilo de los últimos 5 partidos no agrega nada al de 10: en remates el parámetro sale prácticamente 0 y en goles la mejora es nula.
- En córners hace las predicciones peor.
- Queda como está: el ajuste por posesión del rival (ventana de 10) sigue siendo lo que cuenta cuando se enfrenta a un equipo de mucha posesión.
- La ventana de 3 no se prueba, como dice el pre-registro.
