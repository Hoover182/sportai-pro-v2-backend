"""Modelo vs cierre sin margen (Pinnacle 1X2 y mas/menos 2,5; ambos marcan vs consenso).
Sigue PREREGISTRO_clv_pinnacle.md (commit 0ccfb21). Una sola corrida.

Uso: python bt_clv_pinnacle.py <pred_csv> <cierres_dir> <partidos_csv> <historial_csv> <salida_json>
"""
import glob
import json
import sys
import unicodedata

import numpy as np
import pandas as pd
from scipy.optimize import minimize

PRED, CIERRES, PARTIDOS, HIST, SALIDA = sys.argv[1:6]
RNG = np.random.default_rng(2026)
B = 2000
EPS = 1e-6


def cargar_cierres():
    fs = sorted(glob.glob(f"{CIERRES}/*.csv.gz"))
    d = pd.concat(pd.read_csv(f) for f in fs)
    d = d.sort_values("actualizada").drop_duplicates(["fixture_id", "casa", "mercado", "seleccion"], keep="last")
    return d


def novig(grupo, sels):
    q = {s: grupo.get(s) for s in sels}
    if any(v is None or not np.isfinite(v) or v <= 1 for v in q.values()):
        return None
    inv = {s: 1 / v for s, v in q.items()}
    t = sum(inv.values())
    return {s: inv[s] / t for s in sels}


def referencias(c):
    ref = {}
    pin = c[c.casa == "Pinnacle"]
    for fid, g in pin[pin.mercado == "Match Winner"].groupby("fixture_id"):
        r = novig(dict(zip(g.seleccion, g.cuota)), ["Home", "Draw", "Away"])
        if r:
            ref.setdefault(fid, {})["1x2"] = [r["Home"], r["Draw"], r["Away"]]
    for fid, g in pin[pin.mercado == "Goals Over/Under"].groupby("fixture_id"):
        m = dict(zip(g.seleccion, g.cuota))
        ref.setdefault(fid, {})["ou_lineas"] = {}
        for lin in ["1.5", "2.5", "3.5"]:
            r = novig(m, [f"Over {lin}", f"Under {lin}"])
            if r:
                ref[fid]["ou_lineas"][lin] = r[f"Over {lin}"]
        if "2.5" in ref[fid]["ou_lineas"]:
            ref[fid]["ou25"] = ref[fid]["ou_lineas"]["2.5"]
    bt = c[c.mercado == "Both Teams Score"]
    for fid, g in bt.groupby("fixture_id"):
        vals = []
        for _, h in g.groupby("casa"):
            r = novig(dict(zip(h.seleccion, h.cuota)), ["Yes", "No"])
            if r:
                vals.append(r["Yes"])
        if vals:
            ref.setdefault(fid, {})["btts"] = float(np.median(vals))
    return ref


def brier_bin(p, y):
    return (p - y) ** 2


def ll_bin(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ic(dif):
    idx = RNG.integers(0, len(dif), (B, len(dif)))
    m = dif[idx].mean(1)
    return [float(np.percentile(m, 5)), float(np.percentile(m, 95))]


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def benter_bin(pm, pr, y):
    def nll(t):
        w, c = t
        p = 1 / (1 + np.exp(-(w * logit(pm) + (1 - w) * logit(pr) + c)))
        return ll_bin(p, y).sum()
    return minimize(nll, [0.2, 0.0], method="Nelder-Mead").x


def benter_1x2(PM, PR, Y):
    lm, lr = np.log(np.clip(PM, EPS, 1)), np.log(np.clip(PR, EPS, 1))

    def probs(t):
        w, c = t
        z = w * lm + (1 - w) * lr
        z[:, 0] += c  # c: sesgo local
        z = np.exp(z - z.max(1, keepdims=True))
        return z / z.sum(1, keepdims=True)

    def nll(t):
        return -np.log(np.clip(probs(t)[np.arange(len(Y)), Y], EPS, 1)).sum()
    return minimize(nll, [0.2, 0.0], method="Nelder-Mead").x


def ic_w(fun, arrays):
    n = len(arrays[-1])
    ws = []
    for _ in range(300):  # 300 re-muestras para w (cada una es una optimizacion)
        i = RNG.integers(0, n, n)
        ws.append(fun(*[a[i] for a in arrays])[0])
    return [float(np.percentile(ws, 5)), float(np.percentile(ws, 95))]


def calib(p, y, cortes=(0.5, 0.6, 0.7, 0.77, 0.85, 1.01)):
    out = []
    lo = 0.0
    for hi in cortes:
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append({"tramo": f"{lo:.2f}-{min(hi,1):.2f}", "n": int(m.sum()),
                        "dice": round(float(p[m].mean()), 3), "pasa": round(float(y[m].mean()), 3)})
        lo = hi
    return out


def evaluar_bin(nombre, pm, pr, y):
    bm, br = brier_bin(pm, y), brier_bin(pr, y)
    lm, lr = ll_bin(pm, y), ll_bin(pr, y)
    w, c = benter_bin(pm, pr, y)
    iw = ic_w(benter_bin, [pm, pr, y])
    # calibracion de ambos lados (la prob del lado que el modelo favorece)
    lado = np.where(pm >= 0.5, pm, 1 - pm)
    ylado = np.where(pm >= 0.5, y, 1 - y)
    ladoR = np.where(pr >= 0.5, pr, 1 - pr)
    yR = np.where(pr >= 0.5, y, 1 - y)
    return {"mercado": nombre, "n": int(len(y)), "frecuencia": round(float(y.mean()), 3),
            "brier_modelo": round(float(bm.mean()), 4), "brier_ref": round(float(br.mean()), 4),
            "dif_brier_mod_menos_ref": round(float((bm - br).mean()), 4), "ic90_dif_brier": ic(bm - br),
            "logloss_modelo": round(float(lm.mean()), 4), "logloss_ref": round(float(lr.mean()), 4),
            "ic90_dif_logloss": ic(lm - lr),
            "benter_w": round(float(w), 3), "benter_c": round(float(c), 3), "ic90_w": iw,
            "calibracion_modelo_lado_favorecido": calib(lado, ylado),
            "calibracion_ref_lado_favorecido": calib(ladoR, yR)}


def evaluar_1x2(PM, PR, Y):
    oh = np.eye(3)[Y]
    bm, br = ((PM - oh) ** 2).sum(1), ((PR - oh) ** 2).sum(1)
    lm = -np.log(np.clip(PM[np.arange(len(Y)), Y], EPS, 1))
    lr = -np.log(np.clip(PR[np.arange(len(Y)), Y], EPS, 1))
    w, c = benter_1x2(PM, PR, Y)
    iw = ic_w(benter_1x2, [PM, PR, Y])
    pmax = PM.max(1)
    acierto = (PM.argmax(1) == Y).astype(float)
    prmax = PR.max(1)
    aciertoR = (PR.argmax(1) == Y).astype(float)
    return {"mercado": "1X2", "n": int(len(Y)),
            "brier_modelo": round(float(bm.mean()), 4), "brier_ref": round(float(br.mean()), 4),
            "dif_brier_mod_menos_ref": round(float((bm - br).mean()), 4), "ic90_dif_brier": ic(bm - br),
            "logloss_modelo": round(float(lm.mean()), 4), "logloss_ref": round(float(lr.mean()), 4),
            "ic90_dif_logloss": ic(lm - lr),
            "benter_w": round(float(w), 3), "benter_c_local": round(float(c), 3), "ic90_w": iw,
            "calibracion_modelo_favorito": calib(pmax, acierto, (0.4, 0.5, 0.6, 0.7, 0.77, 1.01)),
            "calibracion_ref_favorito": calib(prmax, aciertoR, (0.4, 0.5, 0.6, 0.7, 0.77, 1.01))}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in s if ch.isalnum() or ch == " ").strip()


def clv_picks(hist, partidos, cier, ref):
    """CLV de los picks de 1X2, doble oportunidad y goles mas/menos (lineas 1,5/2,5/3,5) en el rango."""
    h = pd.read_csv(hist)
    h = h[(h.fecha >= "2026-11-29") & (h.fecha <= "2026-12-19")]
    out = []
    for _, r in h.iterrows():
        if r.mercado not in ("ganador_1x2", "doble_oportunidad", "goles_mas", "goles_menos"):
            continue
        if " + " in str(r.partido) or not np.isfinite(r.cuota):
            continue
        par = str(r.partido).replace(" - ", "-").split("-")
        if len(par) != 2:
            continue
        a, b = norm(par[0]), norm(par[1])
        dia = partidos[partidos.fecha.str[:10].between(
            (pd.Timestamp(r.fecha) - pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
            (pd.Timestamp(r.fecha) + pd.Timedelta(days=1)).strftime("%Y-%m-%d"))]
        m = dia[dia.equipo_local.map(norm).str.contains(a.split()[0]) &
                dia.equipo_visitante.map(norm).str.contains(b.split()[0])]
        if len(m) != 1:
            out.append({"partido": r.partido, "pick": r.pick, "estado": f"sin cruce ({len(m)})"})
            continue
        fid = int(m.fixture_id.iloc[0])
        rf = ref.get(fid, {})
        pj = None
        p = norm(r.pick)
        loc, vis = norm(m.equipo_local.iloc[0]), norm(m.equipo_visitante.iloc[0])
        if r.mercado in ("ganador_1x2", "doble_oportunidad") and "1x2" in rf:
            H, D, A = rf["1x2"]
            es_loc = loc.split()[0] in p
            es_vis = vis.split()[0] in p
            if r.mercado == "ganador_1x2":
                pj = H if es_loc else A if es_vis else None
            else:
                pj = H + D if es_loc else A + D if es_vis else None
        elif r.mercado in ("goles_mas", "goles_menos"):
            lin = f"{float(r.linea):.1f}"
            po = rf.get("ou_lineas", {}).get(lin)
            if po is not None:
                pj = po if r.mercado == "goles_mas" else 1 - po
        if pj is None:
            out.append({"partido": r.partido, "pick": r.pick, "estado": "sin cierre Pinnacle"})
            continue
        out.append({"fecha": r.fecha, "partido": r.partido, "pick": r.pick, "cuota_tomada": float(r.cuota),
                    "cuota_justa_cierre": round(1 / pj, 3), "clv_pct": round((float(r.cuota) * pj - 1) * 100, 1),
                    "resultado": r.resultado})
    return out


def main():
    pred = pd.read_csv(PRED)
    pred = pred[pred.error.isna()].copy()
    pred["fixture_id"] = pred.fixture_id.astype(int)
    partidos = pd.read_csv(PARTIDOS, low_memory=False)
    fin = partidos[partidos.estado.isin(["FT", "AET", "PEN"])][["fixture_id", "goles_local", "goles_visitante"]]
    # goles a 90': para AET/PEN el CSV ya trae el marcador a 90 (ver pipeline-datos-y-goles-90)
    df = pred.merge(fin, on="fixture_id")
    cier = cargar_cierres()
    ref = referencias(cier)
    res = {"n_predicciones": int(len(pred)), "n_con_resultado": int(len(df))}

    gl, gv = df.goles_local.values, df.goles_visitante.values
    # 1X2
    m = df.fixture_id.map(lambda f: "1x2" in ref.get(f, {})).values
    d = df[m]
    PM = d[["p_local", "p_empate", "p_visitante"]].values
    PM = PM / PM.sum(1, keepdims=True)
    PR = np.array([ref[f]["1x2"] for f in d.fixture_id])
    Y = np.where(d.goles_local > d.goles_visitante, 0, np.where(d.goles_local == d.goles_visitante, 1, 2))
    res["M1_1x2"] = evaluar_1x2(PM, PR, Y)
    # O/U 2.5
    m = df.fixture_id.map(lambda f: "ou25" in ref.get(f, {})).values
    d = df[m]
    y = ((d.goles_local + d.goles_visitante) > 2.5).astype(float).values
    res["M2_ou25"] = evaluar_bin("Mas/menos 2,5 goles", d.p_over25.values,
                                 np.array([ref[f]["ou25"] for f in d.fixture_id]), y)
    # BTTS
    m = df.fixture_id.map(lambda f: "btts" in ref.get(f, {})).values
    d = df[m]
    y = ((d.goles_local > 0) & (d.goles_visitante > 0)).astype(float).values
    res["M3_btts_consenso"] = evaluar_bin("Ambos marcan (vs consenso)", d.p_ambos.values,
                                          np.array([ref[f]["btts"] for f in d.fixture_id]), y)
    # acierto necesario por cuota
    res["acierto_necesario"] = {str(q): round(1 / q, 3) for q in (1.30, 1.40, 1.50, 1.60, 1.80, 2.00)}
    res["clv_picks_historial"] = clv_picks(HIST, partidos, cier, ref)
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
