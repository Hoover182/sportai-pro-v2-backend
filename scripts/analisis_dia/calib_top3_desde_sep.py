"""Calibracion por mercado y tramo con TODO el registro Top3 (picks de la app registrados antes del partido, desde 18/09/2026).
Cuanto promete el modelo, cuanto salio, cuantos casos y partidos por tramo. Informativo (Hoover 28/12). No cambia modelos.
Uso: python calib_top3_desde_sep.py RUTA_TOP3 SALIDA_CSV"""
import os, sys
import numpy as np, pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(AQUI, ".."))
import filtro_picks as FP  # noqa: E402
m = FP.cargar_top3(sys.argv[1])
m = m[m.hit.notna()].copy()
m["prob"] = m.prob.astype(float); m["hit"] = m.hit.astype(float)
m["tramo"] = pd.cut(m.prob, [0, .6, .7, .8, .9, 1.01], labels=["<60", "60-70", "70-80", "80-90", ">=90"], right=False)
m["periodo"] = np.where(m.gamma, "gamma (revertida)", "normal")
def resumen(g):
    return pd.Series(dict(n=len(g), partidos=g.fixture_id.nunique(), prometido=g.prob.mean(), real=g.hit.mean()))
t = m[~m.gamma].groupby(["grupo", "tramo"], observed=True).apply(resumen).reset_index()
t["brecha_pts"] = ((t.real - t.prometido) * 100).round(1)
# error estandar por partidos (las lineas de un partido van juntas)
t["ee_pts"] = (100 * np.sqrt(t.real * (1 - t.real) / t.partidos.clip(lower=1))).round(1)
t["lectura"] = np.where(t.n < 30, "pocos casos", np.where(t.brecha_pts <= -2 * t.ee_pts, "PROMETE DE MAS",
               np.where(t.brecha_pts >= 2 * t.ee_pts, "promete de menos", "calibrado")))
t.to_csv(sys.argv[2], index=False)
tot = m[~m.gamma]
print(f"{len(tot)} picks liquidados, {tot.fixture_id.nunique()} partidos, {tot.f.min():%d/%m/%Y} a {tot.f.max():%d/%m/%Y} (sin el periodo gamma: {m.gamma.sum()})")
pd.set_option("display.width", 220)
print(t.round(3).to_string(index=False))
