"""Modelo MIN en vivo: el "quien juega hoy" sale del parte oficial de lesiones, no del box score.

El MIN del pre-registro (PREREGISTRO_minutos_jugador.md) usa quien jugo el partido (box score): sirve para medirlo, no para
pronosticar. Aca el mismo delta de minutos se arma ANTES del partido con el parte (scripts/parte_lesiones_nba.py):
no juegan los "Out" y "Doubtful"; "Questionable" se cuenta como que juega (columna aparte).

Uso (desde la raiz del repo):
  python scripts/backtest_nba/min_en_vivo.py armar <fecha ET> [csv del parte]   # antes de los partidos
  python scripts/backtest_nba/min_en_vivo.py medir <fecha ET>                   # despues del sync: parte vs box score
Sale en app/services/nba_lesiones/min_vivo_<fecha>.csv. Medir NO es una evaluacion del modelo (eso sigue siendo
bt_minutos_jugador.py forward): mide cuanto se parece el delta del parte al delta real, que es lo que se pierde en vivo.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
import unicodedata
from collections import defaultdict

import numpy as np
import pandas as pd

AQUI = os.path.dirname(__file__)
sys.path.insert(0, AQUI)
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, RAIZ)
import bt_minutos_jugador as MIN  # noqa: E402
from app.services import nba_jugador as J  # noqa: E402

DIR = os.path.join(RAIZ, "app", "services", "nba_lesiones")
CARTELERA = os.path.join(RAIZ, "app", "services", "nba_cartelera.json")
NO_JUEGA = ("Out", "Doubtful")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", s.lower())


def parte_del_dia(fecha: str, f: str | None):
    if f is None:
        fs = sorted(glob.glob(os.path.join(DIR, f"{fecha}_*.csv")), key=lambda x: pd.to_datetime(
            os.path.basename(x)[11:17], format="%I%M%p"))
        if not fs:
            sys.exit(f"no hay parte bajado para {fecha}: correr scripts/parte_lesiones_nba.py {fecha}")
        f = fs[-1]
    return pd.read_csv(f), os.path.basename(f)


def equipos_del_dia(fecha: str, df: pd.DataFrame):
    c = json.load(open(CARTELERA, encoding="utf8"))
    eqs = [(p[l]["id"]) for p in c["partidos"] if p["fecha"] == fecha for l in ("local", "visitante")]
    if eqs:
        return eqs
    return list(df[df.fecha.dt.strftime("%Y-%m-%d") == fecha].id_equipo.unique())   # dia ya jugado (para medir)


def delta_vivo(p, eq, antes, no_juegan, ctx):
    """Mismo delta y "vuelve" que MIN.delta_y_vuelve, con "hoy" = jugadores del equipo que el parte no da como Out/Doubtful.
    antes = juegos del equipo anteriores a la fecha (en orden)."""
    juegos_eq, pos_eq, presentes, (hist, rango, temporada) = ctx
    if not antes:
        return 0.0, False
    tg = temporada[antes[-1]]
    previos = [g for g in antes[-15:] if temporada[g] == tg]
    aparic = defaultdict(list)
    for g in previos:
        for k, mins in presentes[(g, eq)].items():
            aparic[k].append(mins)
    ult3 = antes[-3:]
    vuelve = (len(ult3) == 3 and all(p not in presentes[(g, eq)] for g in ult3)
              and hist[p][1][-1] == eq and p not in no_juegan)
    u10_gids = sorted(hist[p][2], key=lambda g: rango[g])[-10:]
    u10 = {g for g in u10_gids if p in presentes.get((g, eq), {}) and temporada[g] == tg}
    if len(u10) < 5:
        return 0.0, vuelve
    delta = 0.0
    for k, mins in aparic.items():
        if k == p or len(mins) < 3 or np.mean(mins) < 20 or hist[k][1][-1] != eq:
            continue
        frac = len(u10 & hist[k][2]) / len(u10)
        delta += float(np.mean(mins)) * (frac - (0.0 if k in no_juegan else 1.0))
    return delta, vuelve


def armar(fecha: str, f_parte: str | None = None):
    df = J.cargar_jugadores()
    previo = df[df.fecha.dt.strftime("%Y-%m-%d") < fecha]
    ctx = MIN.contexto(previo)
    parte, nombre = parte_del_dia(fecha, f_parte)
    ids = previo.assign(k=previo.jugador.map(norm)).groupby("k").id_jugador.last()
    parte["id_jugador"] = parte.jugador.map(norm).map(ids)
    no_juegan = set(parte[parte.estado.isin(NO_JUEGA)].id_jugador.dropna().astype(int))
    dudas = set(parte[parte.estado == "Questionable"].id_jugador.dropna().astype(int))
    juegos_eq = ctx[0]
    filas = []
    for eq in equipos_del_dia(fecha, df):
        antes = juegos_eq.get(eq, [])
        if not antes:
            continue
        ult = previo[previo.game_id.isin(antes[-15:])]
        for pid, dj in previo[previo.id_jugador.isin(ult.id_jugador.unique())].groupby("id_jugador"):
            dj = dj.reset_index(drop=True)
            if len(dj) < 20 or dj.minutos.iloc[-10:].mean() < 20 or dj.id_equipo.iloc[-1] != eq:
                continue
            d, v = delta_vivo(pid, eq, antes, no_juegan, ctx)
            filas.append(dict(fecha=fecha, id_equipo=int(eq), id_jugador=int(pid), jugador=dj.jugador.iloc[-1],
                              no_juega=pid in no_juegan, questionable=pid in dudas, delta_vivo=round(d, 2), vuelve_vivo=v,
                              parte=nombre))
    t = pd.DataFrame(filas)
    os.makedirs(DIR, exist_ok=True)
    out = os.path.join(DIR, f"min_vivo_{fecha}.csv")
    t.to_csv(out, index=False)
    print(f"{fecha}: parte {nombre}; {len(t)} jugadores regulares, {int(t.no_juega.sum()) if len(t) else 0} fuera, "
          f"{int((t.delta_vivo.abs() > 0).sum()) if len(t) else 0} con delta distinto de 0 -> {out}")
    return t


def medir(fecha: str):
    v = pd.read_csv(os.path.join(DIR, f"min_vivo_{fecha}.csv"))
    df = J.cargar_jugadores()
    ctx = MIN.contexto(df)
    hoy = df[df.fecha.dt.strftime("%Y-%m-%d") == fecha]
    gid = {(r.id_jugador, r.id_equipo): r.game_id for r in hoy.itertuples()}
    gid_eq = dict(zip(hoy.id_equipo, hoy.game_id))
    filas = []
    for r in v.itertuples():
        g = gid_eq.get(r.id_equipo)
        if g is None:
            continue
        jugo = (r.id_jugador, r.id_equipo) in gid
        dj = df[df.id_jugador == r.id_jugador]
        u10 = dj[dj.fecha.dt.strftime("%Y-%m-%d") < fecha].game_id.to_numpy()[-10:]
        d_real, v_real = MIN.delta_y_vuelve(r.id_jugador, r.id_equipo, g, u10, ctx)
        filas.append(dict(jugador=r.jugador, no_juega=r.no_juega, questionable=r.questionable, jugo=jugo,
                          delta_vivo=r.delta_vivo, delta_real=round(d_real, 2)))
    t = pd.DataFrame(filas)
    out = dict(fecha=fecha, n=len(t),
               parte_acierta_quien_juega=float((t.no_juega != t.jugo).mean()),
               fuera_segun_parte_y_jugo=int((t.no_juega & t.jugo).sum()),
               jugaba_segun_parte_y_no_jugo=int((~t.no_juega & ~t.jugo).sum()),
               questionable_jugaron=f"{int((t.questionable & t.jugo).sum())} de {int(t.questionable.sum())}",
               delta_mismo_valor=float(((t.delta_vivo - t.delta_real).abs() < 0.5)[t.jugo].mean()),
               delta_error_medio_abs=float((t.delta_vivo - t.delta_real).abs()[t.jugo].mean()),
               corr_delta=float(t[t.jugo][["delta_vivo", "delta_real"]].corr().iloc[0, 1]))
    t.to_csv(os.path.join(DIR, f"min_vivo_{fecha}_medido.csv"), index=False)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return out


if __name__ == "__main__":
    modo, fecha = sys.argv[1], sys.argv[2]
    armar(fecha, sys.argv[3] if len(sys.argv) > 3 else None) if modo == "armar" else medir(fecha)
