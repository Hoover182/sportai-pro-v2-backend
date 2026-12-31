"""Evaluador de PREREGISTRO_ganador_favoritos.md (ganador NBA, favoritos p_pick >= 0,70).

Uso (desde wt-nba/): python scripts/backtest_nba/bt_ganador_favoritos.py
Antes de 120 picks solo informa el avance; no ajusta nada.
"""
import json
import os

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
REG = os.path.join(AQUI, "registro_picks_nba.csv")
DESDE, N_FORMAL, SEMILLA, B = "2026-12-31", 120, 20261231, 2000


def muestra(t: pd.DataFrame) -> pd.DataFrame:
    m = ((t.tipo == "equipo") & (t.mercado == "ganador") & t.apta.astype(bool) & t.resultado.isin([0.0, 1.0])
         & (t.p_pick >= 0.70) & (t.snapshot.astype(str) >= DESDE))
    return t[m].sort_values(["fecha", "event_id"]).drop_duplicates(["snapshot", "event_id"])


def ic_por_fecha(d: pd.DataFrame, rng) -> tuple:
    g = d.assign(dif=d.resultado - d.p_pick).groupby("fecha").dif.agg(["sum", "size"])
    s, n = g["sum"].to_numpy(), g["size"].to_numpy()
    idx = rng.integers(0, len(g), size=(B, len(g)))
    med = s[idx].sum(1) / n[idx].sum(1)
    return float(np.quantile(med, 0.05)), float(np.quantile(med, 0.95))


def main() -> dict:
    d = muestra(pd.read_csv(REG, low_memory=False))
    res = {"n": int(len(d)), "fechas": int(d.fecha.nunique()) if len(d) else 0, "n_formal": N_FORMAL}
    if len(d):
        res |= {"prometido": round(float(d.p_pick.mean()), 4), "real": round(float(d.resultado.mean()), 4),
                "dif": round(float((d.resultado - d.p_pick).mean()), 4)}
    if len(d) >= N_FORMAL and d.fecha.nunique() >= 2:
        lo, hi = ic_por_fecha(d.head(N_FORMAL), np.random.default_rng(SEMILLA))
        dif = float((d.head(N_FORMAL).resultado - d.head(N_FORMAL).p_pick).mean())
        res |= {"formal": True, "ic90": [round(lo, 4), round(hi, 4)], "C1": hi < 0, "C2": dif <= -0.03}
    else:
        res["formal"] = False
    with open(os.path.join(AQUI, "resultados_ganador_favoritos.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print(json.dumps(res, ensure_ascii=False))
    return res


if __name__ == "__main__":
    main()
