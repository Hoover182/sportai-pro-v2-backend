"""Decaimiento en jugadores (DEC), parte C de PREREGISTRO_de_futbol.md.

Uso (desde backend/):
  python scripts/backtest_nba/bt_reciente_jugador.py ajuste   # una sola vez: H en 2024-25 -> parametros_reciente_jugador.json
  python scripts/backtest_nba/bt_reciente_jugador.py forward  # cada vuelta: desde 18/12/2026 -> resultados_reciente_jugador.json
"""
from __future__ import annotations

import json
import math
import os
import sys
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
HS = (3, 5, 10, 20, 40)
VENTANA = 40
DESDE = date(2026, 12, 18)
LIMITE = date(2027, 3, 15)
MIN_FECHAS, MIN_CASOS = 20, 3000
F_PARAM = os.path.join(AQUI, "parametros_reciente_jugador.json")
F_RES = os.path.join(AQUI, "resultados_reciente_jugador.json")


def media_dec(previos: np.ndarray, h: float) -> float:
    """Promedio ponderado de los ultimos 40 (previos en orden cronologico), peso 0,5^(i/H), i=0 el mas reciente."""
    u = previos[-VENTANA:][::-1]
    w = 0.5 ** (np.arange(len(u)) / h)
    return float((w * u).sum() / w.sum())


def armar_casos(temporadas: set[str], desde: date | None = None) -> pd.DataFrame:
    """Mismos casos que bt_sueltos_nb (>= 20 previos, minutos medios >= 20 en los ultimos 10), con la media DEC por H."""
    df = J.cargar_jugadores()
    filas = []
    for _, dj in df.groupby("id_jugador", sort=False):
        dj = dj.reset_index(drop=True)
        stats = {m: J.estadistica(dj, m).to_numpy(dtype=float) for m in MERCADOS}
        minutos = dj["minutos"].to_numpy(dtype=float)
        for i in range(20, len(dj)):
            f = dj.at[i, "fecha"]
            t = BT.temporada_de(f)
            if t not in temporadas or (desde is not None and f.date() < desde):
                continue
            if minutos[i - 10:i].mean() < 20:
                continue
            u10 = dj.iloc[i - 10:i].iloc[::-1]
            for m in MERCADOS:
                s = stats[m]
                linea = math.floor(s[i - 20:i].mean()) + 0.5
                fila = dict(temporada=t, fecha=str(f.date()), game_id=int(dj.at[i, "game_id"]), mercado=m,
                            linea=linea, over=int(s[i] > linea), media_m2=J.proyectar(u10, m, "M2")[0])
                for h in HS:
                    fila[f"media_h{h}"] = media_dec(s[:i], h)
                filas.append(fila)
    return pd.DataFrame(filas)


def p_cal(media, m, linea):
    media = np.asarray(media, dtype=float)
    return BC.p_over(media, J.CALIBRACION_A[m] * np.sqrt(np.maximum(media, 0)), linea)


def ajuste():
    if os.path.exists(F_PARAM):
        sys.exit("parametros_reciente_jugador.json ya existe: el pre-registro no permite re-ajustar")
    casos = armar_casos({"2024-25"})
    briers = {}
    for h in HS:
        bs = [BT.brier(p_cal(c[f"media_h{h}"], m, c.linea), c.over) for m, c in casos.groupby("mercado")]
        briers[h] = round(float(np.mean(bs)), 6)
    h = min(HS, key=lambda x: (briers[x], -x))
    out = dict(temporada_ajuste="2024-25", H=h, brier_medio_por_H=briers,
               brier_medio_CAL=round(float(np.mean([BT.brier(p_cal(c.media_m2, m, c.linea), c.over)
                                                     for m, c in casos.groupby("mercado")])), 6),
               freq_over={m: round(float(c.over.mean()), 4) for m, c in casos.groupby("mercado")},
               n_por_mercado={m: int(len(c)) for m, c in casos.groupby("mercado")})
    with open(F_PARAM, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(out)


def evaluar(ev: pd.DataFrame, h: int, freq_over: float, m: str) -> dict:
    ev = ev.copy()
    ev["p_dec"] = p_cal(ev[f"media_h{h}"], m, ev.linea)
    ev["p_cal"] = p_cal(ev.media_m2, m, ev.linea)
    ev["p_fija"] = freq_over
    r = BT.resumen(ev, "p_dec")
    b_cal, b_fija = BT.brier(ev.p_cal, ev.over), BT.brier(ev.p_fija, ev.over)
    ic0, mej0 = BT.ic_mejora(ev, "p_fija", "p_dec")
    ic4, mej4 = BT.ic_mejora(ev, "p_cal", "p_dec")
    gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 200]
    pk = r["picks"]
    c = dict(C0=bool(ic0[0] > 0 and r["brier"] < b_fija), C2=bool(gaps) and max(gaps) <= 0.05,
             C3=bool(pk.get("n", 0) > 0 and pk["acierto"] >= 0.524 and pk["acierto"] >= pk["prob_media_lado"] - 0.03),
             C4p=bool(r["brier"] < b_cal))
    return dict(n=int(len(ev)), fechas=int(ev.fecha.nunique()), dec=r, brier_CAL=round(float(b_cal), 5),
                brier_fija=round(float(b_fija), 5), ic90_mejora_vs_fija=ic0, ic90_mejora_vs_CAL=ic4, **c,
                pasa=all(c.values()))


def forward(hoy: date | None = None):
    with open(F_PARAM, encoding="utf-8") as f:
        par = json.load(f)
    casos = armar_casos({"2026-27"}, desde=DESDE)
    hoy = hoy or date.today()
    res = {"desde": str(DESDE), "H": par["H"], "mercados": {},
           "regla_formal": f">= {MIN_FECHAS} fechas y >= {MIN_CASOS} casos por mercado, o {LIMITE}"}
    for m in MERCADOS:
        ev = casos[casos.mercado == m] if len(casos) else casos
        if len(ev) == 0:
            res["mercados"][m] = dict(n=0, fechas=0, estado="sin partidos todavia")
            continue
        r = evaluar(ev, par["H"], par["freq_over"][m], m)
        formal = (r["fechas"] >= MIN_FECHAS and r["n"] >= MIN_CASOS) or hoy >= LIMITE
        r["estado"] = "FORMAL" if formal else "avance (no se decide nada)"
        res["mercados"][m] = r
        print(m, r["estado"], "| n", r["n"], "| brier DEC", r["dec"]["brier"], "CAL", r["brier_CAL"], flush=True)
    with open(F_RES, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("listo:", F_RES)


if __name__ == "__main__":
    {"ajuste": ajuste, "forward": forward}[sys.argv[1]]()
