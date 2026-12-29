"""Diagnostico PREREGISTRO_min_historial.md (28/12/2026). Sin descargas.
D1: MIN-oraculo (quien jugo de verdad) vs CAL vs mercado en las lineas guardadas (PRA, P+A, R+A).
D2: MIN vs CAL en PTS/REB/AST (y combinados) con linea sustituta, 2025-26 y 2026-27.
Uso (desde wt-nba/): python scripts/backtest_nba/bt_min_historial.py
"""
from __future__ import annotations
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_jugador as J  # noqa: E402
import forward_odds as FO  # noqa: E402
import bt_minutos_jugador as MJ  # noqa: E402

PAR = json.load(open(os.path.join(AQUI, "parametros_minutos_jugador.json"), encoding="utf-8"))
SEMILLA, B = 2026, 2000
br = lambda p, y: float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def ic_fecha(d, ref, var):
    m = (d[ref] - d.over) ** 2 - (d[var] - d.over) ** 2
    g = d.assign(m=m).groupby("fecha").m.agg(["sum", "count"])
    s, c = g["sum"].to_numpy(), g["count"].to_numpy(); rng = np.random.default_rng(SEMILLA)
    v = [s[i].sum() / c[i].sum() for i in (rng.integers(0, len(g), len(g)) for _ in range(B))]
    return [round(float(np.percentile(v, 5)), 5), round(float(np.percentile(v, 95)), 5)]


def d1(df):
    odds = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(FO.DIR_ODDS, "*.csv")))], ignore_index=True)
    ctx = MJ.contexto(df)
    idx = FO.indice_nombres(df)
    filas = []
    for r in FO.lineas_mercado(odds).itertuples():
        if r.mercado not in J.MERCADOS_VALIDADOS:
            continue
        fecha = pd.Timestamp(r.commence_time).tz_convert(FO.ET).date()
        ids = idx.get(FO.normalizar(r.jugador), set())
        if len(ids) != 1:
            continue
        pid = next(iter(ids))
        dj = df[df.id_jugador == pid]
        hoy = dj[dj.fecha.dt.date == fecha]
        if hoy.empty:
            continue
        real = float(J.estadistica(hoy, r.mercado).iloc[0])
        if real == r.linea:
            continue
        u10 = J.ultimos_jugados(dj, pd.Timestamp(fecha))
        if len(u10) < 10:
            continue
        gid = int(hoy.game_id.iloc[0]); eq = hoy.id_equipo.iloc[0]
        prev = dj[dj.fecha.dt.date < fecha].game_id.to_numpy()[-10:]
        delta, vuelve = MJ.delta_y_vuelve(pid, eq, gid, prev, ctx)
        media = J.proyectar(u10, r.mercado, "M2")[0]
        mm = MJ.media_min(pd.DataFrame(dict(media_m2=[media], delta=[delta], vuelve=[vuelve])), PAR["beta"], PAR["rho"], PAR["gamma"][r.mercado])
        filas.append(dict(fecha=str(fecha), jugador=r.jugador, mercado=r.mercado, linea=r.linea, over=int(real > r.linea),
                          p_cal=float(MJ.p_de([media], r.mercado, r.linea)[0]), p_min=float(MJ.p_de(mm, r.mercado, r.linea)[0]),
                          p_mkt=r.p_over_mkt, delta=delta, vuelve=vuelve, principal=None))
    d = pd.DataFrame(filas).drop_duplicates(["fecha", "jugador", "mercado", "linea"])
    d.to_csv(os.path.join(AQUI, "filas_min_historial_lineas.csv"), index=False)

    def res(x):
        o = dict(lineas=len(x), fechas=int(x.fecha.nunique()), brier_min=round(br(x.p_min, x.over), 5),
                 brier_cal=round(br(x.p_cal, x.over), 5), brier_mercado=round(br(x.p_mkt, x.over), 5))
        if x.fecha.nunique() >= 3:
            o["mejora_min_vs_mercado_ic90"] = ic_fecha(x, "p_mkt", "p_min")
            o["mejora_min_vs_cal_ic90"] = ic_fecha(x, "p_cal", "p_min")
        return o
    out = {"todas": res(d), "delta_no_cero_o_vuelve": res(d[(d.delta.abs() > 1e-9) | d.vuelve]),
           "delta_grande_10min": res(d[d.delta.abs() >= 10])}
    out["por_mercado"] = {m: res(x) for m, x in d.groupby("mercado")}
    out["por_signo_delta"] = {s: res(x) for s, x in (("delta>0 (faltan compañeros)", d[d.delta > 1e-9]),
                                                     ("delta<0 (vuelven compañeros)", d[d.delta < -1e-9])) if len(x)}
    return out


def d2():
    out = {}
    for temp in ("2025-26", "2026-27"):
        casos = MJ.armar_casos({temp})
        r = {}
        for m in MJ.MERCADOS:
            ev = casos[casos.mercado == m]
            e = MJ.evaluar(ev, PAR, m)
            r[m] = dict(n=e["n"], brier_MIN=e["min"]["brier"], brier_CAL=e["brier_CAL"], mejora_ic90_vs_CAL=e["ic90_mejora_vs_CAL"],
                        con_bajas_o_vuelta=e["informativo_con_bajas_o_vuelta"])
            print(temp, m, r[m], flush=True)
        out[temp] = r
        del casos
    return out


if __name__ == "__main__":
    df = J.cargar_jugadores()
    res = {"D1_contra_mercado": d1(df)}
    print(json.dumps(res, ensure_ascii=False, indent=1), flush=True)
    del df
    res["D2_linea_sustituta"] = d2()
    json.dump(res, open(os.path.join(AQUI, "resultados_min_historial.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("listo")
