"""Calibracion del desvio del modelo de jugador NBA segun PREREGISTRO_calibracion.md.

Uso (desde backend/):  python scripts/backtest_nba/bt_calibracion.py
Escribe scripts/backtest_nba/resultados_calibracion.json.
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from app.services import nba_jugador as J  # noqa: E402
import bt_jugadores as BT  # noqa: E402

BT.TEMPORADAS = {"2024-25": "ajuste", "2026-27": "evaluacion"}
KS = np.round(np.arange(1.0, 3.0001, 0.05), 2)
AS = np.round(np.arange(0.5, 3.0001, 0.05), 2)


def casos_con_media() -> pd.DataFrame:
    df = J.cargar_jugadores()
    filas = []
    for _, dj in df.groupby("id_jugador", sort=False):
        dj = dj.reset_index(drop=True)
        for i in range(20, len(dj)):
            t = BT.temporada_de(dj.at[i, "fecha"])
            if t not in BT.TEMPORADAS:
                continue
            u10 = dj.iloc[i - 10:i].iloc[::-1]
            if u10["minutos"].mean() < 20:
                continue
            u20 = dj.iloc[i - 20:i]
            for m in J.MERCADOS:
                linea = math.floor(J.estadistica(u20, m).mean()) + 0.5
                real = float(J.estadistica(dj.iloc[i:i + 1], m).iloc[0])
                media, std10 = J.proyectar(u10, m, "M2")
                filas.append(dict(temporada=t, game_id=int(dj.at[i, "game_id"]), mercado=m, linea=linea,
                                  over=int(real > linea), media=media, std10=std10))
    return pd.DataFrame(filas)


def p_over(media, sigma, linea):
    return norm.sf(linea, loc=media, scale=np.maximum(sigma, 1.0))


def sigma_de(g, familia, par):
    return par * g.std10.to_numpy() if familia == "A" else par * np.sqrt(np.maximum(g.media.to_numpy(), 0))


def main():
    casos = casos_con_media()
    print(casos.groupby(["temporada", "mercado"]).size().unstack(), flush=True)
    res = {"casos": {t: int((casos.temporada == t).sum() / len(J.MERCADOS)) for t in BT.TEMPORADAS}, "mercados": {}}
    for m in J.MERCADOS:
        aj = casos[(casos.temporada == "2024-25") & (casos.mercado == m)]
        ev = casos[(casos.temporada == "2026-27") & (casos.mercado == m)].copy()
        mejor = None
        for fam, grilla in (("A", KS), ("B", AS)):
            for par in grilla:
                b = BT.brier(p_over(aj.media, sigma_de(aj, fam, par), aj.linea), aj.over)
                if mejor is None or b < mejor[0] - 1e-12:
                    mejor = (b, fam, float(par))
        _, fam, par = mejor
        base = float(aj.over.mean())
        ev["p_cal"] = p_over(ev.media, sigma_de(ev, fam, par), ev.linea)
        ev["p_M2"] = p_over(ev.media, ev.std10, ev.linea)
        ev["p_fija"] = base
        ic0, mej0 = BT.ic_mejora(ev, "p_fija", "p_cal")
        r_cal = BT.resumen(ev, "p_cal")
        b_m2 = BT.brier(ev.p_M2, ev.over)
        b_fija = BT.brier(ev.p_fija, ev.over)
        c0 = ic0[0] > 0 and r_cal["brier"] < b_fija
        c1 = r_cal["brier"] < b_m2
        gaps = [t["gap"] for t in r_cal["calibracion"] if t["n"] >= 100]
        c2 = bool(gaps) and max(gaps) <= 0.05
        pk = r_cal["picks"]
        c3 = pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03
        res["mercados"][m] = dict(familia=fam, parametro=par, brier_ajuste=round(mejor[0], 5), freq_over_2024_25=round(base, 4),
                                  calibrado=r_cal, brier_M2_original=round(b_m2, 5), brier_fija=round(b_fija, 5),
                                  ic90_mejora_vs_fija=ic0, mejora_vs_fija=mej0,
                                  C0=bool(c0), C1=bool(c1), C2=bool(c2), C3=bool(c3), pasa=bool(c0 and c1 and c2 and c3))
        print(m, fam, par, "| brier cal", r_cal["brier"], "M2", round(b_m2, 5), "fija", round(b_fija, 5), "IC", ic0,
              "| C0", c0, "C1", c1, "C2", c2, "C3", c3, "| picks", pk, "| max gap", max(gaps) if gaps else None, flush=True)
    out = os.path.join(os.path.dirname(__file__), "resultados_calibracion.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("listo:", out, flush=True)


if __name__ == "__main__":
    main()
