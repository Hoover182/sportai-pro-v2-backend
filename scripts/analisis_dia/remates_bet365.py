"""Remates (tiros totales) y tiros al arco con cuota de Bet365 en api-football vs el modelo.

Mercados de Bet365 que trae api-football (19/12, solo ligas top: Premier, LaLiga, Serie A, Bundesliga):
  "Total Shots"              -> remates totales del partido (modelo: sim["tiros_total_ou"], backtest T-tiros PASA)
  "Away Player Shots Total"  -> remates del VISITANTE (nombre engañoso; modelo: tiros_total_ou_visitante, V-tiros PASA)
  "Total ShotOnGoal"         -> tiros al arco del partido (T-arco NO PASA; solo informativo, pre-registro abierto)

Correccion del tracking (filtro_picks.py --tabla, solo baja) igual que barrido.py.
Uso: python remates_bet365.py <dia> <services> <analista> [<top3> <bt>]
Sale: <dia>/remates_bet365.csv. NO es pick publicado: los over de remates tienen tracking bueno, los under no.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

DIA, SERV, AN = sys.argv[1:4]
TOP3 = sys.argv[4] if len(sys.argv) > 4 else r"C:\Users\hoove\sportai-top3-registro"
BT = sys.argv[5] if len(sys.argv) > 5 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend-futbol-bt")
DIA = os.path.abspath(DIA)
sys.path.insert(0, SERV)
os.chdir(SERV)
import data_loader as DL  # noqa: E402
DL.CSV_FUTBOL = os.path.join(AN, "futbol_partidos.csv")
import futbol_service as FS  # noqa: E402

sys.argv = [sys.argv[0], DIA, TOP3, BT]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from barrido import tabla_tracking, logit, expit  # noqa: E402
import estilo as ESTILO  # noqa: E402

MERCADOS = {"Total Shots": ("tiros_total_ou", "total", "remates del partido", "PASA"),
            "Away Player Shots Total": ("tiros_total_ou_visitante", "equipo", "remates del visitante", "PASA"),
            "Total ShotOnGoal": ("tiros_arco_ou", "total", "tiros al arco del partido", "NO PASA")}


def main():
    partidos = pd.read_csv(os.path.join(DIA, "dom_partidos.csv"))
    odds = json.load(open(os.path.join(DIA, "dom_odds.json"), encoding="utf-8"))["odds"]
    trk = tabla_tracking()
    df = FS.cargar_df()
    p_all = pd.read_csv(DL.CSV_FUTBOL, low_memory=False)
    p_all = p_all[p_all.estado.isin(["FT", "AET", "PEN"])]
    filas = []
    for _, f in partidos.iterrows():
        if pd.isna(f.fixture_id):
            continue
        bks = odds.get(str(int(f.fixture_id))) or []
        bets = {b["name"]: b["values"] for bk in bks if bk.get("name") == "Bet365" for b in bk["bets"] if b["name"] in MERCADOS}
        if not bets:
            continue
        try:
            sim, sa, sb = FS.simular(df, f.equipo_local, f.equipo_visitante)
        except Exception:
            continue
        inicio0 = pd.Timestamp(f.fecha)
        inicio0 = inicio0.tz_localize("UTC") if inicio0.tzinfo is None else inicio0
        if not hasattr(FS, "ESTILO"):
            if sim is None:
                continue
            sim, _ = ESTILO.ajustar_sim(sim, p_all, f.equipo_local, f.equipo_visitante, inicio0)   # estilo + favorito (19-20/12)
        stats = min(sa.get("n_partidos_stats_12m", 0) or 0, sb.get("n_partidos_stats_12m", 0) or 0)
        for nombre_b, vals in bets.items():
            clave, ambito, nombre, bt = MERCADOS[nombre_b]
            ou = sim.get(clave) or {}
            cu = {}
            for v in vals:
                s, ln = v["value"].split()
                cu.setdefault(float(ln), {})[s.lower()] = float(v["odd"])
            for ln, d in cu.items():
                if ln not in ou or "over" not in d or "under" not in d:
                    continue
                inv = {k: 1 / c for k, c in d.items()}
                tot = sum(inv.values())
                for s in ("over", "under"):
                    p = ou[ln][s]
                    g = trk.get(f"{clave.split('_ou')[0]}_ou|{ambito}|{s}")
                    pc = min(p, expit(logit(p) + min(logit(g["corr"]) - logit(g["modelo"]), 0))) if g else p
                    filas.append(dict(fecha=f.fecha, partido=f"{f.equipo_local} - {f.equipo_visitante}", liga=f.liga,
                                      mercado=nombre, backtest=bt, apuesta=f"{'mas' if s == 'over' else 'menos'} de {ln}",
                                      proj=round(sim.get({"tiros_total_ou": "tiros_total_totales_proj",
                                                          "tiros_total_ou_visitante": "tiros_total_visitante_proj",
                                                          "tiros_arco_ou": "tiros_arco_totales_proj"}[clave], np.nan), 1),
                                      p_modelo=round(p, 3), p_corr=round(pc, 3), p_mercado=round(inv[s] / tot, 3),
                                      cuota=d[s], ev=round(pc * d[s] - 1, 3), trk_real=g["real"] if g else np.nan,
                                      stats_min=stats))
    t = pd.DataFrame(filas)
    t.to_csv(os.path.join(DIA, "remates_bet365.csv"), index=False)
    if t.empty:
        print("Bet365 no ofrece remates ni tiros al arco en estos partidos: 0 apuestas")
        return
    print(f"{t.partido.nunique()} partidos, {len(t)} apuestas")
    cand = t[(t.cuota >= 1.50) & (t.cuota <= 3.0) & (t.p_corr >= 0.55) & (t.ev >= -0.03)].sort_values("ev", ascending=False)
    print(cand.drop(columns=["liga"]).to_string(index=False))


if __name__ == "__main__":
    main()
