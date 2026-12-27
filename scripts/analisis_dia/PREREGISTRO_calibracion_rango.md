# Pre-registro: calibración del modelo por mercado Y por rango de probabilidad (27/12/2026)

Pedido fijo de Hoover del 27/12: lo principal es que el modelo acierte. Hay que ver dónde dice más de lo que pasa y ajustarlo, con todo el historial desde septiembre.
Se commitea ANTES de ajustar y de mirar la validación. Solo análisis y rama; nada a main, app ni producción.

## Datos (fijos)

- Registro Top3 (`sportai-top3-registro`, `origin/main` al 27/12 21:36 UTC): `top3_registro.csv` + `top3_resultados.csv`.
  - Sin los picks de `top3_contaminados.csv`.
  - Solo ACIERTO/FALLO; NO_EVALUABLE y ANULADO quedan fuera.
  - Quedan 9.018 picks del 18/09 al 27/12.
- Probabilidad del modelo: `prob_pct` / 100, la que se registró antes del partido.
- **Grupo de mercado** = `mercado_id|ambito|lado`, el mismo que usa hoy la corrección TRK del barrido.
- **Partición:**
  - **AJUSTE:** partidos antes del 01/12/2026, 7.299 picks.
  - **VALIDACIÓN:** partidos del 01/12 al 27/12, 1.719 picks. Se mira una sola vez.

## Métodos (todos se ajustan solo con AJUSTE)

- **M0, crudo:** la prob. del modelo sin tocar.
- **M1, actual (TRK):** corrimiento en logit por grupo, igual a lo real del grupo; solo baja, nunca sube. Es la regla de hoy (`filtro_picks.py --tabla`), re-ajustada con AJUSTE.
- **M2, recta en logit por grupo:**
  - logit(p') = a + b·logit(p).
  - Grupos con ≥ 150 picks en AJUSTE usan su propia recta; los demás, la de todos juntos.
  - Puede subir o bajar.
- **M3, por rango:**
  - Rangos de la prob. del modelo: <60, 60-70, 70-80, 80-90 y ≥90 %.
  - Corrimiento en logit por (grupo, rango): real − predicho del bin.
  - Se encoge hacia el corrimiento del grupo con peso n / (n + 50); el del grupo se encoge hacia el global con el mismo peso.
  - Puede subir o bajar.

## Medida y criterio (fijos)

- **Medida:** Brier en VALIDACIÓN. También log-loss y la tabla de calibración por rango (informativas).
- IC 90 % de la diferencia de Brier: bootstrap por partido (`fixture_id`), 2.000 remuestreos, semilla 20261227.
- **Un método entra a la rama** si su Brier en VALIDACIÓN es menor que el de **M1** y el límite superior del IC 90 % de (Brier método − Brier M1) es < 0.
  - Si M2 y M3 pasan los dos, entra el de menor Brier en validación.
  - Si ninguno pasa, se queda M1.
- **Además, por grupo (informativo, no cambia lo anterior):** grupos con ≥ 100 picks en validación donde el método elegido empeora el Brier frente a M1. Se listan.
- **Si entra:** se reemplaza TRK en `barrido.py` de la rama `feat/tiros-prereg` por el método, con los parámetros reajustados con TODO el historial. Se deja una prueba unitaria.

## Lo que no se hace

- No se cambian los grupos, rangos, encogimiento, partición ni criterio después de ver la validación.
- No se toca el backend ni producción.


## Resultado (27/12, `bt_calibracion_rango.py`, `resultados_calibracion_rango.json`)

- Muestra: AJUSTE 7271 picks y VALIDACIÓN 1589 picks (sin los registrados con GAMMA 1,3, igual que TRK).
- Brier en validación:
  - M0 crudo 0.17887;
  - M1 TRK actual 0.17999;
  - M2 recta 0.17996;
  - **M3 por rango 0.17729**.
- En validación lo real fue 76.0%: el modelo crudo dijo 72.5%, TRK 70.8% y M3 73.3%.
- **Diferencias de Brier contra M1:**
  - M3 − M1: IC 90 % [-0.00468, -0.00075] → **M3 ENTRA**.
  - M2 − M1: IC 90 % [-0.00167, 0.00154] → no entra.
- **M3 también le gana al crudo.** TRK solo baja y en diciembre el modelo se quedó corto, por eso empeoraba.
- **Dónde el modelo dice más de lo que pasa** (todo el historial, `calibracion_por_mercado_rango.csv`, bins con ≥ 80 picks):
  - goles menos (70-80 %): dice 76 %, pasa 68 %;
  - tarjetas más (80-90 %): dice 85 %, pasa 78 %;
  - atajadas por equipo más (80-90 %): dice 84 %, pasa 78 %;
  - doble oportunidad X2 (70-80 %): dice 74 %, pasa 69 %;
  - tiros al arco por equipo menos (70-80 %): dice 75 %, pasa 71 %.
  - **En general sobre 80 % promete de más:** 80-90 dice 84,3 % y pasa 81,3 %; ≥ 90 dice 90,8 % y pasa 84,6 %.
- **Dónde dice menos:** tiros totales más (70-80 %, dice 75 % y pasa 90 %) y tiros al arco más.
- **Aplicado en la rama:**
  - `barrido.py` usa M3 en la columna TRK cuando existe `calibracion_rango.json`, reajustado con todo el historial (8.860 picks hasta el 27/12).
  - Test: `tests/test_calibracion_rango.py`.
  - En la semana 27/12-31/12 cambia 939 de 1.562 valores de TRK. La lista oficial sigue en 0.
