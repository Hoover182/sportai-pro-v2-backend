"""PREREGISTRO_muchos_sistemas.md (d54f84d): grilla de 2.592 sistemas, eleccion 14-18/12, prueba ciega desde 19/12."""
import itertools, json
import numpy as np, pandas as pd
import bt_filtros as BF

b, _ = BF.cargar()
b["fecha"] = b.fixture_id.map(BF.fechas()); b = b[b.fecha.notna()].copy()
b["dia"] = pd.to_datetime(b.fecha, utc=True).dt.tz_convert("America/Bogota").dt.strftime("%Y-%m-%d")
b = b[b.cuota_b365.between(1.50, 3.00) & b.F2_sin_copa & b.F3_mercado_usable].copy()
liq = BF.L.liquidar(b[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]])
b["resultado"], b["ganancia"] = liq.resultado.values, liq.ganancia.values
b["clv"] = b.cuota_b365 * np.array([BF.p_cierre(r.fixture_id, r.fecha, r.mercado_api, str(r.seleccion)) for r in b.itertuples()]) - 1
H = b[["TRK", "MCF", "MCX", "MKT"]].copy(); H.loc[~b.modelo_vota.fillna(True).astype(bool), "TRK"] = np.nan
n, mn, mx = H.notna().sum(1), H.min(1), H.max(1)
sinmod = ~b.modelo_vota.fillna(True).astype(bool)
corner = b.apuesta.str.contains("orner", case=False)
pin_ok = b.PIN.notna() & (b.cuota_b365 * b.PIN - 1 >= 0)
ventaja = b.cuota_b365 * b.PIN - 1
base = b.F8_estilo & b.F9_discrepancia
ELEG = b.dia <= "2026-12-18"; PRU = b.dia >= "2026-12-19"

def mask(k, pmin, dif, val, f7, pmode, vmin, cor):
    m = base & (n >= k) & (mn >= pmin) & ((mx - mn) <= dif)
    if val is not None: m &= mn * b.cuota_b365 >= val
    if f7: m &= b.F7_historial
    if pmode != "no":
        ok = b.PIN.notna() & (ventaja > 0) & (ventaja >= vmin)
        m &= (ok | ~sinmod) if pmode == "hoy" else ok
    if not cor: m &= ~corner
    return m

def met(g, dias):
    l = g[g.resultado.notna()]; c = g[g.clv.notna()]
    br = ((mn[l.index] - (l.resultado == 1)) ** 2).mean() if len(l) else np.nan
    return dict(picks=len(g), picks_por_dia=round(len(g) / dias, 2), con_resultado=len(l),
                acierto=round(float((l.ganancia > 0).mean()), 3) if len(l) else None, unidades=round(float(l.ganancia.sum()), 2),
                roi=round(float(l.ganancia.mean()), 3) if len(l) else None, clv=round(float(c.clv.mean()), 4) if len(c) else None,
                con_cierre=len(c), brier=round(float(br), 4) if br == br else None)

grid = list(itertools.product([1, 2, 3], [0.50, 0.55, 0.60], [0.12, 0.20, 9], [0.93, 0.97, 1.00, None], [True, False],
                              ["hoy", "todo", "no"], [0.0, 0.02], [True, False]))
de = b[ELEG].dia.nunique(); dp = b[PRU].dia.nunique()
filas = []
for p in grid:
    m = mask(*p); e = b[m & ELEG]; c = e[e.clv.notna()]
    if len(c) >= 15 and len(e) >= de:
        filas.append((p, float(c.clv.mean()), len(e)))
filas.sort(key=lambda x: (-x[1], -x[2]))
actual = (3, 0.55, 0.12, 0.97, True, "hoy", 0.0, True)
nom = lambda p: dict(zip(["herr_min", "prob_min", "dif_max", "valor", "F7", "pinnacle", "ventaja_min", "corners"], p))
rng = np.random.default_rng(2026)
def dif_ic(m1, m0, col):
    g = b[PRU]; ds = g.dia.unique(); out = []
    for _ in range(2000):
        s = rng.choice(ds, len(ds)); idx = np.concatenate([np.where(g.dia.values == d)[0] for d in s]); x = g.iloc[idx]
        a = x[m1[x.index].values][col].dropna(); z = x[m0[x.index].values][col].dropna()
        out.append((a.mean() if len(a) else np.nan) - (z.mean() if len(z) else 0))
    o = np.array(out); o = o[~np.isnan(o)]
    return [round(float(np.percentile(o, 5)), 4), round(float(np.percentile(o, 95)), 4)]
m0 = mask(*actual)
res = dict(sistemas=len(grid), elegibles=len(filas), dias_eleccion=int(de), dias_prueba=int(dp),
           actual=dict(param=nom(actual), eleccion=met(b[m0 & ELEG], de), prueba=met(b[m0 & PRU], dp)), top5=[])
for p, clv_e, ne in filas[:5]:
    m = mask(*p)
    res["top5"].append(dict(param=nom(p), eleccion=met(b[m & ELEG], de), prueba=met(b[m & PRU], dp),
                            dif_clv_vs_actual_ic90=dif_ic(m, m0, "clv"), dif_roi_vs_actual_ic90=dif_ic(m, m0, "ganancia")))
json.dump(res, open("resultados_muchos_sistemas.json", "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
