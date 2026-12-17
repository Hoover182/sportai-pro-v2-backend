"""Bot de Telegram de SportAI (parte 1: /hoy y /historial).

Uso local:  python -m bot_telegram.bot      (desde la raiz del backend)
Variables:  TELEGRAM_BOT_TOKEN (obligatoria), SPORTAI_API_URL, HISTORIAL_CSV (opcionales). Ver README.md.
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
from datetime import datetime, timedelta, timezone

from bot_telegram import picks as P

BOGOTA = timezone(timedelta(hours=-5))
PIDE_HOY = re.compile(r"\b(hoy|picks?|qu[eé] hay)\b", re.I)
AYUDA = ("Hola 👋 Soy el bot de SportAI.\n\n"
         "/hoy: los 3 mejores picks de fútbol del día + el recomendado\n"
         "/historial: aciertos y fallos de los picks registrados\n\n"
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


async def _texto(update, context):
    if PIDE_HOY.search(update.message.text or ""):
        await _hoy(update, context)
    else:
        await update.message.reply_text(AYUDA)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # no loguear las URLs (llevan el token)
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Falta la variable TELEGRAM_BOT_TOKEN (ver bot_telegram/README.md).")
    from telegram.ext import Application, CommandHandler, MessageHandler, filters

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler(["start", "ayuda", "help"], _start))
    app.add_handler(CommandHandler("hoy", _hoy))
    app.add_handler(CommandHandler("historial", _historial))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, _texto))
    log.info("Bot andando. Ctrl+C para cortar.")
    app.run_polling()


if __name__ == "__main__":
    main()
