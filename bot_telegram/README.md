# Bot de Telegram de SportAI (parte 1)

Qué hace:
- `/hoy` (o escribirle "¿qué hay para hoy?"): los 3 picks de fútbol del día con más probabilidad según el modelo
  (uno por partido, cuota de 1,40 o más), con el % del modelo y la cuota de Betano, más el ⭐ recomendado (el de más
  valor: % del modelo × cuota − 1).
- `/historial`: aciertos, fallos y saldo en unidades de los picks registrados.
- `/start` o `/ayuda`: la lista de comandos.

Todavía no tiene pagos ni códigos premium (son las partes 2 y 3 del plan).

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

## 2. Correrlo en tu computadora

En PowerShell, desde la carpeta del backend:

```powershell
pip install -r bot_telegram/requirements.txt

# El token se carga solo en esta ventana (no queda guardado en ningún archivo):
$env:TELEGRAM_BOT_TOKEN = Read-Host "Token del bot"

# De dónde saca los picks: el backend de SportAI. Por defecto http://localhost:8000.
# Opción A: levantar el backend en otra ventana:  uvicorn main:app --port 8000
# Opción B: apuntar a uno que ya esté andando:
# $env:SPORTAI_API_URL = "https://<tu-backend>"

# (Opcional) Historial: un CSV con columnas partido, pick, cuota_tomada y resultado
# (1 gana, 0.5 medio gana, 0 devuelve, -0.5 medio pierde, -1 pierde; vacío = pendiente).
# $env:HISTORIAL_CSV = "C:\ruta\al\registro.csv"

python -m bot_telegram.bot
```

Mientras esa ventana esté abierta el bot responde. Buscalo en Telegram por su usuario y mandale `/hoy`.
Ctrl+C lo apaga.

Para que quede guardado el token entre sesiones (opcional, solo en tu usuario de Windows):
`[Environment]::SetEnvironmentVariable("TELEGRAM_BOT_TOKEN", "<token>", "User")` y abrir una ventana nueva.

## Notas

- Si el backend no responde, el bot contesta "No pude consultar el modelo ahora mismo" en vez de romperse.
- El registro del canal (`analista-futbol/picks_v2/registro_picks_v2.csv`) todavía no tiene columna `resultado`
  (los resultados se calculan con `medir_clv.py`): con ese archivo `/historial` muestra los picks como pendientes.
- Nada de esto está en vivo: corre solo en tu máquina mientras lo tengas abierto.
- Tests: `python -m pytest tests/test_bot_telegram.py -q` (no necesitan token ni red).
