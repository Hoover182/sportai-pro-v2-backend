"""Evaluacion pre-registrada (PREREGISTRO_estilo_de_juego.md): goles y
corners por equipo SIN vs CON estilo. Uso:
  python evaluar_estilo.py futbol_partidos.csv explora   # ago25-feb26 -> mar26-jul26 (ya visto)
  python evaluar_estilo.py futbol_partidos.csv evalua    # ago25-jul26 -> 2026-08-01..2026-12-05 (UNA vez)
"""
import sys
import numpy as np, pandas as pd
from scipy.stats import poisson

d = pd.read_csv(sys.argv[1], encoding="utf-8-sig", low_memory=False)
MODO = sys.argv[2]
FIN = "2026-08-01" if MODO == "explora" else "2026-12-06"
CORTE = "2026-03-01" if MODO == "explora" else "2026-08-01"
d = d[d.estado.isin(["FT", "AET", "PEN"]) & (d.fecha < FIN)].sort_values("fecha")
g90l = d.goles_90_local.fillna(d.goles_local); g90v = d.goles_90_visitante.fillna(d.goles_visitante)
def lado(yo, el, loc):
    t = pd.DataFrame({"fid": d.fixture_id, "fecha": d.fecha, "liga": d.liga, "equipo": d[f"equipo_{yo}"],
                      "rival": d[f"equipo_{el}"], "local": loc,
                      "corners": d[f"corners_{yo}"], "tiros": d[f"tiros_total_{yo}"],
                      "goles": g90l if yo == "local" else g90v,
                      "corners_rec": d[f"corners_{el}"], "tiros_rec": d[f"tiros_total_{el}"],
                      "goles_rec": g90v if yo == "local" else g90l})
    pt, pr = d[f"pases_total_{yo}"], d[f"pases_total_{el}"]
    t["cuota_pases"] = pt / (pt + pr)
    t["precision"] = d[f"pases_precisos_{yo}"] / pt
    t["dentro"] = d[f"tiros_dentro_{yo}"] / d[f"tiros_total_{yo}"].replace(0, np.nan)
    t["offside"] = d[f"fuera_juego_{yo}"]
    t["dentro_rec"] = d[f"tiros_dentro_{el}"] / d[f"tiros_total_{el}"].replace(0, np.nan)
    return t
t = pd.concat([lado("local", "visitante", 1), lado("visitante", "local", 0)]).sort_values("fecha").reset_index(drop=True)
EST = ["cuota_pases", "precision", "dentro", "offside", "dentro_rec"]
BASE = ["corners", "tiros", "goles", "corners_rec", "tiros_rec", "goles_rec"]
gb = t.groupby("equipo")
for c in BASE + EST:
    t[f"m_{c}"] = gb[c].transform(lambda s: s.shift().rolling(10, min_periods=5).mean())
t["n_est"] = gb["cuota_pases"].transform(lambda s: s.notna().shift().rolling(10, min_periods=1).sum())
# pegar las medias del rival
r = t[["fid", "equipo"] + [f"m_{c}" for c in BASE + EST] + ["n_est"]].rename(columns=lambda c: "r" + c if c != "fid" else c)
t = t.merge(r, left_on=["fid", "rival"], right_on=["fid", "requipo"])
t = t[(t.n_est >= 5) & (t.rn_est >= 5)]

LINEAS = {"corners": [3.5, 4.5, 5.5], "tiros": [9.5, 11.5, 13.5], "goles": [0.5, 1.5]}
def X(df, obj, estilo):
    cols = [f"m_{obj}", f"rm_{obj}_rec", "local"]
    if estilo:
        cols += [f"m_{c}" for c in EST] + [f"rm_{c}" for c in EST]
    return np.column_stack([np.ones(len(df))] + [df[c].values for c in cols])

res = []
for obj in (["corners", "tiros", "goles"] if MODO == "explora" else ["corners", "goles"]):
    u = t.dropna(subset=[obj, f"m_{obj}", f"rm_{obj}_rec"] + [f"m_{c}" for c in EST] + [f"rm_{c}" for c in EST])
    tr, te = u[(u.fecha >= "2025-08-01") & (u.fecha < CORTE)], u[u.fecha >= CORTE]
    for estilo in (False, True):
        b, *_ = np.linalg.lstsq(X(tr, obj, estilo), tr[obj].values, rcond=None)
        mu = np.clip(X(te, obj, estilo) @ b, 0.05, None)
        y = te[obj].values
        fila = {"objetivo": obj, "version": "CON estilo" if estilo else "SIN estilo", "n_prueba": len(te),
                "error_medio": np.abs(y - mu).mean()}
        br = []
        for L in LINEAS[obj]:
            p = 1 - poisson.cdf(np.floor(L), mu); o = (y > L).astype(float)
            br.append(((p - o) ** 2).mean())
            fila[f"acierto_{L}"] = ((p > .5) == (o == 1)).mean()
        fila["brier_medio"] = np.mean(br)
        bri = np.mean([(1 - poisson.cdf(np.floor(L), mu) - (y > L)) ** 2 for L in LINEAS[obj]], axis=0)
        fila["_bri"] = bri; fila["_fid"] = te.fid.values
        res.append(fila)
rng = np.random.default_rng(0)
for i in range(0, len(res), 2):
    a, b = res[i], res[i + 1]
    dif = pd.Series(b["_bri"] - a["_bri"]).groupby(a["_fid"]).sum()  # por partido (2 filas)
    boots = [rng.choice(dif.values, len(dif)).mean() for _ in range(2000)]
    mej = -dif.mean() / (a["_bri"].mean()) * 100 / 2
    lo, hi = np.percentile(boots, [2.5, 97.5])
    print(f"{a['objetivo']}: mejora del Brier {mej:+.2f}% | dif por partido IC95 [{lo:+.4f}, {hi:+.4f}] ({'no cruza 0' if hi < 0 or lo > 0 else 'cruza 0 = puede ser azar'})")
for f in res: f.pop("_bri"); f.pop("_fid")
pd.set_option("display.width", 250)
print(pd.DataFrame(res).round(4).to_string(index=False))
print("entrenamiento:", len(tr), "filas | prueba:", len(te))
