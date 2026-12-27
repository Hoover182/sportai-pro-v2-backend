"""PREREGISTRO_listas_diarias.md. Uso: python bt_listas_diarias.py RUTA_TOP3"""
import json, os, sys
import numpy as np, pandas as pd
TOP3 = sys.argv[1]
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "wt-tiros-prereg", "scripts", "analisis_dia"))
import bt_calibracion_rango as BC  # noqa: E402
sys.path.insert(0, AQUI)
for _m in ("bt_filtros", "sim_liquidar", "registro_unico", "historial"):
    sys.modules.pop(_m, None)
import bt_filtros as BF  # noqa: E402  (cambia argv y cwd)
import sim_liquidar as L  # noqa: E402
SIN_MODELO = {"Match Winner", "Double Chance", "Goals Over/Under", "Both Teams Score"}
SEED = 20261227

m = BC.cargar(TOP3)
par = BC.ajustar(m[m.f < BC.CORTE])


def p_sis(r):
    if r.mercado_api in SIN_MODELO:
        return r.PIN
    if pd.isna(r.MOD) or pd.isna(r.trk_grupo):
        return np.nan
    o = par["m3"].get(f"{r.trk_grupo}#{BC.rango(np.array([r.MOD]))[0]}", par["m3_grupo"].get(r.trk_grupo, par["m3_global"]))
    return float(BC.ex(BC.lg(r.MOD) + o))


b, nf = BF.cargar()
fe = BF.fechas(); b["fecha"] = b.fixture_id.map(fe); b = b[b.fecha.notna()].copy()
b["dia"] = pd.to_datetime(b.fecha, utc=True).dt.tz_convert("America/Bogota").dt.strftime("%Y-%m-%d")
b["p_sis"] = [p_sis(r) for r in b.itertuples()]
b = b[b.p_sis.notna() & b.cuota_b365.notna()]
A = b[b.F2_sin_copa & b.F3_mercado_usable & (b.cuota_b365 >= 1.20)].sort_values("p_sis", ascending=False).drop_duplicates("fixture_id")
A = A.groupby("dia", group_keys=False).apply(lambda x: x.head(10))
B = b[b.F2_sin_copa & b.F3_mercado_usable & b.F7_historial & b.cuota_b365.between(1.50, 1.60) & (b.p_sis >= 0.66)] \
    .sort_values("p_sis", ascending=False).drop_duplicates("fixture_id")


def liq(t):
    l = L.liquidar(t[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]])
    t = t.assign(resultado=l.resultado.values, ganancia=l.ganancia.values)
    return t


def ic(t, f):
    rng = np.random.default_rng(SEED); dias = t.dia.unique(); g = {d: x for d, x in t.groupby("dia")}
    bs = []
    for _ in range(2000):
        x = pd.concat([g[d] for d in rng.choice(dias, len(dias))]); bs.append(f(x))
    return [round(float(np.percentile(bs, 5)), 4), round(float(np.percentile(bs, 95)), 4)]


out = {"barridos": nf}
for nom, t in (("A", A), ("B", B)):
    t = liq(t); s = t[t.ganancia.notna() & t.resultado.isin(["GANADA", "PERDIDA", "ACIERTO", "FALLO", "W", "L"]) | t.ganancia.notna()].copy()
    s = s[s.ganancia.notna()]
    s["hit"] = (s.ganancia > 0).astype(float)
    r = dict(picks=len(t), liquidados=len(s), dias=int(t.dia.nunique()), acierto=round(s.hit.mean(), 4), p_media=round(s.p_sis.mean(), 4),
             cuota_media=round(s.cuota_b365.mean(), 3), roi=round(s.ganancia.mean(), 4))
    r["acierto_menos_p_ic90"] = ic(s, lambda x: x.hit.mean() - x.p_sis.mean())
    r["roi_ic90"] = ic(s, lambda x: x.ganancia.mean())
    r["entra"] = bool(r["acierto_menos_p_ic90"][1] >= 0 and (nom == "A" or r["roi_ic90"][1] > 0))
    r["por_mercado"] = {k: dict(n=len(x), acierto=round(x.hit.mean(), 3), p=round(x.p_sis.mean(), 3), roi=round(x.ganancia.mean(), 3))
                        for k, x in s.groupby("mercado_api")}
    out[nom] = r
    t.to_csv(os.path.join(AQUI, f"listas_diarias_{nom}.csv"), index=False)
json.dump(out, open(os.path.join(AQUI, "resultados_listas_diarias.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))
