# Bot de Telegram de SportAI (partes 1 y 2)

Qué hace:
- `/hoy` (o escribirle "¿qué hay para hoy?"): los 3 picks de fútbol con más probabilidad según el modelo, de los
  partidos que todavía no empezaron hoy (si hoy ya se jugó todo, los de mañana). Uno por partido, con el % del modelo
  y la cuota (Betano primero; si Betano todavía no cotiza ese partido, la otra casa y se aclara), más el ⭐
  recomendado (el de más valor: % del modelo × cuota − 1).
  Reglas del canal: sin copas, modelo ≥ 55 %, cuota entre 1,40 y 3,50, valor ≤ 10 % (más es sospecha) y sin tiros
  totales (Betano no los ofrece). Si un pick no tiene cuota en los datos dice "cuota sin confirmar", y solo entra si
  el modelo le da 71,4 % o menos (si no, su cuota quedaría debajo de 1,40).
- `/historial`: aciertos, fallos y saldo en unidades de los picks publicados en el canal (registro de
  `analista-futbol/picks_v2`), liquidados con los resultados de los datos del día.
- `/start` o `/ayuda`: la lista de comandos.

Parte 2 (25/12/2026):
- `/activar CÓDIGO`: activa el acceso con un código manual (cada código sirve una vez y da N días; si ya tenía
  acceso, se suman). **Nada se vende dentro del bot**: el cobro va a ir por Wompi en una página propia, más adelante.
- `/estado`: hasta cuándo tiene acceso.
- `/post`: el post del canal del día: UNA apuesta recomendada (cuota Betano, stake, % del modelo) y debajo los
  resultados publicados, **fallos incluidos**. Si no hay pick: "Hoy no hay pick con valor".
  Sale del registro único (`analisis_probabilidades/registro_picks.csv`; otra ruta con `REGISTRO_PICKS`).
  Los picks marcados RETIRADO no salen.

Por ahora el acceso no cambia lo que muestra el bot: qué queda para quien tiene código se decide después.


## 1. Crear el bot (una sola vez, lo hacés vos)

1. En Telegram, abrí **@BotFather** y mandale `/newbot`.
2. Elegí un nombre (por ejemplo "SportAI Picks") y un usuario que termine en `bot` (por ejemplo `sportai_picks_bot`).
3. BotFather te da un **token** (algo como `123456:ABC...`). Es la llave del bot: **no se la pases a nadie, tampoco a
   Claude ni a ningún chat**. Si se filtra, en BotFather `/revoke` te da uno nuevo.
4. (Opcional) `/setcommands` en BotFather y pegá:
   ```
   hoy - Picks del día
   historial - Aciertos y fallos
   ayuda - Comandos
   ```

   Para la parte 2 sumá también:
   ```
   post - Apuesta del día y resultados
   activar - Activar acceso con un código
   estado - Hasta cuándo tenés acceso
   ```
5. **Para que el bot publique en el canal** (opcional): en Telegram, agregá el bot como **administrador** del canal
   privado con permiso de publicar. Mandá cualquier mensaje al canal y abrí en el navegador
   `https://api.telegram.org/bot<TOKEN>/getUpdates` (en tu PC, no lo pegues en ningún chat): el número que empieza
   con `-100...` en `"chat":{"id":...}` es el `CANAL_CHAT_ID`.

## 2. Correrlo en tu computadora

En PowerShell, desde la carpeta de esta rama (`C:\Users\hoove\sportai-pro-v2\wt-telegram-bot`):

```powershell
pip install -r bot_telegram/requirements.txt

# El token se carga solo en esta ventana (no queda guardado en ningún archivo):
$env:TELEGRAM_BOT_TOKEN = Read-Host "Token del bot"

python -m bot_telegram.bot
```

O con archivo: creá `bot_telegram\.env` (está en `.gitignore`, nunca va al repo) con estas líneas y el bot lo lee solo:
```
TELEGRAM_BOT_TOKEN=el-token-que-te-dio-BotFather
CANAL_CHAT_ID=-100xxxxxxxxxx
```

Códigos de acceso (en tu PC; se muestran una sola vez y se guardan solo como hash en `bot_telegram\_estado\`):
```powershell
python -m bot_telegram.codigos nuevo --dias 30 --n 5
python -m bot_telegram.codigos lista
```

Post del canal:
```powershell
python -m bot_telegram.canal 2026-12-28            # solo lo muestra
python -m bot_telegram.canal 2026-12-28 --enviar   # lo publica en el canal (TELEGRAM_BOT_TOKEN y CANAL_CHAT_ID)
```

No hace falta prender el backend: el bot baja solo los datos del día de `analista-futbol` (la descarga diaria de
GitHub, sin clave) cada 6 horas, los deja en `app/services/` y corre el modelo ahí mismo. Para forzar la bajada:
`python -m bot_telegram.datos`. La primera respuesta de `/hoy` tarda un poco (calcula todos los partidos).

Opcional:
- `$env:SPORTAI_API_URL = "https://<backend>"`: pedirle los picks a un backend andando en vez de calcularlos local.
- `$env:HISTORIAL_CSV = "C:\ruta\registro.csv"`: otro historial (columnas partido, pick, cuota_tomada y resultado:
  1 gana, 0.5 medio gana, 0 devuelve, -0.5 medio pierde, -1 pierde; vacío = pendiente).

Mientras esa ventana esté abierta el bot responde. Buscalo en Telegram por su usuario y mandale `/hoy`.
Ctrl+C lo apaga.

Para que quede guardado el token entre sesiones (opcional, solo en tu usuario de Windows):
`[Environment]::SetEnvironmentVariable("TELEGRAM_BOT_TOKEN", "<token>", "User")` y abrir una ventana nueva.

## Notas

- Si no puede bajar los datos o calcular, el bot contesta "No pude consultar el modelo ahora mismo" en vez de romperse.
- Los datos bajados pisan `app/services/futbol_partidos.csv` y los cachés de cuotas, ligas e ids **solo en esta
  carpeta**: no los commitees (son los mismos que traen los PR de sync).
- `liquidar_v2.py` es una copia del liquidador del canal (`analista-futbol/picks_v2/liquidar.py`).
- Nada de esto está en vivo: corre solo en tu máquina mientras lo tengas abierto.
- Tests: `python -m pytest tests/test_bot_telegram.py -q` (no necesitan token ni red).
