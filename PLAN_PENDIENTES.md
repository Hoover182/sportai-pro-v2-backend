# Plan de pendientes (actualizado 27/12/2026)

## Rumbo (Hoover, 27/12)

- **Lo principal es que el modelo acierte.** Las cuotas y Pinnacle son solo una guía para detectar errores de cuota.
- Cada prueba lleva pre-registro y una parte de datos guardada para validar.
- Un cambio entra al sistema de la rama solo si mejora en la validación.
- Todo en ramas: nunca main, app, Render ni producción sin visto bueno.
- El bot puede publicar picks y resultados en el canal privado SportAI Picks.
- Nunca se muestran claves y nunca se apuesta.

## Hecho el 27/12 (rama `feat/tiros-prereg`, carpeta `scripts/analisis_dia`)

1. **Calibración por mercado y rango (M3): ENTRA.**
   - Validación diciembre: Brier 0,1773 contra 0,1800 de la corrección TRK actual (IC de la diferencia < 0).
   - Sobre 80 % el modelo promete de más (dice 84 % y pasa 81 %; ≥ 90 % dice 91 % y pasa 85 %). También en tarjetas más (80-90 %), goles menos (70-80 %) y X2.
   - Se queda corto en tiros más.
   - `barrido.py` de la rama usa `calibracion_rango.json`.
2. **Lista "más probables" (A): no entra.** Los córners dicen 89 % y aciertan 58 %; sin córners va bien.
3. **Lista cuota 1,50-1,60 (B): no entra.** Goles por equipo a esa cuota aciertan 40 % contra 71 % prometido.
4. **Crystal Palace 1-1 Arsenal, menos 2,5:** no fue un hueco del modelo. Todas las herramientas daban el over (Pinnacle 60 %), y en diciembre los overs pasaron más de lo previsto.
5. **Regla Pinnacle con datos públicos** (Europa, segundas y otras ligas): no se demuestra en ninguna liga. Es guía, no sistema.

## Siguiente (en orden)

1. **Calibrar con los barridos liquidados**, no solo con el Top3 (que son los 3 más probables de cada partido). Sirve para mercados que el Top3 casi no tiene: córners contra la línea de la casa y goles por equipo.
2. **Lista A sin córners**, pre-registrada y medida hacia adelante (sin stake). Publicarla en el canal solo si pasa.
3. **Córners:** revisar por qué el modelo dice ~89 % contra la línea de Betano. Puede ser el multiplicador o la línea elegida.
4. **Goles por equipo a cuota 1,50-1,60:** ver si es la línea (0,5 o 1,5) o el equipo (visitante).
5. **Pasar `calibracion_rango.json` al barrido diario** de `analisis_probabilidades`, si Hoover está de acuerdo (hoy solo está en la rama).
6. Seguir la lista Pinnacle en prueba (0,25 u, meta ~500 picks) como detector de cuotas mal puestas.
7. **NBA:** vuelta diaria; congelar la mezcla modelo+mercado antes del 11/01/2027.
8. **Esperando a Hoover:** /escalera, el formato de las publicaciones del canal, levantar o no la alerta de córners.
