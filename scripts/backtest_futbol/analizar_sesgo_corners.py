"""Analisis de PREREGISTRO_sesgo_corners.md (congelado en 9d708e2 antes de correr).

Uso:
  python analizar_sesgo_corners.py <pred_eleccion.csv> <pred_evaluacion.csv> <futbol_partidos.csv> <salida.json>
"""
import json
import os
import sys

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar as A  # noqa: E402

TOTAL = (7.5, 8.5, 9.5, 10.5, 11.5)
EQUIPO = (2.5, 3.5, 4.5, 5.5, 6.5)
WS = [round(x, 1) for x in np.arange(0, 1.01, 0.1)]
UMBRAL, TOL = 0.70, -0.03


def logit(p):
    p = np.clip(p, 0.001, 0.999)
    return np.log(p / (1 - p))


def expit(x):
    return 1 / (1 + np.exp(-x))


def platt(p, y):
    """(a, b) por maxima verosimilitud (Newton-Raphson)."""
    x = logit(p); X = np.column_stack([np.ones_like(x), x]); w = np.array([0.0, 1.0])
    for _ in range(100):
        q = expit(X @ w); g = X.T @ (y - q); H = -(X * (q * (1 - q))[:, None]).T @ X
        paso = np.linalg.solve(H, g); w = w - paso
        if np.abs(paso).max() < 1e-10:
            break
    return float(w[0]), float(w[1])


class Tasas:
    """R1 por linea: tasa en la liga en [t-365d, t-1h); con menos de 50, la global."""

    def __init__(self, hist, col, lineas):
        h = hist.sort_values("t")
        self.lineas, self.col = lineas, col
        self.glob = self._armar(h)
        self.liga = {lg: self._armar(g) for lg, g in h.groupby("liga")}

    def _armar(self, g):
        ts = g["t"].astype("int64").to_numpy()
        return ts, {ln: np.concatenate([[0.0], np.cumsum((g[self.col] > ln).to_numpy(float))]) for ln in self.lineas}

    def tasa(self, liga, corte, ln):
        t1, t0 = (corte - pd.Timedelta(hours=1)).value, (corte - pd.Timedelta(days=365)).value
        for serie, minimo in ((self.liga.get(liga), 50), (self.glob, 1)):
            if serie is None:
                continue
            ts, ac = serie
            i, j = np.searchsorted(ts, t0, "left"), np.searchsorted(ts, t1, "left")
            if j - i >= minimo:
                return (ac[ln][j] - ac[ln][i]) / (j - i)
        return np.nan


def preparar(ruta, res, tasas):
    d = pd.read_csv(ruta, low_memory=False).merge(res, on="fixture_id", how="inner")
    ok = ((d["error"].fillna("") == "") & d["o9.5_f1"].notna() & (d["n_prev_local"] >= 5)
          & (d["n_prev_visitante"] >= 5) & d["estado"].isin(("FT", "AET", "PEN")) & (d["co"] > 0))
    d = d[ok].copy().reset_index(drop=True)
    iso = d["t"].dt.isocalendar()
    d["semana"] = iso["year"].astype(str) + "-" + iso["week"].astype(str).str.zfill(2)
    out = {}
    tl = []
    for ln in TOTAL:
        tl.append(pd.DataFrame(dict(fixture_id=d.fixture_id, semana=d.semana, linea=ln, lado="t", p=d[f"o{ln}_f1"],
                                    y=(d.co > ln).astype(float),
                                    r1=[tasas["t"].tasa(lg, c, ln) for lg, c in zip(d.liga, d.t)])))
    out["TOTAL"] = pd.concat(tl, ignore_index=True)
    el = []
    for lado, col in (("l", "cl"), ("v", "cv")):
        for ln in EQUIPO:
            el.append(pd.DataFrame(dict(fixture_id=d.fixture_id, semana=d.semana, linea=ln, lado=lado, p=d[f"{lado}{ln}_f1"],
                                        y=(d[col] > ln).astype(float),
                                        r1=[tasas[lado].tasa(lg, c, ln) for lg, c in zip(d.liga, d.t)])))
    out["EQUIPO"] = pd.concat(el, ignore_index=True)
    for k in out:
        out[k] = out[k][out[k].p.notna() & out[k].r1.notna()].reset_index(drop=True)
    return out, len(d)


def aplicar(f, cand, par):
    if cand == "K0":
        return f.p.to_numpy(float)
    if cand == "K1":
        a, b = par
        return expit(a + b * logit(f.p.to_numpy(float)))
    w = par
    return w * f.p.to_numpy(float) + (1 - w) * f.r1.to_numpy(float)


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def mejora(ref, var, y, sem):
    m, lo, hi = A.ic_bloques((ref - y) ** 2 - (var - y) ** 2, sem)
    return {"brier_ref": round(brier(ref, y), 5), "brier_var": round(brier(var, y), 5), "mejora": round(m, 5),
            "ic90": [round(lo, 5), round(hi, 5)]}


def c4(p, y, sem):
    ps, ys, bs = np.concatenate([p, 1 - p]), np.concatenate([y, 1 - y]), np.concatenate([sem, sem])
    m = ps >= UMBRAL
    if not m.any():
        return {"n": 0, "pasa": True}
    me, lo, hi = A.ic_bloques(ys[m] - ps[m], bs[m])
    return {"n": int(m.sum()), "prometido": round(float(ps[m].mean()), 4), "real": round(float(ys[m].mean()), 4),
            "diferencia": round(me, 4), "ic90": [round(lo, 4), round(hi, 4)], "pasa": bool(hi >= TOL)}


def bandas(p, y):
    return A.calibracion_bandas(p, y)


def main():
    el, ev, csv, sal = sys.argv[1:5]
    r = pd.read_csv(csv, low_memory=False)
    r["t"] = pd.to_datetime(r["fecha"], utc=True)
    r = r[r.fixture_id.notna()].copy(); r["fixture_id"] = r.fixture_id.astype(int)
    r["cl"], r["cv"] = r.corners_local, r.corners_visitante
    r["co"] = r.cl + r.cv
    hist = r[r.estado.isin(("FT", "AET", "PEN")) & (r.co > 0)]
    tasas = {"t": Tasas(hist, "co", TOTAL), "l": Tasas(hist, "cl", EQUIPO), "v": Tasas(hist, "cv", EQUIPO)}
    res = r[["fixture_id", "t", "liga", "estado", "cl", "cv", "co"]].drop_duplicates("fixture_id")
    E, nE = preparar(el, res, tasas)
    V, nV = preparar(ev, res, tasas)
    out = {"partidos_eleccion": nE, "partidos_evaluacion": nV, "familias": {}}
    for fam, central in (("TOTAL", 9.5), ("EQUIPO", 4.5)):
        e, v = E[fam], V[fam]
        ye = e.y.to_numpy()
        k1 = platt(e.p.to_numpy(float), ye)
        b_k1 = brier(aplicar(e, "K1", k1), ye)
        b_w = {w: round(brier(aplicar(e, "K2", w), ye), 4) for w in WS}
        w_best = min(WS, key=lambda w: (b_w[w], -w))   # empate: el mas cercano al actual (w grande)
        b_k2 = b_w[w_best]
        eleg = ("K2", w_best) if round(b_k2, 4) <= round(b_k1, 4) else ("K1", k1)
        fam_out = {"eleccion": {"brier_K0": round(brier(e.p.to_numpy(float), ye), 4), "K1_ab": [round(k1[0], 4), round(k1[1], 4)],
                                "brier_K1": round(b_k1, 4), "brier_K2_por_w": b_w, "K2_w": w_best,
                                "elegido": eleg[0], "parametros": eleg[1] if eleg[0] == "K2" else [round(x, 4) for x in eleg[1]]}}
        yv, sem = v.y.to_numpy(), v.semana.to_numpy()
        p0, pe, pr = aplicar(v, "K0", None), aplicar(v, *eleg), v.r1.to_numpy(float)
        cm = (v.linea == central).to_numpy()
        e1_all, e1_c = mejora(p0, pe, yv, sem), mejora(p0[cm], pe[cm], yv[cm], sem[cm])
        e2 = c4(pe, yv, sem); e2_k0 = c4(p0, yv, sem)
        e3 = mejora(pr[cm], pe[cm], yv[cm], sem[cm])
        k0_vs_r1 = mejora(pr[cm], p0[cm], yv[cm], sem[cm])
        fam_out["evaluacion"] = {
            "E1_todas": e1_all, "E1_central": e1_c, "E1_pasa": e1_all["ic90"][0] > 0 and e1_c["ic90"][0] > 0,
            "E2_C4_elegido": e2, "E2_C4_K0_informativo": e2_k0, "E2_pasa": e2["pasa"],
            "E3_C5_vs_R1": e3, "E3_pasa": e3["ic90"][0] > 0, "K0_vs_R1_informativo": k0_vs_r1,
            "brier_por_linea": {f"{lado}{ln}": {"K0": round(brier(p0[m], yv[m]), 4), "elegido": round(brier(pe[m], yv[m]), 4),
                                                "R1": round(brier(pr[m], yv[m]), 4), "n": int(m.sum())}
                                for (lado, ln), m in ((k, ((v.lado == k[0]) & (v.linea == k[1])).to_numpy())
                                                      for k in sorted(set(zip(v.lado, v.linea))))},
            "calibracion_central_K0": bandas(p0[cm], yv[cm]), "calibracion_central_elegido": bandas(pe[cm], yv[cm])}
        out["familias"][fam] = fam_out
    json.dump(out, open(sal, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for fam, f in out["familias"].items():
        ev_ = f["evaluacion"]
        print(fam, "| elegido", f["eleccion"]["elegido"], f["eleccion"]["parametros"], "| E1", ev_["E1_pasa"], ev_["E1_todas"]["mejora"],
              ev_["E1_todas"]["ic90"], "central", ev_["E1_central"]["ic90"], "| E2", ev_["E2_pasa"], ev_["E2_C4_elegido"],
              "| E3", ev_["E3_pasa"], ev_["E3_C5_vs_R1"])


if __name__ == "__main__":
    main()
