"""PTS, REB, AST y P+R con binomial negativa segun PREREGISTRO_sueltos_nb.md.

Uso (desde backend/):
  python scripts/backtest_nba/bt_sueltos_nb.py ajuste    # una sola vez: (c, phi) en 2024-25 -> parametros_sueltos_nb.json
  python scripts/backtest_nba/bt_sueltos_nb.py forward   # cada vuelta: partidos desde 17/12/2026 -> resultados_sueltos_nb.json
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import date

import numpy as np
import pandas as pd
from scipy.special import betainc
from scipy.stats import poisson

AQUI = os.path.dirname(__file__)
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.abspath(os.path.join(AQUI, "..", "..")))
import bt_calibracion as BC  # noqa: E402
import bt_jugadores as BT  # noqa: E402
from app.services import nba_jugador as J  # noqa: E402

MERCADOS = ("PTS", "REB", "AST", "P+R")
CS = np.round(np.arange(0.80, 1.10001, 0.01), 2)
PHIS = np.round(np.arange(1.0, 30.0001, 0.25), 2)
DESDE = date(2026, 12, 17)
LIMITE = date(2027, 3, 15)
MIN_FECHAS, MIN_CASOS = 20, 3000
F_PARAM = os.path.join(AQUI, "parametros_sueltos_nb.json")
F_RES = os.path.join(AQUI, "resultados_sueltos_nb.json")


def p_over_nb(mu, phi, linea):
    """P(X >= floor(linea)+1) con X binomial negativa de media mu y varianza phi*mu (phi=1: Poisson)."""
    mu = np.maximum(np.asarray(mu, dtype=float), 1e-6)
    k = np.floor(np.asarray(linea, dtype=float))
    if phi <= 1.0:
        return poisson.sf(k, mu)
    # sf de la NB(n, p) con n = mu/(phi-1), p = 1/phi: P(X > k) = I_{1-p}(k+1, n)
    return betainc(k + 1.0, mu / (phi - 1.0), 1.0 - 1.0 / phi)


def armar_casos(temporadas: set[str], desde: date | None = None) -> pd.DataFrame:
    df = J.cargar_jugadores()
    filas = []
    for _, dj in df.groupby("id_jugador", sort=False):
        dj = dj.reset_index(drop=True)
        stats = {m: J.estadistica(dj, m).to_numpy(dtype=float) for m in MERCADOS}
        for i in range(20, len(dj)):
            f = dj.at[i, "fecha"]
            t = BT.temporada_de(f)
            if t not in temporadas or (desde is not None and f.date() < desde):
                continue
            u10 = dj.iloc[i - 10:i].iloc[::-1]
            if u10["minutos"].mean() < 20:
                continue
            for m in MERCADOS:
                s = stats[m]
                linea = math.floor(s[i - 20:i].mean()) + 0.5
                real = float(s[i])
                media, std10 = J.proyectar(u10, m, "M2")
                filas.append(dict(temporada=t, fecha=str(f.date()), game_id=int(dj.at[i, "game_id"]), mercado=m,
                                  linea=linea, over=int(real > linea), media=media, std10=std10))
    return pd.DataFrame(filas)


def _ajustar_mercado(args):
    m, aj = args
    y = aj.over.to_numpy()
    media, linea = aj.media.to_numpy(), aj.linea.to_numpy()
    mejor = None
    for c in sorted(CS, key=lambda v: (abs(v - 1.0), v)):
        for phi in PHIS:
            b = BT.brier(p_over_nb(c * media, phi, linea), y)
            if mejor is None or b < mejor[0] - 1e-12:
                mejor = (b, float(c), float(phi))
    b, c, phi = mejor
    borde = c in (float(CS[0]), float(CS[-1])) or phi in (float(PHIS[0]), float(PHIS[-1]))
    d = aj.assign(p=p_over_nb(c * media, phi, linea))
    cal_n = BT.brier(BC.p_over(aj.media, J.CALIBRACION_A[m] * np.sqrt(np.maximum(aj.media, 0)), aj.linea), y)
    return dict(c=c, phi=phi, borde_grilla=borde, n=int(len(aj)), brier_ajuste=round(float(b), 5),
                brier_CAL_normal_ajuste=round(float(cal_n), 5), freq_over=round(float(y.mean()), 4),
                calibracion_ajuste=BT.resumen(d, "p")["calibracion"])


def ajuste():
    if os.path.exists(F_PARAM):
        sys.exit("parametros_sueltos_nb.json ya existe: el pre-registro no permite re-ajustar")
    casos = armar_casos({"2024-25"})
    out = {"temporada_ajuste": "2024-25", "mercados": {}}
    from multiprocessing import Pool
    with Pool(len(MERCADOS)) as pool:
        for m, r in zip(MERCADOS, pool.map(_ajustar_mercado, [(m, casos[casos.mercado == m]) for m in MERCADOS])):
            out["mercados"][m] = r
            print(m, "c", r["c"], "phi", r["phi"], "borde" if r["borde_grilla"] else "", "| brier", r["brier_ajuste"],
                  "CAL normal", r["brier_CAL_normal_ajuste"], flush=True)
    with open(F_PARAM, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("listo:", F_PARAM)


def evaluar(ev: pd.DataFrame, par: dict, freq_over: float, m: str) -> dict:
    ev = ev.copy()
    ev["p_nb"] = p_over_nb(par["c"] * ev.media.to_numpy(), par["phi"], ev.linea.to_numpy())
    ev["p_M2"] = BC.p_over(ev.media, ev.std10, ev.linea)
    ev["p_cal"] = BC.p_over(ev.media, J.CALIBRACION_A[m] * np.sqrt(np.maximum(ev.media, 0)), ev.linea)
    ev["p_fija"] = freq_over
    r = BT.resumen(ev, "p_nb")
    b_m2, b_cal, b_fija = (BT.brier(ev[c], ev.over) for c in ("p_M2", "p_cal", "p_fija"))
    ic0, mej0 = BT.ic_mejora(ev, "p_fija", "p_nb")
    gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 200]
    pk = r["picks"]
    c = dict(C0=bool(ic0[0] > 0 and r["brier"] < b_fija), C1=bool(r["brier"] < b_m2),
             C2=bool(gaps) and max(gaps) <= 0.05,
             C3=bool(pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03),
             C4=bool(r["brier"] < b_cal))
    return dict(n=int(len(ev)), fechas=int(ev.fecha.nunique()), nb=r, brier_M2=round(float(b_m2), 5),
                brier_CAL_normal=round(float(b_cal), 5), brier_fija=round(float(b_fija), 5), ic90_mejora_vs_fija=ic0,
                mejora_vs_fija=mej0, **c, pasa=all(c.values()))


def forward(hoy: date | None = None):
    with open(F_PARAM, encoding="utf-8") as f:
        par = json.load(f)["mercados"]
    casos = armar_casos({"2026-27"}, desde=DESDE)
    hoy = hoy or date.today()
    res = {"desde": str(DESDE), "regla_formal": f">= {MIN_FECHAS} fechas y >= {MIN_CASOS} casos por mercado, o {LIMITE}",
           "mercados": {}}
    for m in MERCADOS:
        ev = casos[casos.mercado == m] if len(casos) else casos
        if len(ev) == 0:
            res["mercados"][m] = dict(n=0, fechas=0, estado="sin partidos todavia")
            continue
        r = evaluar(ev, par[m], par[m]["freq_over"], m)
        formal = (r["fechas"] >= MIN_FECHAS and r["n"] >= MIN_CASOS) or hoy >= LIMITE
        r["estado"] = "FORMAL" if formal else "avance (no se decide nada)"
        res["mercados"][m] = r
        print(m, r["estado"], "| n", r["n"], "fechas", r["fechas"], "| brier NB", r["nb"]["brier"], "CAL", r["brier_CAL_normal"],
              "M2", r["brier_M2"], "fija", r["brier_fija"], "| C0-C4", [r[k] for k in ("C0", "C1", "C2", "C3", "C4")], flush=True)
    with open(F_RES, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("listo:", F_RES)


if __name__ == "__main__":
    {"ajuste": ajuste, "forward": forward}[sys.argv[1]]()
