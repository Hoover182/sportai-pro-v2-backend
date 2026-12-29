# Pre-registro: choque de estilos local contra visitante (perfiles por condición y tipos de juego)

Fecha: 29/12/2026. Pedido de Hoover: "la capa de estilos de juego, local contra visitante (cómo juega cada equipo de local
y de visitante y qué pasa cuando chocan dos estilos), con backtest y todas las herramientas". Objetivo: lo más probable;
cuotas solo guía. Escrito y commiteado ANTES de calcular nada de esta hipótesis.

## Qué ya se probó (no se repite)
- Estilo por condición con UNA medida (proporción de pases): entró en remates (rival −0,0511, propio +0,0207), goles por
  equipo (−0,1185) y córners por equipo (−0,1148). Es la base de esta prueba.
- Choque como producto de pases K = xo·xr (PREREGISTRO_estilo_cruce.md): NO ENTRA en remates, goles ni córners.

Lo nuevo acá: el estilo se describe con VARIAS medidas, separado de local y de visitante, y el choque es la combinación de
tipos (no lineal), no un producto de una sola variable. También se agrega tarjetas, que nunca se probó con estilo.

## Perfil de cada equipo en su condición de hoy
Últimos 10 partidos del equipo en la condición que juega hoy (local o visitante), anteriores a la fecha, con pases
cargados; mínimo 5. Datos: futbol_partidos.csv de analista-finde (12.071 partidos con pases). Seis medidas (medias):
1. proporción de pases propia; 2. remates propios; 3. remates recibidos; 4. proporción de remates propios desde dentro
del área (tiros_dentro / tiros_total); 5. córners propios; 6. faltas cometidas.

## Tipos de juego
- Se estandarizan las 6 medidas con media y desvío de los perfiles de los partidos de ELECCIÓN (los dos lados juntos).
- k-means con k = 4, n_init = 20, semilla 20261229, ajustado SOLO con perfiles de elección. Cada perfil de evaluación se
  asigna al centro más cercano. Se informan los 4 centros (para nombrarlos: dominante, directo, defensivo, etc.).
- Celda del partido = (tipo del local en su perfil de local, tipo del visitante en su perfil de visitante): 16 celdas.

## Ajuste por celda (uno por mercado, sobre la base que ya entró)
Para cada mercado y lado, con las predicciones de elección ya corregidas por la base:
theta_celda = log((Σy + K) / (Σŷ + K)) − log(Σy_todo / Σŷ_todo), con K = 50 × media de ŷ (50 partidos ficticios con
razón 1; achica celdas chicas) y centrado en el total (no corrige el nivel general del modelo, solo el choque).
La predicción ajustada escala la proyección por e^theta (líneas por interpolación como estilo_v2; goles por Poisson).

| Id | Mercado | Predicciones (elección 2025h2 / evaluación 2026) | Base | Líneas |
|---|---|---|---|---|
| H1 | Remates por equipo | pred_loc_2025h2_c1 / pred_loc_2026 | −0,0511·xr + 0,0207·xo | 9,5-13,5 |
| H2 | Goles por equipo | pred_ga_2025h2 / pred_ga_2026 (mu, Poisson) | −0,1185·xr | 0,5 / 1,5 / 2,5 |
| H3 | Córners por equipo | pred_co_2025h2 / pred_co_2026 (f1) | −0,1148·xr | 2,5-6,5 |
| H4 | Tarjetas totales del partido | pred_ar_2025h2 / pred_ar_2026 (base) | ninguna | 2,5-7,5 |

En H4 la celda escala el total; theta se estima con el total del partido.

## Reglas
- Mismos filtros que estilo_v2/estilo_cruce (remates: analizar_tiros.preparar; goles/córners/tarjetas: sin error,
  terminado a 90', córners > 0).
- Entra si la mejora media de Brier por partido > 0 y el extremo bajo del IC90 (bootstrap por partido, 2.000, semilla
  20261229) > 0, con ≥ 1.000 partidos de evaluación con las dos celdas definidas. Con menos: "sin decidir".
- Cuatro pruebas, se reportan las cuatro, sin corrección; lo que no pase queda cerrado hasta nuevo pre-registro.
- Además (solo descriptivo, no decide): calibración del lado más probable de cada línea en evaluación, con y sin la capa,
  para p ≥ 0,70 (lo que la vuelta diaria usaría como pick).
- Lo que entre va a analisis_probabilidades/estilo.py en la rama. Nada a la app sin el sí de Hoover.

---
## Resultado (29/12/2026, corrida única de evaluación; agregado después, no cambia lo de arriba)
`bt_estilo_choque.py` → `resultados_estilo_choque.json`. 1.805 perfiles de elección. Tipos (centros):
| Tipo | Pases | Remates hechos / recibidos | Dentro del área | Córners | Faltas | Nombre |
|---|---|---|---|---|---|---|
| 0 | 48 % | 11,8 / 12,2 | 65 % | 4,6 | 14,4 | parejo y friccionado |
| 1 | 58 % | 16,6 / 9,5 | 64 % | 6,6 | 11,6 | dominante |
| 2 | 44 % | 9,8 / 15,3 | 58 % | 3,6 | 11,6 | replegado |
| 3 | 53 % | 13,6 / 11,6 | 61 % | 5,0 | 10,8 | con pelota sin dominar |

| Id | Partidos eval. | Mejora Brier | IC90 | Estado |
|---|---|---|---|---|
| H1 remates | 4.029 | −0,0013 | [−0,0043; 0,0015] | NO ENTRA |
| H2 goles por equipo | 4.138 | **+0,0098** | **[0,0072; 0,0124]** | **ENTRA** |
| H3 córners | 4.044 | −0,0117 | [−0,0148; −0,0087] | NO ENTRA |
| H4 tarjetas | 1.844 | −0,0303 | [−0,0353; −0,0256] | NO ENTRA |

Lectura de H2: local dominante contra visitante replegado → el local hace ~14 % más goles; local replegado → ~12-15 %
menos; visitante dominante → ~11-12 % más contra casi cualquier local. Descriptivo p ≥ 0,70 (goles por equipo): promete
80,9 % → 81,3 % y acierta 80,6 % → 80,8 %.
Aplicado en `scripts/analisis_dia/estilo.py` (y `analisis_probabilidades/estilo.py`): theta de la celda sumado a E4, solo
cuando E4 se aplica; parámetros en `estilo_choque.json`. Paridad con el backtest: perfiles idénticos (dif 1e-16), 40/40 tipos.
Remates, córners y tarjetas quedan cerrados hasta nuevo pre-registro. Nada a la app sin el sí de Hoover.
