"""Backtest del modelo de jugador NBA segun PREREGISTRO_jugadores.md.

Uso (desde backend/):  python scripts/backtest_nba/bt_jugadores.py
Escribe scripts/backtest_nba/resultados_jugadores.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from app.services import nba_jugador as J  # noqa: E402

TEMPORADAS = {"2024-25": "ajuste", "2025-26": "evaluacion"}
MUESTRA_M1 = 1500
SEMILLA = 2026
B = 2000


def temporada_de(fecha: pd.Timestamp) -> str:
    a = fecha.year if fecha.month >= 8 else fecha.year - 1
    return f"{a}-{str(a + 1)[2:]}"


def armar_casos(df: pd.DataFrame) -> pd.DataFrame:
    filas = []
    for _, dj in df.groupby("id_jugador", sort=False):
        dj = dj.reset_index(drop=True)
        for i in range(20, len(dj)):
            t = temporada_de(dj.at[i, "fecha"])
            if t not in TEMPORADAS:
                continue
            u10 = dj.iloc[i - 10:i].iloc[::-1]
            if u10["minutos"].mean() < 20:
                continue
            u20 = dj.iloc[i - 20:i]
            for m in J.MERCADOS:
                linea = math.floor(J.estadistica(u20, m).mean()) + 0.5
                real = float(J.estadistica(dj.iloc[i:i + 1], m).iloc[0])
                m0 = J.proyectar(u10, m, "M0")
                m2 = J.proyectar(u10, m, "M2")
                filas.append(dict(temporada=t, game_id=int(dj.at[i, "game_id"]), id_jugador=int(dj.at[i, "id_jugador"]),
                                  idx=i, mercado=m, linea=linea, real=real, over=int(real > linea),
                                  p_M0=J.prob_over(*m0, linea), p_M2=J.prob_over(*m2, linea)))
    return pd.DataFrame(filas)


_DF = None


def _init():
    global _DF
    _DF = {k: g.reset_index(drop=True) for k, g in J.cargar_jugadores().groupby("id_jugador")}


def _p_m1(args):
    id_j, i, m, linea = args
    dj = _DF[id_j]
    u10 = dj.iloc[i - 10:i].iloc[::-1]
    return J.prob_over(*J.proyectar(u10, m, "M1"), linea)


def brier(p, y):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p), 1e-6, 1 - 1e-6)
    y = np.asarray(y)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def calibracion(p, y):
    p, y = np.asarray(p), np.asarray(y)
    tramos = []
    for k in range(10):
        lo, hi = k / 10, (k + 1) / 10
        m = (p >= lo) & ((p < hi) if k < 9 else (p <= hi))
        if m.sum():
            tramos.append(dict(tramo=f"{lo:.1f}-{hi:.1f}", n=int(m.sum()), pred=round(float(p[m].mean()), 4),
                               obs=round(float(y[m].mean()), 4), gap=round(abs(float(y[m].mean() - p[m].mean())), 4)))
    return tramos


def picks(p, y):
    p, y = np.asarray(p), np.asarray(y)
    over = p >= 0.60
    under = p <= 0.40
    n = int(over.sum() + under.sum())
    if n == 0:
        return dict(n=0)
    acierto = (y[over].sum() + (1 - y[under]).sum()) / n
    prob_lado = (p[over].sum() + (1 - p[under]).sum()) / n
    return dict(n=n, acierto=round(float(acierto), 4), prob_media_lado=round(float(prob_lado), 4))


def ic_mejora(d: pd.DataFrame, col_ref: str, col_var: str):
    """IC 90 % bootstrap por partido de la mejora media del Brier (ref - var)."""
    d = d.assign(mej=(d[col_ref] - d["over"]) ** 2 - (d[col_var] - d["over"]) ** 2)
    g = d.groupby("game_id")["mej"].agg(["sum", "count"])
    s, c = g["sum"].to_numpy(), g["count"].to_numpy()
    rng = np.random.default_rng(SEMILLA)
    k = len(g)
    vals = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, k, k)
        vals[b] = s[idx].sum() / c[idx].sum()
    return [round(float(np.percentile(vals, 5)), 5), round(float(np.percentile(vals, 95)), 5)], round(float(d["mej"].mean()), 5)


def resumen(d: pd.DataFrame, col: str) -> dict:
    return dict(n=len(d), brier=round(brier(d[col], d.over), 5), logloss=round(logloss(d[col], d.over), 5),
                calibracion=calibracion(d[col], d.over), picks=picks(d[col], d.over))


def main():
    df = J.cargar_jugadores()
    print("armando casos...", flush=True)
    casos = armar_casos(df)
    print(casos.groupby(["temporada", "mercado"]).size().unstack(), flush=True)

    # muestra para M1
    muestra = (casos.groupby(["temporada", "mercado"], group_keys=False)
               .apply(lambda g: g.sample(n=min(MUESTRA_M1, len(g)), random_state=SEMILLA)))
    args = list(zip(muestra.id_jugador, muestra.idx, muestra.mercado, muestra.linea))
    print(f"M1 (RF) en {len(args)} casos...", flush=True)
    with Pool(initializer=_init) as pool:
        muestra = muestra.assign(p_M1=pool.map(_p_m1, args, chunksize=50))

    res = {"casos": {t: int((casos.temporada == t).sum()) for t in TEMPORADAS}}

    # 1. eleccion M1 vs M2 en 2024-25 sobre la muestra
    aj = muestra[muestra.temporada == "2024-25"]
    b1 = np.mean([brier(g.p_M1, g.over) for _, g in aj.groupby("mercado")])
    b2 = np.mean([brier(g.p_M2, g.over) for _, g in aj.groupby("mercado")])
    elegido = "M1" if b1 < b2 else "M2"
    res["eleccion"] = dict(brier_M1=round(b1, 5), brier_M2=round(b2, 5), elegido=elegido)
    print(res["eleccion"], flush=True)

    # 2. criterios en 2025-26
    base = muestra if elegido == "M1" else casos
    ev = base[base.temporada == "2025-26"]
    col = f"p_{elegido}"
    res["mercados"] = {}
    for m, g in ev.groupby("mercado"):
        ic, mej = ic_mejora(g, "p_M0", col)
        r_mod, r_m0 = resumen(g, col), resumen(g, "p_M0")
        c1 = ic[0] > 0 and r_mod["brier"] < r_m0["brier"]
        gaps = [t["gap"] for t in r_mod["calibracion"] if t["n"] >= 200]
        c2 = bool(gaps) and max(gaps) <= 0.05
        pk = r_mod["picks"]
        c3 = pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03
        res["mercados"][m] = dict(modelo=r_mod, M0=r_m0, mejora_brier=mej, ic90_mejora=ic,
                                  C1=bool(c1), C2=bool(c2), C3=bool(c3), pasa=bool(c1 and c2 and c3))
        print(m, "C1", c1, "C2", c2, "C3", c3, "| brier", r_mod["brier"], "vs M0", r_m0["brier"], "IC", ic,
              "| picks", pk, "| max gap", max(gaps) if gaps else None, flush=True)

    # informativo: las tres variantes en la muestra de 2025-26
    mu = muestra[muestra.temporada == "2025-26"]
    res["muestra_2025_26"] = {m: {v: round(brier(g[f"p_{v}"], g.over), 5) for v in ("M0", "M1", "M2")}
                              for m, g in mu.groupby("mercado")}
    out = os.path.join(os.path.dirname(__file__), "resultados_jugadores.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("listo:", out, flush=True)


if __name__ == "__main__":
    main()
