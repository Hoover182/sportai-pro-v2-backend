# Rechequeo del día de partido: finde 26-28/12/2026 (Hoover, 24/12)

Plan aprobado por Hoover el 24/12:
- este finde **no se publican córners**;
- Marítimo-Braga y Leuven-Westerlo quedan en el registro como retirados (no publicados);
- el día de cada partido se vuelve a mirar todo y, si nada pasa, el post dice "Hoy no hay pick con valor".

Responder en español rioplatense. Nada a main ni a la app sin el sí de Hoover. No se apuesta nada.

1. **Carpeta:** D = `analisis_probabilidades/<fecha>_finde_dia` (absoluta).
   - Partidos de ese día en Bogotá, de 05:00 UTC a 05:00 UTC del día siguiente.
   - Ligas con historial: Premier League (39), Bélgica (144), Egipto (233), Portugal (94) y la segunda de Arabia (308).
   - La lista sale de `/fixtures?date=` y se suma al CSV del analista igual que en `2026-12-26_finde`. El script es `scratchpad/finde/aumentar.py`; si se perdió, rehacerlo.
2. **Pipeline con `CASA=Betano`:**
   - `bajar_cuotas` → `analisis_completo_casa` → `rank` → `bajas_todas` → `dossier` → `tiros_equipo` → `remates_bet365` → `barrido`;
   - **Árbitros por API, siempre** (pedido de Hoover 24/12): `python arbitros_dia.py $D $AN/futbol_partidos.csv`. Baja `fixture.referee` de api-football para todos los partidos de D, guarda `arbitros_api.json` y da, por partido, el árbitro con sus tarjetas por partido en 12 meses contra la media de la liga, o "sin árbitro en la API". En el informe va la lista por partido; nunca decir "no hay árbitros" sin haberlo bajado. Tarjetas sigue F3 = NO USAR: el árbitro se informa, no habilita picks de tarjetas.
   - **Plan de api-football (25/12):** el Pro venció y la cuenta quedó en **Free**: 100 pedidos por día (se reinicia 00:00 UTC), 10 por minuto, sin parámetro `ids`. Python/requests recibe SSLEOFError del servidor, así que los scripts piden con curl vía `apif.py` (bajar_cuotas, bajas_todas, arbitros_dia, sim_liquidar).
     - Costo aprox.: 1 (status) + 1 por día de partidos + 2 por partido (cuotas y bajas) + 1 por día (árbitros). Mirar `usados hoy` que imprime bajar_cuotas.
     - Si no alcanzan los pedidos para todos los partidos del día, priorizar Premier y Portugal, decirlo en el informe y no inventar lo que falte.
3. **Córners en ALERTA** (`historial.ALERTA_MANUAL`): no se publican aunque pasen.
   - Mirar tarjetas (F3 = NO USAR: solo informar), remates contra Bet365, jugadores (`jugadores_tiros.py`), goles por equipo y hándicap.
   - Regla Pinnacle: en 1X2, goles 2,5 y ambos marcan, solo si Betano paga más que Pinnacle justo **en su línea directa**. Si es `pinnacle_marcador` y existe el total por equipo directo, mandar con ese (caso Porto-Nacional).
   - Cuota mínima 1,50.
4. **Si algo pasa todo:**
   - tabla por pick en `backend/reports/picks_<fecha>_dia.md`;
   - captura de la cuota en Betano (betano.co, con Chrome);
   - registrar en `historial_picks.csv` con `hora_publicacion` (hora de Bogotá) y `stake_u`;
   - `python plantillas.py dia <fecha>`.
5. **Si nada pasa:** post "Hoy no hay pick con valor" (`plantillas.py dia`).
6. **Aviso a Hoover:** `python ~/.claude/ping.py "[backend] ..."` y SendUserFile.
   - El canal no tiene credenciales en la PC: **no publicar**, dejar el texto listo.
