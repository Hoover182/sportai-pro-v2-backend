"""Analisis de PREREGISTRO_jugadores.md (congelado 103c1ad; enmiendas 1-3
d8ba294, escritas antes de mirar resultados).

Series (solo titulares): J-gol (1+ gol), J-arco (1+ tiro al arco),
J-tiros2 (2+ tiros totales).
  eleccion  01/08/2025-31/03/2026: k en {2, 5, 15}, menor Brier promedio de
            las tres series (4 decimales, empate -> k mas grande).
  evaluacion 01/04/2026-28/11/2026:
    C5 Brier de H-J contra R1 (tasa del propio jugador encogida), IC90
       inferior de la mejora > 0;
    C4 10% de pronosticos mas altos: real - prometido, IC90 superior >= -3 pt;
    C6 (series que pasan) "gana el equipo y pasa el evento": conjunta contra
       producto ingenuo, IC90 inferior > 0, y C4 en la conjunta.

Uso desde backend/ (este worktree):
  python scripts/backtest_futbol/analizar_jugadores.py --pred pred_jug.jsonl \
      --partidos datos_jug_partidos_85816b8.csv --jugadores datos_jug_jugadores_795b9b6.csv \
      --ligas ligas_jug.txt --salida scripts/backtest_futbol/resultados_jugadores.json
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar as A  # noqa: E402

KS = (2.0, 5.0, 15.0)
INI_ELEC, INI_EVAL, FIN_EVAL = (pd.Timestamp(x, tz="UTC") for x in ("2025-08-01", "2026-04-01", "2026-11-29"))
SERIES = {  # serie: (columna del jugador, columna del equipo, umbral "al menos")
    "J-gol": ("goles", "goles", 1),
    "J-arco": ("tiros_arco", "tiros_arco", 1),
    "J-tiros2": ("tiros_total", "tiros_total", 2),
}
P_MAX, UMBRAL_TOP, TOL_C4, MIN_TIT = 0.95, 0.90, -0.03, 5


def cargar(a):
    p = pd.read_csv(a.partidos, low_memory=False)
    p["t"] = pd.to_datetime(p["fecha"], errors="coerce", utc=True)
    j = pd.read_csv(a.jugadores, low_memory=False)
    j["t"] = pd.to_datetime(j["fecha"], errors="coerce", utc=True)
    j = j[(j["minutos"].fillna(0) > 0) & j["t"].notna()].copy()
    j["titular"] = j["titular"].astype(str).str.lower().isin(["true", "1"])
    j["pos"] = j["posicion"].fillna("?").astype(str).str[0]
    # Enmienda 4: la API manda null (no 0) cuando el jugador no hizo goles o
    # no tiro. Goles: null = 0. Tiros: null = 0 solo si en ese partido algun
    # jugador tiene tiros registrados; si nadie, el partido no tiene el dato.
    j["goles"] = j["goles"].fillna(0)
    for col in ("tiros_arco", "tiros_total"):
        hay = j.groupby("fixture_id")[col].transform(lambda x: x.notna().any())
        j[col] = np.where(hay, j[col].fillna(0), np.nan)
    # totales del equipo del jugador en ese partido
    q = p.set_index("fixture_id")
    for col in ("goles", "tiros_arco", "tiros_total"):
        loc = j["fixture_id"].map(q[f"{col}_local"])
        vis = j["fixture_id"].map(q[f"{col}_visitante"])
        j[f"eq_{col}"] = np.where(j["condicion"] == "local", loc, vis)
        if col != "goles":
            j.loc[j[f"eq_{col}"].fillna(0) <= 0, f"eq_{col}"] = np.nan
    preds = {}
    for l in open(a.pred, encoding="utf-8"):
        r = json.loads(l)
        preds[int(r["fixture_id"])] = r
    ligas = set(x.strip() for x in open(a.ligas, encoding="utf-8") if x.strip())
    return p, j, preds, ligas


def tasas_posicion(j):
    """Por mes M y posicion: participacion (evento / exposicion) y tasa por
    titularidad, con los 365 dias anteriores al primer dia de M."""
    out = {}
    meses = pd.date_range("2025-07-01", "2026-12-01", freq="MS", tz="UTC")
    for m in meses:
        h = j[(j["t"] < m) & (j["t"] >= m - pd.Timedelta(days=365))]
        for pos, g in h.groupby("pos"):
            d = {}
            for s, (cj, ce, u) in SERIES.items():
                ok = g[cj].notna() & g[f"eq_{ce}"].notna()
                e = (g.loc[ok, f"eq_{ce}"] * g.loc[ok, "minutos"] / 90).sum()
                d[s + "_share"] = float(g.loc[ok, cj].sum() / e) if e > 0 else 0.0
                tit = g[ok & g["titular"]]
                d[s + "_rate"] = float((tit[cj] >= u).mean()) if len(tit) else 0.0
            out[(m, pos)] = d
    return out


def prob_goles(marg, p):
    n = np.arange(len(marg))
    return float(np.sum(marg * (1 - (1 - p) ** n)))


def prob_nb_al_menos(mu, k, u):
    if mu is None or not np.isfinite(mu) or mu <= 0:
        return np.nan
    if k is None:
        p0 = np.exp(-mu)
        p1 = mu * p0
    else:
        q = k / (k + mu)
        p0 = q ** k
        p1 = k * (mu / (k + mu)) * p0
    return float(1 - p0) if u == 1 else float(1 - p0 - p1)


def armar_filas(p, j, preds, ligas, tpos):
    """Una fila por titular en partidos evaluables, con lo necesario para
    cualquier k (sumas crudas), sin calcular todavia la probabilidad."""
    por_jug = {pid: g.sort_values("t") for pid, g in j.groupby("player_id")}
    q = p.set_index("fixture_id")
    filas = []
    objetivo = j[j["titular"] & j["fixture_id"].isin(preds.keys())]
    for _, r in objetivo.iterrows():
        fid = int(r["fixture_id"])
        pr = preds[fid]
        if pr.get("error") or "grid" not in pr:
            continue
        if fid not in q.index or q.at[fid, "liga"] not in ligas:
            continue
        if not (pr.get("n_prev_local", 0) >= A.MIN_PREVIOS and pr.get("n_prev_visitante", 0) >= A.MIN_PREVIOS):
            continue
        if not (pr.get("datos_ok_local") and pr.get("datos_ok_visitante")):
            continue
        t = q.at[fid, "t"]
        corte = t - pd.Timedelta(hours=1)
        g = por_jug[r["player_id"]]
        h = g[(g["t"] < corte) & (g["t"] >= corte - pd.Timedelta(days=365))]
        tit = h[h["titular"]]
        if len(tit) < MIN_TIT:
            continue
        lado = "l" if r["condicion"] == "local" else "v"
        grid = np.array(pr["grid"])
        marg = grid.sum(axis=1) if lado == "l" else grid.sum(axis=0)
        ge = np.array(pr["grid_elo"])
        n = ge.shape[0]
        xs, ys = np.meshgrid(np.arange(n), np.arange(n), indexing="ij")
        gana = ge * ((xs > ys) if lado == "l" else (xs < ys))
        marg_gana = gana.sum(axis=1) if lado == "l" else gana.sum(axis=0)
        mes = pd.Timestamp(year=corte.year, month=corte.month, day=1, tz="UTC")
        tp = tpos.get((mes, r["pos"]), {})
        fila = {"fixture_id": fid, "player_id": r["player_id"], "t": t, "pos": r["pos"],
                "f": min(tit.tail(10)["minutos"].mean() / 90, 1.0),
                "marg": marg, "marg_gana": marg_gana, "p_gana": float(gana.sum()),
                "tiros": pr["tiros"], "lado": lado}
        gl = q.at[fid, "goles_90_local"] if "goles_90_local" in q.columns and pd.notna(q.at[fid, "goles_90_local"]) else q.at[fid, "goles_local"]
        gv = q.at[fid, "goles_90_visitante"] if "goles_90_visitante" in q.columns and pd.notna(q.at[fid, "goles_90_visitante"]) else q.at[fid, "goles_visitante"]
        fila["gano"] = float(gl > gv) if lado == "l" else float(gv > gl)
        for s, (cj, ce, u) in SERIES.items():
            ok = h[cj].notna() & h[f"eq_{ce}"].notna()
            fila[s + "_x"] = float(h.loc[ok, cj].sum())
            fila[s + "_e"] = float((h.loc[ok, f"eq_{ce}"] * h.loc[ok, "minutos"] / 90).sum())
            fila[s + "_tbar"] = float(h.loc[ok, f"eq_{ce}"].mean()) if ok.any() else np.nan
            tt = tit[tit[cj].notna()]
            fila[s + "_casos"] = float((tt[cj] >= u).sum())
            fila[s + "_ntit"] = float(len(tt))
            fila[s + "_spos"] = tp.get(s + "_share", 0.0)
            fila[s + "_rpos"] = tp.get(s + "_rate", 0.0)
            fila[s + "_y"] = float(r[cj] >= u) if pd.notna(r[cj]) else np.nan
        filas.append(fila)
    return filas


def parte(fila, s, k):
    tbar = fila[s + "_tbar"]
    if not np.isfinite(tbar) or fila[s + "_ntit"] < MIN_TIT:
        return np.nan
    den = fila[s + "_e"] + k * tbar
    # Equipo sin goles/tiros en todo el historial (den = 0): la de la posicion.
    share = (fila[s + "_x"] + k * fila[s + "_spos"] * tbar) / den if den > 0 else fila[s + "_spos"]
    return min(share * fila["f"], P_MAX)


def predecir(fila, s, k, escala=1.0):
    cj, ce, u = SERIES[s]
    pj = parte(fila, s, k)
    if not np.isfinite(pj):
        return np.nan, np.nan, np.nan
    pj = pj * escala
    r1 = (fila[s + "_casos"] + k * fila[s + "_rpos"]) / (fila[s + "_ntit"] + k)
    if s == "J-gol":
        pm = prob_goles(fila["marg"], pj)
        pconj = prob_goles(fila["marg_gana"], pj)
    else:
        lado = fila["lado"]
        clave = "arco" if s == "J-arco" else "total"
        mu = fila["tiros"].get(f"{clave}_{lado}")
        kk = fila["tiros"].get(f"k_{clave}_{lado}")
        pm = prob_nb_al_menos(None if mu is None else pj * mu, kk, u)
        pconj = pm * fila["p_gana"] if np.isfinite(pm) else np.nan   # tiros y goles independientes en produccion
    return pm, r1, pconj


def tabla(filas, s, k):
    # Enmienda 5: si la suma de las partes de los titulares de un equipo pasa
    # de 1, se escalan todas para que sume 1 (no se reparten mas goles o tiros
    # que los del equipo).
    suma = {}
    for f in filas:
        pj = parte(f, s, k)
        if np.isfinite(pj):
            suma[(f["fixture_id"], f["lado"])] = suma.get((f["fixture_id"], f["lado"]), 0.0) + pj
    reg = []
    for f in filas:
        y = f[s + "_y"]
        if not np.isfinite(y):
            continue
        tot = suma.get((f["fixture_id"], f["lado"]), 0.0)
        pm, r1, pc = predecir(f, s, k, 1.0 / tot if tot > 1 else 1.0)
        if not np.isfinite(pm):
            continue
        reg.append({"t": f["t"], "p": pm, "r1": r1, "r0": f[s + "_rpos"], "y": y, "pc": pc, "pi": pm * f["p_gana"],
                    "yc": y * f["gano"], "pos": f["pos"]})
    d = pd.DataFrame(reg)
    iso = d["t"].dt.isocalendar()
    d["semana"] = iso["year"].astype(str) + "-" + iso["week"].astype(str).str.zfill(2)
    return d


def mejora(ref, var, sem):
    media, lo, hi = A.ic_bloques(ref - var, sem)
    return {"ref": A.r4(ref.mean()), "modelo": A.r4(var.mean()), "mejora": A.r4(media), "ic90": [round(lo, 5), round(hi, 5)]}


def c4_top(p, y, sem):
    corte = np.quantile(p, UMBRAL_TOP)
    m = p >= corte
    media, lo, hi = A.ic_bloques(y[m] - p[m], sem[m])
    return {"umbral_p": A.r4(corte), "n": int(m.sum()), "prob_media": A.r4(p[m].mean()), "tasa_real": A.r4(y[m].mean()),
            "diferencia": A.r4(media), "ic90": [round(lo, 5), round(hi, 5)], "pasa": bool(hi >= TOL_C4)}


def main():
    ap = argparse.ArgumentParser()
    for x in ("--pred", "--partidos", "--jugadores", "--ligas", "--salida"):
        ap.add_argument(x, required=True)
    a = ap.parse_args()
    import pickle
    cache = a.salida + ".filas.pkl"
    if os.path.exists(cache):
        filas = pickle.load(open(cache, "rb"))
    else:
        p, j, preds, ligas = cargar(a)
        tpos = tasas_posicion(j)
        filas = armar_filas(p, j, preds, ligas, tpos)
        pickle.dump(filas, open(cache, "wb"))
    elec = [f for f in filas if INI_ELEC <= f["t"] < INI_EVAL]
    eva = [f for f in filas if INI_EVAL <= f["t"] < FIN_EVAL]
    res = {"n_filas": {"eleccion": len(elec), "evaluacion": len(eva)},
           "n_partidos": {"eleccion": len({f["fixture_id"] for f in elec}), "evaluacion": len({f["fixture_id"] for f in eva})},
           "eleccion": {}, "series": {}, "informativo": {}}

    # --- eleccion de k
    brier_k = {}
    for k in KS:
        bs = [float(A.brier_bin(d["p"].to_numpy(), d["y"].to_numpy()).mean()) for d in (tabla(elec, s, k) for s in SERIES)]
        brier_k[k] = round(float(np.mean(bs)), 4)
    mejor = min(brier_k.values())
    k = max(kk for kk, v in brier_k.items() if v == mejor)
    res["eleccion"] = {"brier_promedio_por_k": {str(kk): v for kk, v in brier_k.items()}, "k_elegido": k}

    # --- evaluacion
    for s in SERIES:
        d = tabla(eva, s, k)
        pm, r1, y, sem = (d[c].to_numpy() for c in ("p", "r1", "y", "semana"))
        rc5 = mejora(A.brier_bin(r1, y), A.brier_bin(pm, y), sem)
        rc5["n"] = len(d)
        rc5["pasa"] = bool(rc5["ic90"][0] > 0)
        rc4 = c4_top(pm, y, sem)
        serie = {"n": len(d), "tasa_real": A.r4(y.mean()), "prob_media": A.r4(pm.mean()), "C5": rc5, "C4": rc4,
                 "pasa": bool(rc5["pasa"] and rc4["pasa"])}
        if serie["pasa"]:
            pc, pi, yc = (d[c].to_numpy() for c in ("pc", "pi", "yc"))
            r6 = mejora(A.brier_bin(pi, yc), A.brier_bin(pc, yc), sem)
            r6["pasa_mejora"] = bool(r6["ic90"][0] > 0)
            r6["C4_conjunta"] = c4_top(pc, yc, sem)
            r6["pasa"] = bool(r6["pasa_mejora"] and r6["C4_conjunta"]["pasa"])
            if s != "J-gol":
                r6["nota"] = "en produccion los tiros se muestrean independientes de los goles: conjunta == producto"
            serie["C6"] = r6
        res["series"][s] = serie
        res["informativo"][s] = {
            "calibracion": A.calibracion_bandas(pm, y),
            "brier_R0_posicion": A.r4(A.brier_bin(d["r0"].to_numpy(), y).mean()),
            "brier_R1": rc5["ref"], "brier_modelo": rc5["modelo"],
            "por_posicion": {pos: {"n": int(len(g)), "prob_media": A.r4(g["p"].mean()), "tasa_real": A.r4(g["y"].mean())}
                             for pos, g in d.groupby("pos")},
        }
    res["resumen"] = {s: ("PASA" if v["pasa"] else "NO PASA") + f" (C5 {'si' if v['C5']['pasa'] else 'no'}, C4 {'si' if v['C4']['pasa'] else 'no'})"
                      + (f", C6 {'si' if v['C6']['pasa'] else 'no'}" if "C6" in v else "") for s, v in res["series"].items()}
    with open(a.salida, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({"n": res["n_filas"], "eleccion": res["eleccion"], "resumen": res["resumen"]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
