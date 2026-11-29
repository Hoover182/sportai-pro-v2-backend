"""PREREGISTRO_sesgos_vs_mercado.md, parte B (tarjetas), enmiendas 2 y 3.
Escrito antes de ver resultados.

Uso desde backend/:
  python scripts/backtest_futbol/analizar_sesgos_b.py --pred pred_tj.jsonl \
      --salida scripts/backtest_futbol/resultados_sesgos_b.json
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import nbinom

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar as A  # noqa: E402
import analizar_tarjetas as ATJ  # noqa: E402
import analizar_tiros as AT  # noqa: E402

CS = (0.0, 0.5, 1.0)
INI_EVAL = pd.Timestamp("2026-01-01", tz="UTC")
FIN_EVAL = pd.Timestamp("2026-10-29", tz="UTC")


def p_over(media, k, ln):
    k = np.maximum(np.asarray(k, float), 0.5)
    m = np.maximum(np.asarray(media, float), 0.1)
    return 1 - nbinom.cdf(np.floor(ln), k, k / (k + m))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred", required=True)
    ap.add_argument("--servicios", default="../wt-main-jug/app/services")
    ap.add_argument("--csv", default="datos_tiros_eea826c.csv")
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    A.SERVICES = os.path.abspath(a.servicios)
    sys.path.insert(0, A.SERVICES)
    import data_loader as DL
    DL.CSV_FUTBOL = os.path.abspath(a.csv)
    crudo, validas, _ = A.cargar_resultados()
    h = crudo[crudo["fixture_id"].isin(validas["fixture_id"]) & crudo["estado"].isin(A.TERMINADOS)]
    h = h[(h["corners_local"].fillna(0) + h["corners_visitante"].fillna(0)) > 0]
    h = h.assign(t=h["fecha"].dt.tz_convert("UTC"), tj=h["tarjetas_local"].fillna(0) + h["tarjetas_visitante"].fillna(0))
    tasa = ATJ.TasaLiga(h)

    p = pd.DataFrame([json.loads(l) for l in open(a.pred, encoding="utf-8")])
    d = p.merge(crudo, on="fixture_id", how="left")
    cor = d["corners_local"].fillna(0) + d["corners_visitante"].fillna(0)
    ok = ((d["error"].fillna("") == "") & d["tj_media"].notna() & d["k_tarjetas"].notna()
          & (d["n_prev_local"] >= A.MIN_PREVIOS) & (d["n_prev_visitante"] >= A.MIN_PREVIOS)
          & d["estado"].isin(A.TERMINADOS) & (cor > 0))
    d = d[ok].copy().reset_index(drop=True)
    d["t"] = d["fecha"].dt.tz_convert("UTC")
    d = d[~d["t"].dt.strftime("%Y-%m").isin(ATJ.MESES_EXCLUIDOS)].reset_index(drop=True)
    d["tj"] = d["tarjetas_local"].fillna(0) + d["tarjetas_visitante"].fillna(0)
    iso = d["t"].dt.isocalendar()
    d["semana"] = iso["year"].astype(str) + "-" + iso["week"].astype(str).str.zfill(2)
    d["r1"] = [tasa.tasa(lg, c) for lg, c in zip(d["liga"], d["t"] - pd.Timedelta(hours=1))]

    e = d[d["t"] < INI_EVAL].reset_index(drop=True)
    v = d[(d["t"] >= INI_EVAL) & (d["t"] < FIN_EVAL)].reset_index(drop=True)
    res = {"n_eleccion": len(e), "n_evaluacion": len(v)}

    # b en la eleccion
    dif = (e["tj"] - e["tj_media"]).to_numpy()
    media, lo, hi = A.ic_bloques(dif, e["semana"].to_numpy())
    b = round(media, 2)
    res["b"] = {"real_menos_proj": A.r4(media), "ic90": [round(lo, 4), round(hi, 4)], "b": b,
                "proj_media": A.r4(e["tj_media"].mean()), "real_medio": A.r4(e["tj"].mean())}
    if lo <= 0 <= hi or b <= 0:
        res["c"] = 0.0
        res["entra"] = False
        res["nota"] = "IC90 de b incluye 0 (o b <= 0): sin correccion"
    else:
        ye = (e["tj"] > 4.5).astype(float).to_numpy()
        br = {c: round(float(A.brier_bin(p_over(e["tj_media"] + c * b, e["k_tarjetas"], 4.5), ye).mean()), 4) for c in CS}
        mejor = min(br.values())
        c = min(x for x, val in br.items() if val == mejor)
        res["brier_eleccion_o4.5"] = {str(k): val for k, val in br.items()}
        res["c"] = c
    c = res["c"]
    sem = v["semana"].to_numpy()
    y = (v["tj"] > 4.5).astype(float).to_numpy()
    p0 = p_over(v["tj_media"], v["k_tarjetas"], 4.5)
    pc = p_over(v["tj_media"] + c * b, v["k_tarjetas"], 4.5)
    if c > 0:
        r1 = AT.mejora(A.brier_bin(p0, y), A.brier_bin(pc, y), sem)
        r1["pasa"] = bool(r1["ic90"][0] > 0)
        res["1_entra_vs_actual"] = r1
        res["entra"] = r1["pasa"]
    # C5 y C4 con el modelo resultante
    pm = pc if res.get("entra") else p0
    m = v["r1"].notna().to_numpy()
    c5 = AT.mejora(A.brier_bin(v["r1"].to_numpy()[m], y[m]), A.brier_bin(pm[m], y[m]), sem[m])
    c5["pasa"] = bool(c5["ic90"][0] > 0)
    ps, ys, bs = [], [], []
    cc = c if res.get("entra") else 0.0
    for ln in (3.5, 4.5, 5.5):
        po = p_over(v["tj_media"] + cc * b, v["k_tarjetas"], ln)
        yo = (v["tj"] > ln).astype(float).to_numpy()
        ps += [po, 1 - po]; ys += [yo, 1 - yo]; bs += [sem, sem]
    ps, ys, bs = np.concatenate(ps), np.concatenate(ys), np.concatenate(bs)
    mk = ps >= 0.70
    if mk.any():
        med, lo4, hi4 = A.ic_bloques(ys[mk] - ps[mk], bs[mk])
        c4 = {"n": int(mk.sum()), "prob_media": A.r4(ps[mk].mean()), "tasa_real": A.r4(ys[mk].mean()),
              "diferencia": A.r4(med), "ic90": [round(lo4, 5), round(hi4, 5)], "pasa": bool(hi4 >= -0.03)}
    else:
        c4 = {"n": 0, "pasa": True, "nota": "sin pronosticos >= 70%"}
    res["2_C5_vs_liga"] = c5
    res["2_C4"] = c4
    res["vuelve_a_la_app"] = bool(res.get("entra") and c5["pasa"] and c4["pasa"])
    res["informativo"] = {"proj_media_eval_actual": A.r4(v["tj_media"].mean()), "proj_media_eval_corregida": A.r4((v["tj_media"] + cc * b).mean()),
                          "real_medio_eval": A.r4(v["tj"].mean()),
                          "calibracion_o4.5": A.calibracion_bandas(pm, y)}
    with open(a.salida, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({k: val for k, val in res.items() if k != "informativo"}, ensure_ascii=False, indent=1, default=str))
    print("informativo:", {k: val for k, val in res["informativo"].items() if k != "calibracion_o4.5"})


if __name__ == "__main__":
    main()
