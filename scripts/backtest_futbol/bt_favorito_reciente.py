"""PREREGISTRO_favorito_reciente.md: F1-F3 fuerza del favorito (f = p_gana - p_rival), F4 cambio de etapa en remates."""
import argparse, json, os, sys
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt_estilo_v2 as V  # noqa: E402

GR_T, GO_T, GR_A, GR_C = -0.0511, 0.0207, -0.0469, -0.1148
SEM = 20261220
LADOS = (("L", "L", "V", "equipo_local", "equipo_visitante", "p_local", "p_visitante"),
         ("V", "V", "L", "equipo_visitante", "equipo_local", "p_visitante", "p_local"))


def probar(nombre, be, bv, lineas, rng):
    ne = len(set(np.concatenate([b["fid"] for b in be]))); nv = len(set(np.concatenate([b["fid"] for b in bv])))
    r = dict(partidos_eleccion=ne, partidos_evaluacion=nv)
    th = float(minimize_scalar(lambda t: sum(V.brier(be, t, lineas).values()), bounds=(-1, 1), method="bounded", options={"xatol": 1e-4}).x)
    r["parametro"] = round(th, 4)
    if th <= 0 or abs(th) < 0.01:
        r["estado"] = "cerrada sin evaluar (signo contrario o muy chico)"
    else:
        ref, var = V.brier(bv, 0.0, lineas), V.brier(bv, th, lineas)
        mej = np.array([ref[f] - var[f] for f in ref if f in var])
        bs = [rng.choice(mej, len(mej)).mean() for _ in range(2000)]
        r.update(mejora=round(float(mej.mean()), 5), ic90=[round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)])
        r["estado"] = (f"sin decidir: {nv} partidos" if nv < 1000 else ("ENTRA" if r["mejora"] > 0 and r["ic90"][0] > 0 else "NO ENTRA"))
    print(nombre, r)
    return r, th


def reciente(todo, eq, fecha):
    if eq not in todo:
        return np.nan
    t, sh = todo[eq]
    k = np.searchsorted(t, fecha, side="left")
    w = sh[:k]; w = w[~np.isnan(w)]
    a, b = w[-5:], w[-20:-5]
    if len(a) < 3 or len(b) < 8 or a.mean() <= 0 or b.mean() <= 0:
        return np.nan
    return float(np.log(a.mean() / b.mean()))


def main():
    ap = argparse.ArgumentParser()
    for k in ("servicios", "csv", "pases", "bt", "salida"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    V.A.SERVICES = os.path.abspath(a.servicios); sys.path.insert(0, V.A.SERVICES)
    import data_loader as DL
    DL.CSV_FUTBOL = os.path.abspath(a.csv)
    crudo, _, _ = V.A.cargar_resultados(); crudo = crudo.copy()
    pz = pd.read_csv(a.pases, usecols=["fecha", "equipo_local", "equipo_visitante", "pases_total_local", "pases_total_visitante",
                                       "tiros_total_local", "tiros_total_visitante"], low_memory=False)
    cond, todo = V.historias(pz)
    rng = np.random.default_rng(SEM)
    f64 = lambda s: pd.to_datetime(s, utc=True).dt.tz_convert(None).to_numpy("datetime64[ns]")  # noqa: E731
    xd = lambda eqs, c, fe: np.array([V.x_dom(cond, e, c, f) for e, f in zip(eqs, fe)])  # noqa: E731
    res, info = {}, {}

    def b_tiros(ruta, serie, feat, th1=0.0):
        d, _ = V.T.preparar([os.path.join(a.bt, ruta)], crudo); fe = f64(d.fecha); out = []
        for lado, c, crv, eqc, rvc, pc, prc in LADOS:
            s = f"{lado}-{serie}"; lin = V.T.lineas_de(d, s)
            xr, xo = xd(d[rvc], crv, fe), xd(d[eqc], c, fe)
            f = (d[pc] - d[prc]).to_numpy(float)
            if serie == "tiros":
                base = GR_T * xr + GO_T * np.nan_to_num(xo)
            else:
                base = GR_A * xr
            if feat == "f":
                ft = f
            else:
                ft = np.array([reciente(todo, e, t) for e, t in zip(d[eqc], fe)]); base = base + th1 * f
            ok = ~np.isnan(xr) & ~np.isnan(ft) & ~np.isnan(f) & d[f"proj_{s}"].notna().to_numpy(); e = d[ok]
            out.append(V.bloque(e.fixture_id, e[[f"o_{s}_{ln}" for ln in lin]].to_numpy(float), lin, V.T.real(e, s), ft[ok], base=base[ok]))
        return out

    def b_corners(ruta):
        p = pd.read_csv(os.path.join(a.bt, ruta))
        p = p[p.error.isna() & p.projl_f1.notna()].merge(
            crudo[["fixture_id", "fecha", "estado", "equipo_local", "equipo_visitante", "corners_local", "corners_visitante"]], on="fixture_id")
        p = p[p.estado.isin(V.A.TERMINADOS) & ((p.corners_local.fillna(0) + p.corners_visitante.fillna(0)) > 0)]
        fe = f64(p.fecha); out = []; lin = [2.5, 3.5, 4.5, 5.5, 6.5]
        for (lado, c, crv, eqc, rvc, pc, prc), pre, yc in zip(LADOS, ("l", "v"), ("corners_local", "corners_visitante")):
            xr = xd(p[rvc], crv, fe); f = (p[pc] - p[prc]).to_numpy(float); ok = ~np.isnan(xr) & ~np.isnan(f); e = p[ok]
            out.append(V.bloque(e.fixture_id, e[[f"{pre}{ln}_f1" for ln in lin]].to_numpy(float), lin, e[yc], f[ok], base=GR_C * xr[ok]))
        return out

    lt, la, lc = (9.5, 10.5, 11.5, 12.5, 13.5), (2.5, 3.5, 4.5, 5.5, 6.5), (2.5, 3.5, 4.5, 5.5, 6.5)
    ev1 = b_tiros("pred_loc_2026.csv", "tiros", "f")
    res["F1_favorito_remates"], t1 = probar("F1", b_tiros("pred_loc_2025h2_c1.csv", "tiros", "f"), ev1, lt, rng)
    res["F2_favorito_arco"], _ = probar("F2", b_tiros("pred_loc_2025h2_c1.csv", "arco", "f"), b_tiros("pred_loc_2026.csv", "arco", "f"), la, rng)
    res["F3_favorito_corners"], _ = probar("F3", b_corners("pred_co_2025h2.csv"), b_corners("pred_co_2026.csv"), lc, rng)
    th1 = t1 if res["F1_favorito_remates"].get("estado") == "ENTRA" else 0.0
    res["F4_reciente_remates"], _ = probar("F4", b_tiros("pred_loc_2025h2_c1.csv", "tiros", "r", th1), b_tiros("pred_loc_2026.csv", "tiros", "r", th1), lt, rng)
    res["F4_reciente_remates"]["base_con_F1"] = bool(th1)

    # informativo: over 20,5 remates del visitante favorito 55-65 % (2026), modelo antes/despues de F1 vs real
    d, _ = V.T.preparar([os.path.join(a.bt, "pred_loc_2026.csv")], crudo); fe = f64(d.fecha)
    xr, xo = xd(d.equipo_local, "L", fe), xd(d.equipo_visitante, "V", fe)
    m = d.p_visitante.between(0.55, 0.65) & ~np.isnan(xr) & d["o_V-tiros_20.5"].notna()
    e = d[m]; lin = V.T.lineas_de(d, "V-tiros"); P = e[[f"o_V-tiros_{ln}" for ln in lin]].to_numpy(float)
    f = (e.p_visitante - e.p_local).to_numpy(float); base = GR_T * xr[m] + GO_T * np.nan_to_num(xo[m])
    b0 = V.bloque(e.fixture_id, P, lin, e.tiros_total_visitante, f, base=base)
    info = dict(n=int(m.sum()), real_over205=round(float((e.tiros_total_visitante > 20.5).mean()), 3),
                modelo_estilo=round(float(np.nanmean(V.prob(b0, 0.0, 20.5))), 3),
                modelo_estilo_F1=round(float(np.nanmean(V.prob(b0, t1, 20.5))), 3))
    res["informativo_visitante_favorito_over205"] = info
    print("info", info)
    json.dump(res, open(a.salida, "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
