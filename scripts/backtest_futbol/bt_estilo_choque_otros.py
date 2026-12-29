"""PREREGISTRO_estilo_choque_otros.md: O1 1X2 y O2 handicap +-1,5 (E4 + H2 congelados), O3 arco por equipo y
O4 tarjetas por equipo (theta por celda ajustado en eleccion). Tipos con los centros congelados de H1-H4.

Uso: python bt_estilo_choque_otros.py --servicios S --csv datos_tiros_eea826c.csv --pases futbol_partidos.csv --bt <backend-futbol-bt> --salida X.json
"""
import argparse, json, os, sys
import numpy as np
import pandas as pd
from scipy.stats import poisson
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import bt_estilo_v2 as V  # noqa: E402
import bt_estilo_choque as B  # noqa: E402
import bt_estilo_choque_totales as TT  # noqa: E402

GR_G, GR_A, SEM, K = -0.1185, -0.0469, 20261229, 4
KG = np.arange(11)


def m1x2(ml, mv):
    a, b = poisson.pmf(KG[None, :], ml[:, None]), poisson.pmf(KG[None, :], mv[:, None])
    M = a[:, :, None] * b[:, None, :]
    i, j = np.meshgrid(KG, KG, indexing="ij")
    return (np.stack([(M * (i > j)).sum((1, 2)), (M * (i == j)).sum((1, 2)), (M * (i < j)).sum((1, 2))], 1),
            np.stack([(M * (i - j >= 2)).sum((1, 2)), (M * (j - i >= 2)).sum((1, 2))], 1))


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
    cond, _ = V.historias(pz[cols[:3] + ["pases_total_local", "pases_total_visitante", "tiros_total_local", "tiros_total_visitante"]])
    H = B.historias6(pz); del pz
    P = json.load(open(os.path.join(AQUI, "resultados_estilo_choque.json")))
    media, desvio, cen = np.array(P["media"]), np.array(P["desvio"]), np.array(P["centros_std"])
    th = P["H2_choque_goles"]["theta_por_celda"]
    f64 = lambda s: pd.to_datetime(s, utc=True).dt.tz_convert(None).to_numpy("datetime64[ns]")  # noqa: E731
    bt = lambda r: os.path.join(a.bt, r)  # noqa: E731

    def tipo(eq, c, f):
        v = B.perfil(H, eq, c, f)
        return -1 if np.isnan(v).any() else int(np.argmin((((v - media) / desvio - cen) ** 2).sum(1)))

    def marcar(d):
        fe = f64(d.fecha)
        d["_xo_l"] = np.array([V.x_dom(cond, e, "L", f) for e, f in zip(d.equipo_local, fe)], float)
        d["_xo_v"] = np.array([V.x_dom(cond, e, "V", f) for e, f in zip(d.equipo_visitante, fe)], float)
        tl = np.array([tipo(e, "L", f) for e, f in zip(d.equipo_local, fe)])
        tv = np.array([tipo(e, "V", f) for e, f in zip(d.equipo_visitante, fe)])
        d["_cel"] = np.where((tl >= 0) & (tv >= 0), tl * K + tv, -1)
        return d

    rng = np.random.default_rng(SEM)
    res = {}

    # ---------- O1 / O2: goles con E4 + H2 congelados ----------
    p = pd.read_csv(bt("pred_ga_2026.csv"), usecols=["fixture_id", "error", "mu_local", "mu_visitante", "pl_s1", "pe_s1", "pv_s1"])
    p = p[p.error.isna() & p.mu_local.notna() & p.pl_s1.notna()].merge(crudo[["fixture_id", "fecha", "equipo_local", "equipo_visitante", "gl", "gv"]], on="fixture_id")
    p = marcar(p[p.gl.notna() & p.gv.notna()].reset_index(drop=True))
    p = p[~np.isnan(p._xo_l) & ~np.isnan(p._xo_v) & (p._cel >= 0)].reset_index(drop=True)
    cel = [f"{c // K}x{c % K}" for c in p._cel]
    ml, mv = p.mu_local.to_numpy(float), p.mu_visitante.to_numpy(float)
    al = GR_G * p._xo_v.to_numpy() + np.array([th[0].get(c, 0.0) for c in cel])
    av = GR_G * p._xo_l.to_numpy() + np.array([th[1].get(c, 0.0) for c in cel])
    r0, h0 = m1x2(ml, mv)
    r1, h1 = m1x2(ml * np.exp(al), mv * np.exp(av))
    ref = p[["pl_s1", "pe_s1", "pv_s1"]].to_numpy(float)
    ref = ref / ref.sum(1, keepdims=True)
    var = np.clip(ref + r1 - r0, 0.001, 0.999); var = var / var.sum(1, keepdims=True)
    gl, gv = p.gl.to_numpy(float), p.gv.to_numpy(float)
    Y = np.stack([gl > gv, gl == gv, gl < gv], 1).astype(float)
    res["O1_1x2"] = TT.resumen(((ref - Y) ** 2).sum(1), ((var - Y) ** 2).sum(1), rng, "O1 1X2")
    # doble oportunidad (descriptivo)
    dc = lambda q: np.stack([q[:, 0] + q[:, 1], q[:, 1] + q[:, 2]], 1)  # noqa: E731
    Yd = np.stack([gl >= gv, gl <= gv], 1).astype(float)
    res["O1_doble_oportunidad_descriptivo"] = TT.resumen(((dc(ref) - Yd) ** 2).sum(1), ((dc(var) - Yd) ** 2).sum(1), rng, "O1 DC")
    Yh = np.stack([gl - gv >= 2, gv - gl >= 2], 1).astype(float)
    res["O2_handicap_1.5"] = TT.resumen(((h0 - Yh) ** 2).sum(1), ((h1 - Yh) ** 2).sum(1), rng, "O2 handicap")

    # ---------- O3 arco por equipo / O4 tarjetas por equipo: theta por celda ----------
    def t_arco(ruta):
        d, _ = V.T.preparar([bt(ruta)], crudo)
        return marcar(d)

    def t_tar(ruta):
        cl = ["fixture_id", "error"] + [f"{s}{x}.5_base" for s in "lv" for x in range(4)]
        d = pd.read_csv(bt(ruta), usecols=cl)
        d = d[d.error.isna() & d["l0.5_base"].notna()].merge(
            crudo[["fixture_id", "fecha", "estado", "equipo_local", "equipo_visitante", "corners_local", "corners_visitante", "tarjetas_local", "tarjetas_visitante"]], on="fixture_id")
        d = d[d.estado.isin(V.A.TERMINADOS) & ((d.corners_local.fillna(0) + d.corners_visitante.fillna(0)) > 0)].reset_index(drop=True)
        return marcar(d)

    def lados_arco(d):
        out = []
        for s, xr in (("L-arco", d._xo_v), ("V-arco", d._xo_l)):
            lin = [ln for ln in V.T.lineas_de(d, s) if ln <= 7.5]
            ok = (~np.isnan(xr) & d[f"proj_{s}"].notna() & (d._cel >= 0)).to_numpy()
            e = d[ok]; base = (GR_A * xr[ok]).to_numpy()
            out.append((e.fixture_id.to_numpy(), e[[f"o_{s}_{ln}" for ln in lin]].to_numpy(float), lin, V.T.real(e, s).to_numpy(float),
                        base, e[f"proj_{s}"].to_numpy(float) * np.exp(base), e._cel.to_numpy(), None))
        return out

    def lados_tar(d):
        out = []; lin = [0.5, 1.5, 2.5, 3.5]
        for pre, yc in (("l", "tarjetas_local"), ("v", "tarjetas_visitante")):
            ok = (d._cel >= 0).to_numpy(); e = d[ok]
            Pm = e[[f"{pre}{ln}_base" for ln in lin]].to_numpy(float)
            # proyeccion para el theta: media aproximada = suma de P(>k) sobre las lineas
            out.append((e.fixture_id.to_numpy(), Pm, lin, e[yc].fillna(0).to_numpy(float), np.zeros(len(e)), Pm.sum(1), e._cel.to_numpy(), None))
        return out

    for hid, fn, rE, rV, lineas in (("O3_arco_por_equipo", lados_arco, None, None, (1.5, 2.5, 3.5, 4.5, 5.5, 6.5)),
                                    ("O4_tarjetas_por_equipo", lados_tar, None, None, (0.5, 1.5, 2.5))):
        if hid.startswith("O3"):
            dE, dV = t_arco("pred_loc_2025h2_c1.csv"), t_arco("pred_loc_2026.csv")
        else:
            dE, dV = t_tar("pred_ar_2025h2.csv"), t_tar("pred_ar_2026.csv")
        le, lv = fn(dE), fn(dV)
        ths = [B.thetas(np.isfinite(yh) & np.isfinite(y), cel_, y, yh) for (_, _, _, y, _, yh, cel_, _) in le]
        bl = lambda L: [V.bloque(fid, Pm, lin, y, np.array([ths[i].get(int(c), 0.0) for c in cel_]), base=base, mu=mu_)  # noqa: E731
                        for i, (fid, Pm, lin, y, base, yh, cel_, mu_) in enumerate(L)]
        r = B.evaluar(hid, bl(le), bl(lv), lineas, rng)
        r["theta_por_celda"] = [{f"{c // K}x{c % K}": round(v, 4) for c, v in t.items()} for t in ths]
        res[hid] = r
        del dE, dV
    json.dump(res, open(a.salida, "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
