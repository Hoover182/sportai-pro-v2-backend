"""Tabla base para PREREGISTRO_calibracion_mercado_b2.md y PREREGISTRO_estilo_sobre_b2.md.

Reusa el armado de p base de bt_calibracion_barridos.py (mismo codigo, hasta la liquidacion) con los barridos 14-31/12
(bt_filtros.cargar + carpetas 2026-12-3*) y agrega M0 = B2 con los coeficientes congelados del 28/12.
Uso: import base_b2 as BB; b = BB.tabla()   (cachea en bloque_3112/base_b2.csv)
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
CACHE = os.path.join(AQUI, "bloque_3112", "base_b2.csv")
W_B2 = (-0.130, 1.136, -0.008)   # resultados_calibracion_barridos.json (ajuste 14-21/12), congelados


def lg(p):
    p = np.clip(p, .02, .98)
    return np.log(p / (1 - p))


def ex(z):
    return 1 / (1 + np.exp(-z))


def _cargar_extendido(BF):
    def cargar():
        fs = [f for f in glob.glob("sim_semana_1412/2026-12-*/barrido.csv")]
        fs += [f for f in glob.glob("2026-12-2*/**/barrido.csv", recursive=True)] + glob.glob("2026-12-2*/barrido.csv")
        fs += [f for f in glob.glob("2026-12-3*/**/barrido.csv", recursive=True)]
        fs = sorted(set(f for f in fs if "viejo" not in f), key=os.path.getmtime)
        partes = []
        for i, f in enumerate(fs):
            b = pd.read_csv(f)
            if not {"mercado_api", "seleccion", "F10_pinnacle", "fixture_id"} <= set(b.columns):
                continue
            partes.append(b.assign(_orden=i, _archivo=f))
        b = pd.concat(partes, ignore_index=True).dropna(subset=["fixture_id", "mercado_api", "seleccion"])
        b["fixture_id"] = b.fixture_id.astype(int)
        b = b.sort_values("_orden").drop_duplicates(["fixture_id", "mercado_api", "seleccion"], keep="last")
        for c in BF.F:
            b[c] = b[c].fillna(True).astype(bool) if c in ("F8_estilo", "F9_discrepancia") else b[c].fillna(False).astype(bool)
        return b, len(fs)
    return cargar


def fam6(grupo, clase):
    g, c = str(grupo).lower(), str(clase).lower()
    if "corner" in g or c == "corners":
        return "corners"
    if "tarjeta" in g or c == "tarjetas":
        return "tarjetas"
    if "goles_equipo" in g or "equipo_marca" in g or c == "goles_eq":
        return "goles_equipo"
    if "ambos" in g or c == "ambos":
        return "ambos"
    if "goles" in g or c == "goles":
        return "goles"
    return "resultado"


def tabla(rehacer=False):
    if os.path.exists(CACHE) and not rehacer:
        return pd.read_csv(CACHE, low_memory=False)
    import bt_filtros as BF  # cambia argv y cwd
    BF.cargar = _cargar_extendido(BF)
    src = open(os.path.join(AQUI, "bt_calibracion_barridos.py"), encoding="utf-8").read()
    corte = src.index('CORTE = "2026-12-21"')
    ns = {"__file__": os.path.join(AQUI, "bt_calibracion_barridos.py"), "__name__": "base_b2_exec"}
    exec(compile(src[:corte], "bt_calibracion_barridos(base)", "exec"), ns)
    b = ns["b"].copy()
    b["fam"] = [fam6(g, c) for g, c in zip(b.grupo, b.clase)]
    b["sentido_f"] = b.sentido.replace("", "sin")
    con = b.PIN.notna()
    b["M0"] = np.where(con, ex(W_B2[0] * lg(b.p_pick) + W_B2[1] * lg(b.PIN.fillna(.5)) + W_B2[2]), b.p_pick)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    b.to_csv(CACHE, index=False)
    return b


if __name__ == "__main__":
    t = tabla(rehacer=True)
    print(len(t), t.dia.min(), t.dia.max())
    print(t.groupby("dia").agg(lineas=("y", "size"), partidos=("fixture_id", "nunique")).to_string())
