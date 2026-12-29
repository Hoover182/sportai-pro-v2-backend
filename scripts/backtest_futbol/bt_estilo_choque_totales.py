"""PREREGISTRO_estilo_choque_totales.md: T1 goles totales (1,5/2,5/3,5) y T2 ambos marcan con E4 + choque H2 congelados.

Uso: python bt_estilo_choque_totales.py --servicios S --csv datos_tiros_eea826c.csv --pases futbol_partidos.csv --bt <backend-futbol-bt> --salida X.json
"""
import argparse, json, os, sys
import numpy as np
import pandas as pd
from scipy.stats import poisson
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import bt_estilo_v2 as V  # noqa: E402
import bt_estilo_choque as B  # noqa: E402

GR_G, SEM, LIN = -0.1185, 20261229, (1.5, 2.5, 3.5)


def p_over(ml, mv, ln):
    return 1 - poisson.cdf(np.floor(ln), ml + mv)


def p_ambos(ml, mv):
    return (1 - np.exp(-ml)) * (1 - np.exp(-mv))


def resumen(ref, var, rng, nombre):
    mej = ref - var
    bs = [rng.choice(mej, len(mej)).mean() for _ in range(2000)]
    r = dict(partidos=int(len(mej)), mejora=round(float(mej.mean()), 5),
             ic90=[round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)])
    r["estado"] = (f"sin decidir: {len(mej)} partidos" if len(mej) < 1000 else ("ENTRA" if r["mejora"] > 0 and r["ic90"][0] > 0 else "NO ENTRA"))
    print(nombre, r, flush=True)
    return r


def p70(P, Y):
    lado = P >= 0.5; pp = np.where(lado, P, 1 - P); yy = np.where(lado, Y, 1 - Y); ok = pp >= 0.70
    return dict(n=int(ok.sum()), promete=round(float(pp[ok].mean()), 4), acierta=round(float(yy[ok].mean()), 4))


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
    th = P["H2_choque_goles"]["theta_por_celda"]   # [local, visitante], claves "LxV"

    p = pd.read_csv(os.path.join(a.bt, "pred_ga_2026.csv"), usecols=["fixture_id", "error", "mu_local", "mu_visitante", "o15_s1", "o25_s1", "o35_s1", "ambos_s1"])
    p = p[p.error.isna() & p.mu_local.notna()].merge(crudo[["fixture_id", "fecha", "equipo_local", "equipo_visitante", "gl", "gv"]], on="fixture_id")
    p = p[p.gl.notna() & p.gv.notna() & p.o25_s1.notna() & p.ambos_s1.notna()].reset_index(drop=True)
    fe = pd.to_datetime(p.fecha, utc=True).dt.tz_convert(None).to_numpy("datetime64[ns]")

    def tipo(eq, c, f):
        v = B.perfil(H, eq, c, f)
        return -1 if np.isnan(v).any() else int(np.argmin((((v - media) / desvio - cen) ** 2).sum(1)))
    xl = np.array([V.x_dom(cond, e, "L", f) for e, f in zip(p.equipo_local, fe)])
    xv = np.array([V.x_dom(cond, e, "V", f) for e, f in zip(p.equipo_visitante, fe)])
    tl = np.array([tipo(e, "L", f) for e, f in zip(p.equipo_local, fe)])
    tv = np.array([tipo(e, "V", f) for e, f in zip(p.equipo_visitante, fe)])
    ok = ~np.isnan(xl) & ~np.isnan(xv) & (tl >= 0) & (tv >= 0)
    p, xl, xv, tl, tv = p[ok].reset_index(drop=True), xl[ok], xv[ok], tl[ok], tv[ok]
    cel = [f"{i}x{j}" for i, j in zip(tl, tv)]
    ml, mv = p.mu_local.to_numpy(float), p.mu_visitante.to_numpy(float)
    e4l, e4v = GR_G * xv, GR_G * xl
    chl = np.array([th[0].get(c, 0.0) for c in cel]); chv = np.array([th[1].get(c, 0.0) for c in cel])
    tot = (p.gl + p.gv).to_numpy(float); amb = ((p.gl > 0) & (p.gv > 0)).to_numpy(float)
    cl = lambda x: np.clip(x, 0.001, 0.999)  # noqa: E731

    def variantes(al, av):
        ml2, mv2 = ml * np.exp(al), mv * np.exp(av)
        o = {ln: cl(p[f"o{str(ln).replace('.', '')}_s1"].to_numpy(float) + p_over(ml2, mv2, ln) - p_over(ml, mv, ln)) for ln in LIN}
        am = cl(p.ambos_s1.to_numpy(float) + p_ambos(ml2, mv2) - p_ambos(ml, mv))
        return o, am

    o_ref = {ln: p[f"o{str(ln).replace('.', '')}_s1"].to_numpy(float) for ln in LIN}; a_ref = p.ambos_s1.to_numpy(float)
    o_ch, a_ch = variantes(e4l + chl, e4v + chv)
    o_e4, a_e4 = variantes(e4l, e4v)
    bt = lambda o: sum((o[ln] - (tot > ln)) ** 2 for ln in LIN)  # noqa: E731
    rng = np.random.default_rng(SEM)
    res = {}
    res["T1_goles_totales"] = resumen(bt(o_ref), bt(o_ch), rng, "T1")
    res["T2_ambos_marcan"] = resumen((a_ref - amb) ** 2, (a_ch - amb) ** 2, rng, "T2")
    res["descriptivo"] = dict(
        solo_E4_totales=resumen(bt(o_ref), bt(o_e4), rng, "T1 solo E4"),
        solo_E4_ambos=resumen((a_ref - amb) ** 2, (a_e4 - amb) ** 2, rng, "T2 solo E4"),
        choque_sobre_E4_totales=resumen(bt(o_e4), bt(o_ch), rng, "T1 choque sobre E4"),
        choque_sobre_E4_ambos=resumen((a_e4 - amb) ** 2, (a_ch - amb) ** 2, rng, "T2 choque sobre E4"),
        p70_totales=dict(sin=p70(np.concatenate([o_ref[l] for l in LIN]), np.concatenate([(tot > l).astype(float) for l in LIN])),
                         con=p70(np.concatenate([o_ch[l] for l in LIN]), np.concatenate([(tot > l).astype(float) for l in LIN]))),
        p70_ambos=dict(sin=p70(a_ref, amb), con=p70(a_ch, amb)))
    print(json.dumps(res["descriptivo"]["p70_totales"]), json.dumps(res["descriptivo"]["p70_ambos"]))
    json.dump(res, open(a.salida, "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
