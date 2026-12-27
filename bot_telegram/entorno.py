"""Carga bot_telegram/.env (si existe) a las variables de entorno, sin pisar las que ya estan puestas.
El .env nunca va al repo (.gitignore). Formato: NOMBRE=valor, una por linea; # para comentarios."""
import os

RUTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def cargar(ruta: str = RUTA) -> None:
    if not os.path.exists(ruta):
        return
    with open(ruta, encoding="utf-8-sig") as f:
        for linea in f:
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            k, v = linea.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
