"""Parte oficial de lesiones de la NBA (PDF de ak-static.cms.nba.com) -> CSV por jugador.

Uso (desde la raiz del repo):
  python scripts/parte_lesiones_nba.py            # el ultimo parte publicado hoy (hora del Este)
  python scripts/parte_lesiones_nba.py 2026-12-23 05:00PM

Sale en app/services/nba_lesiones/<fecha>_<hora>.csv: jugador, sigla_equipo, estado, motivo_corto, en_box.
El PDF trae el equipo centrado en su grupo de filas (el texto sale desordenado), asi que el equipo se toma del
ultimo box score del jugador en la temporada (nba_jugadores/<temporada>.csv). en_box = 1 si sale de 2026-27, 2 si sale de 2025-26
(baja larga: el equipo puede haber cambiado), 0 si no aparece (two-way, recien llegado): equipo vacio. Para que el modelo MIN (PREREGISTRO_minutos_jugador.md) se pueda usar
en vivo hace falta saber quien NO juega antes del partido; esto es solo el dato, no cambia ningun modelo.
Requiere pypdf (pip install pypdf; no esta en requirements.txt para no tocar el deploy).
"""
from __future__ import annotations

import io
import os
import re
import sys
import unicodedata
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from pypdf import PdfReader

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SAL = os.path.join(RAIZ, "app", "services", "nba_lesiones")
BOX = os.path.join(RAIZ, "app", "services", "nba_jugadores", "2026-27.csv")
BOX_ANT = os.path.join(RAIZ, "app", "services", "nba_jugadores", "2025-26.csv")
URL = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_{f}_{h}.pdf"
ESTADOS = ("Out", "Doubtful", "Questionable", "Probable", "Available")
NOMBRE = re.compile(r"^([A-Z][A-Za-z'.\- ]*?),\s*([A-Z][A-Za-z'.\- ]*)$")
CRUCE = re.compile(r"\b([A-Z]{3})@([A-Z]{3})\b")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", s.lower())


def bajar(fecha: str, hora: str | None):
    """Devuelve (hora, bytes) del parte pedido o del ultimo publicado ese dia (prueba cada 15 min hacia atras)."""
    if hora:
        r = requests.get(URL.format(f=fecha, h=hora[:2] + "_" + hora[3:]), timeout=30)
        return (hora, r.content) if r.status_code == 200 else (None, None)
    et = datetime.now(ZoneInfo("America/New_York"))
    t = et.replace(minute=et.minute - et.minute % 15, second=0, microsecond=0) if et.strftime("%Y-%m-%d") == fecha \
        else datetime.strptime(fecha + " 23:45", "%Y-%m-%d %H:%M")
    while t.strftime("%Y-%m-%d") == fecha:
        h = t.strftime("%I_%M%p")
        r = requests.get(URL.format(f=fecha, h=h), timeout=30)
        if r.status_code == 200 and r.content[:4] == b"%PDF":
            return h.replace("_", ":"), r.content
        t -= timedelta(minutes=15)
    return None, None


def leer_linea(linea: str) -> list[dict]:
    """Jugadores (jugador, estado, motivo_corto) de una linea del texto en modo layout."""
    filas = []
    celdas = [c.strip() for c in re.split(r"\s{2,}(?=\S)", linea.strip()) if c.strip()]
    # "Wagner,   Franz" sale partido en dos celdas por el espaciado: unir "X," con la celda siguiente
    unidas, i = [], 0
    while i < len(celdas):
        if celdas[i].endswith(",") and i + 1 < len(celdas):
            unidas.append(celdas[i] + " " + celdas[i + 1]); i += 2
        else:
            unidas.append(celdas[i]); i += 1
    # "Udeh  Jr., Ernest": el sufijo queda en otra celda que el apellido
    for j in range(1, len(unidas)):
        if re.match(r"^(Jr\.?|Sr\.?|II|III|IV),", unidas[j]) and re.match(r"^[A-Z][A-Za-z'.\-]+$", unidas[j - 1]):
            unidas[j - 1:j + 1] = [unidas[j - 1] + " " + unidas[j]] + [""]
    unidas = [u for u in unidas if u]
    for j, c in enumerate(unidas[:-1]):
        m = NOMBRE.match(re.sub(r"\s+", " ", c))
        est = unidas[j + 1].split(" ")[0]
        if m and est in ESTADOS:
            mot = " ".join(unidas[j + 1].split(" ")[1:] + unidas[j + 2:])
            filas.append(dict(jugador=f"{m.group(2)} {m.group(1)}", estado=est, motivo_corto=mot[:60]))
    return filas


def leer(pdf: bytes):
    filas, cruces, sin_enviar = [], set(), 0
    for p in PdfReader(io.BytesIO(pdf)).pages:
        for linea in p.extract_text(extraction_mode="layout").splitlines():
            cruces.update(CRUCE.findall(linea))
            sin_enviar += "NOTYETSUBMITTED" in re.sub(r"\s+", "", linea)
            filas += leer_linea(linea)
    return pd.DataFrame(filas), cruces, sin_enviar


def main():
    fecha = sys.argv[1] if len(sys.argv) > 1 else datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    hora, pdf = bajar(fecha, sys.argv[2] if len(sys.argv) > 2 else None)
    if pdf is None:
        sys.exit(f"sin parte publicado para {fecha}")
    t, cruces, sin_enviar = leer(pdf)
    if not t.empty:
        k = t.jugador.map(norm)
        t["sigla_equipo"], t["en_box"] = None, 0
        for marca, f_box in ((1, BOX), (2, BOX_ANT)):  # 2 = equipo de la temporada pasada (puede haber cambiado)
            box = pd.read_csv(f_box, dtype={"game_id": str}).sort_values("fecha")
            eq = box.assign(k=box.jugador.map(norm)).groupby("k").sigla_equipo.last()
            falta = t.sigla_equipo.isna() & k.isin(eq.index)
            t.loc[falta, "sigla_equipo"] = k[falta].map(eq)
            t.loc[falta, "en_box"] = marca
        t = t.drop_duplicates("jugador")[["jugador", "sigla_equipo", "estado", "motivo_corto", "en_box"]]
    os.makedirs(SAL, exist_ok=True)
    f = os.path.join(SAL, f"{fecha}_{hora.replace(':', '')}.csv")
    t.to_csv(f, index=False)
    print(f"parte {fecha} {hora} ET: {len(cruces)} partidos, {len(t)} jugadores, equipos sin enviar {sin_enviar}")
    if not t.empty:
        print(t.estado.value_counts().to_string())
        print(f"equipo de 2026-27: {int((t.en_box == 1).sum())}, de 2025-26: {int((t.en_box == 2).sum())}, sin box (equipo vacio): {int((t.en_box == 0).sum())}")
    print("->", f)


if __name__ == "__main__":
    main()
