"""Prueba hacia adelante: modelo de jugador NBA vs lineas reales (PREREGISTRO_forward_odds.md).

Uso (desde backend/):  python scripts/backtest_nba/forward_odds.py
Escribe scripts/backtest_nba/resultados_forward_odds.json. Antes de la evaluacion
formal (300 picks o 15/03/2027) los numeros son solo avance.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
import unicodedata
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
from app.services import nba_jugador as J  # noqa: E402

DIR_ODDS = os.path.join(AQUI, "..", "..", "app", "services", "nba_odds")
ET = ZoneInfo("America/New_York")
P_MIN, VENTAJA = 0.55, 0.05


def normalizar(nombre: str) -> str:
    s = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[.\']", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()


def indice_nombres(df: pd.DataFrame) -> dict:
    idx = {}
    for (pid, nom) in df[["id_jugador", "jugador"]].drop_duplicates().itertuples(index=False):
        idx.setdefault(normalizar(nom), set()).add(int(pid))
    return idx


def lineas_mercado(odds: pd.DataFrame) -> pd.DataFrame:
    o = odds.dropna(subset=["over", "under", "linea"]).copy()
    o["p_over_casa"] = (1 / o.over) / (1 / o.over + 1 / o.under)
    g = o.groupby(["event_id", "commence_time", "jugador", "mercado", "linea"], as_index=False).agg(
        p_over_mkt=("p_over_casa", "median"), over=("over", "median"), under=("under", "median"), casas=("casa", "nunique"))
    return g


def evaluar(odds: pd.DataFrame, df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    idx = indice_nombres(df)
    filas, desc = [], {"sin_nombre": 0, "ambiguo": 0, "no_jugo_o_sin_dato": 0, "mercado_no_validado": 0}
    for r in lineas_mercado(odds).itertuples():
        if r.mercado not in J.MERCADOS_VALIDADOS:
            desc["mercado_no_validado"] += 1
            continue
        ids = idx.get(normalizar(r.jugador), set())
        if not ids:
            desc["sin_nombre"] += 1
            continue
        if len(ids) > 1:
            desc["ambiguo"] += 1
            continue
        pid = next(iter(ids))  # no pop(): vaciaria el indice y el resto de lineas del jugador quedaria "sin_nombre"
        fecha = pd.Timestamp(r.commence_time).tz_convert(ET).date()
        dj = df[(df.id_jugador == pid) & (df.fecha.dt.date == fecha)]
        if dj.empty:
            desc["no_jugo_o_sin_dato"] += 1
            continue
        real = float(J.estadistica(dj, r.mercado).iloc[0])
        if real == r.linea:
            continue
        m = J.analizar_jugador(pid, r.mercado, float(r.linea), fecha=pd.Timestamp(fecha), variante="CAL")
        if m is None:
            desc["no_jugo_o_sin_dato"] += 1
            continue
        p_mod, p_mkt = m["prob_over"], r.p_over_mkt
        over = int(real > r.linea)
        lado = None
        if p_mod >= P_MIN and p_mod - p_mkt >= VENTAJA:
            lado, cuota, gana = "over", r.over, over
        elif 1 - p_mod >= P_MIN and (1 - p_mod) - (1 - p_mkt) >= VENTAJA:
            lado, cuota, gana = "under", r.under, 1 - over
        filas.append(dict(fecha=str(fecha), jugador=r.jugador, mercado=r.mercado, linea=r.linea, real=real, over=over,
                          p_mod=p_mod, p_mkt=p_mkt, casas=r.casas, lado=lado,
                          ganancia=(cuota - 1 if gana else -1.0) if lado else np.nan))
    return pd.DataFrame(filas), desc


def linea_principal(d: pd.DataFrame) -> pd.DataFrame:
    """Una linea por (partido, jugador, mercado): la de mas casas; empate -> p_mkt mas cerca de 0,5 (anexo 16/12)."""
    if d.empty:
        return d
    d = d.assign(_dist=(d.p_mkt - 0.5).abs()).sort_values(["casas", "_dist"], ascending=[False, True])
    return d.drop_duplicates(["fecha", "jugador", "mercado"]).drop(columns="_dist")


def resumen(d: pd.DataFrame, minimo_fechas: int = 20) -> dict:
    if d.empty:
        return {"lineas": 0}
    b_mod = float(((d.p_mod - d.over) ** 2).mean())
    b_mkt = float(((d.p_mkt - d.over) ** 2).mean())
    pk = d[d.lado.notna()]
    out = dict(lineas=len(d), dias=int(d.fecha.nunique()), brier_modelo=round(b_mod, 5), brier_mercado=round(b_mkt, 5),
               picks=len(pk))
    if len(pk):
        out.update(acierto=round(float((pk.ganancia > 0).mean()), 4), roi=round(float(pk.ganancia.mean()), 4))
        rng = np.random.default_rng(2026)
        dias = pk.fecha.unique()
        rois = []
        for _ in range(2000):
            s = pd.concat([pk[pk.fecha == x] for x in rng.choice(dias, len(dias))])
            rois.append(s.ganancia.mean())
        out["roi_ic90"] = [round(float(np.percentile(rois, 5)), 4), round(float(np.percentile(rois, 95)), 4)]
    out["evaluacion_formal"] = ((len(pk) >= 300 and d.fecha.nunique() >= minimo_fechas)
                                or pd.Timestamp.today() >= pd.Timestamp("2027-03-15"))
    return out


def main():
    archivos = sorted(glob.glob(os.path.join(DIR_ODDS, "*.csv")))
    if not archivos:
        print("Todavia no hay snapshots en app/services/nba_odds/ (falta correr scripts/odds_nba.py).")
        return
    odds = pd.concat([pd.read_csv(f) for f in archivos], ignore_index=True)
    d, desc = evaluar(odds, J.cargar_jugadores())
    d.to_csv(os.path.join(AQUI, "filas_forward_odds.csv"), index=False)  # lo usa bt_mezcla_mercado_jugador.py
    res = {"principal": resumen(linea_principal(d)), "todas_las_lineas_secundario": resumen(d),
           "descartadas": desc}
    print(json.dumps(res, ensure_ascii=False, indent=2))
    with open(os.path.join(AQUI, "resultados_forward_odds.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
