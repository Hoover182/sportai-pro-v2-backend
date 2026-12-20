"""PREREGISTRO_mezcla_mercado_jugador.md: p = expit(w*logit(p_mod) + (1-w)*logit(q) + c).

Uso (desde backend/, despues de forward_odds.py, que deja filas_forward_odds.csv):
    python scripts/backtest_nba/bt_mezcla_mercado_jugador.py
Ajuste: filas de linea principal con partido < 11/01/2027 (hasta esa fecha el ajuste es PROVISIONAL y cambia cada dia).
Desde el 11/01 se congelan w y c (anexo con fecha en el pre-registro) y se evalua cuando haya 20 fechas y 1.000 filas,
o el 15/03/2027 (con menos de 10 fechas no se evalua).
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from forward_odds import linea_principal  # noqa: E402

CORTE = pd.Timestamp("2027-01-11")
FIN = pd.Timestamp("2027-03-15")
EPS = 1e-4


def mezcla(d, w, c):
    lm = logit(np.clip(d.p_mod.to_numpy(float), EPS, 1 - EPS))
    lq = logit(np.clip(d.p_mkt.to_numpy(float), EPS, 1 - EPS))
    return expit(w * lm + (1 - w) * lq + c)


def ajustar(d):
    y = d.over.to_numpy(float)

    def nll(t):
        p = np.clip(mezcla(d, t[0], t[1]), EPS, 1 - EPS)
        return -float(np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    r = minimize(nll, x0=[0.2, 0.0], method="L-BFGS-B", bounds=[(0.0, 1.0), (-1.0, 1.0)])
    return float(r.x[0]), float(r.x[1])


def main():
    ruta = os.path.join(AQUI, "filas_forward_odds.csv")
    if not os.path.exists(ruta):
        print("Falta filas_forward_odds.csv: correr antes forward_odds.py")
        return
    d = linea_principal(pd.read_csv(ruta))
    d["f"] = pd.to_datetime(d.fecha)
    aj, ev = d[d.f < CORTE], d[d.f >= CORTE]
    w, c = ajustar(aj)
    hoy = pd.Timestamp.today().normalize()
    res = dict(ajuste=dict(filas=len(aj), fechas=int(aj.fecha.nunique()), w=round(w, 4), c=round(c, 4),
                           provisional=hoy < CORTE,
                           brier_mercado=round(float(((aj.p_mkt - aj.over) ** 2).mean()), 5),
                           brier_modelo=round(float(((aj.p_mod - aj.over) ** 2).mean()), 5),
                           brier_mezcla_en_ajuste=round(float(((mezcla(aj, w, c) - aj.over) ** 2).mean()), 5)))
    if w <= 0.02:
        res["estado"] = "w <= 0,02: el modelo no agrega nada sobre el mercado" + (" (provisional)" if hoy < CORTE else " -> CERRADA")
    elif ev.empty:
        res["estado"] = "sin filas de evaluacion todavia (empiezan el 11/01/2027)"
    else:
        nf, n = int(ev.fecha.nunique()), len(ev)
        p = mezcla(ev, w, c)
        e = ev.assign(mej=(ev.p_mkt - ev.over) ** 2 - (p - ev.over) ** 2, p=p)
        por = e.groupby("fecha").mej.agg(["sum", "size"])
        rng = np.random.default_rng(2026)
        bs = []
        for _ in range(2000):
            s = por.iloc[rng.integers(0, len(por), len(por))]
            bs.append(s["sum"].sum() / s["size"].sum())
        po = (e.p >= 0.55) & (e.p - e.p_mkt >= 0.03)
        pu = (1 - e.p >= 0.55) & (e.p_mkt - e.p >= 0.03)
        pk = pd.concat([e[po].assign(gana=e[po].over), e[pu].assign(gana=1 - e[pu].over)])
        formal = (nf >= 20 and n >= 1000) or hoy >= FIN
        res["evaluacion"] = dict(filas=n, fechas=nf, mejora=round(float(e.mej.mean()), 5),
                                 ic90=[round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)],
                                 picks=len(pk), acierto=round(float(pk.gana.mean()), 4) if len(pk) else None,
                                 formal=formal)
        if not formal:
            res["estado"] = "avance (no decide)"
        elif nf < 10:
            res["estado"] = "no se evalua: menos de 10 fechas al 15/03/2027"
        else:
            ok = res["evaluacion"]["mejora"] > 0 and res["evaluacion"]["ic90"][0] > 0
            res["estado"] = "PASA" if ok else "NO PASA"
    print(json.dumps(res, ensure_ascii=False, indent=1))
    with open(os.path.join(AQUI, "resultados_mezcla_mercado_jugador.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
