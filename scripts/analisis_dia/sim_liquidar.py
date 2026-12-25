"""Liquida los picks de la simulacion de la semana (sim_semana.py): pasan todos los filtros, sistema nuevo y viejo.
Resultados: futbol_partidos.csv del analista (api-football, goles a 90'); lo que falte se baja de api-football.
Uso: python sim_liquidar.py <carpeta sim> [<subcarpeta viejo>]
"""
import glob
import json
import os
import re
import sys
import time

import pandas as pd
import requests

import apif  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
AN = os.path.join(AQUI, "..", "analista-finde", "futbol_partidos.csv")
CACHE = os.path.join(AQUI, "resultados_api.csv")  # resultados bajados aparte cuando el analista todavia no los tiene
SIM = sys.argv[1]

STAT = {"Corners Over Under": ("corners_local", "corners_visitante", "t"),
        "Home Corners Over/Under": ("corners_local", None, "t"), "Away Corners Over/Under": ("corners_visitante", None, "t"),
        "Cards Over/Under": ("tarjetas_local", "tarjetas_visitante", "t"),
        "Total Shots": ("tiros_total_local", "tiros_total_visitante", "t"),
        "Home Player Shots Total": ("tiros_total_local", None, "t"), "Away Player Shots Total": ("tiros_total_visitante", None, "t"),
        "Total ShotOnGoal": ("tiros_arco_local", "tiros_arco_visitante", "t"),
        "Goals Over/Under": ("goles_local", "goles_visitante", "t"),
        "Total - Home": ("goles_local", None, "t"), "Total - Away": ("goles_visitante", None, "t")}


def key():
    k = os.environ.get("APIFOOTBALL_KEY")
    if not k:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
            k = winreg.QueryValueEx(h, "APIFOOTBALL_KEY")[0]
    return k


def faltantes(ids):
    """Goles a 90' y stats basicas desde api-football para partidos sin resultado en el CSV."""
    H = {"x-apisports-key": key()}
    out = {}
    cache = pd.read_csv(CACHE).set_index("fixture_id") if os.path.exists(CACHE) else pd.DataFrame()
    nuevas = []
    for fid in ids:
        if fid in cache.index:  # ya bajado antes: no gastar pedidos (plan Free, 100/dia)
            out[fid] = {k: v for k, v in cache.loc[fid].to_dict().items() if v == v} | {"fixture_id": fid}
            continue
        time.sleep(7)  # plan Free: 10 pedidos por minuto
        try:
            r = apif.get("/fixtures", pausa=0, id=fid)  # curl (ver apif.py)
        except RuntimeError as e:
            print("api-football:", e)
            break
        if not r.get("response"):
            continue
        f = r["response"][0]
        if f["fixture"]["status"]["short"] not in ("FT", "AET", "PEN"):
            continue
        ft = f["score"]["fulltime"]
        fila = {"fixture_id": fid, "estado": "FT", "goles_local": ft["home"], "goles_visitante": ft["away"]}
        nombres = {"Corner Kicks": "corners", "Total Shots": "tiros_total", "Shots on Goal": "tiros_arco",
                   "Yellow Cards": "amarillas", "Red Cards": "rojas"}
        for i, eq in enumerate(f.get("statistics", [])):
            lado = "local" if i == 0 else "visitante"
            for s in eq["statistics"]:
                if s["type"] in nombres:
                    fila[f"{nombres[s['type']]}_{lado}"] = s["value"] or 0
        for lado in ("local", "visitante"):
            if f"amarillas_{lado}" in fila:
                fila[f"tarjetas_{lado}"] = fila[f"amarillas_{lado}"] + fila.get(f"rojas_{lado}", 0)
        out[fid] = fila
        nuevas.append(fila)
    if nuevas:
        pd.concat([cache.reset_index() if len(cache) else pd.DataFrame(), pd.DataFrame(nuevas)], ignore_index=True).to_csv(CACHE, index=False)
    return out


def resultado(r, p):
    """1 gana, 0 pierde, 0.5 devolucion (linea exacta o empate no va; los cuartos no se usan), None sin dato. p: fila de resultados."""
    m, s = r.mercado_api, str(r.seleccion)
    gl, gv = p.get("goles_local"), p.get("goles_visitante")
    if m == "Match Winner":
        return float({"Home": gl > gv, "Draw": gl == gv, "Away": gl < gv}[s])
    if m == "Double Chance":
        return float({"Home/Draw": gl >= gv, "Draw/Away": gl <= gv, "Home/Away": gl != gv}[s])
    if m == "Home/Away":   # empate no va: empate = se devuelve
        return 0.5 if gl == gv else float((gl > gv) == (s == "Home"))
    if m == "Both Teams Score":
        return float((gl > 0 and gv > 0) == (s == "Yes"))
    if m in STAT:
        a, b, _ = STAT[m]
        va = p.get(a)
        vb = p.get(b) if b else 0
        if va is None or pd.isna(va) or (b and (vb is None or pd.isna(vb))):
            return None
        v = float(va) + float(vb)
        ln = float(re.search(r"([\d.]+)$", s).group(1))
        if v == ln:
            return 0.5
        return float(v > ln) if s.startswith("Over") else float(v < ln)
    if m == "Asian Handicap":
        mm = re.match(r"(Home|Away) ([+-]?[\d.]+)", s)
        if not mm:
            return None
        lado, h = mm.group(1), float(mm.group(2))
        dif = (gl - gv + h) if lado == "Home" else (gv - gl - h)   # linea del local en los dos lados
        return 1.0 if dif > 0 else 0.0 if dif < 0 else 0.5
    return None


def picks(carpeta, col="pasa"):
    filas = []
    for d in sorted(glob.glob(os.path.join(carpeta, "2026-*"))):
        bf, rk = os.path.join(d, "barrido.csv"), os.path.join(d, "dom_mercados_rank.csv")
        if not (os.path.exists(bf) and os.path.exists(rk)):
            continue
        b = pd.read_csv(bf)
        if col not in b:
            continue
        b = b[b[col].fillna(False).astype(bool)]
        if b.empty:
            continue
        rk = pd.read_csv(rk)[["fixture_id", "apuesta", "mercado_api", "seleccion"]].drop_duplicates(["fixture_id", "apuesta"])
        if "mercado_api" not in b:
            b = b.merge(rk, on=["fixture_id", "apuesta"], how="left")
        b["dia"] = os.path.basename(d)
        filas.append(b)
    return pd.concat(filas, ignore_index=True) if filas else pd.DataFrame()


def liquidar(t):
    if t.empty:
        return t
    res = pd.read_csv(AN, low_memory=False).set_index("fixture_id")
    fin = res[res.estado.isin(["FT", "AET", "PEN"])]
    ya = pd.to_datetime(t.fecha, utc=True, errors="coerce") < pd.Timestamp.now(tz="UTC") - pd.Timedelta(hours=2)
    falta = [int(f) for f in t[ya].fixture_id.unique() if f not in fin.index]  # solo partidos ya terminados: no gastar pedidos
    extra = faltantes(falta)
    out = []
    for r in t.itertuples():
        p = extra.get(int(r.fixture_id)) or (fin.loc[r.fixture_id].to_dict() if r.fixture_id in fin.index else None)
        out.append(None if p is None else resultado(r, p))
    t = t.assign(resultado=out)
    t["ganancia"] = [None if pd.isna(x) else (r.cuota_b365 - 1 if x == 1 else -1 if x == 0 else 0.0)   # 0.5 = devolucion (linea exacta / empate no va)
                     for x, r in zip(t.resultado, t.itertuples())]
    return t


def resumen(t, nombre):
    print(f"\n==== {nombre}: {len(t)} picks")
    if t.empty:
        return {}
    ok = t.dropna(subset=["resultado"])
    g = ok.groupby("clase").agg(n=("resultado", "size"), ganadas=("resultado", lambda s: (s == 1).sum()),
                                ganancia=("ganancia", "sum"))
    print(g.to_string())
    print(f"TOTAL: {int((ok.resultado == 1).sum())} de {len(ok)} ganadas, ganancia {ok.ganancia.sum():+.2f} unidades "
          f"(apostando 1 a cada una), sin resultado {t.resultado.isna().sum()}")
    cols = ["dia", "hora", "partido", "apuesta", "cuota_b365", "PIN", "p_mix", "clv_pin", "p_cons", "MCF", "MCX", "MKT", "MOD",
            "modelo_vota", "HIS_lectura", "EST_lectura", "DIS_lectura", "resultado", "ganancia"]
    with pd.option_context("display.width", 300, "display.max_colwidth", 50, "display.float_format", "{:.3f}".format):
        print(t[[c for c in cols if c in t]].to_string(index=False))
    return {"n": int(len(ok)), "ganadas": int((ok.resultado == 1).sum()), "ganancia": round(float(ok.ganancia.sum()), 2)}


if __name__ == "__main__":
    nuevo = liquidar(picks(SIM))
    nuevo.to_csv(os.path.join(SIM, "picks_nuevo_liquidados.csv"), index=False)
    out = {"nuevo": resumen(nuevo, "SISTEMA NUEVO (con Pinnacle)")}
    if len(sys.argv) > 2:
        viejo = liquidar(picks(os.path.join(SIM, sys.argv[2])))
        viejo.to_csv(os.path.join(SIM, "picks_viejo_liquidados.csv"), index=False)
        out["viejo"] = resumen(viejo, "SISTEMA VIEJO (mismos datos)")
    l8 = liquidar(picks(SIM, "lista_8020"))
    if not l8.empty:
        l8.to_csv(os.path.join(SIM, "picks_8020_liquidados.csv"), index=False)
        out["lista_8020"] = resumen(l8, "LISTA 80-20 (80 % Pinnacle + 20 % modelo)")
    json.dump(out, open(os.path.join(SIM, "resumen.json"), "w"), indent=1)
