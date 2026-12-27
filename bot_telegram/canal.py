"""Post del canal (parte 2 del bot): UNA apuesta recomendada con cuota Betano, stake y % del modelo, y debajo los
resultados de lo publicado, fallos incluidos.

Fuente: el registro unico de picks (analisis_probabilidades/registro_picks.csv, lo arma registro_unico.py).
Ruta cambiable con REGISTRO_PICKS. Columnas usadas: fecha, partido, pick, casa, cuota_tomada, prob_modelo, stake_u,
publicado, recomendada, resultado (1 gana, 0 pierde, 0.5 devolucion; vacio = pendiente), ganancia_u, nota.

Uso:
    python -m bot_telegram.canal 2026-12-26            # imprime el post, no manda nada
    python -m bot_telegram.canal 2026-12-26 --enviar   # lo manda al canal (TELEGRAM_BOT_TOKEN y CANAL_CHAT_ID)
El canal es privado (solo Hoover) mientras no se decida otra cosa.
"""
from __future__ import annotations

import argparse
import csv
import os
from datetime import date

PIE = "Probabilidades, no garantías. Solo mayores de 18. Jugá con responsabilidad."
RUTA_DEF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "analisis_probabilidades",
                        "registro_picks.csv")


def _f(x) -> float | None:
    try:
        v = float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def _si(x) -> bool:
    return str(x).strip().lower() in ("true", "1", "si", "sí", "yes")


def _num(x: float, dec: int = 2) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


def leer(ruta: str | None = None) -> list[dict]:
    ruta = ruta or os.environ.get("REGISTRO_PICKS") or RUTA_DEF
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def retirado(fila: dict) -> bool:
    return "RETIRADO" in str(fila.get("nota", "")).upper()


def pick_del_dia(filas: list[dict], fecha: str) -> dict | None:
    """La apuesta recomendada del dia: publicada o recomendada, no retirada, con cuota. Si hay varias, la marcada
    como recomendada y despues la de mas valor (prob x cuota - 1)."""
    cand = [f for f in filas if f.get("fecha") == fecha and not retirado(f) and _f(f.get("cuota_tomada"))
            and (_si(f.get("publicado")) or _si(f.get("recomendada")))]
    if not cand:
        return None

    def clave(f):
        p, c = _f(f.get("prob_modelo")), _f(f.get("cuota_tomada"))
        return (_si(f.get("recomendada")), (p / 100 * c - 1) if p and c else -9)
    return max(cand, key=clave)


def resultados(filas: list[dict], hasta: str | None = None) -> list[dict]:
    """Picks publicados con resultado (antes de `hasta`, si se da), en orden de fecha. Ganados y perdidos."""
    out = [f for f in filas if _si(f.get("publicado")) and _f(f.get("resultado")) is not None
           and (hasta is None or f.get("fecha", "") < hasta)]
    return sorted(out, key=lambda f: f.get("fecha", ""))


def _ganancia(f: dict) -> float:
    g = _f(f.get("ganancia_u"))
    if g is not None:
        return g
    r, c, s = _f(f.get("resultado")), _f(f.get("cuota_tomada")) or 0, _f(f.get("stake_u")) or 1
    return s * (c - 1) if r == 1 else 0.0 if r == 0.5 else -s


def formato_post(pick: dict | None, liquidados: list[dict], fecha: str, ultimos: int = 8) -> str:
    dd = date.fromisoformat(fecha).strftime("%d/%m")
    t = [f"⚽ SportAI Picks | {dd}", ""]
    if pick is None:
        t += ["Hoy no hay pick con valor: nada pasó todos los filtros.", "No apostar también es una decisión.", ""]
    else:
        casa = pick.get("casa") or "Betano"
        cuota = f"Cuota {casa} {_num(_f(pick['cuota_tomada']))}"
        if casa.lower() != "betano":
            cuota += " (no es Betano: verificá la cuota)"
        prob = _f(pick.get("prob_modelo"))
        stake = _f(pick.get("stake_u")) or 1
        t += ["⭐ Apuesta recomendada", f"{pick.get('partido', '')}", f"👉 {pick.get('pick', '')}",
              f"{cuota} · Stake {_num(stake, 1).rstrip('0').rstrip(',')} u · Modelo {_num(prob, 1) + ' %' if prob else 's/d'}",
              "Verificá la cuota antes de apostar.", ""]
    if liquidados:
        g = sum(1 for f in liquidados if _f(f["resultado"]) == 1)
        p = sum(1 for f in liquidados if _f(f["resultado"]) == 0)
        u = sum(_ganancia(f) for f in liquidados)
        t += [f"📒 Resultados publicados: {g} ✅ · {p} ❌ · saldo {'+' if u >= 0 else ''}{_num(u)} u", ""]
        t.append(f"Últimos {min(ultimos, len(liquidados))} (también los fallos):")
        for f in liquidados[-ultimos:]:
            r = _f(f["resultado"])
            marca = "✅" if r == 1 else "❌" if r == 0 else "↩️"
            t.append(f"{marca} {f.get('partido', '')}: {f.get('pick', '')} @{_num(_f(f.get('cuota_tomada')) or 0)}")
        t.append("")
    t.append(PIE)
    return "\n".join(t)


def post(fecha: str, filas: list[dict] | None = None) -> str:
    filas = leer() if filas is None else filas
    return formato_post(pick_del_dia(filas, fecha), resultados(filas, hasta=fecha), fecha)


def enviar(texto: str, post_fn=None) -> int:
    """Manda el texto al canal con la API de Telegram. Token y chat solo de variables de entorno."""
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("CANAL_CHAT_ID")
    if not token or not chat:
        raise SystemExit("Faltan TELEGRAM_BOT_TOKEN y/o CANAL_CHAT_ID (ver bot_telegram/README.md).")
    if post_fn is None:
        import requests
        post_fn = requests.post
    r = post_fn(f"https://api.telegram.org/bot{token}/sendMessage", data={"chat_id": chat, "text": texto}, timeout=30)
    j = r.json()
    if not j.get("ok"):
        raise SystemExit(f"Telegram no aceptó el mensaje: {j.get('description', 'sin detalle')}")
    return j["result"]["message_id"]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Post del canal de SportAI Picks")
    ap.add_argument("fecha", help="YYYY-MM-DD")
    ap.add_argument("--enviar", action="store_true", help="mandarlo al canal (si no, solo se imprime)")
    x = ap.parse_args(argv)
    from bot_telegram import entorno
    entorno.cargar()
    texto = post(x.fecha)
    print(texto)
    if x.enviar:
        print("\nenviado, message_id", enviar(texto))


if __name__ == "__main__":
    main()
