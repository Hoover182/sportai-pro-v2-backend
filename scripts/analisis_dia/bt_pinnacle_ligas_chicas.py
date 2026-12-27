"""PREREGISTRO_pinnacle_ligas_chicas.md. Uso: python bt_pinnacle_ligas_chicas.py desarrollo|final"""
import glob, json, os, sys
import numpy as np, pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__)); FASE = sys.argv[1]; SEED = 20261227
S_T = ["2122", "2223", "2324", "2425"] if FASE == "desarrollo" else ["2526", "2627"]
O_Y = ["2021", "2022", "2023", "2024"] if FASE == "desarrollo" else ["2025", "2026"]
SEL_S = {"1X2": [("1", "PSH", "PSCH", "B365H", "AvgH", "H"), ("X", "PSD", "PSCD", "B365D", "AvgD", "D"), ("2", "PSA", "PSCA", "B365A", "AvgA", "A")],
         "OU25": [("mas", "P>2.5", "PC>2.5", "B365>2.5", "Avg>2.5", "O"), ("menos", "P<2.5", "PC<2.5", "B365<2.5", "Avg<2.5", "U")]}
SEL_O = {"1X2": [("1", "PSCH", "PSCH", "B365CH", "AvgCH", "H"), ("X", "PSCD", "PSCD", "B365CD", "AvgCD", "D"), ("2", "PSCA", "PSCA", "B365CA", "AvgCA", "A")]}

def limpiar(d):
    d.columns = [c.lstrip("﻿").lstrip("ï»¿") for c in d.columns]; return d

def cargar_s():
    out = []
    for t in S_T:
        for f in glob.glob(os.path.join(AQUI, "fd_s", f"*_{t}.csv")):
            d = limpiar(pd.read_csv(f, encoding="latin-1", on_bad_lines="skip")); d["liga"], d["temp"] = os.path.basename(f).split("_")[0], t
            out.append(d)
    d = pd.concat(out, ignore_index=True).dropna(subset=["FTHG", "FTAG", "Date"])
    d["fecha"] = pd.to_datetime(d.Date, dayfirst=True, errors="coerce"); d["HG"], d["AG"] = d.FTHG, d.FTAG
    return d

def cargar_o():
    out = []
    for f in glob.glob(os.path.join(AQUI, "fd_o", "*.csv")):
        d = limpiar(pd.read_csv(f, encoding="latin-1", on_bad_lines="skip")); d["liga"] = os.path.basename(f)[:-4]
        d["temp"] = d.Season.astype(str).str[:4]; out.append(d[d.temp.isin(O_Y)])
    d = pd.concat(out, ignore_index=True).dropna(subset=["HG", "AG", "Date"])
    d["fecha"] = pd.to_datetime(d.Date, dayfirst=True, errors="coerce"); return d

def gana(x, k):
    tg = x.HG + x.AG
    return {"H": x.HG > x.AG, "D": x.HG == x.AG, "A": x.HG < x.AG, "O": tg > 2.5, "U": tg < 2.5}[k]

def picks(d, MERC, casa):
    filas = []
    for m, sels in MERC.items():
        cols = list(dict.fromkeys(c for s in sels for c in (s[1], s[2], s[3] if casa == "B365" else s[4])))
        if not all(c in d for c in cols): continue
        x = d.copy()
        for c in cols: x[c] = pd.to_numeric(x[c], errors="coerce")
        x = x.dropna(subset=cols); x = x[(x[cols] > 1).all(axis=1)]
        inv_p = sum(1 / x[s[1]] for s in sels); inv_c = sum(1 / x[s[2]] for s in sels)
        n_part = x.groupby("liga").size()
        for nom, pp, pc, b, a, k in sels:
            cu = x[b if casa == "B365" else a]; p = (1 / x[pp]) / inv_p; pcl = (1 / x[pc]) / inv_c
            ok = (cu >= 1.5) & (cu <= 3.0) & (p >= 0.45) & (cu * p > 1)
            y = x[ok]
            filas.append(pd.DataFrame(dict(temp=y.temp, liga=y.liga, fecha=y.fecha, mercado=m, sel=nom, cuota=cu[ok], gana=gana(y, k).astype(float),
                                           clv=(cu * pcl - 1)[ok], ventaja=(cu * p - 1)[ok])))
        filas.append(pd.DataFrame(dict(liga=n_part.index, _npart=n_part.values, mercado=m)))
    t = pd.concat(filas, ignore_index=True)
    npart = t[t._npart.notna()].groupby("liga")._npart.max(); t = t[t._npart.isna()].drop(columns="_npart")
    t["ganancia"] = np.where(t.gana == 1, t.cuota - 1, -1.0); return t, npart

def ic(t, col):
    if len(t) < 30: return None
    rng = np.random.default_rng(SEED); g = t.groupby("fecha")[col].agg(["sum", "count"]); s, n = g["sum"].to_numpy(), g["count"].to_numpy(); k = len(g)
    bs = [(lambda i: s[i].sum() / n[i].sum())(rng.integers(0, k, k)) for _ in range(2000)]
    return [round(float(np.percentile(bs, 5)), 4), round(float(np.percentile(bs, 95)), 4)]

def res(t):
    if not len(t): return dict(picks=0)
    return dict(picks=len(t), acierto=round(t.gana.mean(), 3), cuota_media=round(t.cuota.mean(), 2), roi=round(t.ganancia.mean(), 4), roi_ic90=ic(t, "ganancia"),
                clv=round(t.clv.mean(), 4), clv_ic90=ic(t, "clv"), unidades=round(t.ganancia.sum(), 1))

R = {"fase": FASE}
for grupo, carga, MERC in (("S", cargar_s, SEL_S), ("O", cargar_o, SEL_O)):
    d = carga(); R[grupo] = {"partidos": len(d)}
    for casa in ("B365", "AVG"):
        t, npart = picks(d, MERC, casa); t.to_csv(os.path.join(AQUI, f"pin_chicas_{FASE}_{grupo}_{casa}.csv"), index=False)
        t["rango"] = pd.cut(t.cuota, [1.499, 1.795, 2.195, 3.0], labels=["1,50-1,79", "1,80-2,19", "2,20-3,00"])
        R[grupo][casa] = dict(total=res(t), por_temporada={k: res(g) for k, g in t.groupby("temp")},
                              por_liga={k: dict(res(g), pct_partidos_con_pick=round(len(g) / npart.get(k, np.nan), 3)) for k, g in t.groupby("liga")},
                              por_mercado={f"{a}-{b}": res(g) for (a, b), g in t.groupby(["mercado", "sel"])},
                              por_rango={str(k): res(g) for k, g in t.groupby("rango", observed=True)})
json.dump(R, open(os.path.join(AQUI, f"resultados_pin_chicas_{FASE}.json"), "w"), indent=1, ensure_ascii=False, default=float)
for g in ("S", "O"):
    for c in ("B365", "AVG"):
        print(g, c, R[g]["partidos"], R[g][c]["total"])
        print(pd.DataFrame(R[g][c]["por_liga"]).T[["picks", "pct_partidos_con_pick", "roi", "roi_ic90", "clv", "clv_ic90"]].to_string() if R[g][c]["por_liga"] else "")
