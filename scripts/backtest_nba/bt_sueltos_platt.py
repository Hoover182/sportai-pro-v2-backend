"""PTS, REB, AST y P+R con recalibracion logistica (Platt) segun PREREGISTRO_sueltos_platt.md.

Uso (desde backend/):
  python scripts/backtest_nba/bt_sueltos_platt.py ajuste    # una sola vez: (alfa, beta) en 2024-25
  python scripts/backtest_nba/bt_sueltos_platt.py forward   # cada vuelta: partidos desde 17/12/2026
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date

import numpy as np
import pandas as pd
from scipy.optimize import minimize

AQUI = os.path.dirname(__file__)
sys.path.insert(0, AQUI)
import bt_calibracion as BC  # noqa: E402
import bt_jugadores as BT  # noqa: E402
import bt_sueltos_nb as NB  # noqa: E402
from app.services import nba_jugador as J  # noqa: E402

F_PARAM = os.path.join(AQUI, "parametros_sueltos_platt.json")
F_RES = os.path.join(AQUI, "resultados_sueltos_platt.json")


def p_cal(d: pd.DataFrame, m: str) -> np.ndarray:
    return np.asarray(BC.p_over(d.media, J.CALIBRACION_A[m] * np.sqrt(np.maximum(d.media, 0)), d.linea), dtype=float)


def platt(p, alfa: float, beta: float) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), 0.01, 0.99)
    z = alfa + beta * np.log(p / (1 - p))
    return 1.0 / (1.0 + np.exp(-z))


def ajustar_platt(p, y) -> tuple[float, float]:
    """Maxima verosimilitud de (alfa, beta), sin penalizacion."""
    p = np.clip(np.asarray(p, dtype=float), 0.01, 0.99)
    x, y = np.log(p / (1 - p)), np.asarray(y, dtype=float)

    def nll(t):
        z = t[0] + t[1] * x
        return float(np.sum(np.logaddexp(0, z) - y * z))

    def grad(t):
        r = 1.0 / (1.0 + np.exp(-(t[0] + t[1] * x))) - y
        return np.array([r.sum(), (r * x).sum()])

    s = minimize(nll, np.array([0.0, 1.0]), jac=grad, method="BFGS")
    return float(s.x[0]), float(s.x[1])


def ajuste():
    if os.path.exists(F_PARAM):
        sys.exit("parametros_sueltos_platt.json ya existe: el pre-registro no permite re-ajustar")
    casos = NB.armar_casos({"2024-25"})
    out = {"temporada_ajuste": "2024-25", "mercados": {}}
    for m in NB.MERCADOS:
        aj = casos[casos.mercado == m]
        pc = p_cal(aj, m)
        alfa, beta = ajustar_platt(pc, aj.over)
        pp = platt(pc, alfa, beta)
        out["mercados"][m] = dict(alfa=round(alfa, 6), beta=round(beta, 6), n=int(len(aj)),
                                  brier_ajuste=round(BT.brier(pp, aj.over), 5), brier_CAL_ajuste=round(BT.brier(pc, aj.over), 5),
                                  freq_over=round(float(aj.over.mean()), 4), calibracion_ajuste=BT.calibracion(pp, aj.over))
        print(m, {k: v for k, v in out["mercados"][m].items() if k != "calibracion_ajuste"}, flush=True)
    with open(F_PARAM, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)


def evaluar(ev: pd.DataFrame, par: dict, m: str) -> dict:
    ev = ev.copy()
    ev["p_cal"] = p_cal(ev, m)
    ev["p_platt"] = platt(ev.p_cal, par["alfa"], par["beta"])
    ev["p_M2"] = BC.p_over(ev.media, ev.std10, ev.linea)
    ev["p_fija"] = par["freq_over"]
    r = BT.resumen(ev, "p_platt")
    b_m2, b_cal, b_fija = (BT.brier(ev[c], ev.over) for c in ("p_M2", "p_cal", "p_fija"))
    ic0, mej0 = BT.ic_mejora(ev, "p_fija", "p_platt")
    gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 200]
    pk = r["picks"]
    c = dict(C0=bool(ic0[0] > 0 and r["brier"] < b_fija), C1=bool(r["brier"] < b_m2),
             C2=bool(gaps) and max(gaps) <= 0.05,
             C3=bool(pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03),
             C4=bool(r["brier"] < b_cal))
    return dict(n=int(len(ev)), fechas=int(ev.fecha.nunique()), platt=r, brier_M2=round(float(b_m2), 5),
                brier_CAL=round(float(b_cal), 5), brier_fija=round(float(b_fija), 5), ic90_mejora_vs_fija=ic0,
                mejora_vs_fija=mej0, **c, pasa=all(c.values()))


def forward(hoy: date | None = None):
    with open(F_PARAM, encoding="utf-8") as f:
        par = json.load(f)["mercados"]
    casos = NB.armar_casos({"2026-27"}, desde=NB.DESDE)
    hoy = hoy or date.today()
    res = {"desde": str(NB.DESDE), "regla_formal": f">= {NB.MIN_FECHAS} fechas y >= {NB.MIN_CASOS} casos por mercado, o {NB.LIMITE}",
           "mercados": {}}
    for m in NB.MERCADOS:
        ev = casos[casos.mercado == m] if len(casos) else casos
        if len(ev) == 0:
            res["mercados"][m] = dict(n=0, fechas=0, estado="sin partidos todavia")
            print(m, "sin partidos todavia")
            continue
        r = evaluar(ev, par[m], m)
        formal = (r["fechas"] >= NB.MIN_FECHAS and r["n"] >= NB.MIN_CASOS) or hoy >= NB.LIMITE
        r["estado"] = "FORMAL" if formal else "avance (no se decide nada)"
        res["mercados"][m] = r
        print(m, r["estado"], "| n", r["n"], "| brier PLATT", r["platt"]["brier"], "CAL", r["brier_CAL"], "M2", r["brier_M2"],
              "| C0-C4", [r[k] for k in ("C0", "C1", "C2", "C3", "C4")], flush=True)
    with open(F_RES, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    {"ajuste": ajuste, "forward": forward}[sys.argv[1]]()
