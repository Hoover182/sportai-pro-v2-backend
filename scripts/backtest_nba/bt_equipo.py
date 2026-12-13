"""Mercados de equipo NBA (total, handicap, ganador) segun PREREGISTRO_equipo.md.

Uso (desde backend/):  python scripts/backtest_nba/bt_equipo.py
Escribe scripts/backtest_nba/resultados_equipo.json.
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

AQUI = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_model as M  # noqa: E402
import bt as BTP  # noqa: E402
import bt_jugadores as BTJ  # noqa: E402

CSV = os.path.join(AQUI, "..", "..", "app", "services", "nba_partidos.csv")
PARAMS = M.Params(ventaja_local=1.5)
KS = np.round(np.arange(0.5, 3.0001, 0.05), 2)


def casos(partidos, largo, temporada):
    filas = []
    for p in partidos[partidos["temporada"] == temporada].itertuples():
        ul = M.ultimos_partidos(largo, int(p.id_local), p.fecha)
        uv = M.ultimos_partidos(largo, int(p.id_visitante), p.fecha)
        if len(ul) < 10 or len(uv) < 10:
            continue
        r = M.analizar_partido(largo, int(p.id_local), int(p.id_visitante), p.fecha, p.temporada, PARAMS)
        sl = M.normalizar_std(ul["pts"].std(), M.STD_MIN)
        sv = M.normalizar_std(uv["pts"].std(), M.STD_MIN)
        tot_prev = pd.concat([ul["pts"] + ul["pts_rival"], uv["pts"] + uv["pts_rival"]])
        dif = ((ul["pts"] - ul["pts_rival"]).mean() - (uv["pts"] - uv["pts_rival"]).mean()) / 2
        filas.append(dict(game_id=p.game_id, fecha=p.fecha, id_local=p.id_local, id_visitante=p.id_visitante,
                          mu_tot=r["total"], mu_mar=r["margen_local"], sigma=math.sqrt(sl ** 2 + sv ** 2),
                          linea_tot=math.floor(tot_prev.mean()) + 0.5, linea_hcp=math.floor(dif) + 0.5,
                          total_real=p.puntos_local + p.puntos_visitante,
                          margen_real=p.puntos_local - p.puntos_visitante))
    d = pd.DataFrame(filas)
    d["ev_total"] = (d.total_real > d.linea_tot).astype(int)
    d["ev_handicap"] = (d.margen_real > d.linea_hcp).astype(int)
    d["ev_ganador"] = (d.margen_real > 0).astype(int)
    return d


def probs(d, mercado, k):
    s = k * d.sigma
    if mercado == "total":
        return norm.sf(d.linea_tot, d.mu_tot, s)
    if mercado == "handicap":
        return norm.sf(d.linea_hcp, d.mu_mar, s)
    return norm.sf(0.0, d.mu_mar, s)


def main():
    partidos = pd.read_csv(CSV, dtype={"game_id": str})
    largo = M.partidos_por_equipo(partidos)
    aj, ev = casos(partidos, largo, "2024-25"), casos(partidos, largo, "2026-27")
    print("casos", len(aj), len(ev), flush=True)
    res = {"casos": {"2024-25": len(aj), "2026-27": len(ev)}, "mercados": {}}
    mejor_record = BTP.bases(partidos, "2026-27")["acierto_mejor_record"]
    for m in ("total", "handicap", "ganador"):
        y_aj = aj[f"ev_{m}"]
        k = min(KS, key=lambda k: (round(BTJ.brier(probs(aj, m, k), y_aj), 8), abs(k - 1)))
        e = ev.assign(over=ev[f"ev_{m}"], p_cal=probs(ev, m, k), p_k1=probs(ev, m, 1.0), p_fija=float(y_aj.mean()))
        ic, mej = BTJ.ic_mejora(e, "p_fija", "p_cal")
        r = BTJ.resumen(e, "p_cal")
        b_fija = BTJ.brier(e.p_fija, e.over)
        c0 = ic[0] > 0 and r["brier"] < b_fija
        gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 100]
        c2 = bool(gaps) and max(gaps) <= 0.05
        pk = r["picks"]
        c3 = pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03
        out = dict(k=float(k), calibrado=r, brier_k1=round(BTJ.brier(e.p_k1, e.over), 5), brier_fija=round(b_fija, 5),
                   freq_2024_25=round(float(y_aj.mean()), 4), ic90_mejora_vs_fija=ic, mejora_vs_fija=mej,
                   C0=bool(c0), C2=bool(c2), C2_tramos_n100=len(gaps), C3=bool(c3))
        ok = c0 and c2 and c3
        if m == "ganador":
            acierto = float(((e.p_cal >= 0.5).astype(int) == e.over).mean())
            c1 = acierto >= mejor_record
            out.update(acierto=round(acierto, 4), acierto_mejor_record=mejor_record, C1=bool(c1))
            ok = ok and c1
        out["pasa"] = bool(ok)
        res["mercados"][m] = out
        print(m, "k", k, "| brier", r["brier"], "k1", out["brier_k1"], "fija", out["brier_fija"], "IC", ic,
              "| C0", c0, "C2", c2, f"({len(gaps)} tramos)", "max gap", max(gaps) if gaps else None, "C3", c3,
              "| picks", pk, ("| acierto %.4f vs record %.4f" % (out["acierto"], mejor_record)) if m == "ganador" else "",
              flush=True)
    with open(os.path.join(AQUI, "resultados_equipo.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("listo", flush=True)


if __name__ == "__main__":
    main()
