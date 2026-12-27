"""Codigos de acceso premium, manuales (parte 2 del bot).

Nada se vende dentro del bot: el cobro va a ir por Wompi en una pagina propia (mas adelante). Mientras tanto Hoover
genera codigos a mano y los entrega; el usuario los canjea con /activar CODIGO.

- Los codigos se guardan solo como hash SHA-256 (si alguien lee el archivo, no puede canjearlos).
- Cada codigo sirve una sola vez y da N dias de acceso desde que se canjea (si ya tenia acceso, se suman).
- Estado en bot_telegram/_estado/codigos.json (fuera del repo, ver .gitignore). Ruta cambiable con BOT_ESTADO_DIR.

Generar codigos (lo hace Hoover en su PC):
    python -m bot_telegram.codigos nuevo --dias 30 --n 5
Ver estado:
    python -m bot_telegram.codigos lista
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import threading
from datetime import datetime, timedelta, timezone

ALFABETO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0/O ni 1/I para no confundir al tipear
LARGO = 10
_lock = threading.Lock()


def _dir() -> str:
    return os.environ.get("BOT_ESTADO_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "_estado")


def _ruta() -> str:
    return os.path.join(_dir(), "codigos.json")


def _leer() -> dict:
    try:
        with open(_ruta(), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"codigos": {}, "usuarios": {}}


def _guardar(d: dict) -> None:
    os.makedirs(_dir(), exist_ok=True)
    tmp = _ruta() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _ruta())


def normalizar(codigo: str) -> str:
    return "".join(c for c in str(codigo).upper() if c.isalnum())


def _hash(codigo: str) -> str:
    return hashlib.sha256(normalizar(codigo).encode()).hexdigest()


def nuevos(n: int, dias: int, nota: str = "") -> list[str]:
    """Crea n codigos de `dias` dias. Devuelve los codigos en claro (solo esta vez: despues queda el hash)."""
    if n < 1 or dias < 1:
        raise ValueError("n y dias tienen que ser >= 1")
    out = []
    with _lock:
        d = _leer()
        for _ in range(n):
            c = "".join(secrets.choice(ALFABETO) for _ in range(LARGO))
            d["codigos"][_hash(c)] = {"dias": dias, "creado": _ahora().isoformat(), "nota": nota,
                                      "usado_por": None, "usado_el": None}
            out.append(f"{c[:5]}-{c[5:]}")
        _guardar(d)
    return out


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def activar(usuario_id: int | str, codigo: str, ahora: datetime | None = None) -> tuple[bool, str]:
    """Canjea un codigo. Devuelve (ok, mensaje para el usuario)."""
    ahora = ahora or _ahora()
    if len(normalizar(codigo)) != LARGO:
        return False, "Ese código no tiene el formato correcto. Escribilo así: /activar ABCDE-12345"
    h, uid = _hash(codigo), str(usuario_id)
    with _lock:
        d = _leer()
        c = d["codigos"].get(h)
        if c is None:
            return False, "Ese código no existe. Revisalo y probá de nuevo."
        if c["usado_por"] is not None:
            return False, "Ese código ya fue usado."
        hasta_prev = _vence(d, uid)
        base = hasta_prev if hasta_prev and hasta_prev > ahora else ahora
        hasta = base + timedelta(days=int(c["dias"]))
        c["usado_por"], c["usado_el"] = uid, ahora.isoformat()
        d["usuarios"][uid] = {"hasta": hasta.isoformat()}
        _guardar(d)
    return True, f"✅ Acceso activado hasta el {hasta.astimezone(timezone(timedelta(hours=-5))):%d/%m/%Y}."


def _vence(d: dict, uid: str) -> datetime | None:
    u = d["usuarios"].get(uid)
    return datetime.fromisoformat(u["hasta"]) if u else None


def vence(usuario_id: int | str) -> datetime | None:
    return _vence(_leer(), str(usuario_id))


def es_premium(usuario_id: int | str, ahora: datetime | None = None) -> bool:
    v = vence(usuario_id)
    return bool(v and v > (ahora or _ahora()))


def estado(usuario_id: int | str, ahora: datetime | None = None) -> str:
    v = vence(usuario_id)
    if v and v > (ahora or _ahora()):
        return f"Tenés acceso activo hasta el {v.astimezone(timezone(timedelta(hours=-5))):%d/%m/%Y}."
    if v:
        return "Tu acceso venció. Si tenés un código nuevo: /activar CÓDIGO"
    return "No tenés acceso activo. Si tenés un código: /activar CÓDIGO"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Codigos de acceso del bot (manuales)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("nuevo")
    a.add_argument("--dias", type=int, default=30)
    a.add_argument("--n", type=int, default=1)
    a.add_argument("--nota", default="")
    sub.add_parser("lista")
    x = ap.parse_args(argv)
    if x.cmd == "nuevo":
        print(f"{x.n} código(s) de {x.dias} días (se muestran UNA sola vez, guardalos):")
        for c in nuevos(x.n, x.dias, x.nota):
            print(" ", c)
    else:
        d = _leer()
        usados = sum(1 for c in d["codigos"].values() if c["usado_por"])
        print(f"códigos: {len(d['codigos'])} ({usados} usados); usuarios con acceso: "
              f"{sum(1 for u in d['usuarios'] if es_premium(u))}")


if __name__ == "__main__":
    main()
