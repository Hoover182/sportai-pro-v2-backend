"""Correccion logistica (Platt) de H-J segun PREREGISTRO_jugadores_platt.md.

Uso: python scripts/backtest_futbol/analizar_jugadores_platt.py --filas <resultados_jugadores.json.filas.pkl> --salida <json>
"""
from __future__ import annotations

import argparse
import json
import os
import pickle
import sys

import numpy as np
from scipy.optimize import minimize

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar as A  # noqa: E402
import analizar_jugadores as AJ  # noqa: E402

K = 5.0
SERIES = ("J-gol", "J-arco")
CLIP = (0.005, 0.995)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), *CLIP)
    return np.log(p / (1 - p))


def platt(p, alfa, beta):
    return 1.0 / (1.0 + np.exp(-(alfa + beta * logit(p))))


def ajustar(p, y):
    x, y = logit(p), np.asarray(y, dtype=float)

    def nll(t):
        z = t[0] + t[1] * x
        return float(np.sum(np.logaddexp(0, z) - y * z))

    def grad(t):
        r = 1.0 / (1.0 + np.exp(-(t[0] + t[1] * x))) - y
        return np.array([r.sum(), (r * x).sum()])

    s = minimize(nll, np.array([0.0, 1.0]), jac=grad, method="BFGS")
    return float(s.x[0]), float(s.x[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--filas", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    filas = pickle.load(open(a.filas, "rb"))
    elec = [f for f in filas if AJ.INI_ELEC <= f["t"] < AJ.INI_EVAL]
    eva = [f for f in filas if AJ.INI_EVAL <= f["t"] < AJ.FIN_EVAL]
    res = {"k": K, "series": {}}
    for s in SERIES:
        de, dv = AJ.tabla(elec, s, K), AJ.tabla(eva, s, K)
        alfa, beta = ajustar(de["p"].to_numpy(), de["y"].to_numpy())
        p0, r1, y, sem = (dv[c].to_numpy() for c in ("p", "r1", "y", "semana"))
        p1 = platt(p0, alfa, beta)
        mej = AJ.mejora(A.brier_bin(p0, y), A.brier_bin(p1, y), sem)
        c5 = AJ.mejora(A.brier_bin(r1, y), A.brier_bin(p1, y), sem)
        c4 = AJ.c4_top(p1, y, sem)
        ok = dict(mejora=bool(mej["ic90"][0] > 0), C5=bool(c5["ic90"][0] > 0), C4=bool(c4["pasa"]))
        res["series"][s] = dict(alfa=round(alfa, 5), beta=round(beta, 5), n_eleccion=int(len(de)), n_evaluacion=int(len(dv)),
                                mejora_vs_HJ=mej, C5_vs_R1=c5, C4_top10=c4, **ok, entra=all(ok.values()),
                                calibracion_HJ=A.calibracion_bandas(p0, y), calibracion_platt=A.calibracion_bandas(p1, y))
        print(s, "alfa", round(alfa, 4), "beta", round(beta, 4), "| brier HJ", mej["ref"], "platt", mej["modelo"],
              "IC", mej["ic90"], "| C5", ok["C5"], "C4", ok["C4"], c4["diferencia"], "| ENTRA" if all(ok.values()) else "| no entra",
              flush=True)
    with open(a.salida, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
    main()
