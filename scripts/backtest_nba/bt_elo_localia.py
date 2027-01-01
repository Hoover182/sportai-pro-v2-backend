"""Localia del Elo NBA, prueba hacia adelante (PREREGISTRO_elo_localia.md).

Uso (desde la raiz del worktree):  python scripts/backtest_nba/bt_elo_localia.py
La primera corrida ajusta y CONGELA h y s (partidos <= 2026-12-31); las siguientes los leen del json y solo reportan avance.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
import bt_elo as BEL  # noqa: E402
import bt_elo_descanso as BED  # noqa: E402
import bt_jugadores as BTJ  # noqa: E402

SALIDA = os.path.join(AQUI, "resultados_elo_localia.json")
CORTE, DESDE, N_FORMAL = "2026-12-31", "2027-01-01", 300
H = np.arange(0.0, 150.0001, 5.0)
S = BED.S
S0, H0 = 0.74, BEL.HCA


def p(c, h, s):
    return 1 / (1 + 10 ** (-s * (c.elo_l + h - c.elo_v) / 400))


def evaluar(e, gap_n):
    out = {}
    for v in ("E0", "E3"):
        r = BTJ.resumen(e.assign(over=e.ev_ganador), f"p_{v}")
        gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= gap_n]
        out[v] = dict(brier=r["brier"], acierto=round(float(((e[f"p_{v}"] >= 0.5).astype(int) == e.ev_ganador).mean()), 4),
                      prometido_local=round(float(e[f"p_{v}"].mean()), 4), gap_max=max(gaps) if gaps else None,
                      calibracion=r["calibracion"], picks=r["picks"])
    out["real_local"] = round(float(e.ev_ganador.mean()), 4)
    if len(e) >= 30:
        ic, mej = BTJ.ic_mejora(e.assign(over=e.ev_ganador), "p_E0", "p_E3")
        out.update(mejora=mej, ic90=ic)
    return out


def main():
    partidos = pd.read_csv(BEL.CSV, dtype={"game_id": str})
    c = BED.casos(partidos)
    c = c[c.temporada >= "2022-23"]
    previo = json.load(open(SALIDA, encoding="utf-8")) if os.path.exists(SALIDA) else None
    if previo:
        h, s = previo["congelado"]["h"], previo["congelado"]["s"]
        congelado = previo["congelado"]
    else:
        aj = c[c.fecha <= CORTE]
        best = min(((hh, ss) for hh in H for ss in S),
                   key=lambda x: (round(BTJ.brier(p(aj, *x), aj.ev_ganador), 8), abs(x[0] - 100), abs(x[1] - 1)))
        h, s = float(best[0]), float(best[1])
        congelado = dict(h=h, s=s, ajuste_n=len(aj), corte=CORTE, en_borde=bool(h in (H[0], H[-1]) or s in (S[0], S[-1])))
    c = c.assign(p_E0=p(c, H0, S0), p_E3=p(c, h, s))
    retro = c[(c.temporada >= "2025-26") & (c.fecha <= CORTE)]
    fw = c[c.fecha >= DESDE]
    res = dict(congelado=congelado, retro_contaminado=evaluar(retro, 100), forward=dict(n=len(fw), formal=len(fw) >= N_FORMAL))
    if len(fw):
        res["forward"].update(evaluar(fw, 60))
        if len(fw) >= N_FORMAL:
            f = res["forward"]
            c1 = f["ic90"][0] > 0 and f["mejora"] > 0
            c2 = f["E3"]["acierto"] >= f["E0"]["acierto"] - 0.005
            g3, g0 = f["E3"]["gap_max"], f["E0"]["gap_max"]
            c3 = g3 is not None and g3 <= 0.06 and (g0 is None or g3 <= g0)
            f.update(C1=bool(c1), C2=bool(c2), C3=bool(c3), pasa=bool(c1 and c2 and c3))
    corto = lambda d: {k: ({k2: v2 for k2, v2 in v.items() if k2 != "calibracion"} if isinstance(v, dict) else v) for k, v in d.items()}
    print("congelado", congelado)
    print("retro (contaminado, informativo)", corto(res["retro_contaminado"]))
    print("forward", corto(res["forward"]), f"de {N_FORMAL}")
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
