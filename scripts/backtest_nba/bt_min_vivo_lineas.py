"""Evaluacion hacia adelante de PREREGISTRO_min_vivo_lineas.md (25/12/2026).

H1: MIN en vivo (parte oficial de lesiones, min_vivo_<fecha>.csv) vs CAL contra lineas reales (PRA, P+A, R+A).
H2: regla "solo unders" con CAL.
Solo lineas de partidos desde el 25/12/2026, y solo partidos que empezaron DESPUES de la hora del parte usado.

Uso (desde wt-nba/):  python scripts/backtest_nba/bt_min_vivo_lineas.py
Escribe resultados_min_vivo_lineas.json y filas_min_vivo_lineas.csv. Antes de la evaluacion formal: solo avance.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
from datetime import datetime

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_jugador as J  # noqa: E402
import forward_odds as FO  # noqa: E402
import bt_minutos_jugador as MJ  # noqa: E402

DESDE = pd.Timestamp("2026-12-25").date()
DIR_LES = os.path.join(AQUI, "..", "..", "app", "services", "nba_lesiones")
PAR = json.load(open(os.path.join(AQUI, "parametros_minutos_jugador.json"), encoding="utf-8"))
SEMILLA, B = 2026, 2000


def hora_parte(nombre: str) -> pd.Timestamp:
    """'2026-12-25_0145PM.csv' -> hora ET del parte, en UTC."""
    m = re.match(r"(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})(AM|PM)", os.path.basename(nombre))
    t = datetime.strptime(f"{m.group(1)} {m.group(2)}:{m.group(3)} {m.group(4)}", "%Y-%m-%d %I:%M %p")
    return pd.Timestamp(t, tz=FO.ET).tz_convert("UTC")


def cargar_vivo() -> dict:
    out = {}
    for f in glob.glob(os.path.join(DIR_LES, "min_vivo_*.csv")):
        if f.endswith("_medido.csv"):
            continue
        v = pd.read_csv(f)
        if v.empty:
            continue
        fecha = pd.Timestamp(v.fecha.iloc[0]).date()
        out[fecha] = (hora_parte(v.parte.iloc[0]), v.set_index("id_jugador"))
    return out


def armar(odds: pd.DataFrame, df: pd.DataFrame, vivo: dict) -> tuple[pd.DataFrame, dict]:
    idx = FO.indice_nombres(df)
    filas = []
    desc = dict(antes_del_25=0, sin_parte=0, empezo_antes_del_parte=0, sin_nombre_o_ambiguo=0, no_jugo=0)
    for r in FO.lineas_mercado(odds).itertuples():
        if r.mercado not in J.MERCADOS_VALIDADOS:
            continue
        ini = pd.Timestamp(r.commence_time)
        fecha = ini.tz_convert(FO.ET).date()
        if fecha < DESDE:
            desc["antes_del_25"] += 1
            continue
        if fecha not in vivo:
            desc["sin_parte"] += 1
            continue
        hp, tabla = vivo[fecha]
        if ini <= hp:
            desc["empezo_antes_del_parte"] += 1
            continue
        ids = idx.get(FO.normalizar(r.jugador), set())
        if len(ids) != 1:
            desc["sin_nombre_o_ambiguo"] += 1
            continue
        pid = next(iter(ids))
        dj_hoy = df[(df.id_jugador == pid) & (df.fecha.dt.date == fecha)]
        if dj_hoy.empty:
            desc["no_jugo"] += 1
            continue
        real = float(J.estadistica(dj_hoy, r.mercado).iloc[0])
        if real == r.linea:
            continue
        u10 = J.ultimos_jugados(df[df.id_jugador == pid], pd.Timestamp(fecha))
        if len(u10) < 10:
            desc["no_jugo"] += 1
            continue
        media_cal = J.proyectar(u10, r.mercado, "M2")[0]
        delta, vuelve = (float(tabla.loc[pid, "delta_vivo"]), bool(tabla.loc[pid, "vuelve_vivo"])) \
            if pid in tabla.index else (0.0, False)
        c = pd.DataFrame(dict(media_m2=[media_cal], delta=[delta], vuelve=[vuelve]))
        media_min = MJ.media_min(c, PAR["beta"], PAR["rho"], PAR["gamma"][r.mercado])
        filas.append(dict(fecha=str(fecha), jugador=r.jugador, mercado=r.mercado, linea=r.linea, real=real,
                          over=int(real > r.linea), p_cal=float(MJ.p_de([media_cal], r.mercado, r.linea)[0]),
                          p_min=float(MJ.p_de(media_min, r.mercado, r.linea)[0]), p_mkt=r.p_over_mkt,
                          cuota_over=r.over, cuota_under=r.under, casas=r.casas, delta=delta, vuelve=vuelve))
    return pd.DataFrame(filas), desc


def picks(d: pd.DataFrame, col: str) -> pd.DataFrame:
    """Regla de forward_odds: lado >= 0,55 y >= 0,05 sobre el mercado. Devuelve lado y ganancia por fila."""
    p, m = d[col], d.p_mkt
    over = (p >= FO.P_MIN) & (p - m >= FO.VENTAJA)
    under = ~over & (1 - p >= FO.P_MIN) & ((1 - p) - (1 - m) >= FO.VENTAJA)
    lado = np.where(over, "over", np.where(under, "under", None))
    gan = np.where(over, np.where(d.over == 1, d.cuota_over - 1, -1.0),
                   np.where(under, np.where(d.over == 0, d.cuota_under - 1, -1.0), np.nan))
    return d.assign(lado=lado, ganancia=gan)


def boot_por_fecha(d: pd.DataFrame, f) -> list[float]:
    rng = np.random.default_rng(SEMILLA)
    fechas = d.fecha.unique()
    g = {x: d[d.fecha == x] for x in fechas}
    v = [f(pd.concat([g[x] for x in rng.choice(fechas, len(fechas))])) for _ in range(B)]
    return [round(float(np.percentile(v, 5)), 5), round(float(np.percentile(v, 95)), 5)]


def brier(p, y):
    return float(((p - y) ** 2).mean())


def main():
    archivos = sorted(glob.glob(os.path.join(FO.DIR_ODDS, "*.csv")))
    odds = pd.concat([pd.read_csv(f) for f in archivos], ignore_index=True)
    d, desc = armar(odds, J.cargar_jugadores(), cargar_vivo())
    d.to_csv(os.path.join(AQUI, "filas_min_vivo_lineas.csv"), index=False)
    res = {"descartadas": desc, "lineas": len(d)}
    if d.empty:
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return
    nf = int(d.fecha.nunique())
    mejora = lambda s: brier(s.p_cal, s.over) - brier(s.p_min, s.over)  # noqa: E731
    pm, pc = picks(d, "p_min"), picks(d, "p_cal")
    ov_m, ov_c = pm[pm.lado == "over"], pc[pc.lado == "over"]
    un = pc[pc.lado == "under"]
    h1 = dict(fechas=nf, brier_min_vivo=round(brier(d.p_min, d.over), 5), brier_cal=round(brier(d.p_cal, d.over), 5),
              brier_mercado=round(brier(d.p_mkt, d.over), 5), mejora=round(mejora(d), 5),
              mejora_ic90=boot_por_fecha(d, mejora),
              overs_min=dict(n=len(ov_m), roi=round(float(ov_m.ganancia.mean()), 4) if len(ov_m) else None),
              overs_cal=dict(n=len(ov_c), roi=round(float(ov_c.ganancia.mean()), 4) if len(ov_c) else None),
              picks_min=dict(n=int(pm.lado.notna().sum()), roi=round(float(pm.ganancia.mean()), 4) if pm.lado.notna().any() else None),
              informativo_delta_no_cero=dict(n=int((d.delta != 0).sum()),
                                             brier_min=round(brier(d[d.delta != 0].p_min, d[d.delta != 0].over), 5) if (d.delta != 0).any() else None,
                                             brier_cal=round(brier(d[d.delta != 0].p_cal, d[d.delta != 0].over), 5) if (d.delta != 0).any() else None))
    h1["evaluacion_formal"] = bool((nf >= 15 and len(d) >= 1500) or pd.Timestamp.today() >= pd.Timestamp("2027-03-15"))
    if h1["evaluacion_formal"]:
        c1 = h1["mejora"] > 0 and h1["mejora_ic90"][0] > 0
        c2 = len(ov_m) > 0 and (len(ov_c) == 0 or ov_m.ganancia.mean() >= ov_c.ganancia.mean())
        h1.update(C1=bool(c1), C2=bool(c2), PASA=bool(c1 and c2))
    h2 = dict(picks=len(un))
    if len(un):
        h2.update(acierto=round(float((un.ganancia > 0).mean()), 4), roi=round(float(un.ganancia.mean()), 4),
                  roi_ic90=boot_por_fecha(un, lambda s: s.ganancia.mean()))
    h2["evaluacion_formal"] = bool(len(un) >= 200 or pd.Timestamp.today() >= pd.Timestamp("2027-03-15"))
    if h2["evaluacion_formal"] and len(un):
        h2["PASA"] = bool(h2["acierto"] >= 0.524 and h2["roi_ic90"][0] > -0.02 and h2["roi"] > 0)
    res.update(H1_min_vivo=h1, H2_solo_unders=h2)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    with open(os.path.join(AQUI, "resultados_min_vivo_lineas.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
