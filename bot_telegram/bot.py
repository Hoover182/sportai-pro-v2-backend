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

BOGOTA = timezone(timedelta(hours=-5))
PIDE_HOY = re.compile(r"\b(hoy|picks?|qu[eé] hay)\b", re.I)
AYUDA = ("Hola 👋 Soy el bot de SportAI.\n\n"
         "/hoy: los 3 mejores picks de fútbol del día + el recomendado\n"
         "/historial: aciertos y fallos de los picks registrados\n"
         "/post: la apuesta recomendada del día y los resultados, fallos incluidos\n"
         "/activar CÓDIGO: activar tu acceso con un código\n"
         "/estado: hasta cuándo tenés acceso\n\n"
         "También podés escribirme \"¿qué hay para hoy?\".")

log = logging.getLogger("sportai-bot")


def texto_hoy() -> str:
    try:
        partidos = P.traer_partidos()
    except Exception as e:  # backend caido o sin red: se avisa, no se rompe el bot
        log.warning("no pude traer los partidos: %s", e)
        return "No pude consultar el modelo ahora mismo. Probá de nuevo en un rato."
    elegidos, recomendado = P.elegir(P.candidatos(partidos))
    return P.formato_hoy(elegidos, recomendado, datetime.now(BOGOTA).strftime("%d/%m"))


def texto_historial() -> str:
    return P.formato_historial(P.leer_historial())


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


async def _texto(update, context):
    if PIDE_HOY.search(update.message.text or ""):
        await _hoy(update, context)
    else:
        await update.message.reply_text(AYUDA)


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
    app.add_handler(CommandHandler(["start", "ayuda", "help"], _start))
    app.add_handler(CommandHandler("hoy", _hoy))
    app.add_handler(CommandHandler("historial", _historial))
    app.add_handler(CommandHandler("activar", _activar))
    app.add_handler(CommandHandler("estado", _estado))
    app.add_handler(CommandHandler("post", _post))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, _texto))
    log.info("Bot andando. Ctrl+C para cortar.")
    app.run_polling()


if __name__ == "__main__":
    main()
