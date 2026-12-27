"""PREREGISTRO_pinnacle_ligas_chicas_v2.md. Uso: python bt_pinnacle_ligas_v2.py desarrollo|final"""
import json, os, sys
import numpy as np, pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__)); FASE = sys.argv[1]; SEED = 20261227
FUENTE = {"ARG": "fd_o2/ARG_todas.csv", "MEX": "fd_o2/MEX_todas.csv", "BRA": "fd_o/brazil.csv", "DNK": "fd_o/denmark.csv", "FIN": "fd_o/finland.csv",
          "JPN": "fd_o/japan.csv", "NOR": "fd_o/norway.csv", "SWE": "fd_o/sweden.csv", "USA": "fd_o/usa.csv"}
ANIOS = [str(y) for y in range(2016, 2024)] if FASE == "desarrollo" else ["2024", "2025"]
CASAS = {"MAX": ("MaxCH", "MaxCD", "MaxCA"), "BFE": ("BFECH", "BFECD", "BFECA"), "B365": ("B365CH", "B365CD", "B365CA")}

def cargar(p):
    d = pd.read_csv(os.path.join(AQUI, FUENTE[p]), encoding="latin-1", on_bad_lines="skip", low_memory=False)
    d.columns = [c.lstrip("﻿").lstrip("ï»¿") for c in d.columns]
    d["temp"] = d.Season.astype(str).str[:4]; d = d[d.temp.isin(ANIOS)].copy(); d["liga"] = p
    d["fecha"] = pd.to_datetime(d.Date, dayfirst=True, errors="coerce")
    for c in ["HG", "AG", "PSCH", "PSCD", "PSCA"] + [c for v in CASAS.values() for c in v]:
        if c in d: d[c] = pd.to_numeric(d[c], errors="coerce")
    return d.dropna(subset=["HG", "AG", "PSCH", "PSCD", "PSCA"])

def picks(d, casa):
    cols = CASAS[casa]
    if not all(c in d for c in cols): return pd.DataFrame(), 0
    x = d.dropna(subset=list(cols)); x = x[(x[list(cols)] > 1).all(axis=1)]
    inv = 1 / x.PSCH + 1 / x.PSCD + 1 / x.PSCA; out = []
    for c, pc, g in zip(cols, ("PSCH", "PSCD", "PSCA"), (x.HG > x.AG, x.HG == x.AG, x.HG < x.AG)):
        cu = x[c]; p = (1 / x[pc]) / inv
        ok = (cu >= 1.5) & (cu <= 3.0) & (p >= 0.45) & (cu * p > 1)
        ef = 1 + (cu - 1) * 0.98 if casa == "BFE" else cu
        out.append(pd.DataFrame(dict(liga=x.liga[ok], temp=x.temp[ok], fecha=x.fecha[ok], cuota=ef[ok], ventaja=(cu * p - 1)[ok], gana=g[ok].astype(float))))
    t = pd.concat(out); t["ganancia"] = np.where(t.gana == 1, t.cuota - 1, -1.0); return t, len(x)

def ic(t):
    if len(t) < 30: return None
    rng = np.random.default_rng(SEED); g = t.groupby("fecha").ganancia.agg(["sum", "count"]); s, n = g["sum"].to_numpy(), g["count"].to_numpy(); k = len(g)
    bs = [(lambda i: s[i].sum() / n[i].sum())(rng.integers(0, k, k)) for _ in range(2000)]
    return [round(float(np.percentile(bs, 5)), 4), round(float(np.percentile(bs, 95)), 4)]

def res(t, npart):
    if not len(t): return dict(partidos=npart, picks=0)
    return dict(partidos=npart, picks=len(t), pct=round(len(t) / max(npart, 1), 3), acierto=round(t.gana.mean(), 3), cuota=round(t.cuota.mean(), 2),
                ventaja=round(t.ventaja.mean(), 4), roi=round(t.ganancia.mean(), 4), roi_ic90=ic(t), u=round(t.ganancia.sum(), 1))

R = {"fase": FASE, "anios": ANIOS}
for casa in CASAS:
    todos, tot_n, R[casa] = [], 0, {}
    for p in FUENTE:
        t, n = picks(cargar(p), casa); R[casa][p] = res(t, n); tot_n += n
        if len(t): todos.append(t)
    T = pd.concat(todos) if todos else pd.DataFrame(); R[casa]["TOTAL"] = res(T, tot_n)
    if len(T): T.to_csv(os.path.join(AQUI, f"pin_ligas_v2_{FASE}_{casa}.csv"), index=False)
json.dump(R, open(os.path.join(AQUI, f"resultados_pin_ligas_v2_{FASE}.json"), "w"), indent=1, ensure_ascii=False)
for casa in CASAS:
    print("==", casa); print(pd.DataFrame(R[casa]).T.to_string())
