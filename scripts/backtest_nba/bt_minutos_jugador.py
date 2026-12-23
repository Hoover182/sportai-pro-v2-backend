"""Modelo de jugador por minutos y lesiones (MIN), PREREGISTRO_minutos_jugador.md (032c35a).

Uso (desde la raiz del repo):
  python scripts/backtest_nba/bt_minutos_jugador.py ajuste   # una sola vez: beta, rho, gamma_m en 2024-25
  python scripts/backtest_nba/bt_minutos_jugador.py forward  # cada vuelta: 2026-27 desde 24/12/2026
"""
from __future__ import annotations

import bisect
import json
import math
import os
import sys
from collections import defaultdict
from datetime import date

import numpy as np
import pandas as pd

AQUI = os.path.dirname(__file__)
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.abspath(os.path.join(AQUI, "..", "..")))
import bt_calibracion as BC  # noqa: E402
import bt_jugadores as BT  # noqa: E402
from app.services import nba_jugador as J  # noqa: E402

MERCADOS = ("PTS", "REB", "AST", "PRA", "P+R", "P+A", "R+A")
BETAS = tuple(round(x, 2) for x in np.arange(0, 2.0001, 0.25))
RHOS = tuple(round(x, 2) for x in np.arange(0.70, 1.0001, 0.05))
GAMMAS = tuple(round(x, 2) for x in np.arange(0, 1.5001, 0.25))
DESDE = date(2026, 12, 24)
LIMITE = date(2027, 3, 15)
MIN_FECHAS, MIN_CASOS = 20, 3000
F_PARAM = os.path.join(AQUI, "parametros_minutos_jugador.json")
F_RES = os.path.join(AQUI, "resultados_minutos_jugador.json")


def contexto(df: pd.DataFrame):
    """Indices auxiliares: partidos de cada equipo en orden, quien jugo cada partido y con que minutos, historial de equipo por jugador."""
    juegos_eq = {}                       # equipo -> lista de game_id en orden
    presentes = defaultdict(dict)        # (game_id, equipo) -> {jugador: minutos}
    for (gid, eq), g in df.groupby(["game_id", "id_equipo"], sort=False):
        presentes[(gid, eq)] = dict(zip(g.id_jugador, g.minutos))
    orden = df.drop_duplicates(["game_id", "id_equipo"])[["game_id", "id_equipo", "fecha"]]
    temporada = {gid: BT.temporada_de(f) for gid, f in zip(orden.game_id, orden.fecha)}
    for eq, g in orden.groupby("id_equipo"):
        juegos_eq[eq] = list(g.sort_values(["fecha", "game_id"]).game_id)
    pos_eq = {eq: {gid: i for i, gid in enumerate(l)} for eq, l in juegos_eq.items()}
    # ultimo equipo de cada jugador antes de cada partido: lista cronologica (game_id, equipo)
    rango = {gid: i for i, gid in enumerate(df.drop_duplicates("game_id").game_id)}   # df ya viene en orden cronologico
    hist = {}
    for pid, g in df.groupby("id_jugador", sort=False):
        hist[pid] = ([rango[x] for x in g.game_id], list(g.id_equipo), set(g.game_id))
    return juegos_eq, pos_eq, presentes, (hist, rango, temporada)


def ultimo_equipo_antes(hist_k, r_gid):
    """equipo del ultimo partido de k anterior al partido de rango r_gid."""
    rangos, equipos, _ = hist_k
    j = bisect.bisect_left(rangos, r_gid) - 1
    return equipos[j] if j >= 0 else None


def delta_y_vuelve(p, eq, gid, u10_gids, ctx):
    juegos_eq, pos_eq, presentes, (hist, rango, temporada) = ctx
    tg = temporada[gid]
    r_gid = rango[gid]
    i = pos_eq[eq][gid]
    previos = [g for g in juegos_eq[eq][max(0, i - 15):i] if temporada[g] == tg]   # anexo 1: misma temporada
    if not previos:
        return 0.0, False
    aparic = defaultdict(list)
    for g in previos:
        for k, mins in presentes[(g, eq)].items():
            aparic[k].append(mins)
    hoy = presentes[(gid, eq)]
    ult3 = juegos_eq[eq][max(0, i - 3):i]
    vuelve = (len(ult3) == 3 and all(p not in presentes[(g, eq)] for g in ult3)
              and ultimo_equipo_antes(hist[p], r_gid) == eq)          # anexo 1: un recien llegado no "vuelve"
    u10 = {g for g in u10_gids if p in presentes.get((g, eq), {}) and temporada[g] == tg}   # anexo 1: con T, misma temporada
    if len(u10) < 5:
        return 0.0, vuelve
    delta = 0.0
    for k, mins in aparic.items():
        if k == p or len(mins) < 3 or np.mean(mins) < 20:
            continue
        if ultimo_equipo_antes(hist[k], r_gid) != eq:
            continue
        frac = len(u10 & hist[k][2]) / len(u10) if u10 else 0.0
        delta += float(np.mean(mins)) * (frac - (1.0 if k in hoy else 0.0))
    return delta, vuelve


def armar_casos(temporadas: set[str], desde: date | None = None) -> pd.DataFrame:
    df = J.cargar_jugadores()
    ctx = contexto(df)
    filas = []
    for pid, dj in df.groupby("id_jugador", sort=False):
        dj = dj.reset_index(drop=True)
        stats = {m: J.estadistica(dj, m).to_numpy(dtype=float) for m in MERCADOS}
        minutos = dj["minutos"].to_numpy(dtype=float)
        gids = dj["game_id"].to_numpy()
        for i in range(20, len(dj)):
            f = dj.at[i, "fecha"]
            t = BT.temporada_de(f)
            if t not in temporadas or (desde is not None and f.date() < desde):
                continue
            if minutos[i - 10:i].mean() < 20:
                continue
            u10 = dj.iloc[i - 10:i].iloc[::-1]
            delta, vuelve = delta_y_vuelve(pid, dj.at[i, "id_equipo"], gids[i], gids[i - 10:i], ctx)
            for m in MERCADOS:
                s = stats[m]
                linea = math.floor(s[i - 20:i].mean()) + 0.5
                filas.append(dict(temporada=t, fecha=str(f.date()), game_id=int(gids[i]), jugador=dj.at[i, "jugador"],
                                  mercado=m, linea=linea, over=int(s[i] > linea),
                                  media_m2=J.proyectar(u10, m, "M2")[0], delta=delta, vuelve=bool(vuelve)))
    return pd.DataFrame(filas)


def media_min(c, beta, rho, gamma):
    fmin = np.clip((1 + beta * c.delta / 240) * np.where(c.vuelve, rho, 1.0), 0.5, 1.5)
    ftasa = np.clip(1 + gamma * c.delta / 240, 0.7, 1.5)
    return c.media_m2.to_numpy() * fmin * ftasa


def p_de(media, m, linea):
    media = np.asarray(media, dtype=float)
    return BC.p_over(media, np.maximum(J.CALIBRACION_A[m] * np.sqrt(np.maximum(media, 0)), 1.0), linea)


def ajuste():
    if os.path.exists(F_PARAM):
        sys.exit("parametros_minutos_jugador.json ya existe: el pre-registro no permite re-ajustar")
    casos = armar_casos({"2024-25"})
    por_m = dict(tuple(casos.groupby("mercado")))
    br = {}
    for b in BETAS:
        for r in RHOS:
            br[(b, r)] = float(np.mean([BT.brier(p_de(media_min(c, b, r, 0), m, c.linea), c.over) for m, c in por_m.items()]))
    b, r = min(br, key=lambda k: (round(br[k], 7), abs(k[0]), -k[1]))
    gam, br_g = {}, {}
    for m, c in por_m.items():
        bg = {g: BT.brier(p_de(media_min(c, b, r, g), m, c.linea), c.over) for g in GAMMAS}
        gam[m] = min(bg, key=lambda g: (round(bg[g], 7), g))
        br_g[m] = {str(g): round(float(v), 6) for g, v in bg.items()}
    una = casos[casos.mercado == "PTS"]
    out = dict(temporada_ajuste="2024-25", beta=b, rho=r, gamma=gam,
               en_borde=dict(beta=b in (BETAS[0], BETAS[-1]), rho=r in (RHOS[0], RHOS[-1]),
                             gamma={m: g in (GAMMAS[0], GAMMAS[-1]) for m, g in gam.items()}),
               brier_medio_beta_rho=round(br[(b, r)], 6), brier_medio_CAL=round(br[(0.0, 1.0)], 6),
               brier_gamma_por_mercado=br_g,
               freq_over={m: round(float(c.over.mean()), 4) for m, c in por_m.items()},
               casos_por_mercado=int(len(una)), casos_delta_no_cero=int((una.delta.abs() > 1e-9).sum()),
               casos_vuelve=int(una.vuelve.sum()), delta_medio_abs=round(float(una.delta.abs().mean()), 2))
    with open(F_PARAM, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in out.items() if k != "brier_gamma_por_mercado"}, ensure_ascii=False, indent=1))


def evaluar(ev, par, m):
    ev = ev.copy()
    ev["p_min"] = p_de(media_min(ev, par["beta"], par["rho"], par["gamma"][m]), m, ev.linea)
    ev["p_cal"] = p_de(ev.media_m2, m, ev.linea)
    ev["p_fija"] = par["freq_over"][m]
    r = BT.resumen(ev, "p_min")
    b_cal, b_fija = BT.brier(ev.p_cal, ev.over), BT.brier(ev.p_fija, ev.over)
    ic0, _ = BT.ic_mejora(ev, "p_fija", "p_min")
    ic4, _ = BT.ic_mejora(ev, "p_cal", "p_min")
    gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 200]
    pk = r["picks"]
    c = dict(C0=bool(ic0[0] > 0 and r["brier"] < b_fija), C2=bool(gaps) and max(gaps) <= 0.05,
             C3=bool(pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03),
             C4=bool(ic4[0] > 0 and r["brier"] < b_cal))
    sub = ev[(ev.delta.abs() > 1e-9) | ev.vuelve]
    info = dict(n=int(len(sub)))
    if len(sub):
        info.update(brier_MIN=round(float(BT.brier(sub.p_min, sub.over)), 5), brier_CAL=round(float(BT.brier(sub.p_cal, sub.over)), 5))
    return dict(n=int(len(ev)), fechas=int(ev.fecha.nunique()), min=r, brier_CAL=round(float(b_cal), 5),
                brier_fija=round(float(b_fija), 5), ic90_mejora_vs_fija=ic0, ic90_mejora_vs_CAL=ic4, **c,
                pasa=all(c.values()), informativo_con_bajas_o_vuelta=info)


def forward(hoy: date | None = None):
    with open(F_PARAM, encoding="utf-8") as f:
        par = json.load(f)
    casos = armar_casos({"2026-27"}, desde=DESDE)
    hoy = hoy or date.today()
    res = {"desde": str(DESDE), "parametros": {k: par[k] for k in ("beta", "rho", "gamma")}, "mercados": {},
           "regla_formal": f">= {MIN_FECHAS} fechas y >= {MIN_CASOS} casos por mercado, o {LIMITE}"}
    for m in MERCADOS:
        ev = casos[casos.mercado == m] if len(casos) else casos
        if len(ev) == 0:
            res["mercados"][m] = dict(n=0, fechas=0, estado="sin partidos todavia")
            print(m, "sin partidos todavia")
            continue
        r = evaluar(ev, par, m)
        formal = (r["fechas"] >= MIN_FECHAS and r["n"] >= MIN_CASOS) or hoy >= LIMITE
        r["estado"] = "FORMAL" if formal else "avance (no se decide nada)"
        res["mercados"][m] = r
        print(m, r["estado"], "| n", r["n"], "| brier MIN", r["min"]["brier"], "CAL", r["brier_CAL"], flush=True)
    with open(F_RES, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("listo:", F_RES)


if __name__ == "__main__":
    {"ajuste": ajuste, "forward": forward}[sys.argv[1]]()
