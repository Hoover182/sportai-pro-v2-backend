"""PREREGISTRO_calibracion_mercado_b2.md: offsets por mercado encima de B2 (M0). Ajuste 22-28/12, validacion 29-31/12.
Uso (desde analisis_probabilidades, donde estan los barridos): python bt_calibracion_mercado_b2.py
-> resultados_calibracion_mercado_b2.json"""
import json
import os
import sys

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import base_b2 as BB  # noqa: E402

SEED, K = 20261231, 20
b = BB.tabla()
b = b[b.y.isin([0, 1])].copy()
aj = b[(b.dia >= "2026-12-22") & (b.dia <= "2026-12-28")]
va = b[b.dia >= "2026-12-29"].copy()


def offsets(t, col):
    out = {}
    for g, x in t.groupby(col):
        n, s, pm = len(x), x.y.sum(), x.M0.mean()
        out[g] = float(np.log((s + K * pm) / (n - s + K * (1 - pm))) - BB.lg(pm))
    return out


aj = aj.assign(fs=aj.fam + "|" + aj.sentido_f)
va["fs"] = va.fam + "|" + va.sentido_f
o1, o2 = offsets(aj, "fs"), offsets(aj, "grupo")
va["M1"] = BB.ex(BB.lg(va.M0) + va.fs.map(o1).fillna(0))
va["M2"] = BB.ex(BB.lg(va.M0) + va.grupo.map(o2).fillna(0))
va["M3"] = np.where(va.PIN.isna(), va.M1, va.M0)

br = lambda t, c: float(((t[c] - t.y) ** 2).mean())


def ic(t, c):
    rng = np.random.default_rng(SEED)
    g = {f: x for f, x in t.groupby("fixture_id")}
    ids = list(g)
    bs = []
    for _ in range(2000):
        s = pd.concat([g[i] for i in rng.choice(ids, len(ids))])
        bs.append(br(s, c) - br(s, "M0"))
    return [round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)]


MET = ("M0", "M1", "M2", "M3")
out = {"lineas_ajuste": len(aj), "partidos_ajuste": int(aj.fixture_id.nunique()), "lineas_validacion": len(va),
       "partidos_validacion": int(va.fixture_id.nunique()), "dias_validacion": sorted(va.dia.unique().tolist()),
       "offsets_M1": {k: round(v, 3) for k, v in o1.items()},
       "brier": {c: round(br(va, c), 5) for c in MET}}
out["dif_vs_M0_ic90"] = {c: ic(va, c) for c in ("M1", "M2", "M3")}
alcanza = out["partidos_validacion"] >= 25 and out["lineas_validacion"] >= 2000
entran = [c for c in ("M3", "M1", "M2") if out["dif_vs_M0_ic90"][c][1] < 0]
if not alcanza:
    out["decision"] = "SIN DECIDIR (menos de 25 partidos o 2.000 lineas en validacion)"
elif entran:
    mejor = min(entran, key=lambda c: out["brier"][c])
    out["decision"] = "ENTRA " + [c for c in entran if out["brier"][c] - out["brier"][mejor] < 0.0005][0]
else:
    out["decision"] = "NO ENTRA ninguno"
out["por_familia"] = {f: dict(n=len(x), con_pin=int(x.PIN.notna().sum()), **{c: round(br(x, c), 4) for c in MET},
                              prometido_M0=round(float(x.M0.mean()), 3), real=round(float(x.y.mean()), 3))
                      for f, x in va.groupby("fs")}
tr = lambda p: ["<50", "50-60", "60-70", "70-80", "80-90", ">=90"][int(np.searchsorted([.5, .6, .7, .8, .9], p, side="right"))]
out["tramos_validacion"] = {c: {t: dict(n=len(x), prometido=round(float(x[c].mean()), 3), real=round(float(x.y.mean()), 3))
                                for t, x in va.groupby(va[c].map(tr))} for c in ("M0", "M1")}
json.dump(out, open(os.path.join(AQUI, "resultados_calibracion_mercado_b2.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps({k: out[k] for k in ("lineas_ajuste", "partidos_ajuste", "lineas_validacion", "partidos_validacion",
                                      "brier", "dif_vs_M0_ic90", "decision")}, ensure_ascii=False))
