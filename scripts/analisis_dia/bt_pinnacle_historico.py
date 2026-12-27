"""Regla lista Pinnacle en temporadas pasadas (PREREGISTRO_pinnacle_historico.md).
Uso: python bt_pinnacle_historico.py desarrollo | final"""
import glob, json, os, sys
import numpy as np, pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
FASE = sys.argv[1]
DEV, FIN = ["2122", "2223", "2324", "2425"], ["2526", "2627"]
TEMPS = DEV if FASE == "desarrollo" else FIN
SEED = 20261227

MERC = {  # selecciones: (pin previo, pin cierre, b365, avg, gana(row))
    "1X2": [("1", "PSH", "PSCH", "B365H", "AvgH", lambda r: r.FTHG > r.FTAG),
            ("X", "PSD", "PSCD", "B365D", "AvgD", lambda r: r.FTHG == r.FTAG),
            ("2", "PSA", "PSCA", "B365A", "AvgA", lambda r: r.FTHG < r.FTAG)],
    "OU25": [("mas", "P>2.5", "PC>2.5", "B365>2.5", "Avg>2.5", lambda r: r.FTHG + r.FTAG > 2.5),
             ("menos", "P<2.5", "PC<2.5", "B365<2.5", "Avg<2.5", lambda r: r.FTHG + r.FTAG < 2.5)],
}


def cargar():
    out = []
    for t in TEMPS:
        for f in glob.glob(os.path.join(AQUI, "fd_datos", f"*_{t}.csv")):
            d = pd.read_csv(f, encoding="latin-1", on_bad_lines="skip")
            d["liga"], d["temp"] = os.path.basename(f).split("_")[0], t
            out.append(d)
    d = pd.concat(out, ignore_index=True)
    d = d.dropna(subset=["FTHG", "FTAG", "Date"])
    d["fecha"] = pd.to_datetime(d.Date, dayfirst=True, errors="coerce")
    return d


def picks(d, casa):
    filas = []
    for m, sels in MERC.items():
        cols = [c for s in sels for c in s[1:5]]
        if not all(c in d for c in cols):
            continue
        x = d.dropna(subset=cols).copy()
        x = x[(x[cols] > 1).all(axis=1)]
        inv_pre = sum(1 / x[s[1]] for s in sels)
        inv_cie = sum(1 / x[s[2]] for s in sels)
        for nom, pp, pc, b, a, gana in sels:
            cuota = x[b if casa == "B365" else a]
            p = (1 / x[pp]) / inv_pre
            pcl = (1 / x[pc]) / inv_cie
            ok = (cuota >= 1.5) & (cuota <= 3.0) & (p >= 0.45) & (cuota * p > 1)
            y = x[ok]
            g = y.apply(gana, axis=1).astype(float)
            filas.append(pd.DataFrame(dict(temp=y.temp, liga=y.liga, fecha=y.fecha, mercado=m, sel=nom,
                                           cuota=cuota[ok], p_pre=p[ok], p_cierre=pcl[ok], gana=g,
                                           ventaja=(cuota * p - 1)[ok])))
    t = pd.concat(filas, ignore_index=True)
    t["ganancia"] = np.where(t.gana == 1, t.cuota - 1, -1.0)
    t["clv"] = t.cuota * t.p_cierre - 1
    return t


def ic(t, col):
    rng = np.random.default_rng(SEED)
    g = t.groupby("fecha")[col].agg(["sum", "count"])
    s, n = g["sum"].to_numpy(), g["count"].to_numpy()
    k = len(g)
    bs = [(lambda i: s[i].sum() / n[i].sum())(rng.integers(0, k, k)) for _ in range(2000)]
    return [round(float(np.percentile(bs, 5)), 4), round(float(np.percentile(bs, 95)), 4)]


def resumen(t, con_ic=True):
    r = dict(picks=len(t), acierto=round(t.gana.mean(), 4), cuota_media=round(t.cuota.mean(), 3),
             roi=round(t.ganancia.mean(), 4), clv=round(t.clv.mean(), 4), unidades=round(t.ganancia.sum(), 1))
    if con_ic and len(t) >= 30:
        r["roi_ic90"], r["clv_ic90"] = ic(t, "ganancia"), ic(t, "clv")
    return r


d = cargar()
res = {"fase": FASE, "temporadas": TEMPS, "partidos": len(d)}
for casa in ("B365", "AVG"):
    t = picks(d, casa)
    t.to_csv(os.path.join(AQUI, f"pin_hist_{FASE}_{casa}.csv"), index=False)
    t["rango"] = pd.cut(t.cuota, [1.499, 1.795, 2.195, 3.0], labels=["1,50-1,79", "1,80-2,19", "2,20-3,00"])
    res[casa] = dict(
        total=resumen(t),
        por_temporada={k: resumen(g) for k, g in t.groupby("temp")},
        por_liga={k: resumen(g, False) for k, g in t.groupby("liga")},
        por_mercado={f"{a}-{b}": resumen(g, False) for (a, b), g in t.groupby(["mercado", "sel"])},
        por_rango={str(k): resumen(g, False) for k, g in t.groupby("rango", observed=True)},
        ventaja_2=resumen(t[t.ventaja >= 0.02]),
    )
json.dump(res, open(os.path.join(AQUI, f"resultados_pin_hist_{FASE}.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps({k: (v["total"] if isinstance(v, dict) and "total" in v else v) for k, v in res.items()}, indent=1))
for casa in ("B365", "AVG"):
    print(casa, "ventaja>=2%", res[casa]["ventaja_2"])
    print(pd.DataFrame(res[casa]["por_temporada"]).T.to_string())
