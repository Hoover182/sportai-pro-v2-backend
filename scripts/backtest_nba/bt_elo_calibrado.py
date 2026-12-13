"""Elo NBA calibrado con prueba hacia adelante (PREREGISTRO_elo_calibrado.md).

Uso (desde backend/):  python scripts/backtest_nba/bt_elo_calibrado.py
Se puede correr todos los dias: reporta avance hasta llegar a 600 partidos evaluables.
"""
from __future__ import annotations

import json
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
import bt_elo as BEL  # noqa: E402
import bt_equipo as BE  # noqa: E402
import bt_jugadores as BTJ  # noqa: E402

DESDE = "2026-12-14"
N_FORMAL = 600
S_GAN = np.round(np.arange(0.50, 1.2001, 0.02), 2)
S_HCP = np.round(np.arange(0.50, 1.2001, 0.05), 2)
SIGMAS = np.arange(8.0, 30.0001, 0.5)


def p_gan(d, s):
    return 1 / (1 + 10 ** (-s * d / 400))


def main():
    partidos = pd.read_csv(BEL.CSV, dtype={"game_id": str})
    largo = M.partidos_por_equipo(partidos)
    elo = BEL.elo_previo(partidos)
    elo["d"] = elo.elo_l + BEL.HCA - elo.elo_v
    aj = BE.casos(partidos, largo, "2024-25").merge(elo, on="game_id")
    s_g = min(S_GAN, key=lambda s: (round(BTJ.brier(p_gan(aj.d, s), aj.ev_ganador), 8), abs(s - 1)))
    s_h, sig = min(((s, g) for s in S_HCP for g in SIGMAS),
                   key=lambda x: (round(BTJ.brier(norm.sf(aj.linea_hcp, x[0] * aj.d / 28, x[1]), aj.ev_handicap), 8),
                                  abs(x[0] - 1), x[1]))
    borde = dict(s_ganador=s_g in (S_GAN[0], S_GAN[-1]), s_handicap=s_h in (S_HCP[0], S_HCP[-1]),
                 sigma=sig in (SIGMAS[0], SIGMAS[-1]))
    ev = BE.casos(partidos, largo, "2026-27").merge(elo, on="game_id")
    ev = ev[ev.fecha >= DESDE]
    res = dict(ajuste=dict(s_ganador=float(s_g), s_handicap=float(s_h), sigma=float(sig), en_borde=borde),
               partidos_evaluables=len(ev), formal=len(ev) >= N_FORMAL, mercados={})
    print(res["ajuste"], "| evaluables desde", DESDE, ":", len(ev), "de", N_FORMAL, flush=True)
    if len(ev):
        record = BTP.bases(partidos[partidos.fecha >= "2026-08-01"], "2026-27")["acierto_mejor_record"]
        for m, p in (("ganador", p_gan(ev.d, s_g)), ("handicap", norm.sf(ev.linea_hcp, s_h * ev.d / 28, sig))):
            e = ev.assign(over=ev[f"ev_{m}"], p_cal=p, p_fija=float(aj[f"ev_{m}"].mean()))
            r = BTJ.resumen(e, "p_cal")
            out = dict(calibrado=r, brier_fija=round(BTJ.brier(e.p_fija, e.over), 5))
            if len(ev) >= 30:
                out["ic90_mejora_vs_fija"] = BTJ.ic_mejora(e, "p_fija", "p_cal")[0]
            if m == "ganador":
                out["acierto"] = round(float(((e.p_cal >= 0.5).astype(int) == e.over).mean()), 4)
                out["acierto_mejor_record_2026_27"] = record
            res["mercados"][m] = out
            print(m, {k: v for k, v in out.items() if k != "calibrado"}, "| brier", r["brier"], "| picks", r["picks"], flush=True)
    with open(os.path.join(AQUI, "resultados_elo_calibrado.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
