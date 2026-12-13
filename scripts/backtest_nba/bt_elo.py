"""Elo NBA para ganador y handicap segun PREREGISTRO_elo.md.

Uso (desde backend/):  python scripts/backtest_nba/bt_elo.py
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_model as M  # noqa: E402
import bt as BTP  # noqa: E402
import bt_jugadores as BTJ  # noqa: E402

CSV = os.path.join(AQUI, "..", "..", "app", "services", "nba_partidos.csv")
K, HCA, CARRY, MEDIA = 20.0, 100.0, 0.75, 1505.0
SIGMAS = np.arange(8.0, 18.0001, 0.5)
EVAL = ("2025-26", "2026-27")


def elo_previo(partidos: pd.DataFrame) -> pd.DataFrame:
    """Elo de cada equipo ANTES de cada partido (los del mismo dia no se ven entre si)."""
    p = partidos.sort_values(["fecha", "game_id"]).reset_index(drop=True)
    elo, temporada_eq, filas = {}, {}, []
    for fecha, dia in p.groupby("fecha", sort=True):
        previos = {}
        for r in dia.itertuples():
            for eq in (r.id_local, r.id_visitante):
                if eq not in elo:
                    elo[eq] = 1500.0
                elif temporada_eq.get(eq) != r.temporada:
                    elo[eq] = CARRY * elo[eq] + (1 - CARRY) * MEDIA
                temporada_eq[eq] = r.temporada
            previos[r.game_id] = (elo[r.id_local], elo[r.id_visitante])
        for r in dia.itertuples():
            el, ev = previos[r.game_id]
            d = el + HCA - ev
            filas.append(dict(game_id=r.game_id, elo_l=el, elo_v=ev, p_elo=1 / (1 + 10 ** (-d / 400)), mar_elo=d / 28))
            margen = r.puntos_local - r.puntos_visitante
            gana_l = margen > 0
            dif_ganador = d if gana_l else -d
            mult = ((abs(margen) + 3) ** 0.8) / (7.5 + 0.006 * dif_ganador)
            cambio = K * mult * ((1.0 if gana_l else 0.0) - 1 / (1 + 10 ** (-d / 400)))
            elo[r.id_local] += cambio
            elo[r.id_visitante] -= cambio
    return pd.DataFrame(filas)


def main():
    partidos = pd.read_csv(CSV, dtype={"game_id": str})
    largo = M.partidos_por_equipo(partidos)
    elo = elo_previo(partidos)
    import bt_equipo as BE
    filas = {}
    for t in ("2024-25",) + EVAL:
        c = BE.casos(partidos, largo, t).merge(elo, on="game_id")
        filas[t] = c
    aj = filas["2024-25"]
    ev = pd.concat([filas[t] for t in EVAL], ignore_index=True)
    sigma = min(SIGMAS, key=lambda s: (round(BTJ.brier(norm.sf(aj.linea_hcp, aj.mar_elo, s), aj.ev_handicap), 8), s))
    mejor_record = np.mean([BTP.bases(partidos, t)["acierto_mejor_record"] for t in EVAL])
    n_t = {t: len(filas[t]) for t in EVAL}
    mejor_record = sum(BTP.bases(partidos, t)["acierto_mejor_record"] * n_t[t] for t in EVAL) / sum(n_t.values())
    res = {"casos": {t: len(f) for t, f in filas.items()}, "sigma_handicap": float(sigma), "mercados": {}}
    for m in ("ganador", "handicap"):
        y = f"ev_{m}"
        p_elo = ev.p_elo if m == "ganador" else norm.sf(ev.linea_hcp, ev.mar_elo, sigma)
        p_k1 = BE.probs(ev, m, 1.0)
        e = ev.assign(over=ev[y], p_cal=p_elo, p_k1=p_k1, p_fija=float(aj[y].mean()))
        ic, mej = BTJ.ic_mejora(e, "p_fija", "p_cal")
        r = BTJ.resumen(e, "p_cal")
        b_fija = BTJ.brier(e.p_fija, e.over)
        c0 = ic[0] > 0 and r["brier"] < b_fija
        gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 100]
        c2 = bool(gaps) and max(gaps) <= 0.05
        pk = r["picks"]
        c3 = pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03
        out = dict(calibrado=r, brier_modelo_partido_k1=round(BTJ.brier(e.p_k1, e.over), 5), brier_fija=round(b_fija, 5),
                   ic90_mejora_vs_fija=ic, C0=bool(c0), C2=bool(c2), C2_tramos=len(gaps), C3=bool(c3))
        ok = c0 and c2 and c3
        if m == "ganador":
            acierto = float(((e.p_cal >= 0.5).astype(int) == e.over).mean())
            acierto_k1 = float(((e.p_k1 >= 0.5).astype(int) == e.over).mean())
            out.update(acierto=round(acierto, 4), acierto_modelo_partido=round(acierto_k1, 4),
                       acierto_mejor_record=round(mejor_record, 4), C1=bool(acierto >= mejor_record))
            ok = ok and acierto >= mejor_record
        out["pasa"] = bool(ok)
        res["mercados"][m] = out
        print(m, "| brier", r["brier"], "modelo_partido", out["brier_modelo_partido_k1"], "fija", round(b_fija, 5), "IC", ic,
              "| C0", c0, "C2", c2, f"({len(gaps)} tramos, max {max(gaps) if gaps else None})", "C3", c3, "| picks", pk,
              ("| acierto %.4f (modelo partido %.4f) vs record %.4f" % (acierto, acierto_k1, mejor_record)) if m == "ganador" else "",
              flush=True)
    print("sigma", sigma, res["casos"])
    with open(os.path.join(AQUI, "resultados_elo.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
