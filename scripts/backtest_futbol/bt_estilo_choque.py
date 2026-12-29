"""PREREGISTRO_estilo_choque.md: perfiles de 6 medidas por condicion, 4 tipos (k-means), 16 celdas local x visitante.
H1 remates por equipo, H2 goles por equipo, H3 corners por equipo, H4 tarjetas totales.

Uso: python bt_estilo_choque.py --servicios S --csv datos_tiros_eea826c.csv --pases futbol_partidos.csv --bt <backend-futbol-bt> --salida X.json
"""
import argparse, json, os, sys
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt_estilo_v2 as V  # noqa: E402

GR_T, GO_T, GR_G, GR_C = -0.0511, 0.0207, -0.1185, -0.1148
SEM, KTIPOS, PSEUDO = 20261229, 4, 50
MEDIDAS = ["pases", "rem_prop", "rem_rec", "dentro", "corners", "faltas"]


def historias6(pz):
    pz = pz.copy()
    pz["t"] = pd.to_datetime(pz.fecha, utc=True, errors="coerce").dt.tz_convert(None)
    tot = pz.pases_total_local + pz.pases_total_visitante
    pz = pz[pz.t.notna() & (tot > 0)].sort_values("t")
    tot = pz.pases_total_local + pz.pases_total_visitante
    out = {}
    for c, a, b in (("L", "local", "visitante"), ("V", "visitante", "local")):
        f = pd.DataFrame({
            "t": pz.t, "eq": pz[f"equipo_{a}"],
            "pases": pz[f"pases_total_{a}"] / tot,
            "rem_prop": pz[f"tiros_total_{a}"], "rem_rec": pz[f"tiros_total_{b}"],
            "dentro": np.where(pz[f"tiros_total_{a}"] > 0, pz[f"tiros_dentro_{a}"] / pz[f"tiros_total_{a}"], np.nan),
            "corners": pz[f"corners_{a}"], "faltas": pz[f"faltas_{a}"]})
        for e, h in f.groupby("eq"):
            out[(e, c)] = (h.t.to_numpy("datetime64[ns]"), h[MEDIDAS].to_numpy(float))
    return out


def perfil(H, eq, c, fecha):
    if (eq, c) not in H:
        return np.full(6, np.nan)
    t, M = H[(eq, c)]
    k = np.searchsorted(t, fecha, side="left")
    w = M[max(0, k - 10):k]
    if len(w) < 5:
        return np.full(6, np.nan)
    with np.errstate(all="ignore"):
        m = np.nanmean(w, axis=0) if len(w) else np.full(6, np.nan)
    n = (~np.isnan(w)).sum(axis=0)
    m[n < 5] = np.nan
    return m


def thetas(cel_ok, cel, y, yhat):
    """theta por celda centrado en el total (pre-registro)."""
    K = PSEUDO * np.nanmean(yhat[cel_ok])
    tot = np.log(np.nansum(y[cel_ok]) / np.nansum(yhat[cel_ok]))
    th = {}
    for c in np.unique(cel[cel_ok]):
        s = cel_ok & (cel == c)
        th[int(c)] = float(np.log((np.nansum(y[s]) + K) / (np.nansum(yhat[s]) + K)) - tot)
    return th


def evaluar(nombre, be, bv, lineas, rng):
    ne = len(set(np.concatenate([b["fid"] for b in be])))
    nv = len(set(np.concatenate([b["fid"] for b in bv])))
    r = dict(partidos_eleccion=ne, partidos_evaluacion=nv)
    ref, var = V.brier(bv, 0.0, lineas), V.brier(bv, 1.0, lineas)
    mej = np.array([ref[f] - var[f] for f in ref if f in var])
    bs = [rng.choice(mej, len(mej)).mean() for _ in range(2000)]
    r.update(mejora=round(float(mej.mean()), 5), ic90=[round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)])
    r["estado"] = (f"sin decidir: {nv} partidos" if nv < 1000 else ("ENTRA" if r["mejora"] > 0 and r["ic90"][0] > 0 else "NO ENTRA"))
    # descriptivo: lado mas probable con p >= 0,70
    for th, et in ((0.0, "sin"), (1.0, "con")):
        P, Y = [], []
        for b in bv:
            for ln in lineas:
                p = V.prob(b, th, ln); y = (b["y"] > ln).astype(float)
                lado = p >= 0.5; pp = np.where(lado, p, 1 - p); yy = np.where(lado, y, 1 - y)
                ok = ~np.isnan(pp) & (pp >= 0.70); P.append(pp[ok]); Y.append(yy[ok])
        P, Y = np.concatenate(P), np.concatenate(Y)
        r[f"p70_{et}"] = dict(n=int(len(P)), promete=round(float(P.mean()), 4) if len(P) else None, acierta=round(float(Y.mean()), 4) if len(P) else None)
    print(nombre, r, flush=True)
    return r


def main():
    ap = argparse.ArgumentParser()
    for k in ("servicios", "csv", "pases", "bt", "salida"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    V.A.SERVICES = os.path.abspath(a.servicios); sys.path.insert(0, V.A.SERVICES)
    import data_loader as DL
    DL.CSV_FUTBOL = os.path.abspath(a.csv)
    crudo, _, _ = V.A.cargar_resultados(); crudo = crudo.copy()
    crudo["gl"], crudo["gv"] = V.A.goles_90(crudo)
    cols = ["fecha", "equipo_local", "equipo_visitante"] + [f"{m}_{s}" for m in ("pases_total", "tiros_total", "tiros_dentro", "corners", "faltas") for s in ("local", "visitante")]
    pz = pd.read_csv(a.pases, usecols=cols, low_memory=False, encoding="utf-8-sig")
    cond, _ = V.historias(pz[["fecha", "equipo_local", "equipo_visitante", "pases_total_local", "pases_total_visitante", "tiros_total_local", "tiros_total_visitante"]])
    H = historias6(pz); del pz
    rng = np.random.default_rng(SEM)
    f64 = lambda s: pd.to_datetime(s, utc=True).dt.tz_convert(None).to_numpy("datetime64[ns]")  # noqa: E731
    bt = lambda r: os.path.join(a.bt, r)  # noqa: E731

    # --- tablas por periodo (una fila por partido) ---
    def t_remates(ruta):
        d, _ = V.T.preparar([bt(ruta)], crudo); return d

    def t_goles(ruta):
        p = pd.read_csv(bt(ruta), usecols=["fixture_id", "error", "mu_local", "mu_visitante"])
        p = p[p.error.isna() & p.mu_local.notna()].merge(crudo[["fixture_id", "fecha", "equipo_local", "equipo_visitante", "gl", "gv"]], on="fixture_id")
        return p[p.gl.notna()].reset_index(drop=True)

    def t_corners(ruta):
        p = pd.read_csv(bt(ruta))
        p = p[p.error.isna() & p.projl_f1.notna()].merge(
            crudo[["fixture_id", "fecha", "estado", "equipo_local", "equipo_visitante", "corners_local", "corners_visitante"]], on="fixture_id")
        return p[p.estado.isin(V.A.TERMINADOS) & ((p.corners_local.fillna(0) + p.corners_visitante.fillna(0)) > 0)].reset_index(drop=True)

    def t_tarjetas(ruta):
        p = pd.read_csv(bt(ruta), usecols=["fixture_id", "error", "proj_base"] + [f"o{x}.5_base" for x in range(2, 8)])
        p = p[p.error.isna() & p.proj_base.notna()].merge(
            crudo[["fixture_id", "fecha", "estado", "equipo_local", "equipo_visitante", "corners_local", "corners_visitante", "tarjetas_local", "tarjetas_visitante"]], on="fixture_id")
        p = p[p.estado.isin(V.A.TERMINADOS) & ((p.corners_local.fillna(0) + p.corners_visitante.fillna(0)) > 0)].reset_index(drop=True)
        p["tj"] = p.tarjetas_local.fillna(0) + p.tarjetas_visitante.fillna(0)
        return p

    T = {}
    for per, sfx in (("E", "2025h2"), ("V", "2026")):
        T[("rem", per)] = t_remates("pred_loc_2025h2_c1.csv" if per == "E" else "pred_loc_2026.csv")
        T[("gol", per)] = t_goles(f"pred_ga_{sfx}.csv")
        T[("cor", per)] = t_corners(f"pred_co_{sfx}.csv")
        T[("tar", per)] = t_tarjetas(f"pred_ar_{sfx}.csv")

    # --- perfiles ---
    for k, d in T.items():
        fe = f64(d.fecha)
        d["_pl"] = list(np.array([perfil(H, e, "L", f) for e, f in zip(d.equipo_local, fe)]))
        d["_pv"] = list(np.array([perfil(H, e, "V", f) for e, f in zip(d.equipo_visitante, fe)]))
        d["_xo_l"] = [V.x_dom(cond, e, "L", f) for e, f in zip(d.equipo_local, fe)]
        d["_xo_v"] = [V.x_dom(cond, e, "V", f) for e, f in zip(d.equipo_visitante, fe)]

    # --- k-means solo con perfiles de eleccion (union de partidos, los dos lados) ---
    pe = {}
    for (m, per), d in T.items():
        if per == "E":
            for fid, pl, pv in zip(d.fixture_id, d._pl, d._pv):
                pe[(fid, "L")] = pl; pe[(fid, "V")] = pv
    X = np.array([v for v in pe.values() if not np.isnan(v).any()])
    mu, sd = X.mean(0), X.std(0)
    km = KMeans(n_clusters=KTIPOS, n_init=20, random_state=SEM).fit((X - mu) / sd)
    centros = km.cluster_centers_ * sd + mu
    print("perfiles eleccion:", len(X))
    for i, c in enumerate(centros):
        print(" tipo", i, dict(zip(MEDIDAS, np.round(c, 3))), "n", int((km.labels_ == i).sum()))

    def tipo(P):
        P = np.stack(P); ok = ~np.isnan(P).any(1); t = np.full(len(P), -1)
        if ok.any():
            t[ok] = km.predict((P[ok] - mu) / sd)
        return t

    for d in T.values():
        d["_tl"], d["_tv"] = tipo(d._pl), tipo(d._pv)
        d["_cel"] = np.where((d._tl >= 0) & (d._tv >= 0), d._tl * KTIPOS + d._tv, -1)
        d["_xo_l"] = d._xo_l.astype(float); d["_xo_v"] = d._xo_v.astype(float)

    res = dict(centros={str(i): dict(zip(MEDIDAS, [round(float(x), 3) for x in c])) for i, c in enumerate(centros)},
               perfiles_eleccion=int(len(X)), media=[float(x) for x in mu], desvio=[float(x) for x in sd],
               centros_std=[[float(x) for x in c] for c in km.cluster_centers_])

    # --- bloques por mercado: devuelve lista de (fid, P, lineas, y, base, yhat, cel) por lado ---
    def lados_rem(d):
        out = []
        for s, xo, xr in (("L-tiros", d._xo_l, d._xo_v), ("V-tiros", d._xo_v, d._xo_l)):
            lin = V.T.lineas_de(d, s)
            ok = (~np.isnan(xo) & ~np.isnan(xr) & d[f"proj_{s}"].notna() & (d._cel >= 0)).to_numpy()
            e = d[ok]; base = (GR_T * xr[ok] + GO_T * xo[ok]).to_numpy()
            out.append((e.fixture_id.to_numpy(), e[[f"o_{s}_{ln}" for ln in lin]].to_numpy(float), lin, V.T.real(e, s).to_numpy(float),
                        base, e[f"proj_{s}"].to_numpy(float) * np.exp(base), e._cel.to_numpy(), None))
        return out

    def lados_gol(d):
        out = []
        for mu_c, yc, xr in (("mu_local", "gl", d._xo_v), ("mu_visitante", "gv", d._xo_l)):
            ok = (~np.isnan(xr) & (d._cel >= 0)).to_numpy(); e = d[ok]; base = (GR_G * xr[ok]).to_numpy()
            m = e[mu_c].to_numpy(float)
            out.append((e.fixture_id.to_numpy(), None, [], e[yc].to_numpy(float), base, m * np.exp(base), e._cel.to_numpy(), m))
        return out

    def lados_cor(d):
        out = []; lin = [2.5, 3.5, 4.5, 5.5, 6.5]
        for pre, yc, xr in (("l", "corners_local", d._xo_v), ("v", "corners_visitante", d._xo_l)):
            ok = (~np.isnan(xr) & (d._cel >= 0)).to_numpy(); e = d[ok]; base = (GR_C * xr[ok]).to_numpy()
            out.append((e.fixture_id.to_numpy(), e[[f"{pre}{ln}_f1" for ln in lin]].to_numpy(float), lin, e[yc].to_numpy(float),
                        base, e[f"proj{pre}_f1"].to_numpy(float) * np.exp(base), e._cel.to_numpy(), None))
        return out

    def lados_tar(d):
        lin = [2.5, 3.5, 4.5, 5.5, 6.5, 7.5]; ok = (d._cel >= 0).to_numpy(); e = d[ok]
        return [(e.fixture_id.to_numpy(), e[[f"o{ln}_base" for ln in lin]].to_numpy(float), lin, e.tj.to_numpy(float),
                 np.zeros(len(e)), e.proj_base.to_numpy(float), e._cel.to_numpy(), None)]

    def bloques(lados, ths):
        return [V.bloque(fid, P, lin, y, np.array([ths[i].get(int(c), 0.0) for c in cel]), base=base, mu=mu_)
                for i, (fid, P, lin, y, base, yh, cel, mu_) in enumerate(lados)]

    rng = np.random.default_rng(SEM)
    for hid, m, fn, lineas in (("H1_choque_remates", "rem", lados_rem, (9.5, 10.5, 11.5, 12.5, 13.5)),
                               ("H2_choque_goles", "gol", lados_gol, (0.5, 1.5, 2.5)),
                               ("H3_choque_corners", "cor", lados_cor, (2.5, 3.5, 4.5, 5.5, 6.5)),
                               ("H4_choque_tarjetas", "tar", lados_tar, (2.5, 3.5, 4.5, 5.5, 6.5, 7.5))):
        le, lv = fn(T[(m, "E")]), fn(T[(m, "V")])
        ths = [thetas(np.isfinite(yh) & np.isfinite(y), cel, y, yh) for (_, _, _, y, _, yh, cel, _) in le]
        r = evaluar(hid, bloques(le, ths), bloques(lv, ths), lineas, rng)
        r["theta_por_celda"] = [{f"{c // KTIPOS}x{c % KTIPOS}": round(v, 4) for c, v in t.items()} for t in ths]
        res[hid] = r
        json.dump(res, open(a.salida, "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
