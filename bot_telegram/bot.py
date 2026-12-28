"""Bot de Telegram de SportAI (parte 1: /hoy y /historial; parte 2: /activar, /estado y /post).

Uso local:  python -m bot_telegram.bot      (desde la raiz del backend)
Variables:  TELEGRAM_BOT_TOKEN (obligatoria), SPORTAI_API_URL, HISTORIAL_CSV (opcionales). Ver README.md.
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
from datetime import datetime, timedelta, timezone

from bot_telegram import canal as C
from bot_telegram import codigos as K
from bot_telegram import picks as P
from bot_telegram import probables as Q

BOGOTA = timezone(timedelta(hours=-5))
PIDE_HOY = re.compile(r"\b(hoy|picks?|qu[eé] hay)\b", re.I)
AYUDA = ("Hola 👋 Soy el bot de SportAI.\n\n"
         "/hoy: los picks más probables de fútbol del día\n"
         "/historial: aciertos y fallos de los picks registrados\n"
         "/post: la apuesta recomendada del día y los resultados, fallos incluidos\n"
         "/activar CÓDIGO: activar tu acceso con un código\n"
         "/estado: hasta cuándo tenés acceso\n\n"
         "También podés escribirme \"¿qué hay para hoy?\" o un partido: \"¿Porto vs Nacional?\".")

log = logging.getLogger("sportai-bot")


def texto_hoy() -> str:
    try:  # 28/12: lo mas probable de la vuelta diaria (picks_probables.csv); si no hay, el /hoy viejo
        t = Q.texto_hoy()
        if not t.startswith("Todavía no hay"):
            return t
    except Exception as e:
        log.warning("picks_probables no disponible: %s", e)
    try:
        partidos = P.traer_partidos()
    except Exception as e:  # backend caido o sin red: se avisa, no se rompe el bot
        log.warning("no pude traer los partidos: %s", e)
        return "No pude consultar el modelo ahora mismo. Probá de nuevo en un rato."
    elegidos, recomendado = P.elegir(P.candidatos(partidos))
    return P.formato_hoy(elegidos, recomendado, datetime.now(BOGOTA).strftime("%d/%m"))


def texto_historial() -> str:
    filas = Q.historial_real()
    return P.formato_historial(filas if filas else P.leer_historial())


async def _start(update, context):
    await update.message.reply_text(AYUDA)


async def _hoy(update, context):
    await update.message.reply_text(await asyncio.to_thread(texto_hoy))


async def _historial(update, context):
    await update.message.reply_text(await asyncio.to_thread(texto_historial))


def texto_activar(usuario_id, args) -> str:
    if not args:
        return "Mandame el código así: /activar ABCDE-12345"
    return K.activar(usuario_id, " ".join(args))[1]


def texto_post() -> str:
    try:
        return C.post(datetime.now(BOGOTA).strftime("%Y-%m-%d"))
    except Exception as e:
        log.warning("no pude armar el post: %s", e)
        return "No pude armar el post ahora mismo."


async def _activar(update, context):
    await update.message.reply_text(texto_activar(update.effective_user.id, context.args))


async def _estado(update, context):
    await update.message.reply_text(K.estado(update.effective_user.id))


async def _post(update, context):
    await update.message.reply_text(await asyncio.to_thread(texto_post))


def texto_libre(t: str) -> str:
    if PIDE_HOY.search(t or ""):
        return texto_hoy()
    try:
        r = Q.texto_partido(t or "")
    except Exception as e:
        log.warning("no pude buscar el partido: %s", e); r = None
    return r or ("No encontré ese partido en el análisis de hoy.\n\n" + AYUDA)


async def _texto(update, context):
    await update.message.reply_text(await asyncio.to_thread(texto_libre, update.message.text or ""))


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # no loguear las URLs (llevan el token)
    from bot_telegram import entorno
    entorno.cargar()
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Falta la variable TELEGRAM_BOT_TOKEN (ver bot_telegram/README.md).")
    from telegram.ext import Application, CommandHandler, MessageHandler, filters

    app = Application.builder().token(token).build()
    priv = filters.ChatType.PRIVATE & filters.UpdateType.MESSAGE  # nunca contesta en el canal ni en grupos
    app.add_handler(CommandHandler(["start", "ayuda", "help"], _start, filters=priv))
    app.add_handler(CommandHandler("hoy", _hoy, filters=priv))
    app.add_handler(CommandHandler("historial", _historial, filters=priv))
    app.add_handler(CommandHandler("activar", _activar, filters=priv))
    app.add_handler(CommandHandler("estado", _estado, filters=priv))
    app.add_handler(CommandHandler("post", _post, filters=priv))
    app.add_handler(MessageHandler(priv & filters.TEXT & ~filters.COMMAND, _texto))
    log.info("Bot andando. Ctrl+C para cortar.")
    asyncio.set_event_loop(asyncio.new_event_loop())  # Python 3.14 ya no crea el loop solo (run_polling lo pide)
    app.run_polling()


if __name__ == "__main__":
    main()
