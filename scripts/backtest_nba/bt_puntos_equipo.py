"""Puntos por equipo NBA segun PREREGISTRO_puntos_equipo.md.

Uso (desde backend/):
  python scripts/backtest_nba/bt_puntos_equipo.py ajuste    # una sola vez: k en 2024-25 -> parametros_puntos_equipo.json
  python scripts/backtest_nba/bt_puntos_equipo.py forward   # cada vuelta: 2026-27 desde 17/12 -> resultados_puntos_equipo.json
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

AQUI = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_model as M  # noqa: E402
import bt_jugadores as BTJ  # noqa: E402

CSV = os.path.join(AQUI, "..", "..", "app", "services", "nba_partidos.csv")
PARAMS = M.Params(ventaja_local=1.5)
KS = np.round(np.arange(0.5, 3.0001, 0.05), 2)
DESDE = "2026-12-17"
LIMITE = date(2027, 3, 15)
MIN_FECHAS, MIN_CASOS = 20, 600
F_PARAM = os.path.join(AQUI, "parametros_puntos_equipo.json")
F_RES = os.path.join(AQUI, "resultados_puntos_equipo.json")


def casos(partidos: pd.DataFrame, largo, temporada: str) -> pd.DataFrame:
    filas = []
    for p in partidos[partidos["temporada"] == temporada].itertuples():
        ul = M.ultimos_partidos(largo, int(p.id_local), p.fecha)
        uv = M.ultimos_partidos(largo, int(p.id_visitante), p.fecha)
        if len(ul) < 10 or len(uv) < 10:
            continue
        r = M.analizar_partido(largo, int(p.id_local), int(p.id_visitante), p.fecha, p.temporada, PARAMS)
        for lado, u, proy, real in (("local", ul, r["proy_local"], p.puntos_local),
                                    ("visitante", uv, r["proy_visitante"], p.puntos_visitante)):
            linea = math.floor(u["pts"].mean()) + 0.5
            filas.append(dict(game_id=p.game_id, fecha=str(p.fecha), lado=lado, mu=float(proy),
                              sigma=M.normalizar_std(u["pts"].std(), M.STD_MIN), linea=linea, real=int(real),
                              over=int(real > linea)))
    return pd.DataFrame(filas)


def prob(d: pd.DataFrame, k: float):
    return norm.sf(d.linea, d.mu, k * d.sigma)


def datos():
    partidos = pd.read_csv(CSV, dtype={"game_id": str})
    return partidos, M.partidos_por_equipo(partidos)


def ajuste():
    if os.path.exists(F_PARAM):
        sys.exit("parametros_puntos_equipo.json ya existe: el pre-registro no permite re-ajustar")
    partidos, largo = datos()
    aj = casos(partidos, largo, "2024-25")
    k = min(KS, key=lambda k: (round(BTJ.brier(prob(aj, k), aj.over), 8), abs(k - 1)))
    out = dict(temporada_ajuste="2024-25", casos=int(len(aj)), k=float(k), borde_grilla=bool(k in (KS[0], KS[-1])),
               brier_ajuste=round(BTJ.brier(prob(aj, k), aj.over), 5), brier_k1_ajuste=round(BTJ.brier(prob(aj, 1.0), aj.over), 5),
               freq_over=round(float(aj.over.mean()), 4),
               calibracion_ajuste=BTJ.calibracion(prob(aj, k), aj.over))
    with open(F_PARAM, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print({x: out[x] for x in out if x != "calibracion_ajuste"})


def evaluar(ev: pd.DataFrame, k: float, freq_over: float) -> dict:
    e = ev.assign(p=prob(ev, k), p_k1=prob(ev, 1.0), p_fija=freq_over)
    r = BTJ.resumen(e, "p")
    b_k1, b_fija = BTJ.brier(e.p_k1, e.over), BTJ.brier(e.p_fija, e.over)
    ic, mej = BTJ.ic_mejora(e, "p_fija", "p")
    gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 100]
    pk = r["picks"]
    c = dict(C0=bool(ic[0] > 0 and r["brier"] < b_fija), C1=bool(r["brier"] < b_k1), C2=bool(gaps) and max(gaps) <= 0.05,
             C3=bool(pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03))
    return dict(casos=int(len(e)), partidos=int(e.game_id.nunique()), fechas=int(e.fecha.nunique()), modelo=r,
                brier_k1=round(b_k1, 5), brier_fija=round(b_fija, 5), ic90_mejora_vs_fija=ic, mejora_vs_fija=mej,
                **c, pasa=all(c.values()))


def forward(hoy: date | None = None):
    with open(F_PARAM, encoding="utf-8") as f:
        par = json.load(f)
    partidos, largo = datos()
    ev = casos(partidos, largo, "2026-27")
    hoy = hoy or date.today()
    res = dict(k=par["k"], desde=DESDE, regla_formal=f">= {MIN_FECHAS} fechas y >= {MIN_CASOS} casos, o {LIMITE}")
    fw = ev[ev.fecha >= DESDE]
    if len(fw):
        r = evaluar(fw, par["k"], par["freq_over"])
        formal = (r["fechas"] >= MIN_FECHAS and r["casos"] >= MIN_CASOS) or hoy >= LIMITE
        r["estado"] = "FORMAL" if formal else "avance (no se decide nada)"
        res["hacia_adelante"] = r
    else:
        res["hacia_adelante"] = dict(casos=0, estado="sin partidos todavia")
    previo = ev[ev.fecha < DESDE]
    if len(previo):
        res["informativo_2026_27_hasta_16_12"] = evaluar(previo, par["k"], par["freq_over"])
    with open(F_RES, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    for clave in ("hacia_adelante", "informativo_2026_27_hasta_16_12"):
        r = res.get(clave, {})
        if r.get("casos"):
            print(clave, "| casos", r["casos"], "fechas", r["fechas"], "| brier", r["modelo"]["brier"], "k1", r["brier_k1"],
                  "fija", r["brier_fija"], "| C0-C3", [r[x] for x in ("C0", "C1", "C2", "C3")], "| picks", r["modelo"]["picks"])
        else:
            print(clave, r)


if __name__ == "__main__":
    {"ajuste": ajuste, "forward": forward}[sys.argv[1]]()
