"""PREREGISTRO_reglas_contexto.md: R1 cansancio, R2 goleador fuera, R3 copa+favorito.

Uso: python bt_reglas_contexto.py --servicios <main/app/services> --csv datos_tiros_eea826c.csv
       --jug datos_jug_jugadores_795b9b6.csv --eleccion pred_ga_2025h2.csv --evaluacion pred_ga_2026.csv --salida X.json
"""
import argparse
import json
import os
import re
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.stats import poisson

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar as A  # noqa: E402

COPA = re.compile(r"cup|copa|pokal|beker|ta[cç]a|coupe|coppa|trophy|champions|europa|conference", re.I)
G = np.arange(0, 11)


def probs(ml, mv):
    pl, pv = poisson.pmf(G[:, None], ml[None, :]), poisson.pmf(G[:, None], mv[None, :])
    m = pl[:, None, :] * pv[None, :, :]
    i, j = np.meshgrid(G, G, indexing="ij")
    p1 = (m * (i > j)[:, :, None]).sum((0, 1))
    px = (m * (i == j)[:, :, None]).sum((0, 1))
    po = (m * ((i + j) > 2.5)[:, :, None]).sum((0, 1))
    return p1, px, 1 - p1 - px, po


def brier(d, ml, mv):
    p1, px, p2, po = probs(ml, mv)
    y1, yx, y2 = (d.gl > d.gv).astype(float), (d.gl == d.gv).astype(float), (d.gl < d.gv).astype(float)
    yo = ((d.gl + d.gv) > 2.5).astype(float)
    return ((p1 - y1) ** 2 + (px - yx) ** 2 + (p2 - y2) ** 2 + (po - yo) ** 2).to_numpy()


def aplicar(d, beta):
    """d.lado: 'L' o 'V' (equipo marcado). Marcado x e^beta, rival x e^-beta."""
    fl = np.where(d.lado == "L", np.exp(beta), np.exp(-beta))
    return d.mu_local.to_numpy() * fl, d.mu_visitante.to_numpy() / fl


def ajustar(d):
    def nll(b):
        ml, mv = aplicar(d, b)
        return -(poisson.logpmf(d.gl, ml).sum() + poisson.logpmf(d.gv, mv).sum())
    return float(minimize_scalar(nll, bounds=(-1, 1), method="bounded").x)


def evaluar(d, beta, rng):
    ref = brier(d, d.mu_local.to_numpy(), d.mu_visitante.to_numpy())
    ml, mv = aplicar(d, beta)
    mej = ref - brier(d, ml, mv)
    bs = [rng.choice(mej, len(mej)).mean() for _ in range(2000)]
    return dict(n=int(len(d)), mejora=round(float(mej.mean()), 5), ic90=[round(float(np.percentile(bs, 5)), 5),
                round(float(np.percentile(bs, 95)), 5)], ref=round(float(ref.mean()), 5))


def marcas(base, crudo, jug):
    """Devuelve dict regla -> DataFrame (una fila por equipo marcado y partido, con lado)."""
    out = {}
    # R1 cansancio: tercer partido o mas en 7 dias (contando este), todas las competiciones
    cal = pd.concat([crudo[["fixture_id", "fecha_dt", "equipo_local"]].rename(columns={"equipo_local": "eq"}),
                     crudo[["fixture_id", "fecha_dt", "equipo_visitante"]].rename(columns={"equipo_visitante": "eq"})])
    cal = cal.dropna().drop_duplicates(["fixture_id", "eq"]).sort_values("fecha_dt")
    cnt = {}
    for eq, g in cal.groupby("eq"):
        t = g.fecha_dt.dt.tz_localize(None).to_numpy(dtype="datetime64[ns]")
        k = np.searchsorted(t, t - np.timedelta64(7, "D"), side="left")
        for fid, n in zip(g.fixture_id, np.arange(len(t)) - k + 1):
            cnt[(fid, eq)] = n
    r = []
    for d in base.itertuples():
        for lado, eq in (("L", d.equipo_local), ("V", d.equipo_visitante)):
            if cnt.get((d.fixture_id, eq), 0) >= 3:
                r.append((d.Index, lado))
    out["R1_cansancio"] = r
    # R2 goleador fuera: maximo goleador 365 dias previos (>=4 goles) no titular
    jug = jug.copy()
    jug["fecha"] = pd.to_datetime(jug.fecha, utc=True, errors="coerce")
    tit = jug.groupby(["fixture_id", "equipo"])
    por_eq = {e: g for e, g in jug.groupby("equipo")}
    r = []
    for d in base.itertuples():
        for lado, eq in (("L", d.equipo_local), ("V", d.equipo_visitante)):
            if (d.fixture_id, eq) not in tit.groups:
                continue
            je = por_eq[eq]
            prev = je[(je.fecha < d.fecha_dt) & (je.fecha >= d.fecha_dt - pd.Timedelta(days=365))]
            if prev.empty:
                continue
            gol = prev.groupby("player_id").goles.sum()
            if gol.max() < 4:
                continue
            top = gol.idxmax()
            este = tit.get_group((d.fixture_id, eq))
            fila = este[este.player_id == top]
            if fila.empty or not bool(fila.titular.iloc[0]):
                r.append((d.Index, lado))
    out["R2_goleador_fuera"] = r
    # R3 copa + favorito del modelo (p >= 0,60)
    r = []
    for d in base.itertuples():
        if COPA.search(str(d.liga)):
            if d.p_local >= 0.60:
                r.append((d.Index, "L"))
            elif d.p_visitante >= 0.60:
                r.append((d.Index, "V"))
    out["R3_copa_favorito"] = r
    return out


def preparar(ruta, crudo):
    p = pd.read_csv(ruta)
    p = p[p.error.isna() & p.mu_local.notna() & p.mu_visitante.notna()]
    p = p.merge(crudo[["fixture_id", "fecha_dt", "liga", "equipo_local", "equipo_visitante", "gl", "gv"]], on="fixture_id")
    return p[p.gl.notna() & p.gv.notna()].reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser()
    for k in ("servicios", "csv", "jug", "eleccion", "evaluacion", "salida"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    A.SERVICES = os.path.abspath(a.servicios)
    sys.path.insert(0, A.SERVICES)
    import data_loader as DL
    DL.CSV_FUTBOL = os.path.abspath(a.csv)
    crudo, _, _ = A.cargar_resultados()
    crudo = crudo.copy()
    crudo["fecha_dt"] = pd.to_datetime(crudo.fecha, utc=True, errors="coerce")
    crudo["gl"], crudo["gv"] = A.goles_90(crudo)
    jug = pd.read_csv(a.jug, usecols=["fixture_id", "player_id", "equipo", "fecha", "titular", "goles"], low_memory=False)
    rng = np.random.default_rng(20261219)
    res = {}
    el, ev = preparar(a.eleccion, crudo), preparar(a.evaluacion, crudo)
    me, mv = marcas(el, crudo, jug), marcas(ev, crudo, jug)
    signo = {"R1_cansancio": -1, "R2_goleador_fuera": -1, "R3_copa_favorito": -1}
    for regla in signo:
        de = el.loc[[i for i, _ in me[regla]]].assign(lado=[l for _, l in me[regla]]).reset_index(drop=True)
        dv = ev.loc[[i for i, _ in mv[regla]]].assign(lado=[l for _, l in mv[regla]]).reset_index(drop=True)
        r = dict(n_eleccion=int(len(de)), n_evaluacion=int(len(dv)))
        if len(de) < 30:
            r["estado"] = "sin datos suficientes en la eleccion"
            res[regla] = r
            continue
        beta = ajustar(de)
        r["beta"] = round(beta, 4)
        if np.sign(beta) != signo[regla] or abs(beta) < 0.03:
            r["estado"] = "cerrada sin evaluar (beta con signo contrario o chico)"
        elif len(dv) < 150:
            r["estado"] = "menos de 150 partidos marcados en evaluacion"
            r["evaluacion"] = evaluar(dv, beta, rng) if len(dv) else None
        else:
            ev_ = evaluar(dv, beta, rng)
            r["evaluacion"] = ev_
            r["estado"] = "ENTRA" if ev_["mejora"] > 0 and ev_["ic90"][0] > 0 else "NO ENTRA"
        res[regla] = r
        print(regla, r)
    json.dump(res, open(a.salida, "w"), indent=1)


if __name__ == "__main__":
    main()
