"""PREREGISTRO_estilo_v2.md: E2 (pases propios en remates), E3 (split local/visitante en remates),
E4 (dominio del rival en goles por equipo), E5 (rival en corners por equipo), E6 (pases propios en corners).

Uso: python bt_estilo_v2.py --servicios S --csv datos_tiros_eea826c.csv --pases futbol_partidos.csv --bt <backend-futbol-bt> --salida X.json
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import poisson

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar as A  # noqa: E402
import analizar_tiros as T  # noqa: E402

G_RIVAL_TIROS = -0.0511   # v1, entro 19/12
SEM = 20261220


# ------------------------------------------------ variables
def historias(pz):
    pz = pz.copy()
    pz["t"] = pd.to_datetime(pz.fecha, utc=True, errors="coerce").dt.tz_convert(None)
    pz = pz[pz.t.notna()].sort_values("t")
    tot = pz.pases_total_local + pz.pases_total_visitante
    pz["pl"] = np.where(tot > 0, pz.pases_total_local / tot, np.nan)
    cond, todo = {}, {}
    for c, eq, sh, ps in (("L", "equipo_local", "tiros_total_local", "pl"), ("V", "equipo_visitante", "tiros_total_visitante", None)):
        g = pz[["t", eq, sh, "pl"]].rename(columns={eq: "eq", sh: "sh"})
        g["p"] = g.pl if c == "L" else 1 - g.pl
        for e, h in g.groupby("eq"):
            cond[(e, c)] = (h.t.to_numpy("datetime64[ns]"), h.p.to_numpy(float), h.sh.to_numpy(float))
        for e, h in g.groupby("eq"):
            todo.setdefault(e, []).append(h[["t", "sh"]])
    todo = {e: pd.concat(v).sort_values("t") for e, v in todo.items()}
    todo = {e: (h.t.to_numpy("datetime64[ns]"), h.sh.to_numpy(float)) for e, h in todo.items()}
    return cond, todo


def _prev(t, v, fecha, n, minimo):
    k = np.searchsorted(t, fecha, side="left")
    w = v[max(0, k - n):k]
    w = w[~np.isnan(w)]
    return float(w.mean()) if len(w) >= minimo else np.nan


def x_dom(cond, eq, c, fecha):
    if (eq, c) not in cond:
        return np.nan
    t, p, _ = cond[(eq, c)]
    d = _prev(t, p, fecha, 10, 5)
    return (d - 0.5) * 10 if not np.isnan(d) else np.nan


def s_split(cond, todo, eq, c, fecha):
    if (eq, c) not in cond or eq not in todo:
        return np.nan
    t, _, sh = cond[(eq, c)]
    a = _prev(t, sh, fecha, 10, 5)
    t2, sh2 = todo[eq]
    b = _prev(t2, sh2, fecha, 20, 10)
    return float(np.log(a / b)) if a > 0 and b > 0 else np.nan


# ------------------------------------------------ bloques (una fila por partido y lado)
def bloque(fid, P, lineas, y, feats, base=None, mu=None):
    return dict(fid=np.asarray(fid), P=P, lineas=np.asarray(lineas, float), y=np.asarray(y, float),
                f=np.asarray(feats, float), base=np.zeros(len(fid)) if base is None else np.asarray(base, float), mu=mu)


def prob(b, th, ln):
    a = b["base"] + th * b["f"]
    if b["mu"] is not None:
        return 1 - poisson.cdf(np.floor(ln), b["mu"] * np.exp(a))
    q = ln * np.exp(-a)
    out = np.empty(len(q))
    for i in range(len(q)):
        r = b["P"][i]
        ok = ~np.isnan(r)
        out[i] = np.interp(q[i], b["lineas"][ok], r[ok]) if ok.any() else np.nan
    return out


def brier(bloques, th, lineas):
    s = {}
    for b in bloques:
        for ln in lineas:
            p = prob(b, th, ln)
            e = (p - (b["y"] > ln)) ** 2
            for f, v in zip(b["fid"], e):
                if not np.isnan(v):
                    s[f] = s.get(f, 0.0) + v
    return s


def probar(nombre, be, bv, lineas, signo, rng):
    ne = len(set(np.concatenate([b["fid"] for b in be]))) if be else 0
    nv = len(set(np.concatenate([b["fid"] for b in bv]))) if bv else 0
    r = dict(partidos_eleccion=ne, partidos_evaluacion=nv)
    th = float(minimize_scalar(lambda t: sum(brier(be, t, lineas).values()), bounds=(-0.6, 0.6), method="bounded",
                               options={"xatol": 1e-4}).x)
    r["parametro"] = round(th, 4)
    if np.sign(th) != signo or abs(th) < 0.01:
        r["estado"] = "cerrada sin evaluar (signo contrario o muy chico)"
    else:
        ref, var = brier(bv, 0.0, lineas), brier(bv, th, lineas)
        mej = np.array([ref[f] - var[f] for f in ref if f in var])
        bs = [rng.choice(mej, len(mej)).mean() for _ in range(2000)]
        r.update(mejora=round(float(mej.mean()), 5), ic90=[round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)])
        if nv < 1000:
            r["estado"] = f"sin decidir: {nv} partidos (< 1.000)"
        else:
            r["estado"] = "ENTRA" if r["mejora"] > 0 and r["ic90"][0] > 0 else "NO ENTRA"
    print(nombre, r)
    return r, th


def main():
    ap = argparse.ArgumentParser()
    for k in ("servicios", "csv", "pases", "bt", "salida"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    A.SERVICES = os.path.abspath(a.servicios)
    sys.path.insert(0, A.SERVICES)
    import data_loader as DL
    DL.CSV_FUTBOL = os.path.abspath(a.csv)
    crudo, _, _ = A.cargar_resultados()
    crudo = crudo.copy()
    crudo["gl"], crudo["gv"] = A.goles_90(crudo)
    pz = pd.read_csv(a.pases, usecols=["fecha", "equipo_local", "equipo_visitante", "pases_total_local", "pases_total_visitante",
                                       "tiros_total_local", "tiros_total_visitante"], low_memory=False)
    cond, todo = historias(pz)
    rng = np.random.default_rng(SEM)
    bt = a.bt
    res = {}

    def fecha64(s):
        return pd.to_datetime(s, utc=True).dt.tz_convert(None).to_numpy("datetime64[ns]")

    # ---------- remates (E2, E3)
    def bloques_tiros(ruta, extra):
        d, _ = T.preparar([os.path.join(bt, ruta)], crudo)
        fe = fecha64(d.fecha)
        out = []
        for lado, c, crv, eqc, rvc in (("L", "L", "V", "equipo_local", "equipo_visitante"), ("V", "V", "L", "equipo_visitante", "equipo_local")):
            s = f"{lado}-tiros"
            lin = T.lineas_de(d, s)
            xr = np.array([x_dom(cond, r, crv, f) for r, f in zip(d[rvc], fe)])
            if extra == "propio":
                ft = np.array([x_dom(cond, e, c, f) for e, f in zip(d[eqc], fe)])
            else:
                ft = np.array([s_split(cond, todo, e, c, f) for e, f in zip(d[eqc], fe)])
            ok = ~np.isnan(xr) & ~np.isnan(ft) & d[f"proj_{s}"].notna().to_numpy()
            e = d[ok]
            out.append(bloque(e.fixture_id, e[[f"o_{s}_{ln}" for ln in lin]].to_numpy(float), lin, T.real(e, s), ft[ok],
                              base=G_RIVAL_TIROS * xr[ok]))
        return out
    lt = (9.5, 10.5, 11.5, 12.5, 13.5)
    res["E2_pases_propios_remates"], _ = probar("E2", bloques_tiros("pred_loc_2025h2_c1.csv", "propio"),
                                                bloques_tiros("pred_loc_2026.csv", "propio"), lt, +1, rng)
    res["E3_split_remates"], _ = probar("E3", bloques_tiros("pred_loc_2025h2_c1.csv", "split"),
                                        bloques_tiros("pred_loc_2026.csv", "split"), lt, +1, rng)

    # ---------- goles por equipo (E4)
    def bloques_goles(ruta):
        p = pd.read_csv(os.path.join(bt, ruta), usecols=["fixture_id", "error", "mu_local", "mu_visitante"])
        p = p[p.error.isna() & p.mu_local.notna()].merge(crudo[["fixture_id", "fecha", "equipo_local", "equipo_visitante", "gl", "gv"]], on="fixture_id")
        p = p[p.gl.notna()]
        fe = fecha64(p.fecha)
        out = []
        for mu, yc, crv, rvc in (("mu_local", "gl", "V", "equipo_visitante"), ("mu_visitante", "gv", "L", "equipo_local")):
            xr = np.array([x_dom(cond, r, crv, f) for r, f in zip(p[rvc], fe)])
            ok = ~np.isnan(xr)
            e = p[ok]
            out.append(bloque(e.fixture_id, None, [], e[yc], xr[ok], mu=e[mu].to_numpy(float)))
        return out
    res["E4_rival_goles_equipo"], _ = probar("E4", bloques_goles("pred_ga_2025h2.csv"), bloques_goles("pred_ga_2026.csv"),
                                             (0.5, 1.5, 2.5), -1, rng)

    # ---------- corners por equipo (E5, E6)
    def bloques_corners(ruta, feat, base_th=0.0):
        p = pd.read_csv(os.path.join(bt, ruta))
        p = p[p.error.isna() & p.projl_f1.notna()].merge(
            crudo[["fixture_id", "fecha", "estado", "equipo_local", "equipo_visitante", "corners_local", "corners_visitante"]], on="fixture_id")
        p = p[p.estado.isin(A.TERMINADOS) & ((p.corners_local.fillna(0) + p.corners_visitante.fillna(0)) > 0)]
        fe = fecha64(p.fecha)
        out = []
        for pre, yc, c, crv, eqc, rvc in (("l", "corners_local", "L", "V", "equipo_local", "equipo_visitante"),
                                          ("v", "corners_visitante", "V", "L", "equipo_visitante", "equipo_local")):
            lin = [2.5, 3.5, 4.5, 5.5, 6.5]
            xr = np.array([x_dom(cond, r, crv, f) for r, f in zip(p[rvc], fe)])
            xo = np.array([x_dom(cond, e, c, f) for e, f in zip(p[eqc], fe)])
            if feat == "rival":
                ok, ft, base = ~np.isnan(xr), xr, np.zeros(len(xr))
            else:
                ok = ~np.isnan(xo) & (~np.isnan(xr) if base_th else True)
                ft, base = xo, (base_th * np.nan_to_num(xr))
            e = p[ok]
            out.append(bloque(e.fixture_id, e[[f"{pre}{ln}_f1" for ln in lin]].to_numpy(float), lin, e[yc], ft[ok], base=base[ok]))
        return out
    lc = (2.5, 3.5, 4.5, 5.5, 6.5)
    r5, t5 = probar("E5", bloques_corners("pred_co_2025h2.csv", "rival"), bloques_corners("pred_co_2026.csv", "rival"), lc, -1, rng)
    res["E5_rival_corners_equipo"] = r5
    b6 = t5 if r5.get("estado") == "ENTRA" else 0.0
    res["E6_pases_propios_corners"], _ = probar("E6", bloques_corners("pred_co_2025h2.csv", "propio", b6),
                                                bloques_corners("pred_co_2026.csv", "propio", b6), lc, +1, rng)
    res["E6_pases_propios_corners"]["base_con_E5"] = bool(b6)
    json.dump(res, open(a.salida, "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
