"""Uso: python eval_corners_c2.py   (evaluacion hacia adelante de PREREGISTRO_corners_mix.md)
Junta las lineas de corners con p_corner_c2 de las carpetas <dia>/manana desde el 30/12, las liquida y aplica el criterio:
(1) Brier C2 < Brier modelo con IC90 por partido bajo 0; (2) corner mas probable por partido segun C2: real - prometido, IC90 superior >= 0 y punto >= -5 pts.
Meta 60 partidos (o 15/02/2027). Antes de eso solo informa avance."""
import glob
import os
import sys
import numpy as np
import pandas as pd
sys.argv = sys.argv[:1] + ["."]   # sim_liquidar lee argv[1] al importarse
import sim_liquidar as L  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
filas = []
for d in sorted(glob.glob(os.path.join(AQUI, "2026-12-3*", "manana"))) + sorted(glob.glob(os.path.join(AQUI, "2027-*", "manana"))):
    f = os.path.join(d, "picks_probables.csv")
    if not os.path.exists(f):
        continue
    p = pd.read_csv(f)
    if "p_corner_c2" not in p:
        continue
    p = p[p.p_corner_c2.notna()]
    rk = pd.read_csv(os.path.join(d, "dom_mercados_rank.csv"))[["fixture_id", "apuesta", "mercado_api", "seleccion"]].drop_duplicates(["fixture_id", "apuesta"])
    fe = pd.read_csv(os.path.join(d, "dom_partidos.csv"))[["fixture_id", "fecha"]].drop_duplicates("fixture_id")
    filas.append(p.merge(rk, on=["fixture_id", "apuesta"], how="left").merge(fe, on="fixture_id", how="left").assign(dia=os.path.basename(os.path.dirname(d))))
if not filas:
    sys.exit("sin datos hacia adelante todavia")
t = pd.concat(filas, ignore_index=True)
t = t[t.mercado_api.notna()].drop_duplicates(["fixture_id", "apuesta"])
r = L.liquidar(t.assign(cuota_b365=t.cuota_betano, clase="")[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]].reset_index(drop=True))
t = t.reset_index(drop=True).assign(y=r.resultado.values)
t = t[t.y.isin([0.0, 1.0])]
n = t.fixture_id.nunique()
print(f"corners C2: {len(t)} lineas liquidadas, {n} partidos (meta 60)")
if t.empty:
    sys.exit()
e_c2, e_mod = (t.p_corner_c2 - t.y) ** 2, (t.MOD - t.y) ** 2
top = t.sort_values("p_corner_c2", ascending=False).drop_duplicates("fixture_id")
rng = np.random.default_rng(0)
ids = t.fixture_id.unique()
g = {i: np.where(t.fixture_id.values == i)[0] for i in ids}
gt = {i: np.where(top.fixture_id.values == i)[0] for i in ids}
d1, d2 = [], []
for _ in range(2000):
    s = rng.choice(ids, len(ids))
    ix = np.concatenate([g[i] for i in s]); it = np.concatenate([gt[i] for i in s])
    d1.append(e_c2.values[ix].mean() - e_mod.values[ix].mean())
    d2.append((top.y.values[it] - top.p_corner_c2.values[it]).mean() * 100)
print(f"Brier C2 {e_c2.mean():.4f} vs modelo {e_mod.mean():.4f}; C2-modelo IC90 {np.percentile(d1, [5, 95]).round(4)}")
print(f"top por partido: real {top.y.mean() * 100:.1f}% vs prometido {top.p_corner_c2.mean() * 100:.1f}%; dif IC90 {np.percentile(d2, [5, 95]).round(1)} pts")
if n >= 60 or pd.Timestamp.now() >= pd.Timestamp("2027-02-15"):
    pasa = np.percentile(d1, 95) < 0 and np.percentile(d2, 95) >= 0 and np.mean(d2) >= -5
    print("EVALUACION FORMAL:", "PASA" if pasa else "NO PASA")
else:
    print("avance, no concluye")
