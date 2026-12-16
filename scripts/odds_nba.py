"""Colector diario de lineas NBA de jugadores desde The Odds API v4 (plan gratis).

La clave sale SOLO de la variable de entorno ODDS_API_KEY (en Windows tambien se
lee la variable de usuario del registro). Nunca se imprime ni se guarda.

Uso (desde backend/):
  python scripts/odds_nba.py            # snapshot del dia (respeta el presupuesto)
  python scripts/odds_nba.py --dry-run  # muestra que pediria y cuanto costaria, sin gastar

Costo (doc oficial v4): /events = 0 creditos; /events/{id}/odds = mercados
devueltos x regiones. Plan gratis = 500 creditos/mes. Presupuesto por defecto:
3 mercados validados x 1 region x 5 partidos = 15 creditos/dia, mas 3 creditos/dia de
ganador/handicap/total de TODOS los partidos (nba_odds/equipo/) = 18/dia (~540/mes: el
freno por reserva corta antes; si falta, se sacan partidos de jugador, no los de equipo).
  python scripts/odds_nba.py --solo-equipo   # solo el snapshot de equipo

Guarda app/services/nba_odds/AAAA-MM-DD.csv: una fila por casa, mercado y jugador,
con la linea y las cuotas decimales del over y del under.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import requests

BASE = "https://api.the-odds-api.com/v4"
SPORT = "basketball_nba"
# Mercados que pasaron la calibracion v2 (PREREGISTRO_calibracion_v2.md)
MERCADOS = {
    "player_points_rebounds_assists": "PRA",
    "player_points_assists": "P+A",
    "player_rebounds_assists": "R+A",
}
REGIONES = "us"
MAX_PARTIDOS_DIA = 5
RESERVA = 10            # creditos que nunca se gastan (margen para errores)
AQUI = os.path.dirname(os.path.abspath(__file__))
DIR_SALIDA = os.path.join(AQUI, "..", "app", "services", "nba_odds")
ESTADO = os.path.join(DIR_SALIDA, "_uso.json")
COLUMNAS = ["fecha_snapshot", "event_id", "commence_time", "local", "visitante", "casa", "mercado",
            "jugador", "linea", "over", "under", "last_update"]


class SinClave(RuntimeError):
    pass


def leer_clave() -> str:
    clave = os.environ.get("ODDS_API_KEY", "").strip()
    if not clave and sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                clave = str(winreg.QueryValueEx(k, "ODDS_API_KEY")[0]).strip()
        except OSError:
            clave = ""
    if not clave:
        raise SinClave("Falta la variable de entorno ODDS_API_KEY")
    return clave


def pedir(ruta: str, params: dict, clave: str, http=requests):
    r = http.get(f"{BASE}{ruta}", params={**params, "apiKey": clave}, timeout=30)
    uso = {h: r.headers.get(h) for h in ("x-requests-remaining", "x-requests-used", "x-requests-last")}
    if r.status_code != 200:
        # El mensaje de error de la API no trae la clave; igual no se imprime la URL.
        raise RuntimeError(f"The Odds API respondio {r.status_code} en {ruta}: {r.text[:200]}")
    return r.json(), uso


def partidos_del_dia(eventos: list, ahora: datetime, horas: int = 30) -> list:
    """Partidos que empiezan entre ahora y las proximas `horas`, ordenados por hora."""
    hasta = ahora + timedelta(hours=horas)
    sel = [e for e in eventos
           if ahora <= datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")) <= hasta]
    return sorted(sel, key=lambda e: e["commence_time"])


def filas_de_evento(ev: dict, fecha_snapshot: str) -> list[dict]:
    filas = {}
    for casa in ev.get("bookmakers", []):
        for mk in casa.get("markets", []):
            if mk["key"] not in MERCADOS:
                continue
            for o in mk.get("outcomes", []):
                clave = (casa["key"], mk["key"], o.get("description"), o.get("point"))
                f = filas.setdefault(clave, dict(
                    fecha_snapshot=fecha_snapshot, event_id=ev["id"], commence_time=ev["commence_time"],
                    local=ev["home_team"], visitante=ev["away_team"], casa=casa["key"], mercado=MERCADOS[mk["key"]],
                    jugador=o.get("description"), linea=o.get("point"), over=None, under=None,
                    last_update=mk.get("last_update")))
                if o.get("name") == "Over":
                    f["over"] = o.get("price")
                elif o.get("name") == "Under":
                    f["under"] = o.get("price")
    return list(filas.values())


def leer_estado() -> dict:
    try:
        with open(ESTADO, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def guardar_estado(estado: dict):
    os.makedirs(DIR_SALIDA, exist_ok=True)
    with open(ESTADO, "w", encoding="utf-8") as f:
        json.dump(estado, f, indent=2)


def snapshot(clave: str, ahora: datetime | None = None, http=requests, dry_run=False, log=print) -> str | None:
    ahora = ahora or datetime.now(timezone.utc)
    hoy = ahora.date().isoformat()
    estado = leer_estado()
    if estado.get("ultimo_snapshot") == hoy and not dry_run:
        log(f"Ya hay snapshot de {hoy}: no se gasta de nuevo.")
        return None
    eventos, uso = pedir(f"/sports/{SPORT}/events", {"dateFormat": "iso"}, clave, http)
    sel = partidos_del_dia(eventos, ahora)[:MAX_PARTIDOS_DIA]
    costo_max = len(MERCADOS) * len(REGIONES.split(",")) * len(sel)
    restantes = int(uso["x-requests-remaining"]) if uso.get("x-requests-remaining") else None
    log(f"{len(eventos)} partidos en la API, {len(sel)} elegidos; costo maximo {costo_max} creditos; "
        f"quedan {restantes if restantes is not None else '?'}")
    if dry_run:
        for e in sel:
            log(f"  {e['commence_time']}  {e['away_team']} @ {e['home_team']}")
        return None
    filas = []
    for e in sel:
        costo_ev = len(MERCADOS) * len(REGIONES.split(","))
        if restantes is not None and restantes - costo_ev < RESERVA:
            log(f"Freno: quedan {restantes} creditos y el partido cuesta hasta {costo_ev} (reserva {RESERVA}).")
            break
        ev, uso = pedir(f"/sports/{SPORT}/events/{e['id']}/odds",
                        {"regions": REGIONES, "markets": ",".join(MERCADOS), "oddsFormat": "decimal",
                         "dateFormat": "iso"}, clave, http)
        if uso.get("x-requests-remaining"):
            restantes = int(uso["x-requests-remaining"])
        filas += filas_de_evento(ev, ahora.isoformat(timespec="seconds"))
        log(f"  {e['away_team']} @ {e['home_team']}: costo {uso.get('x-requests-last')}, quedan {restantes}")
    os.makedirs(DIR_SALIDA, exist_ok=True)
    salida = os.path.join(DIR_SALIDA, f"{hoy}.csv")
    with open(salida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)
    estado.update(ultimo_snapshot=hoy, creditos_restantes=restantes, filas=len(filas))
    guardar_estado(estado)
    log(f"Guardado {salida} ({len(filas)} lineas).")
    return salida


MERCADOS_EQUIPO = {"h2h": "ganador", "spreads": "handicap", "totals": "total"}
DIR_EQUIPO = os.path.join(DIR_SALIDA, "equipo")
COLUMNAS_EQUIPO = ["fecha_snapshot", "event_id", "commence_time", "local", "visitante", "casa", "mercado",
                   "lado", "linea", "cuota", "last_update"]


def filas_equipo(eventos: list, fecha_snapshot: str) -> list[dict]:
    filas = []
    for ev in eventos:
        for casa in ev.get("bookmakers", []):
            for mk in casa.get("markets", []):
                if mk["key"] not in MERCADOS_EQUIPO:
                    continue
                for o in mk.get("outcomes", []):
                    filas.append(dict(fecha_snapshot=fecha_snapshot, event_id=ev["id"], commence_time=ev["commence_time"],
                                      local=ev["home_team"], visitante=ev["away_team"], casa=casa["key"],
                                      mercado=MERCADOS_EQUIPO[mk["key"]], lado=o.get("name"), linea=o.get("point"),
                                      cuota=o.get("price"), last_update=mk.get("last_update")))
    return filas


def snapshot_equipo(clave: str, ahora: datetime | None = None, http=requests, log=print, horas: int = 30) -> str | None:
    """Ganador, handicap y total de TODOS los partidos de las proximas `horas` en una sola llamada.

    /sports/{sport}/odds cobra mercados x regiones (3 creditos), sin importar cuantos partidos devuelva.
    """
    ahora = ahora or datetime.now(timezone.utc)
    hoy = ahora.date().isoformat()
    estado = leer_estado()
    if estado.get("ultimo_snapshot_equipo") == hoy:
        log(f"Ya hay snapshot de equipo de {hoy}: no se gasta de nuevo.")
        return None
    costo = len(MERCADOS_EQUIPO) * len(REGIONES.split(","))
    restantes = estado.get("creditos_restantes")
    if restantes is not None and restantes - costo < RESERVA:
        log(f"Freno equipo: quedan {restantes} creditos (reserva {RESERVA}).")
        return None
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    eventos, uso = pedir(f"/sports/{SPORT}/odds",
                         {"regions": REGIONES, "markets": ",".join(MERCADOS_EQUIPO), "oddsFormat": "decimal",
                          "dateFormat": "iso", "commenceTimeFrom": ahora.strftime(fmt),
                          "commenceTimeTo": (ahora + timedelta(hours=horas)).strftime(fmt)}, clave, http)
    filas = filas_equipo(eventos, ahora.isoformat(timespec="seconds"))
    os.makedirs(DIR_EQUIPO, exist_ok=True)
    salida = os.path.join(DIR_EQUIPO, f"{hoy}.csv")
    with open(salida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS_EQUIPO)
        w.writeheader()
        w.writerows(filas)
    estado = leer_estado()
    if uso.get("x-requests-remaining"):
        estado["creditos_restantes"] = int(uso["x-requests-remaining"])
    estado.update(ultimo_snapshot_equipo=hoy, filas_equipo=len(filas))
    guardar_estado(estado)
    log(f"Equipo: {len(eventos)} partidos, costo {uso.get('x-requests-last')}, quedan "
        f"{estado.get('creditos_restantes')}. Guardado {salida} ({len(filas)} lineas).")
    return salida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--solo-equipo", action="store_true", help="solo ganador/handicap/total (3 creditos)")
    args = ap.parse_args()
    try:
        clave = leer_clave()
    except SinClave as e:
        print(f"{e}. Crea la cuenta gratis en the-odds-api.com y guarda la clave en esa variable.")
        sys.exit(1)
    if not args.solo_equipo:
        snapshot(clave, dry_run=args.dry_run)
    if not args.dry_run:
        snapshot_equipo(clave)


if __name__ == "__main__":
    main()
