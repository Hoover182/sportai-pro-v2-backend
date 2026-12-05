"""PREREGISTRO_sesgos_vs_mercado.md, partes A (1X2, favoritos) y C
(rematadores), con la enmienda 1. Escrito antes de ver resultados.

Uso desde backend/ (este worktree):
  python scripts/backtest_futbol/analizar_sesgos_ac.py --salida scripts/backtest_futbol/resultados_sesgos_ac.json
"""
import argparse
import json
import os
import pickle
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar as A  # noqa: E402
import analizar_tiros as AT  # noqa: E402
import analizar_jugadores as AJ  # noqa: E402

GAMMAS = (1.0, 1.15, 1.3, 1.5)
AS = (1.0, 1.1, 1.2, 1.35)
EPS = 1e-12


def estirar_1x2(P, g):
    q = np.power(np.clip(P, EPS, 1), g)
    return q / q.sum(axis=1, keepdims=True)


def logloss(P, y):
    return -np.log(np.clip(P[np.arange(len(y)), y], EPS, 1))


def preparar_1x2(rutas, crudo):
    d, _ = AT.preparar(rutas, crudo)
    d = d[d["p_local"].notna()].reset_index(drop=True)
    if "goles_90_local" in d.columns:
        gl = d["goles_90_local"].where(d["goles_90_local"].notna(), d["goles_local"])
        gv = d["goles_90_visitante"].where(d["goles_90_visitante"].notna(), d["goles_visitante"])
    else:
        gl, gv = d["goles_local"], d["goles_visitante"]
    ok = (gl.notna() & gv.notna()).to_numpy()
    d = d[ok].reset_index(drop=True)
    gl, gv = gl.to_numpy()[ok], gv.to_numpy()[ok]
    P = d[["p_local", "p_empate", "p_visitante"]].to_numpy(float)
    if P.max() > 1.5:
        P = P / 100
    y = np.where(gl > gv, 0, np.where(gl == gv, 1, 2))
    return d, P, y


def c4_fav(P, y, sem):
    f = P.argmax(axis=1)
    pf = P[np.arange(len(P)), f]
    m = pf >= 0.60
    dif = (y[m] == f[m]).astype(float) - pf[m]
    media, lo, hi = A.ic_bloques(dif, sem[m])
    return {"n": int(m.sum()), "prob_media": A.r4(pf[m].mean()), "tasa_real": A.r4((y[m] == f[m]).mean()),
            "d": A.r4(media), "ic90": [round(lo, 5), round(hi, 5)]}


def parte_a(a):
    A.SERVICES = os.path.abspath(a.servicios)
    sys.path.insert(0, A.SERVICES)
    import data_loader as DL
    DL.CSV_FUTBOL = os.path.abspath(a.csv)
    crudo, _, _ = A.cargar_resultados()
    e, Pe, ye = preparar_1x2(["pred_ti_2025h2.csv"], crudo)
    v, Pv, yv = preparar_1x2(["pred_ti_2026a.csv", "pred_ti_2026b.csv"], crudo)
    ll = {g: round(float(logloss(estirar_1x2(Pe, g), ye).mean()), 4) for g in GAMMAS}
    mejor = min(ll.values())
    g = min(x for x, val in ll.items() if val == mejor)
    sem = v["semana"].to_numpy()
    P1, Pg = estirar_1x2(Pv, 1.0), estirar_1x2(Pv, g)
    res = {"n_eleccion": len(e), "n_evaluacion": len(v), "logloss_eleccion": {str(k): x for k, x in ll.items()}, "gamma": g,
           "C4_favorito_actual": c4_fav(P1, yv, sem)}
    if g == 1.0:
        res["entra"] = False
        res["nota"] = "la eleccion deja gamma = 1: no cambia nada"
        return res
    r1 = AT.mejora(logloss(P1, yv), logloss(Pg, yv), sem)
    r1["pasa"] = bool(r1["ic90"][0] > 0)
    c4n, c4a = c4_fav(Pg, yv, sem), res["C4_favorito_actual"]
    c4n["pasa"] = bool(abs(c4n["d"]) <= 0.03 and c4n["ic90"][0] <= 0.03 and c4n["ic90"][1] >= -0.03
                       and abs(c4n["d"]) <= abs(c4a["d"]))
    emp = (yv == 1).astype(float)
    r3 = AT.mejora(A.brier_bin(P1[:, 1], emp), A.brier_bin(Pg[:, 1], emp), sem)
    r3["pasa"] = bool(r3["ic90"][1] >= 0)
    res.update({"1_logloss": r1, "2_C4_favorito": c4n, "3_brier_empate": r3,
                "entra": bool(r1["pasa"] and c4n["pasa"] and r3["pasa"])})
    res["informativo"] = {
        "calibracion_favorito_actual": A.calibracion_bandas(P1.max(axis=1), (yv == P1.argmax(axis=1)).astype(float)),
        "calibracion_favorito_nuevo": A.calibracion_bandas(Pg.max(axis=1), (yv == Pg.argmax(axis=1)).astype(float))}
    return res


def estirar_logit(p, a):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return 1 / (1 + np.exp(-a * np.log(p / (1 - p))))


def parte_c(a):
    filas = pickle.load(open(a.filas, "rb"))
    k = 5.0
    elec = [f for f in filas if AJ.INI_ELEC <= f["t"] < AJ.INI_EVAL]
    eva = [f for f in filas if AJ.INI_EVAL <= f["t"] < AJ.FIN_EVAL]
    res = {}
    for s in ("J-arco", "J-tiros2"):
        de, dv = AJ.tabla(elec, s, k), AJ.tabla(eva, s, k)
        br = {x: round(float(A.brier_bin(estirar_logit(de["p"].to_numpy(), x), de["y"].to_numpy()).mean()), 4) for x in AS}
        mejor = min(br.values())
        ae = min(x for x, val in br.items() if val == mejor)
        y, sem = dv["y"].to_numpy(), dv["semana"].to_numpy()
        p1, pa = dv["p"].to_numpy(), estirar_logit(dv["p"].to_numpy(), ae)
        r = {"brier_eleccion": {str(x): v for x, v in br.items()}, "a": ae, "C4_actual": AJ.c4_top(p1, y, sem)}
        if ae == 1.0:
            r.update({"entra": False, "nota": "la eleccion deja a = 1"})
        else:
            m = AT.mejora(A.brier_bin(p1, y), A.brier_bin(pa, y), sem)
            m["pasa"] = bool(m["ic90"][0] > 0)
            c4 = AJ.c4_top(pa, y, sem)
            r.update({"mejora_vs_HJ": m, "C4": c4, "entra": bool(m["pasa"] and c4["pasa"])})
        top = p1 >= np.quantile(p1, 0.95)
        r["informativo_5pct_mayor"] = {"n": int(top.sum()), "prob_actual": A.r4(p1[top].mean()),
                                       "prob_nueva": A.r4(pa[top].mean()), "tasa_real": A.r4(y[top].mean())}
        res[s] = r
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--servicios", default="../wt-main-localia/app/services")
    ap.add_argument("--csv", default="datos_tiros_eea826c.csv")
    ap.add_argument("--filas", default="scripts/backtest_futbol/resultados_jugadores.json.filas.pkl")
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    res = {"A_1x2_favoritos": parte_a(a), "C_rematadores": parte_c(a)}
    with open(a.salida, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str)[:7000])


if __name__ == "__main__":
    main()
