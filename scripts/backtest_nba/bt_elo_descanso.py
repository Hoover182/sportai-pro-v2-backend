"""Elo NBA con descanso para el ganador (PREREGISTRO_elo_descanso.md).

Uso (desde la raiz del worktree):  python scripts/backtest_nba/bt_elo_descanso.py
Solo usa nba_partidos.csv (sin creditos de The Odds API).
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import norm

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_model as M  # noqa: E402
import bt_elo as BEL  # noqa: E402
import bt_jugadores as BTJ  # noqa: E402

AJUSTE = ("2022-23", "2023-24", "2024-25")
EVAL = ("2025-26", "2026-27")
S = np.round(np.arange(0.50, 1.2001, 0.02), 2)
R = np.arange(0.0, 100.0001, 5.0)
Q = np.arange(0.0, 50.0001, 2.5)
S_HCP = np.round(np.arange(0.50, 1.2001, 0.05), 2)
SIGMAS = np.arange(8.0, 30.0001, 0.5)


def casos(partidos):
    """Una fila por partido con Elo previo, descanso y linea sustituta de handicap (solo datos previos)."""
    largo = M.partidos_por_equipo(partidos)
    elo = BEL.elo_previo(partidos)
    ultimo, temp_eq, filas = {}, {}, []
    p = partidos.sort_values(["fecha", "game_id"])
    for r in p.itertuples():
        f = date.fromisoformat(r.fecha)
        fila = dict(game_id=r.game_id, fecha=r.fecha, temporada=r.temporada,
                    ev_ganador=int(r.puntos_local > r.puntos_visitante), margen=r.puntos_local - r.puntos_visitante)
        for lado, eq in (("l", r.id_local), ("v", r.id_visitante)):
            if eq in ultimo and temp_eq[eq] == r.temporada:
                fila[f"desc_{lado}"] = (f - ultimo[eq]).days - 1
            else:
                fila[f"desc_{lado}"] = 3
        filas.append(fila)
        for eq in (r.id_local, r.id_visitante):
            ultimo[eq], temp_eq[eq] = f, r.temporada
    d = pd.DataFrame(filas).merge(elo, on="game_id")
    # >= 10 previos y linea sustituta de handicap (como bt_equipo.casos, sin Monte Carlo)
    lin, ok = [], []
    for r in p.itertuples():
        ul = M.ultimos_partidos(largo, int(r.id_local), r.fecha)
        uv = M.ultimos_partidos(largo, int(r.id_visitante), r.fecha)
        if len(ul) < 10 or len(uv) < 10:
            ok.append(False)
            lin.append(np.nan)
            continue
        dif = ((ul["pts"] - ul["pts_rival"]).mean() - (uv["pts"] - uv["pts_rival"]).mean()) / 2
        ok.append(True)
        lin.append(math.floor(dif) + 0.5)
    x = pd.DataFrame(dict(game_id=p.game_id.to_numpy(), ok=ok, linea_hcp=lin))
    d = d.merge(x, on="game_id")
    d = d[d.ok].copy()
    d["d"] = d.elo_l + BEL.HCA - d.elo_v
    d["b2b_l"] = (d.desc_l == 0).astype(int)
    d["b2b_v"] = (d.desc_v == 0).astype(int)
    d["ev_handicap"] = (d.margen > d.linea_hcp).astype(int)
    return d


def p_gan(dd, s):
    return 1 / (1 + 10 ** (-s * dd / 400))


def d_var(c, var, k):
    if var == "E0":
        return c.d
    if var == "E1":
        return c.d + k * (c.b2b_v - c.b2b_l)
    return c.d + k * (np.minimum(c.desc_l, 3) - np.minimum(c.desc_v, 3))


def ajustar(aj, var, grilla):
    best = None
    for k in grilla:
        dd = d_var(aj, var, k)
        for s in S:
            b = round(BTJ.brier(p_gan(dd, s), aj.ev_ganador), 8)
            clave = (b, k, abs(s - 1))
            if best is None or clave < best[0]:
                best = (clave, float(s), float(k))
    return best[1], best[2]


def main():
    partidos = pd.read_csv(BEL.CSV, dtype={"game_id": str})
    c = casos(partidos)
    aj, ev = c[c.temporada.isin(AJUSTE)], c[c.temporada.isin(EVAL)].copy()
    print("casos ajuste", len(aj), "evaluacion", len(ev), "| b2b en evaluacion: local", int(ev.b2b_l.sum()),
          "visitante", int(ev.b2b_v.sum()), flush=True)
    res = dict(casos=dict(ajuste=len(aj), evaluacion=len(ev), ultimo_partido=str(c.fecha.max())), variantes={})
    params = {}
    for var, grilla in (("E0", [0.0]), ("E1", R), ("E2", Q)):
        s, k = ajustar(aj, var, grilla)
        params[var] = (s, k)
        ev[f"p_{var}"] = p_gan(d_var(ev, var, k), s)
    for var in ("E0", "E1", "E2"):
        s, k = params[var]
        e = ev.assign(over=ev.ev_ganador)
        r = BTJ.resumen(e, f"p_{var}")
        acierto = float(((e[f"p_{var}"] >= 0.5).astype(int) == e.over).mean())
        gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 100]
        out = dict(s=s, k=k, brier=r["brier"], logloss=r["logloss"], acierto=round(acierto, 4), calibracion=r["calibracion"],
                   picks=r["picks"], C3_tramos=len(gaps), C3_gap_max=max(gaps) if gaps else None)
        if var != "E0":
            ic, mej = BTJ.ic_mejora(e, "p_E0", f"p_{var}")
            grilla = R if var == "E1" else Q
            out.update(mejora_vs_E0=mej, ic90_mejora_vs_E0=ic, C1=bool(ic[0] > 0 and mej > 0),
                       C2=bool(acierto >= res["variantes"]["E0"]["acierto"] - 0.005),
                       C3=bool(gaps) and max(gaps) <= 0.05, C4=bool(k not in (grilla[0], grilla[-1])))
            out["pasa"] = bool(out["C1"] and out["C2"] and out["C3"] and out["C4"])
        res["variantes"][var] = out
        print(var, {k2: v for k2, v in out.items() if k2 not in ("calibracion",)}, flush=True)
    e = ev.assign(over=ev.ev_ganador)
    ic12, mej12 = BTJ.ic_mejora(e, "p_E1", "p_E2")
    res["E2_vs_E1"] = dict(mejora=mej12, ic90=ic12)
    e2 = res["variantes"]["E2"]
    res["entra"] = ("E2" if e2["pasa"] and ic12[0] > 0 else "E1" if res["variantes"]["E1"]["pasa"] else "ninguna")
    # informativo: tasa real por situacion de descanso (evaluacion) vs lo que promete cada variante
    sit = np.select([(ev.b2b_l == 1) & (ev.b2b_v == 0), (ev.b2b_l == 0) & (ev.b2b_v == 1)], ["local b2b", "visitante b2b"], "iguales")
    res["por_situacion"] = [dict(situacion=k, n=int(len(g)), real=round(float(g.ev_ganador.mean()), 4),
                                 E0=round(float(g.p_E0.mean()), 4), E1=round(float(g.p_E1.mean()), 4))
                            for k, g in ev.groupby(sit)]
    print("por situacion", res["por_situacion"], flush=True)
    # informativo: handicap con lineas sustitutas
    hc = {}
    for var in ("E0", "E1"):
        s, k = params[var]
        da, de = d_var(aj, var, k), d_var(ev, var, k)
        sh, sg = min(((a, b) for a in S_HCP for b in SIGMAS),
                     key=lambda x: (round(BTJ.brier(norm.sf(aj.linea_hcp, x[0] * da / 28, x[1]), aj.ev_handicap), 8), abs(x[0] - 1), x[1]))
        hc[var] = dict(s_h=float(sh), sigma=float(sg), brier=round(BTJ.brier(norm.sf(ev.linea_hcp, sh * de / 28, sg), ev.ev_handicap), 5))
        ev[f"h_{var}"] = norm.sf(ev.linea_hcp, sh * de / 28, sg)
    ich, mejh = BTJ.ic_mejora(ev.assign(over=ev.ev_handicap), "h_E0", "h_E1")
    hc["mejora_E1"], hc["ic90"] = mejh, ich
    res["handicap_informativo"] = hc
    print("handicap", hc, "| entra:", res["entra"], flush=True)
    with open(os.path.join(AQUI, "resultados_elo_descanso.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
