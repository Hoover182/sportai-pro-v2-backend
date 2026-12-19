# Pre-registro: tiros al arco TOTALES del partido (contracción)

**Congelado el 19/12/2026 con el OK de Hoover** ("Sí, apruébalos"). Mientras no pase, el mercado sigue oculto en la app y fuera de los picks.

## Antecedentes (resultados ya publicados, no son evaluación)
- **resultados_tiros.json (14/11):** T-arco 8.5 no pasó C5 (−0,0013, IC90 [−0,0036; +0,0009]).
- **resultados_tiros_localia.json (17/11):** con la corrección del local (+0,19 arco, en producción), T-arco quedó en C5 +0,0003, IC90 [−0,0020; +0,0026]: sigue sin pasar. C4 pasa.
- **Diagnóstico (informativo del mismo JSON):**
  - El sesgo medio se corrigió: proyección 8,90 contra 8,96 reales.
  - Pero la calibración es demasiado extrema: el modelo dice 10-20 % y pasa 33 %; dice 80-90 % y pasa 57 %.
  - El total ya es la suma de las muestras por equipo (simulator.py), y esas sí pasan.
  - Por equipo, la señal es la diferencia entre equipos. En el total esa diferencia se compensa, y el modelo trata como señal lo que es ruido.

## Hipótesis H-T1 (una sola, sin variantes)
p_nueva(línea) = expit(a · logit(p_modelo(línea)) + b)

- **Parámetros:** a y b, comunes a todas las líneas del total de tiros al arco.
- **Ajuste:** máxima verosimilitud (log-loss binaria) **solo con la elección**, el archivo `pred_loc_2025h2_c1.csv` (jul-dic 2025, modelo con la corrección del local tal como está en producción). Se usan las líneas 7.5, 8.5 y 9.5, con los filtros comunes del harness (datos_ok de ambos, n_stats12 ≥ 5 de ambos, sin error).
- **Lo que no cambia:** el modelo de cada equipo (L-arco y V-arco).
- **Si a ≥ 1:** se registra el resultado y la hipótesis se cierra sin evaluar, porque no habría contracción que probar.

## Evaluación (corrida única)
- **Datos:** partidos terminados con tiros al arco de ambos equipos y fecha **≥ 2026-11-07**. Ningún backtest de tiros usó estos partidos. Predicciones point-in-time con harness_localia.py (sumas 0,19 / 0,58 = producción), verificado antes contra main en 30 partidos o más.
- **Cuándo:** cuando haya **1.500** partidos evaluables con los filtros comunes, o el **08/03/2027** (junto con la confirmación de marzo), lo que llegue primero. El 19/12/2026 hay 1.191 terminados con tiros (sin filtrar).
- **R1:** tasa de la liga de la línea central, con la misma definición que resultados_tiros.json (stats, 365 días previos, mínimo 50).
- **C5:** Brier de p_nueva en la línea 8.5 menor que el de R1, con el IC90 bootstrap por partido entero arriba de 0.
- **C4:** en las líneas 6.5, 7.5 y 8.5, los casos con p_nueva ≥ 70 % no se pasan más de 3 puntos (tasa real ≥ prob media − 3 pt, con IC90).

## Qué pasa con el resultado
- **Pasa C5 y C4:** vuelve el O/U de tiros al arco total en la app (con la contracción, en un PR aparte con el visto bueno de Hoover) y entra al barrido de picks.
- **Falla:** sigue oculto, con el bloque gris del promedio de la liga. No se prueban variantes sobre estos mismos datos.
