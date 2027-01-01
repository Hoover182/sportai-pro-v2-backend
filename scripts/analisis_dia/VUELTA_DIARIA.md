# Vuelta diaria de picks de fútbol (06:12 Bogotá)

Una sola vuelta por la mañana (Hoover 29/12): la tarea `trig_01B8NaTUTJ7feAC5k27Hsfp8` de las 06:12. La de las 06:43 de la otra sesión se quitó.
Responder en español rioplatense. Nada a main, app ni Telegram sin el sí de Hoover. No se apuesta nada.

0. Datos al día: `cd analista-finde && git fetch -q && git checkout -q --detach origin/main` (sin cambios locales) y `git pull` en `C:\Users\hoove\sportai-top3-registro`.
1. Liquidar los picks de ayer (historial_picks.csv recomendadas, prueba_8020.csv, prueba_p10.csv) con api-football, y las listas A, G y B con `python liquidar_listas.py`. Además `python registro_todos.py` (Hoover 29/12): junta TODOS los picks del análisis de cada día (picks_probables.csv, guardado antes de los partidos, todos los mercados con probabilidad y cuota) en registro_todos_futbol.csv, liquida los terminados y muestra % prometido vs % real por mercado. Por eso picks_probables.py tiene que correr antes del primer partido (paso 3b) y no volver a correrse después sobre ese día. NO registrar picks propios de Hoover.
2. `python cierres_extra.py` (sin argumentos).
3. Pipeline (partidos desde ahora hasta ~24 h), D = `analisis_probabilidades/<fecha>/manana`:
   ```
   S=/c/Users/hoove/sportai-pro-v2/wt-telegram-bot/app/services; AN=/c/Users/hoove/sportai-pro-v2/analista-finde
   python bajar_cuotas.py $D $AN/futbol_partidos.csv <desde UTC> <hasta UTC>
   CASA=Bet365 python analisis_completo_casa.py $D $S $AN > $D/completo.log 2>&1
   python rank.py $D; python bajas_todas.py $D; python dossier.py $D $S $AN
   python tiros_equipo.py $D $S $AN; python remates_bet365.py $D $S $AN
   python capturar_betano_web.py $D <fechas AAAA-MM-DD de los partidos>   # Hoover 27/12: cuotas de tiros de la web publica de Betano (solo lectura) -> cuotas_betano_web.csv
   python barrido.py $D /c/Users/hoove/sportai-top3-registro > $D/barrido.log 2>&1
   ```
   F1-F10: cuota mínima 1,50; F10 casa > Pinnacle justo en 1X2/doble/goles/ambos (el modelo NO vota ahí); F8 estilo, F9 discrepancia, historial por mercado; mirar instancia del partido (league.round).
3b. Desde el 29/12 (PREREGISTRO_lista_A_150_160.md y PREREGISTRO_lista_A_adelante.md): `python picks_probables.py <D Betano>` y `python registrar_lista_A.py <D Betano>` ANTES del primer partido del día (registra lista A = cuota 1,50-1,60 con p_pick >= 0,70, y lista G = top 10 general); liquidar ambas con el resto en el paso 1. Sin stake, no se publica.
   Desde el 30/12 (Hoover 29/12, "Si a B2"): picks_probables usa p_pick = B2 (modelo + Pinnacle justo, calibracion_barridos.json) por defecto; `P_PICK_B2=0` vuelve a M3s. El informe ordena por B2. Las listas A y G se siguen eligiendo con M3s (columna p_pick_m3s) como se pre-registraron; registrar_lista_A.py agrega la lista B (top 10 por B2, cuota >= 1,25). Liquidar A, G y B en el paso 1 con `python liquidar_listas.py` (completa solo filas sin resultado e imprime real vs prometido y ROI por lista).
3c. Córners C2 en prueba (PREREGISTRO_corners_mix.md): `python eval_corners_c2.py` (avance; formal a los 60 partidos). La alerta de córners sigue.
4. P10 en prueba: columna P10_pinnacle_prueba sin filtrar; `python eval_p10.py` solo conteos.
5. Lista 80-20 en prueba: informe con DOS listas lado a lado ("nuestra lista" F1-F10 y "lista 80-20"). En remates/tiros/jugadores la 80-20 no saca picks: decirlo.
5b. `python registro_unico.py` (registro único del plan: une historial + pruebas, cierre justo de Pinnacle, CLV, resultado).
   Las plantillas del canal salen de ahí: `python plantillas.py dia <fecha>` y el domingo `python plantillas.py resumen <lunes> <domingo>`.
6. Informe en `backend/reports/picks_<fecha>.md`: modelo vs casa vs Pinnacle justo, tabla por pick con cada herramienta y filtro (incluida P10), los que quedan a un filtro y por qué. Recomendadas EN PRUEBA hasta 50. Si nada pasa, decirlo tal cual.
7. Copiar scripts cambiados a `wt-tiros-prereg/scripts/analisis_dia` y commitear en feat/tiros-prereg. `python ~/.claude/ping.py "[backend] ..."` con una línea y SendUserFile del informe.
8. El 28/12: resumen semanal por lista y mercado (aciertos, ganancia a stake 1, CLV vs cierre de Pinnacle, n), estado de P10, sin concluir con pocos datos.

## Paso 8b (REGLA de Hoover 29/12): publicar los 3 mejores de fútbol en el canal privado cada mañana, ANTES del primer partido
- Solo fútbol (NBA no, por ahora). No hace falta pedir el sí: es pedido fijo de Hoover.
- Elegir de `picks_probables.csv` (p_pick = B2): los 3 más probables, uno por partido, de partidos que todavía no empezaron, con cuota Betano 1,25 o más (si dos están parejos, primero la de 1,30 o más). Fuera: córners y tarjetas mientras sigan en alerta (aviso "no se publica"/"no usar"), copas con aviso de instancia sin revisar.
- Verificar cada cuota en la web pública de Betano (Chrome, sin iniciar sesión). Si el mercado no está en Betano, se descarta y entra el siguiente.
- Foto: al MEJOR pick (el ⭐ Recomendada), agregarlo al cupón, escribir 200000 en el monto, captura con zoom (save_to_disk), vaciar el cupón y cerrar la pestaña. NUNCA tocar "Apuesta ahora"; si pide sesión, parar y avisar.
- Texto con el formato del 28-29/12 (msg 11 y 13): "🔥 LOS 3 MEJORES DE HOY · <DÍA> <dd/mm>", cada pick con hora, partido, liga, pick, cuota Betano y % del modelo, "⭐ Recomendada" en el primero, hora en que se tomaron las cuotas y "Probabilidades, no garantías. Juega con responsabilidad, +18."
- Publicar con `python publicar_foto.py <captura.png> <texto.txt>` y anotar los 3 en historial_picks.csv (origen canal, recomendada si, nota "canal privado msg N", hora_publicacion). El resultado lo publica el paso 9.

## Soñadora semanal (REGLA de Hoover 29/12)
- **30/12 (Hoover):** son DOS: "Soñadora entre semana" el LUNES (partidos del día) y "Soñadora de fin de semana" el VIERNES (partidos de viernes, sábado y domingo, carpeta <fecha>_finde con ventana hasta el domingo 23:59). Ya no va el sábado. Tareas de esta sesión: lunes 07:37 y viernes 07:37. Si ni con la regla suave sale la MINI, no se relaja más: se avisa y no se publica.
- Dos por semana en el canal privado: una el LUNES y una el SÁBADO (fin de semana), solo fútbol, solo entretenimiento, 0,1 u, nunca se apuesta.
- La arma la tarea de las 07:37 (lunes y sábado), después de esta vuelta: `SONADORA=1 SONADORA_DESDE=<UTC> python barrido.py $D`, sin patas de córners ni tarjetas mientras sigan en alerta, cuotas verificadas en la web de Betano, `publicar_texto.py`, anotada en historial_sonadora.csv.
- **REGLA de Hoover 01/01/2027:** en las soñadoras se pueden repetir mercados (sin tope de patas por tipo; `MINI max_por_clase` = 99). La regla principal es que cada pata sea lo más probable para que pueda pasar, con el modelo dándole buena probabilidad; sigue valiendo cambiar la pata si las herramientas se contradicen (S8). Córners y tarjetas siguen afuera mientras estén en alerta. Primera: fin de semana 01-03/01, 5 patas, cuota 10,48, msg 21.
- **REGLA de Hoover 31/12 (versión suave, REEMPLAZA a la estricta del 29/12 de abajo):** cuenta como aprobada la pata que pasa los filtros propios de la soñadora (S1-S6 de `filtros_sonadora` más F8-F10) y no tiene NINGUNA herramienta en contra (S8: ninguna de TRK, MCF, MCX, MKT con prob × cuota Bet365 < 0,93). Ya no hace falta `pasa` = True del barrido ni F4. Es el default de barrido.py; `SONADORA_REGLA=estricta` vuelve a la del 29/12. Lo demás igual: 0,1 u, entretenimiento, reglas por pata (todas las herramientas, historial, estilos, cuota mínima 1,25, sin córners/tarjetas en alerta, instancia en copas), nunca una pata elegida solo por p_pick/B2, sin apostar ni tocar la app. Motivo: desde el 24/12 el barrido no aprueba ninguna pata (con la estricta, 29-31/12 daban 0 patas; con la suave, 3, 11 y 2).
- (Reemplazada el 31/12) REGLA FIJA de Hoover 29/12: en las soñadoras solo entran patas que el barrido APRUEBA (`pasa` = True) y sin la alerta de herramientas en desacuerdo (`F4_acuerdo` = True: 3+ herramientas, la más baja ≥ 55 %, rango ≤ 12 pts). Nunca una pata elegida solo por p_pick/B2. Está en el código (`filtros_sonadora` de barrido.py). Si no se arma ni la MINI con patas aprobadas, se avisa y NO se publica. (Origen: Casa Pia menos 1,5 del 29/12: no pasaba, F4 en falso con modelo 75 % vs Monte Carlo 59-61 %, estilo "contradice"; terminó 2-2 con gol al 90'.)
- La soñadora del 29/12 (7 patas, msg 14) era SOLO PARA HOOVER: se borró del canal; su resultado se le cuenta a él, NO se publica.
- El paso 9 también publica "cómo nos fue" de la soñadora cuando terminan todas sus patas (respuesta al post, ✅/❌ por pata, GANADA/PERDIDA) y completa historial_sonadora.csv.

## Paso 9 (REGLA de Hoover 28/12): publicar "cómo nos fue" al terminar los picks del día
- Cuando termina el último partido de los picks publicados en el canal privado ese día:
  1. Confirmar cada marcador final: api-football (`sim_liquidar.faltantes`) y una segunda fuente si hay duda (365Scores/Flashscore). Decir cuál se usó.
  2. Publicar en el canal privado con `python publicar_texto.py <txt> <msg_id de los picks>`, como respuesta al post de los picks. Va cada pick con su marcador y ✅/❌, también los perdidos, el total del día y cómo salió el pick recomendado (el del cupón con 200.000).
  3. Poner `resultado` (1/0) en historial_picks.csv y anotar "resultado publicado msg N".
- No hace falta pedir el sí por cada post del canal privado. Nunca el canal público, nunca se apuesta y nunca se entra a Betano con cuenta.
