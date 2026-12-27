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
