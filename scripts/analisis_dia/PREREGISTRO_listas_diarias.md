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

## Resultado (27/12, `bt_listas_diarias.py`, `resultados_listas_diarias.json`)

- **A, "más probables":** 119 picks en 14 días, 92 liquidados.
  - Acierto **70,7 %** contra p_sis **83,8 %**.
  - Acierto − p: IC 90 % [−19,5; −6,9] pts. **NO ENTRA:** promete de más.
  - ROI −4,6 % [−12,8; +2,8].
  - **La culpa es de los córners:** 41 picks dicen 88,6 % y aciertan 58,5 %. El resto va bien:
    - goles por equipo: local 84 % contra 76 % prometido; visitante 81 % contra 84 %;
    - doble oportunidad: 80 % contra 76 %;
    - goles: 75 % contra 81 %.
- **B, "1,50-1,60":** 29 picks en 9 días, 28 liquidados.
  - Acierto **42,9 %** contra p_sis 73,0 %.
  - ROI −34,7 % [−56,2; −18,1]. **NO ENTRA.**
  - Casi todos son goles por equipo (20 picks, aciertan 40 %): con cuota 1,50-1,60 en ese mercado, Betano sabe algo que el modelo no.
- **Ninguna lista entra a la rama.**
- **Lectura:**
  - El modelo calibrado con el Top3 no sirve para elegir entre todas las cuotas del día. El Top3 son los 3 picks más probables de cada partido; cuando el modelo elige contra la línea de la casa, se equivoca más (sesgo de selección).
  - Lo que se puede probar hacia adelante con pre-registro nuevo: A sin córners, o calibrar con los barridos liquidados en lugar del Top3.
- **Revisión de Crystal Palace 1-1 Arsenal, menos 2,5:** no fue un pick que el modelo "se perdió". Todas las herramientas daban el over como más probable:
  - menos 2,5: MOD 47 %, MCF 32 %, MCX 35 %, Pinnacle 40 %, cuota 2,42;
  - el 1-1 era un resultado de ~40 %.
  - En diciembre (252 partidos) el over 2,5 pasó 62,7 % de las veces y todas las herramientas lo dieron por debajo: MOD 53,5 %, Pinnacle 57,9 %. No hay sesgo a favor del under que corregir.
