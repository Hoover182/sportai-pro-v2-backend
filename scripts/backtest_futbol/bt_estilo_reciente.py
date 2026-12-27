"""PREREGISTRO_estilo_reciente.md: R = xr5 - xr10 (estilo reciente del rival) sobre la base que ya entro."""
import argparse, json, os, sys
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bt_estilo_v2 as V  # noqa: E402

GR_T, GO_T, GR_G, GR_C = -0.0511, 0.0207, -0.1185, -0.1148
SEM = 20261227


def x5(cond, eq, c, fecha):
    """Como V.x_dom pero con los ultimos 5 partidos en la condicion (minimo 3)."""
    if (eq, c) not in cond:
        return np.nan
    t, p, _ = cond[(eq, c)]
    d = V._prev(t, p, fecha, 5, 3)
    return (d - 0.5) * 10 if not np.isnan(d) else np.nan


def probar(nombre, be, bv, lineas, rng):
    ne = len(set(np.concatenate([b["fid"] for b in be])))
    nv = len(set(np.concatenate([b["fid"] for b in bv])))
    r = dict(partidos_eleccion=ne, partidos_evaluacion=nv)
    th = float(minimize_scalar(lambda t: sum(V.brier(be, t, lineas).values()), bounds=(-0.3, 0.3), method="bounded", options={"xatol": 1e-5}).x)
    r["parametro"] = round(th, 4)
    if abs(th) < 0.005:
        r["estado"] = "cerrada sin evaluar (|theta| < 0,005)"
    else:
        ref, var = V.brier(bv, 0.0, lineas), V.brier(bv, th, lineas)
        mej = np.array([ref[f] - var[f] for f in ref if f in var])
        bs = [rng.choice(mej, len(mej)).mean() for _ in range(2000)]
        r.update(mejora=round(float(mej.mean()), 5), ic90=[round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)])
        r["estado"] = (f"sin decidir: {nv} partidos" if nv < 1000 else ("ENTRA" if r["mejora"] > 0 and r["ic90"][0] > 0 else "NO ENTRA"))
    print(nombre, r)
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
    pz = pd.read_csv(a.pases, usecols=["fecha", "equipo_local", "equipo_visitante", "pases_total_local", "pases_total_visitante",
                                       "tiros_total_local", "tiros_total_visitante"], low_memory=False)
    cond, _ = V.historias(pz)
    rng = np.random.default_rng(SEM)
    f64 = lambda s: pd.to_datetime(s, utc=True).dt.tz_convert(None).to_numpy("datetime64[ns]")  # noqa: E731
    LADOS = (("L", "L", "V", "equipo_local", "equipo_visitante"), ("V", "V", "L", "equipo_visitante", "equipo_local"))

    def xs(d, c, crv, eqc, rvc, fe):
        xo = np.array([V.x_dom(cond, e, c, f) for e, f in zip(d[eqc], fe)])
        xr = np.array([V.x_dom(cond, r, crv, f) for r, f in zip(d[rvc], fe)])
        r5 = np.array([x5(cond, r, crv, f) for r, f in zip(d[rvc], fe)])
        xs.R = r5 - xr  # nan si falta alguno: el partido queda afuera
        return xo, xr

    def b_tiros(ruta):
        d, _ = V.T.preparar([os.path.join(a.bt, ruta)], crudo); fe = f64(d.fecha); out = []
        for lado, c, crv, eqc, rvc in LADOS:
            s = f"{lado}-tiros"; lin = V.T.lineas_de(d, s); xo, xr = xs(d, c, crv, eqc, rvc, fe)
            ok = ~np.isnan(xo) & ~np.isnan(xr) & ~np.isnan(xs.R) & d[f"proj_{s}"].notna().to_numpy(); e = d[ok]
            out.append(V.bloque(e.fixture_id, e[[f"o_{s}_{ln}" for ln in lin]].to_numpy(float), lin, V.T.real(e, s),
                                xs.R[ok], base=GR_T * xr[ok] + GO_T * xo[ok]))
        return out

    def b_goles(ruta):
        p = pd.read_csv(os.path.join(a.bt, ruta), usecols=["fixture_id", "error", "mu_local", "mu_visitante"])
        p = p[p.error.isna() & p.mu_local.notna()].merge(crudo[["fixture_id", "fecha", "equipo_local", "equipo_visitante", "gl", "gv"]], on="fixture_id")
        p = p[p.gl.notna()]; fe = f64(p.fecha); out = []
        for (lado, c, crv, eqc, rvc), mu, yc in zip(LADOS, ("mu_local", "mu_visitante"), ("gl", "gv")):
            xo, xr = xs(p, c, crv, eqc, rvc, fe); ok = ~np.isnan(xo) & ~np.isnan(xr) & ~np.isnan(xs.R); e = p[ok]
            out.append(V.bloque(e.fixture_id, None, [], e[yc], xs.R[ok], base=GR_G * xr[ok], mu=e[mu].to_numpy(float)))
        return out

    def b_corners(ruta):
        p = pd.read_csv(os.path.join(a.bt, ruta))
        p = p[p.error.isna() & p.projl_f1.notna()].merge(
            crudo[["fixture_id", "fecha", "estado", "equipo_local", "equipo_visitante", "corners_local", "corners_visitante"]], on="fixture_id")
        p = p[p.estado.isin(V.A.TERMINADOS) & ((p.corners_local.fillna(0) + p.corners_visitante.fillna(0)) > 0)]
        fe = f64(p.fecha); out = []; lin = [2.5, 3.5, 4.5, 5.5, 6.5]
        for (lado, c, crv, eqc, rvc), pre, yc in zip(LADOS, ("l", "v"), ("corners_local", "corners_visitante")):
            xo, xr = xs(p, c, crv, eqc, rvc, fe); ok = ~np.isnan(xo) & ~np.isnan(xr) & ~np.isnan(xs.R); e = p[ok]
            out.append(V.bloque(e.fixture_id, e[[f"{pre}{ln}_f1" for ln in lin]].to_numpy(float), lin, e[yc], xs.R[ok], base=GR_C * xr[ok]))
        return out

    res = {}
    res["R1_reciente_remates"] = probar("R1", b_tiros("pred_loc_2025h2_c1.csv"), b_tiros("pred_loc_2026.csv"), (9.5, 10.5, 11.5, 12.5, 13.5), rng)
    res["R2_reciente_goles"] = probar("R2", b_goles("pred_ga_2025h2.csv"), b_goles("pred_ga_2026.csv"), (0.5, 1.5, 2.5), rng)
    res["R3_reciente_corners"] = probar("R3", b_corners("pred_co_2025h2.csv"), b_corners("pred_co_2026.csv"), (2.5, 3.5, 4.5, 5.5, 6.5), rng)
    json.dump(res, open(a.salida, "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
