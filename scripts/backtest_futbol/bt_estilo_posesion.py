"""PREREGISTRO_estilo_posesion.md: dominio del rival (proporcion de pases) en remates y tiros al arco por equipo.

Uso: python bt_estilo_posesion.py --servicios <main/app/services> --csv datos_tiros_eea826c.csv
       --eleccion pred_loc_2025h2_c1.csv --evaluacion pred_loc_2026.csv --salida X.json
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar as A  # noqa: E402
import analizar_tiros as T  # noqa: E402

FAMILIAS = {"tiros": (9.5, 10.5, 11.5, 12.5, 13.5), "arco": (2.5, 3.5, 4.5)}


def dominio(crudo):
    """D por (fixture_id, equipo): proporcion de pases media del equipo en sus 10 partidos previos en la MISMA condicion."""
    c = crudo[crudo.pases_total_local.notna() & crudo.pases_total_visitante.notna()].copy()
    tot = c.pases_total_local + c.pases_total_visitante
    c = c[tot > 0]
    c["pl"] = c.pases_total_local / (c.pases_total_local + c.pases_total_visitante)
    filas = []
    for cond, col_eq, col_p in (("L", "equipo_local", "pl"), ("V", "equipo_visitante", None)):
        g = c[["fixture_id", "fecha_dt", col_eq, "pl"]].rename(columns={col_eq: "eq"})
        g["p"] = g.pl if cond == "L" else 1 - g.pl
        filas.append(g.assign(cond=cond)[["fixture_id", "fecha_dt", "eq", "cond", "p"]])
    h = pd.concat(filas).sort_values("fecha_dt")
    h["t"] = h.fecha_dt.dt.tz_convert(None).to_numpy("datetime64[ns]")
    return {k: (g.t.to_numpy("datetime64[ns]"), g.p.to_numpy()) for k, g in h.groupby(["eq", "cond"])}


def d_rival(hist, rival, cond, fecha):
    if (rival, cond) not in hist:
        return np.nan
    t, p = hist[(rival, cond)]
    k = np.searchsorted(t, np.datetime64(pd.Timestamp(fecha).tz_convert(None), "ns"), side="left")
    v = p[max(0, k - 10):k]
    return float(v.mean()) if len(v) >= 5 else np.nan


def filas_familia(d, fam, hist):
    """Una fila por (partido, lado): x, matriz de probabilidades por linea guardada, resultado real."""
    out = []
    for lado, cond_rival, eq_rival in (("L", "V", "equipo_visitante"), ("V", "L", "equipo_local")):
        serie = f"{lado}-{fam}"
        lineas = T.lineas_de(d, serie)
        e = d[d[f"proj_{serie}"].notna()].copy()
        e["x"] = [(d_rival(hist, r, cond_rival, f) - 0.5) * 10 for r, f in zip(e[eq_rival], e.fecha_dt)]
        e = e[e.x.notna()]
        P = e[[f"o_{serie}_{ln}" for ln in lineas]].to_numpy(float)
        y = T.real(e, serie).to_numpy(float)
        out.append(dict(fid=e.fixture_id.to_numpy(), x=e.x.to_numpy(), P=P, lineas=np.array(lineas), y=y))
    return out


def prob_ajustada(blk, gamma, ln):
    """p(over ln) con proyeccion x e^(gamma x): la del modelo en ln*e^(-gamma x)."""
    q = ln * np.exp(-gamma * blk["x"])
    res = np.empty(len(q))
    for i in range(len(q)):
        row = blk["P"][i]
        ok = ~np.isnan(row)
        res[i] = np.interp(q[i], blk["lineas"][ok], row[ok]) if ok.any() else np.nan
    return res


def brier_por_partido(bloques, gamma, lineas):
    s = {}
    for blk in bloques:
        for ln in lineas:
            p = prob_ajustada(blk, gamma, ln)
            yy = (blk["y"] > ln).astype(float)
            for f, v in zip(blk["fid"], (p - yy) ** 2):
                if not np.isnan(v):
                    s[f] = s.get(f, 0.0) + v
    return s


def main():
    ap = argparse.ArgumentParser()
    for k in ("servicios", "csv", "pases", "eleccion", "evaluacion", "salida"):
        ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    A.SERVICES = os.path.abspath(a.servicios)
    sys.path.insert(0, A.SERVICES)
    import data_loader as DL
    DL.CSV_FUTBOL = os.path.abspath(a.csv)
    crudo, _, _ = A.cargar_resultados()
    crudo = crudo.copy()
    crudo["fecha_dt"] = pd.to_datetime(crudo.fecha, utc=True, errors="coerce")
    pz = pd.read_csv(a.pases, usecols=["fixture_id", "fecha", "equipo_local", "equipo_visitante", "pases_total_local",
                                         "pases_total_visitante"], low_memory=False)
    pz["fecha_dt"] = pd.to_datetime(pz.fecha, utc=True, errors="coerce")
    hist = dominio(pz)   # enmienda 1: pases de futbol_partidos.csv del analista (la foto eea826c no los tiene)
    el, _ = T.preparar([a.eleccion], crudo)
    ev, _ = T.preparar([a.evaluacion], crudo)
    for d in (el, ev):
        d["fecha_dt"] = pd.to_datetime(d["fecha_dt"] if "fecha_dt" in d else d["fecha"], utc=True, errors="coerce")
    rng = np.random.default_rng(20261219)
    res = {}
    for fam, lineas in FAMILIAS.items():
        be, bv = filas_familia(el, fam, hist), filas_familia(ev, fam, hist)
        ne = len(set(np.concatenate([b["fid"] for b in be])))
        nv = len(set(np.concatenate([b["fid"] for b in bv])))
        r = dict(partidos_eleccion=ne, partidos_evaluacion=nv)
        ref_e = brier_por_partido(be, 0.0, lineas)

        def obj(g):
            s = brier_por_partido(be, g, lineas)
            return sum(s.values())
        g = float(minimize_scalar(obj, bounds=(-0.5, 0.5), method="bounded", options={"xatol": 1e-4}).x)
        r["gamma"] = round(g, 4)
        r["mejora_en_eleccion"] = round((sum(ref_e.values()) - obj(g)) / max(ne, 1), 5)
        if g >= 0 or abs(g) < 0.01:
            r["estado"] = "cerrada sin evaluar (gamma >= 0 o muy chico)"
        else:
            ref, var = brier_por_partido(bv, 0.0, lineas), brier_por_partido(bv, g, lineas)
            mej = np.array([ref[f] - var[f] for f in ref])
            bs = [rng.choice(mej, len(mej)).mean() for _ in range(2000)]
            ic = [round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)]
            r.update(mejora=round(float(mej.mean()), 5), ic90=ic)
            # informativo |x| >= 1
            fuertes = set()
            for b in bv:
                fuertes |= set(b["fid"][np.abs(b["x"]) >= 1])
            mf = np.array([ref[f] - var[f] for f in ref if f in fuertes])
            r["informativo_rival_extremo"] = dict(n=int(len(mf)), mejora=round(float(mf.mean()), 5) if len(mf) else None)
            r["estado"] = "ENTRA" if r["mejora"] > 0 and ic[0] > 0 and nv >= 1000 else "NO ENTRA"
        res[fam] = r
        print(fam, r)
    json.dump(res, open(a.salida, "w"), indent=1)


if __name__ == "__main__":
    main()
