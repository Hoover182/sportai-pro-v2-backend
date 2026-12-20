# Pre-registro: fuerza del favorito y peso a lo reciente (remates, tiros al arco y corners por equipo)

Fecha: 20/12/2026. Pedido de Hoover ("Si, que la pruebe") tras Deportivo-Real Madrid: el modelo daba 78 % al under 20,5
remates del Madrid y la casa ~50 %. Avance visto ANTES de este pre-registro (pred_loc_2026, sin corregir):
favorito visitante 55-65 % proyecta 14,3 remates y hace 15,6; local 65-75 % proyecta 17,1 y hace 18,8.
Ese avance usa la evaluacion de 2026: por eso el ajuste es en 2025-h2 y el criterio de IC90 sobre 2026 se mantiene,
pero se declara que el sentido del efecto ya se conocia (riesgo de sesgo de eleccion: solo se prueba UNA forma por mercado).

## Variables
- f = p_gana_equipo - p_gana_rival (probabilidades del 1X2 del propio modelo, columnas p_local / p_visitante). Rango -1..1.
- r = ln( media de remates del equipo en sus ultimos 5 partidos (cualquier condicion, min 3) /
         media en los 15 anteriores a esos 5 (min 8) ). Mide cambio de etapa.

## Pruebas (proyeccion x e^(theta*variable), sobre la base que ya esta en el modelo)
- F1 remates por equipo, f, signo esperado +. Base: estilo (rival -0,0511, propio +0,0207).
- F2 tiros al arco por equipo, f, signo +. Base: estilo rival -0,0469.
- F3 corners por equipo, f, signo +. Base: estilo rival -0,1148.
- F4 remates por equipo, r, signo +. Base: estilo + F1 si F1 entra.

## Reglas (iguales a estilo_v2)
- Ajuste jul-dic 2025 (pred_*_2025h2*), evaluacion 2026 (pred_*_2026), mismos filtros; pases y remates historicos del
  futbol_partidos.csv del analista. Lineas: remates 9,5-13,5; arco 2,5-6,5; corners 2,5-6,5.
- theta por minimo Brier en ajuste, acotado a [-1, 1]; se cierra sin evaluar si el signo es contrario o |theta| < 0,01.
- Entra solo si mejora de Brier media por partido > 0 y extremo bajo del IC90 (bootstrap 2.000, semilla 20261220) > 0,
  con >= 1.000 partidos de evaluacion.
- Ademas, informativo: sesgo medio (real - proyeccion) por tramo de f antes y despues, y frecuencia real vs modelo de
  over 20,5 remates para visitantes favoritos (55-65 %).
- Lo que entre va al analisis del dia en la rama; a la app solo con el si de Hoover.
