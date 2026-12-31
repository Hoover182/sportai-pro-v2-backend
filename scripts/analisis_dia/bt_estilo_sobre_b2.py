"""PREREGISTRO_estilo_sobre_b2.md: corrimiento de estilo (E4 + H2) encima de B2 en goles por equipo y handicap +-1,5.
Uso (desde analisis_probabilidades, con los barridos): python bt_estilo_sobre_b2.py -> resultados_estilo_sobre_b2.json
El estilo se toma de estilo.py de la RAMA (con con_extra, como barrido.py de la rama)."""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import poisson

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import base_b2 as BB  # noqa: E402

RAMA = r"C:\Users\hoove\sportai-pro-v2\wt-tiros-prereg\scripts\analisis_dia"
_sp = importlib.util.spec_from_file_location("estilo_rama", os.path.join(RAMA, "estilo.py"))
ES = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(ES)
ANALISTA = r"C:\Users\hoove\sportai-pro-v2\analista-finde"
SEED = 20261231
K = np.arange(11)

b = BB.tabla()
b = b[b.y.isin([0, 1]) & b.PIN.notna()].copy()
sel = b.seleccion.astype(str)
gq = b.mercado_api.isin(["Total - Home", "Total - Away"])
hc = (b.mercado_api == "Asian Handicap") & sel.str.match(r"^(Home|Away) [+-]1\.5$")
b = b[gq | hc].copy()

# nombres y hora de inicio por fixture
fs = [os.path.join(ANALISTA, "futbol_partidos.csv"), "2026-12-26_finde/futbol_partidos_finde.csv",
      "2026-12-28_finde_dia/futbol_partidos_aumentado.csv"]
info = pd.concat([pd.read_csv(f, low_memory=False, usecols=["fixture_id", "fecha", "equipo_local", "equipo_visitante"])
                  for f in fs if os.path.exists(f)]).dropna(subset=["fixture_id"])
info = info.assign(fixture_id=info.fixture_id.astype(int)).drop_duplicates("fixture_id", keep="last").set_index("fixture_id")
p_all = ES.con_extra(pd.read_csv(os.path.join(ANALISTA, "futbol_partidos.csv"), low_memory=False))


def corrimiento(fid):
    if fid not in info.index:
        return None
    r = info.loc[fid]
    ini = pd.Timestamp(r.fecha)
    ini = ini.tz_localize("UTC") if ini.tzinfo is None else ini.tz_convert("UTC")
    loc, vis = r.equipo_local, r.equipo_visitante
    xl, xv = ES._x(ES.dominio(p_all, loc, True, ini)), ES._x(ES.dominio(p_all, vis, False, ini))
    tl, tv = ES.tipo_de(ES.perfil6(p_all, loc, True, ini)), ES.tipo_de(ES.perfil6(p_all, vis, False, ini))
    if np.isnan(xl) or np.isnan(xv) or tl is None or tv is None:
        return None
    celda = f"{tl}x{tv}"
    g = ES.G["goles"]["rival"]
    return {"local": g * xv + ES.CHOQUE["goles"][0].get(celda, 0.0),
            "visitante": g * xl + ES.CHOQUE["goles"][1].get(celda, 0.0), "celda": celda}


A = {fid: corrimiento(fid) for fid in b.fixture_id.unique()}
b["calc"] = b.fixture_id.map(lambda f: A.get(f) is not None)
b = b[b.calc].copy()


def mu_de(p_over, linea):
    fl = np.floor(linea)
    p = float(np.clip(p_over, 1e-4, 1 - 1e-4))
    return brentq(lambda m: poisson.sf(fl, m) - p, 1e-4, 15)


b["lado"] = np.where(b.mercado_api == "Total - Home", "local", np.where(b.mercado_api == "Total - Away", "visitante", ""))
b["linea"] = sel.loc[b.index].str.extract(r"([+-]?[\d.]+)$")[0].astype(float)
b["over"] = sel.loc[b.index].str.startswith("Over")
# mu de cada equipo: de su linea 0,5 (B2, mas de 0,5); si no hay, de la linea mas baja disponible
mus = {}
for (fid, lado), x in b[b.lado != ""].groupby(["fixture_id", "lado"]):
    x = x.sort_values("linea")
    r = x[x.linea == 0.5]
    r = r.iloc[0] if len(r) else x.iloc[0]
    po = r.M0 if r.over else 1 - r.M0
    mus[(fid, lado)] = mu_de(po, r.linea)


def dif2(a, c):
    M = np.outer(poisson.pmf(K, a), poisson.pmf(K, c))
    i, j = np.meshgrid(K, K, indexing="ij")
    return float(M[i - j >= 2].sum()), float(M[j - i >= 2].sum())


delta = []
for r in b.itertuples():
    a = A[r.fixture_id]
    if r.lado:
        po = r.M0 if r.over else 1 - r.M0
        mu = mu_de(po, r.linea)
        d = poisson.sf(np.floor(r.linea), mu * np.exp(a[r.lado])) - poisson.sf(np.floor(r.linea), mu)
        delta.append(d if r.over else -d)
        continue
    ml, mv = mus.get((r.fixture_id, "local")), mus.get((r.fixture_id, "visitante"))
    if ml is None or mv is None:
        delta.append(np.nan)
        continue
    l0, v0 = dif2(ml, mv)
    l1, v1 = dif2(ml * np.exp(a["local"]), mv * np.exp(a["visitante"]))
    s = str(r.seleccion)
    delta.append({"Home -1.5": l1 - l0, "Home +1.5": -(v1 - v0), "Away -1.5": v1 - v0, "Away +1.5": -(l1 - l0)}[s])
b["delta"] = delta
b = b[b.delta.notna()].copy()
b["mercado"] = np.where(b.lado == "", "handicap 1,5", np.where(b.over, "goles equipo mas", "goles equipo menos"))

aj = b[b.dia <= "2026-12-21"]
ev = b[b.dia >= "2026-12-22"].copy()
gam = float(np.clip((aj.delta * (aj.y - aj.M0)).sum() / max((aj.delta ** 2).sum(), 1e-12), 0, 2))
ev["E0"] = ev.M0
ev["E1"] = np.clip(ev.M0 + ev.delta, .001, .999)
ev["E2"] = np.clip(ev.M0 + gam * ev.delta, .001, .999)
br = lambda t, c: float(((t[c] - t.y) ** 2).mean())


def ic(t, c):
    rng = np.random.default_rng(SEED)
    g = {f: x for f, x in t.groupby("fixture_id")}
    ids = list(g)
    bs = [(lambda s: br(s, c) - br(s, "E0"))(pd.concat([g[i] for i in rng.choice(ids, len(ids))])) for _ in range(2000)]
    return [round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)]


out = {"lineas_ajuste_gamma": len(aj), "gamma_E2": round(gam, 3), "lineas_eval": len(ev),
       "partidos_eval": int(ev.fixture_id.nunique()), "delta_medio_abs_eval": round(float(ev.delta.abs().mean()), 4),
       "brier": {c: round(br(ev, c), 5) for c in ("E0", "E1", "E2")},
       "dif_vs_E0_ic90": {c: ic(ev, c) for c in ("E1", "E2")}}
alcanza = out["partidos_eval"] >= 40 and out["lineas_eval"] >= 400
entran = [c for c in ("E1", "E2") if out["dif_vs_E0_ic90"][c][1] < 0]
if not alcanza:
    out["decision"] = "SIN DECIDIR (menos de 40 partidos o 400 lineas)"
elif entran:
    mejor = min(entran, key=lambda c: out["brier"][c])
    out["decision"] = "ENTRA " + [c for c in entran if out["brier"][c] - out["brier"][mejor] < 0.0005][0]
else:
    out["decision"] = "NO ENTRA"
out["por_mercado"] = {m: dict(n=len(x), partidos=int(x.fixture_id.nunique()), **{c: round(br(x, c), 5) for c in ("E0", "E1", "E2")})
                      for m, x in ev.groupby("mercado")}
json.dump(out, open(os.path.join(AQUI, "resultados_estilo_sobre_b2.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps(out, ensure_ascii=False))
