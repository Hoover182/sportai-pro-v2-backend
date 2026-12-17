"""Descuento por bajas segun PREREGISTRO_bajas.md (factor 0,65 fijo, evaluacion 2025-26).

Uso (desde backend/):  python scripts/backtest_nba/bt_bajas.py   -> resultados_bajas.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

AQUI = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_jugador as J  # noqa: E402
from app.services import nba_model as M  # noqa: E402
import bt_equipo as BE  # noqa: E402
import bt_jugadores as BTJ  # noqa: E402
import bt_puntos_equipo as PE  # noqa: E402

CSV = os.path.join(AQUI, "..", "..", "app", "services", "nba_partidos.csv")
FACTOR = 0.65
TEMPORADA = "2025-26"
K_TOTAL, K_GANADOR, K_PTS = 1.3, 0.7, 1.15
F_RES = os.path.join(AQUI, "resultados_bajas.json")


def descuentos(jug: pd.DataFrame, partidos: pd.DataFrame) -> dict:
    """{(game_id, id_equipo): descuento} con la definicion fija de baja."""
    jug = jug.sort_values(["fecha", "game_id"], kind="stable")
    por_jugador = {pid: d.reset_index(drop=True) for pid, d in jug.groupby("id_jugador", sort=False)}
    out = {}
    for tid, dt in jug.groupby("id_equipo"):
        juegos = dt.drop_duplicates("game_id")[["game_id", "fecha"]].reset_index(drop=True)
        presentes = dt.groupby("game_id")["id_jugador"].apply(set).to_dict()
        for i in range(10, len(juegos)):
            g, f = int(juegos.at[i, "game_id"]), juegos.at[i, "fecha"]
            prev = juegos.game_id.iloc[i - 10:i].tolist()
            ult = dt[dt.game_id.isin(prev)]
            cand = ult.groupby("id_jugador").agg(n=("game_id", "size"), mins=("minutos", "mean"))
            cand = cand[(cand.n >= 7) & (cand.mins >= 20)]
            total = 0.0
            for pid in cand.index:
                if pid in presentes.get(g, set()):
                    continue
                dj = por_jugador[pid]
                sig = dj[dj.fecha > f]
                if len(sig) and int(sig.iloc[0].id_equipo) != int(tid):
                    continue  # traspaso
                antes = dj[dj.fecha < f].tail(10)
                total += FACTOR * float(antes.pts.mean())
            if total:
                out[(g, int(tid))] = total
    return out


def main():
    partidos = pd.read_csv(CSV, dtype={"game_id": str})
    largo = M.partidos_por_equipo(partidos)
    eq = BE.casos(partidos, largo, TEMPORADA)
    pe = PE.casos(partidos, largo, TEMPORADA)
    jug = J.cargar_jugadores()
    jug = jug[(jug.fecha >= pd.Timestamp("2025-06-01")) & (jug.fecha < pd.Timestamp("2026-08-01"))]
    desc = descuentos(jug, partidos)

    ids = partidos.set_index("game_id")[["id_local", "id_visitante"]]
    eq["d_l"] = [desc.get((int(g), int(ids.at[g, "id_local"])), 0.0) for g in eq.game_id]
    eq["d_v"] = [desc.get((int(g), int(ids.at[g, "id_visitante"])), 0.0) for g in eq.game_id]
    pe["d"] = [desc.get((int(g), int(ids.at[g, "id_local" if lado == "local" else "id_visitante"])), 0.0)
               for g, lado in zip(pe.game_id, pe.lado)]

    s = eq.sigma
    filas = {
        "total": pd.DataFrame(dict(game_id=eq.game_id, over=eq.ev_total, con=eq.d_l + eq.d_v > 0,
                                   base=norm.sf(eq.linea_tot, eq.mu_tot, K_TOTAL * s),
                                   var=norm.sf(eq.linea_tot, eq.mu_tot - eq.d_l - eq.d_v, K_TOTAL * s))),
        "ganador": pd.DataFrame(dict(game_id=eq.game_id, over=eq.ev_ganador, con=eq.d_l + eq.d_v > 0,
                                     base=norm.sf(0.0, eq.mu_mar, K_GANADOR * s),
                                     var=norm.sf(0.0, eq.mu_mar - eq.d_l + eq.d_v, K_GANADOR * s))),
        "puntos_equipo": pd.DataFrame(dict(game_id=pe.game_id, over=pe.over, con=pe.d > 0,
                                           base=norm.sf(pe.linea, pe.mu, K_PTS * pe.sigma),
                                           var=norm.sf(pe.linea, pe.mu - pe.d, K_PTS * pe.sigma))),
    }
    res = dict(temporada=TEMPORADA, factor=FACTOR, partidos=int(len(eq)),
               partidos_con_baja=int(((eq.d_l + eq.d_v) > 0).sum()),
               descuento_medio_equipo_con_baja=round(float(pe.d[pe.d > 0].mean()), 2), mercados={})
    for m, d in filas.items():
        rv = BTJ.resumen(d, "var")
        ic, mej = BTJ.ic_mejora(d, "base", "var")
        gaps = [t["gap"] for t in rv["calibracion"] if t["n"] >= 100]
        c1, c2 = bool(ic[0] > 0 and rv["brier"] < BTJ.brier(d.base, d.over)), bool(gaps) and max(gaps) <= 0.05
        dc = d[d.con]
        res["mercados"][m] = dict(n=int(len(d)), brier_base=round(BTJ.brier(d.base, d.over), 5), brier_var=rv["brier"],
                                  ic90_mejora=ic, calibracion_var=rv["calibracion"], C1=c1, C2=c2, entra=c1 and c2,
                                  solo_con_baja=dict(n=int(len(dc)), brier_base=round(BTJ.brier(dc.base, dc.over), 5),
                                                     brier_var=round(BTJ.brier(dc["var"], dc.over), 5)))
        print(m, res["mercados"][m]["brier_base"], "->", rv["brier"], "IC", ic, "C1", c1, "C2", c2,
              "| con baja", res["mercados"][m]["solo_con_baja"], flush=True)
    print("partidos", res["partidos"], "con baja", res["partidos_con_baja"], "desc medio", res["descuento_medio_equipo_con_baja"])
    with open(F_RES, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
