"""Backtest pre-registrado PREREGISTRO_revision_filtros.md (27/12/2026, commit 2fd1ed9).
Uso: python bt_filtros.py  -> resultados_filtros.json, filtros_picks.csv
"""
import glob, json, os, re, sys
import numpy as np, pandas as pd

sys.argv = sys.argv[:1] + ["x"]
AQUI = os.path.dirname(os.path.abspath(__file__))
os.chdir(AQUI)
import sim_liquidar as L  # noqa: E402
import registro_unico as R  # noqa: E402

SEM, B = 2026, 2000
F = ["F1_cuota", "F2_sin_copa", "F3_mercado_usable", "F4_acuerdo", "F5_prob", "F6_valor", "F7_historial",
     "F8_estilo", "F9_discrepancia", "F10_pinnacle"]
REGLAS = ["F1_cuota", "F2_sin_copa", "F3_mercado_usable"]


def cargar():
    fs = [f for f in glob.glob("sim_semana_1412/2026-12-*/barrido.csv")]
    fs += [f for f in glob.glob("2026-12-2*/**/barrido.csv", recursive=True)] + glob.glob("2026-12-2*/barrido.csv")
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
    for c in F:
        b[c] = b[c].fillna(True).astype(bool) if c in ("F8_estilo", "F9_discrepancia") else b[c].fillna(False).astype(bool)
    return b, len(fs)


def fechas():
    fs = ["../analista-finde/futbol_partidos.csv", "2026-12-26_finde/futbol_partidos_finde.csv",
          "2026-12-28_finde_dia/futbol_partidos_aumentado.csv"]
    d = pd.concat([pd.read_csv(f, low_memory=False, usecols=["fecha", "fixture_id"]) for f in fs if os.path.exists(f)])
    return d.dropna().assign(fixture_id=lambda x: x.fixture_id.astype(int)).drop_duplicates("fixture_id", keep="last") \
        .set_index("fixture_id").fecha


def p_cierre(fid, fecha, m, s):
    f = pd.Timestamp(fecha)
    for dia in (f.strftime("%Y-%m-%d"), (f - pd.Timedelta(days=1)).strftime("%Y-%m-%d")):
        c = R.cierres(dia)
        if c.empty:
            continue
        if m == "Match Winner":
            return R.justa(c, fid, m, s, [x for x in ("Home", "Draw", "Away") if x != s])
        if m == "Double Chance":
            a, b_ = (s.split("/") + [""])[:2]
            ps = [R.justa(c, fid, "Match Winner", x, [y for y in ("Home", "Draw", "Away") if y != x]) for x in (a, b_)]
            return sum(ps) if all(p == p for p in ps) else np.nan
        mm = re.match(r"(Home|Away)\s*([+-]?\d+(?:\.\d+)?)$", s)
        if m == "Asian Handicap" and mm:
            otro = ("Away " if mm.group(1) == "Home" else "Home ") + (f"{-float(mm.group(2)):+g}")
            return R.justa(c, fid, m, s, [otro])
        if s in ("Yes", "No"):
            return R.justa(c, fid, m, s, ["No" if s == "Yes" else "Yes"])
        o = R.otra_punta(s)
        if o:
            return R.justa(c, fid, m, s, [o])
    return np.nan


def variantes(b):
    p_sin = b[["TRK", "MCF", "MCX"]].where(pd.notna(b[["TRK", "MCF", "MCX"]]))
    p_sin.loc[~b.modelo_vota.fillna(True).astype(bool), "TRK"] = np.nan
    b["p_sin"] = p_sin.min(axis=1)
    herr = b[["TRK", "MCF", "MCX", "MKT"]].copy()
    herr.loc[~b.modelo_vota.fillna(True).astype(bool), "TRK"] = np.nan
    n, mn, mx = herr.notna().sum(axis=1), herr.min(axis=1), herr.max(axis=1)
    a4 = (n >= 2) & (mn >= 0.55) & ((mx - mn) <= 0.15)
    a5 = b.p_sin >= 0.55
    a6 = (b.p_sin * b.cuota_b365) >= 1.00
    todos = b[F].all(axis=1)
    v = {"V0_actual": todos}
    for k in ["F4_acuerdo", "F5_prob", "F6_valor", "F7_historial", "F8_estilo", "F9_discrepancia", "F10_pinnacle"]:
        v["D" + k.split("_")[0][1:] + "_sin_" + k.split("_", 1)[1]] = b[[x for x in F if x != k]].all(axis=1)
    v["A4_acuerdo_flojo"] = b[[x for x in F if x != "F4_acuerdo"]].all(axis=1) & a4
    v["A6_valor_sin_casa"] = b[[x for x in F if x not in ("F5_prob", "F6_valor")]].all(axis=1) & a5 & a6
    v["P_pinnacle_principal"] = b[REGLAS + ["F7_historial"]].all(axis=1) & b.PIN.notna() & (b.PIN >= 0.45) & (b.cuota_b365 > 1 / b.PIN)
    v["C_propuesta"] = b[REGLAS + ["F7_historial", "F8_estilo", "F9_discrepancia", "F10_pinnacle"]].all(axis=1) & a4 & a5 & a6
    return v


def finde(f):
    d = pd.Timestamp(f).tz_convert("America/Bogota")
    if d.dayofweek in (5, 6, 0):
        sab = (d - pd.Timedelta(days=(d.dayofweek - 5) % 7)).strftime("%d/%m")
        return f"finde {sab}"
    return "entre semana"


def resumen(g):
    out = dict(picks=len(g), dias=int(g.dia.nunique()))
    out["picks_por_dia"] = round(len(g) / max(out["dias"], 1), 2)
    liq = g[g.resultado.notna()]
    out["con_resultado"] = len(liq)
    if len(liq):
        out["acierto"] = round(float((liq.ganancia > 0).mean()), 3)
        out["unidades"] = round(float(liq.ganancia.sum()), 2)
        out["roi"] = round(float(liq.ganancia.mean()), 3)
        if liq.dia.nunique() >= 2:
            rng = np.random.default_rng(SEM)
            ds = liq.dia.unique()
            gr = {x: liq[liq.dia == x].ganancia.to_numpy() for x in ds}
            v = [np.concatenate([gr[x] for x in rng.choice(ds, len(ds))]).mean() for _ in range(B)]
            out["roi_ic90"] = [round(float(np.percentile(v, 5)), 3), round(float(np.percentile(v, 95)), 3)]
    c = g[g.clv.notna()]
    out["con_cierre"] = len(c)
    if len(c):
        out["clv_medio"] = round(float(c.clv.mean()), 4)
    return out


def main():
    b, nf = cargar()
    fe = fechas()
    b["fecha"] = b.fixture_id.map(fe)
    sinf = int(b.fecha.isna().sum())
    b = b[b.fecha.notna()].copy()
    b["dia"] = pd.to_datetime(b.fecha, utc=True).dt.tz_convert("America/Bogota").dt.strftime("%Y-%m-%d")
    V = variantes(b)
    usar = pd.concat(V, axis=1).any(axis=1)
    t = b[usar].copy()
    liq = L.liquidar(t[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]])
    t["resultado"], t["ganancia"] = liq.resultado.values, liq.ganancia.values
    t["p_close"] = [p_cierre(r.fixture_id, r.fecha, r.mercado_api, str(r.seleccion)) for r in t.itertuples()]
    t["clv"] = t.cuota_b365 * t.p_close - 1
    t["grupo"] = [finde(x) for x in pd.to_datetime(t.fecha, utc=True)]
    out = {"archivos_barrido": nf, "filas_unicas": len(b), "sin_fecha": sinf,
           "dias": sorted(b.dia.unique().tolist()), "variantes": {}}
    filas = []
    for k, m in V.items():
        g = t[m[usar].values]
        r = resumen(g)
        r["por_grupo"] = {gr: resumen(x) for gr, x in g.groupby("grupo")}
        out["variantes"][k] = r
        filas.append(g.assign(variante=k))
    pd.concat(filas)[["variante", "dia", "partido", "apuesta", "cuota_b365", "PIN", "p_cons", "p_sin", "resultado", "ganancia", "clv", "grupo"]] \
        .to_csv("filtros_picks.csv", index=False)
    json.dump(out, open("resultados_filtros.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, r in out["variantes"].items():
        print(f"{k:24s} picks {r['picks']:4d} ({r['picks_por_dia']}/dia) liq {r['con_resultado']:4d} acierto {r.get('acierto','-')} "
              f"u {r.get('unidades','-')} roi {r.get('roi','-')} ic {r.get('roi_ic90','-')} clv {r.get('clv_medio','-')} (n {r['con_cierre']})")


if __name__ == "__main__":
    main()
