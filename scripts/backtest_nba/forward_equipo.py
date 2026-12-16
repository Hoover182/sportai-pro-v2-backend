"""Prueba hacia adelante: mercados de equipo NBA vs lineas reales (PREREGISTRO_forward_equipo.md).

Uso (desde backend/):  python scripts/backtest_nba/forward_equipo.py
Escribe scripts/backtest_nba/resultados_forward_equipo.json. Antes de la evaluacion formal solo es avance.
"""
from __future__ import annotations

import glob
import json
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.stats import norm

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_model as M  # noqa: E402
import bt_elo as BEL  # noqa: E402
import bt_equipo as BE  # noqa: E402

DIR_EQ = os.path.join(AQUI, "..", "..", "app", "services", "nba_odds", "equipo")
ET = ZoneInfo("America/New_York")
S_GAN, S_HCP, SIGMA_HCP, K_TOTAL = 0.74, 1.2, 22.0, 1.3
P_MIN, VENTAJA, N_FORMAL, MIN_FECHAS = 0.55, 0.05, 300, 20


def apodo(nombre: str) -> str:
    return str(nombre).split()[-1].lower()


def ultimo_snapshot(odds: pd.DataFrame) -> pd.DataFrame:
    """Por partido, solo las filas del snapshot mas cercano al inicio."""
    ult = odds.groupby("event_id").fecha_snapshot.transform("max")
    return odds[odds.fecha_snapshot == ult]


def _devig(a: float, b: float) -> float:
    return (1 / a) / (1 / a + 1 / b)


def mercado_partido(ev: pd.DataFrame) -> dict:
    """Probabilidades sin margen (lado local / over) y cuotas medianas de un partido."""
    out = {}
    loc = ev.local.iloc[0]
    g = ev[ev.mercado == "ganador"]
    ps, cl, cv = [], [], []
    for _, c in g.groupby("casa"):
        a, b = c[c.lado == loc].cuota, c[c.lado != loc].cuota
        if len(a) and len(b):
            ps.append(_devig(a.iloc[0], b.iloc[0]))
            cl.append(a.iloc[0])
            cv.append(b.iloc[0])
    if ps:
        out["ganador"] = dict(linea=0.0, p_mkt=float(np.median(ps)), cuota_si=float(np.median(cl)),
                              cuota_no=float(np.median(cv)), casas=len(ps))
    for m, lado_si in (("handicap", loc), ("total", "Over")):
        x = ev[(ev.mercado == m) & (ev.lado == lado_si)].dropna(subset=["linea"])
        if x.empty:
            continue
        cuenta = x.groupby("linea").casa.nunique()
        med = x.linea.median()
        linea = min(cuenta.index, key=lambda l: (-cuenta[l], abs(l - med)))
        ps, cs, cn = [], [], []
        for casa, c in ev[(ev.mercado == m)].groupby("casa"):
            si = c[(c.lado == lado_si) & (c.linea == linea)].cuota
            punto_no = -linea if m == "handicap" else linea
            no = c[(c.lado != lado_si) & (c.linea == punto_no)].cuota
            if len(si) and len(no):
                ps.append(_devig(si.iloc[0], no.iloc[0]))
                cs.append(si.iloc[0])
                cn.append(no.iloc[0])
        if ps:
            # handicap: el local cubre si margen > -punto_local
            umbral = -linea if m == "handicap" else linea
            out[m] = dict(linea=float(umbral), p_mkt=float(np.median(ps)), cuota_si=float(np.median(cs)),
                          cuota_no=float(np.median(cn)), casas=len(ps))
    return out


def evaluar(odds: pd.DataFrame, partidos: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    largo = M.partidos_por_equipo(partidos)
    elo = BEL.elo_previo(partidos).set_index("game_id")
    p = partidos.assign(_l=partidos.equipo_local.map(apodo), _v=partidos.equipo_visitante.map(apodo))
    p = p.set_index(["fecha", "_l", "_v"])
    desc = {"pendiente": 0, "sin_partido": 0, "pocos_previos": 0}
    ultima = str(partidos.fecha.max())
    filas = []
    for eid, ev in ultimo_snapshot(odds).groupby("event_id"):
        r0 = ev.iloc[0]
        fecha = str(pd.Timestamp(r0.commence_time).tz_convert(ET).date())
        clave = (fecha, apodo(r0.local), apodo(r0.visitante))
        if clave not in p.index:
            desc["pendiente" if fecha > ultima else "sin_partido"] += 1
            continue
        pt = p.loc[[clave]].iloc[0]
        ul = M.ultimos_partidos(largo, int(pt.id_local), pt.name[0])
        uv = M.ultimos_partidos(largo, int(pt.id_visitante), pt.name[0])
        if len(ul) < 10 or len(uv) < 10:
            desc["pocos_previos"] += 1
            continue
        caso = BE.casos(partidos[partidos.game_id == pt.game_id], largo, pt.temporada).iloc[0]
        e = elo.loc[pt.game_id]
        d = e.elo_l + BEL.HCA - e.elo_v
        margen = pt.puntos_local - pt.puntos_visitante
        total = pt.puntos_local + pt.puntos_visitante
        for m, mk in mercado_partido(ev).items():
            if m == "ganador":
                p_mod, real = 1 / (1 + 10 ** (-S_GAN * d / 400)), margen
            elif m == "handicap":
                p_mod, real = float(norm.sf(mk["linea"], S_HCP * d / 28, SIGMA_HCP)), margen
            else:
                p_mod, real = float(norm.sf(mk["linea"], caso.mu_tot, K_TOTAL * caso.sigma)), total
            if real == mk["linea"]:
                continue
            si = int(real > mk["linea"])
            lado = None
            if p_mod >= P_MIN and p_mod - mk["p_mkt"] >= VENTAJA:
                lado, cuota, gana = "si", mk["cuota_si"], si
            elif 1 - p_mod >= P_MIN and mk["p_mkt"] - p_mod >= VENTAJA:
                lado, cuota, gana = "no", mk["cuota_no"], 1 - si
            filas.append(dict(fecha=fecha, game_id=pt.game_id, mercado=m, linea=mk["linea"], real=real, si=si,
                              p_mod=float(p_mod), p_mkt=mk["p_mkt"], casas=mk["casas"], lado=lado,
                              ganancia=(cuota - 1 if gana else -1.0) if lado else np.nan))
    return pd.DataFrame(filas), desc


def _ic(d: pd.DataFrame, f, n=2000) -> list:
    rng = np.random.default_rng(2026)
    fechas = d.fecha.unique()
    grupos = {x: d[d.fecha == x] for x in fechas}
    vals = [f(pd.concat([grupos[x] for x in rng.choice(fechas, len(fechas))])) for _ in range(n)]
    return [round(float(np.percentile(vals, 5)), 4), round(float(np.percentile(vals, 95)), 4)]


def resumen(d: pd.DataFrame) -> dict:
    if d.empty:
        return {"partidos": 0}
    mejora = lambda x: float(((x.p_mkt - x.si) ** 2).mean() - ((x.p_mod - x.si) ** 2).mean())  # noqa: E731
    out = dict(partidos=len(d), fechas=int(d.fecha.nunique()),
               brier_modelo=round(float(((d.p_mod - d.si) ** 2).mean()), 5),
               brier_mercado=round(float(((d.p_mkt - d.si) ** 2).mean()), 5),
               mejora_brier=round(mejora(d), 5), mejora_brier_ic90=_ic(d, mejora))
    pk = d[d.lado.notna()]
    out["picks"] = len(pk)
    if len(pk):
        out.update(acierto=round(float((pk.ganancia > 0).mean()), 4), roi=round(float(pk.ganancia.mean()), 4),
                   roi_ic90=_ic(pk, lambda x: float(x.ganancia.mean())))
    formal = (len(d) >= N_FORMAL and d.fecha.nunique() >= MIN_FECHAS) or pd.Timestamp.today() >= pd.Timestamp("2027-03-15")
    out["evaluacion_formal"] = bool(formal)
    if formal:
        out["sirve"] = bool(out["mejora_brier_ic90"][0] > 0 or out.get("roi_ic90", [0])[0] > 0)
    return out


def main():
    archivos = sorted(glob.glob(os.path.join(DIR_EQ, "*.csv")))
    if not archivos:
        print("Todavia no hay snapshots de equipo (falta correr scripts/odds_nba.py).")
        return
    odds = pd.concat([pd.read_csv(f) for f in archivos], ignore_index=True)
    partidos = pd.read_csv(BE.CSV, dtype={"game_id": str})
    d, desc = evaluar(odds, partidos)
    res = {m: resumen(d[d.mercado == m] if not d.empty else d) for m in ("ganador", "handicap", "total")}
    res["descartados"] = desc
    print(json.dumps(res, ensure_ascii=False, indent=2))
    with open(os.path.join(AQUI, "resultados_forward_equipo.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
