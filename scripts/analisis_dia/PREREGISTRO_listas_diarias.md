# Pre-registro: dos listas diarias, "más probables" y "cuota 1,50-1,60 con buen porcentaje" (27/12/2026)

Pedido fijo de Hoover del 27/12. Se commitea ANTES de correr la prueba. Solo análisis y rama.

## Probabilidad del sistema (p_sis)

- **Mercados donde el modelo vota:** MOD calibrado con M3 (`PREREGISTRO_calibracion_rango.md`), con parámetros ajustados SOLO con picks anteriores al 01/12. Así no hay fuga hacia los días de prueba.
- **1X2, doble oportunidad, goles del partido y ambos marcan** (el modelo no vota): la prob. justa de Pinnacle (PIN). Si falta, la fila no entra.

## Listas (fijas)

- **A, "más probables":**
  - F2 (sin copa) y F3 (mercado usable);
  - cuota de Betano ≥ 1,20 (más baja no se puede jugar);
  - por partido, la selección de mayor p_sis;
  - por día (hora Bogotá), las 10 de mayor p_sis.
- **B, "1,50-1,60":**
  - F2, F3 y F7 (sin alerta de historial);
  - cuota de Betano entre 1,50 y 1,60;
  - p_sis ≥ 0,66 (la cuota pide ~64 %);
  - por partido, la de mayor p_sis;
  - sin tope por día.

## Datos

- Los barridos del 14/12 al 28/12 (`bt_filtros.cargar`, última versión por fixture, mercado y selección).
- Se liquidan con `sim_liquidar.liquidar` (goles a 90'). Lo que no se pueda liquidar se informa y queda fuera.

## Medidas y criterio

- **Medidas:** acierto, p_sis media, ROI a la cuota de Betano y sus IC 90 % (bootstrap por día, 2.000 remuestreos, semilla 20261227), más los resultados por mercado.
- **A entra a la rama** como lista diaria informativa si el IC 90 % de (acierto − p_sis media) tiene límite superior ≥ 0. Es decir, si no promete de más de forma demostrada.
- **B entra** con la misma condición y además con límite superior del IC 90 % del ROI > 0 (que no pierda de forma demostrada).
- Las dos se registran desde la entrada como "EN PRUEBA", sin stake, para medirlas hacia adelante. No se publican sin el visto bueno de Hoover.
