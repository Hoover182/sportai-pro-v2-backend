# Pre-registro: choque de estilos local × visitante en otros mercados (29/12/2026)

Escrito ANTES de correr. Sigue a `PREREGISTRO_estilo_choque.md` (H2 goles por equipo ENTRA; H1 remates, H3 corners
por equipo, H4 tarjetas totales NO) y a `PREREGISTRO_estilo_choque_totales.md` (goles totales y ambos marcan NO).
Pregunta de Hoover: ¿qué más mercados, además de goles por equipo, puede mejorar el choque?

## Lo que queda fijo (no se toca)
- Perfiles de 6 medidas, tipos k-means (k=4, semilla 20261229) y centros/medias/desvíos de `resultados_estilo_choque.json`.
- Elección = 2025h2, evaluación = 2026, igual que antes. Mínimo 1.000 partidos en evaluación.
- Regla: ENTRA si la mejora media de Brier (ref − variante) es > 0 y el IC90 bootstrap (2.000 remuestreos por
  partido, semilla 20261229) tiene su borde inferior > 0. Si no, NO ENTRA. Son 4 pruebas: se anota, sin corregir el IC
  (mismo criterio que H1-H4 y T1-T2, para que sean comparables).

## Hipótesis
- **O1 1X2** (pred_ga, `pl_s1/pe_s1/pv_s1`): los goles esperados de cada lado se mueven con E4 + choque H2 **congelados**
  (los mismos θ de H2, no se ajusta nada nuevo). La probabilidad nueva = referencia + (Poisson con μ movidos − Poisson con μ
  originales), recortada a [0,001; 0,999] y renormalizada a 1. Brier de 3 clases. Doble oportunidad sale de acá (descriptivo).
- **O2 hándicap ±1,5** (diferencia de goles ≥ 2 para el local y para el visitante): referencia = Poisson independiente con
  μ originales; variante = con μ movidos (E4 + H2 congelados). Brier sumado de los dos eventos.
- **O3 tiros al arco por equipo** (pred_loc, series L-arco y V-arco, líneas 1,5 a 6,5): base = término E4 de arco que ya está
  en producción (−0,0469 · x del rival; el término "fav" no entra, igual que en H1); θ por celda ajustado en elección con
  la misma fórmula de H1-H4 (pseudo 50 · media).
- **O4 tarjetas por equipo** (pred_ar, `l0.5..l3.5_base` y `v0.5..v3.5_base`, líneas 0,5 a 2,5): sin base; θ por celda
  ajustado en elección.

## Qué pasa con el resultado
- Si una ENTRA, se aplica solo en `scripts/analisis_dia/estilo.py` de la rama (y en `analisis_probabilidades` para la vuelta
  del día), nunca en main ni en la app. Si ninguna entra, se anota y no cambia nada.
- O1/O2 que entren no se suman a goles totales ni a ambos marcan (esos quedan como están, T1/T2 NO).

## Resultado (29/12, `bt_estilo_choque_otros.py`, `resultados_estilo_choque_otros.json`)
| | partidos eval | mejora Brier | IC90 | estado |
|---|---|---|---|---|
| O1 1X2 | 4.084 | +0,0017 | [−0,0011; +0,0044] | NO ENTRA |
| O1 doble oportunidad (descriptivo) | 4.084 | +0,0015 | [−0,0012; +0,0041] | — |
| **O2 hándicap ±1,5** | 4.084 | **+0,0073** | **[+0,0058; +0,0088]** | **ENTRA** |
| O3 arco por equipo | 4.079 | +0,0016 | [−0,0011; +0,0041] | NO ENTRA |
| **O4 tarjetas por equipo** | 1.844 | **+0,0021** | **[+0,00003; +0,0041]** | **ENTRA (justo)** |

- O2 sale de los mismos goles por equipo de E4 + H2 (nada ajustado de nuevo): la referencia es Poisson sin estilo, así
  que mide sobre todo que esos goles movidos también ordenan mejor las goleadas. Aplicado solo en las líneas −1,5/+1,5.
- O4 entra por el borde (4 pruebas sin corregir: anotar y re-medir en marzo con más 2026). θ por celda en `estilo_choque.json`.
- Aplicado en `scripts/analisis_dia/estilo.py` (y copia en `analisis_probabilidades`): `_handicap_15` y tarjetas por equipo
  con `_escalar_ou`. 1X2, doble oportunidad y arco quedan como estaban.
