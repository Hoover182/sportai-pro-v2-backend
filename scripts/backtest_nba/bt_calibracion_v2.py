"""Calibracion v2 del modelo de jugador NBA segun PREREGISTRO_calibracion_v2.md.

Uso (desde backend/):  python scripts/backtest_nba/bt_calibracion_v2.py
Escribe scripts/backtest_nba/resultados_calibracion_v2.json.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(__file__)
sys.path.insert(0, AQUI)
import bt_calibracion as BC  # noqa: E402
import bt_jugadores as BT  # noqa: E402
from app.services import nba_jugador as J  # noqa: E402

BT.TEMPORADAS = {"2024-25": "ajuste", "2023-24": "evaluacion"}
LAMBDAS = np.round(np.arange(0.0, 1.0001, 0.1), 2)
AS = np.round(np.arange(0.5, 6.0001, 0.1), 2)


def prob(g, lam, a):
    media = lam * g.media.to_numpy() + (1 - lam) * g.linea.to_numpy()
    sigma = a * np.sqrt(np.maximum(media, 0))
    return BC.p_over(media, sigma, g.linea.to_numpy())


def main():
    casos = BC.casos_con_media()
    print(casos.groupby(["temporada", "mercado"]).size().unstack(), flush=True)
    res = {"casos": {t: int((casos.temporada == t).sum() / len(J.MERCADOS)) for t in BT.TEMPORADAS}, "mercados": {}}
    for m in J.MERCADOS:
        aj = casos[(casos.temporada == "2024-25") & (casos.mercado == m)]
        ev = casos[(casos.temporada == "2023-24") & (casos.mercado == m)].copy()
        mejor = None
        for lam in LAMBDAS[::-1]:
            for a in AS:
                b = BT.brier(prob(aj, lam, a), aj.over)
                if mejor is None or b < mejor[0] - 1e-12:
                    mejor = (b, float(lam), float(a))
        _, lam, a = mejor
        borde = lam in (0.0, 1.0) or a in (float(AS[0]), float(AS[-1]))
        base = float(aj.over.mean())
        ev["p_cal"] = prob(ev, lam, a)
        ev["p_M2"] = BC.p_over(ev.media, ev.std10, ev.linea)
        ev["p_fija"] = base
        ic0, mej0 = BT.ic_mejora(ev, "p_fija", "p_cal")
        r = BT.resumen(ev, "p_cal")
        b_m2, b_fija = BT.brier(ev.p_M2, ev.over), BT.brier(ev.p_fija, ev.over)
        c0 = ic0[0] > 0 and r["brier"] < b_fija
        c1 = r["brier"] < b_m2
        gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 200]
        c2 = bool(gaps) and max(gaps) <= 0.05
        pk = r["picks"]
        c3 = pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03
        res["mercados"][m] = dict(lam=lam, a=a, borde_grilla=borde, brier_ajuste=round(mejor[0], 5), calibrado=r,
                                  brier_M2_original=round(b_m2, 5), brier_fija=round(b_fija, 5), ic90_mejora_vs_fija=ic0,
                                  mejora_vs_fija=mej0, C0=bool(c0), C1=bool(c1), C2=bool(c2), C3=bool(c3),
                                  pasa=bool(c0 and c1 and c2 and c3))
        print(m, "lam", lam, "a", a, "borde" if borde else "", "| brier", r["brier"], "M2", round(b_m2, 5),
              "fija", round(b_fija, 5), "IC", ic0, "| C0", c0, "C1", c1, "C2", c2, "C3", c3, "| picks", pk,
              "| max gap", max(gaps) if gaps else None, flush=True)
    with open(os.path.join(AQUI, "resultados_calibracion_v2.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("listo", flush=True)


if __name__ == "__main__":
    main()
