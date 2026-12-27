"""Parte 2 de PREREGISTRO_revision_filtros.md: regla Pinnacle sobre los cierres guardados 29/11-24/12 (sin modelo).
Pick = cuota de cierre Betano 1,50-3,00 > 1 / prob justa de cierre Pinnacle, con Pinnacle >= 0,45. 1X2, doble oportunidad, goles O/U."""
import glob, json, sys
import numpy as np, pandas as pd
sys.argv = sys.argv[:1] + ["x"]
import sim_liquidar as L  # noqa: E402

res = pd.read_csv(L.AN, low_memory=False)
res = res[res.estado.isin(["FT", "AET", "PEN"])].drop_duplicates("fixture_id").set_index("fixture_id")
filas = []
for f in sorted(glob.glob("../analista-finde/cierres/*.csv.gz")):
    c = pd.read_csv(f).drop_duplicates(["fixture_id", "casa", "mercado", "seleccion"], keep="last")
    pin, bet = c[c.casa == "Pinnacle"], c[c.casa == "Betano"]
    for fid, g in pin.groupby("fixture_id"):
        b = bet[bet.fixture_id == fid].set_index(["mercado", "seleccion"]).cuota
        if b.empty or fid not in res.index:
            continue
        probs = {}
        mw = g[g.mercado == "Match Winner"].set_index("seleccion").cuota
        if {"Home", "Draw", "Away"} <= set(mw.index):
            inv = 1 / mw[["Home", "Draw", "Away"]]; inv /= inv.sum()
            probs.update({("Match Winner", k): v for k, v in inv.items()})
            probs[("Double Chance", "Home/Draw")] = inv.Home + inv.Draw
            probs[("Double Chance", "Draw/Away")] = inv.Draw + inv.Away
            probs[("Double Chance", "Home/Away")] = inv.Home + inv.Away
        ou = g[g.mercado == "Goals Over/Under"].set_index("seleccion").cuota
        for s in ou.index:
            if s.startswith("Over") and ("Under" + s[4:]) in ou.index:
                a, u = 1 / ou[s], 1 / ou["Under" + s[4:]]
                probs[("Goals Over/Under", s)] = a / (a + u); probs[("Goals Over/Under", "Under" + s[4:])] = u / (a + u)
        for (m, s), p in probs.items():
            if (m, s) not in b.index:
                continue
            q = float(b[(m, s)])
            if 1.50 <= q <= 3.00 and p >= 0.45 and q > 1 / p:
                r = res.loc[fid]
                filas.append(dict(dia=f[-17:-7], fixture_id=fid, liga=g.liga.iloc[0], mercado_api=m, seleccion=s, cuota_b365=q,
                                  p_pin=p, ventaja=q * p - 1, resultado=L.resultado(pd.Series(dict(mercado_api=m, seleccion=s)), r.to_dict())))
t = pd.DataFrame(filas)
t["ganancia"] = np.where(t.resultado == 1, t.cuota_b365 - 1, np.where(t.resultado == 0, -1.0, 0.0))
t["finde"] = pd.to_datetime(t.dia).dt.dayofweek.isin([4, 5, 6, 0])
rng = np.random.default_rng(2026)
def res_(g):
    ds = g.dia.unique(); gr = {d: g[g.dia == d].ganancia.to_numpy() for d in ds}
    v = [np.concatenate([gr[x] for x in rng.choice(ds, len(ds))]).mean() for _ in range(2000)]
    return dict(picks=len(g), dias=len(ds), picks_por_dia=round(len(g) / len(ds), 1), acierto=round(float((g.resultado == 1).mean()), 3),
                unidades=round(float(g.ganancia.sum()), 2), roi=round(float(g.ganancia.mean()), 3),
                roi_ic90=[round(float(np.percentile(v, 5)), 3), round(float(np.percentile(v, 95)), 3)],
                ventaja_media_vs_pinnacle=round(float(t.loc[g.index].ventaja.mean()), 4))
out = {"todo": res_(t), "por_mercado": {m: res_(g) for m, g in t.groupby("mercado_api")},
       "por_semana": {str(k.date()): res_(g) for k, g in t.groupby(pd.to_datetime(t.dia).dt.to_period("W-SUN").dt.start_time)}}
json.dump(out, open("resultados_filtros_cierres.json", "w"), indent=1); t.to_csv("filtros_cierres_picks.csv", index=False)
print(json.dumps(out, indent=1))
