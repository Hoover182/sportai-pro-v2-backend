"""(base copiada de bt_lista_A_150_160.py) PREREGISTRO_calibracion_barridos.md: lista A (cuota Betano 1,50-1,60, p_pick >= 0,70) medida con los barridos 14-28/12.
Uso: python bt_lista_A_150_160.py -> resultados_lista_A_150_160.json, lista_A_150_160_historial.csv"""
import json, os, re, sys
import numpy as np, pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import bt_filtros as BF  # noqa: E402  (cambia argv y cwd)
import sim_liquidar as L  # noqa: E402
SEED = 20261228
M3 = json.load(open(os.path.join(AQUI, "calibracion_rango.json")))
T3 = pd.read_csv(os.path.join(AQUI, "bloque_2812", "calib_top3_desde_sep.csv"))
T3N = {(g, t): n for g, t, n in zip(T3.grupo, T3.tramo, T3.n)}
cal = pd.read_csv(os.path.join(AQUI, "calib_historial_mercados.csv")).set_index(["grupo", "tramo"])
ET = ["<60", "60-70", "70-80", "80-90", ">=90"]
tramo = lambda p: ET[int(np.searchsorted([.6, .7, .8, .9], p, side="right"))]


def cal_m3(p, g):
    if pd.isna(p) or not isinstance(g, str):
        return np.nan
    o = M3["m3"].get(f"{g}#{tramo(p)}", M3["m3_grupo"].get(g, M3["m3_global"]))
    q = min(max(p, 0.02), 0.98)
    return float(1 / (1 + np.exp(-(np.log(q / (1 - q)) + o))))


b, nf = BF.cargar()
fe = BF.fechas(); b["fecha"] = b.fixture_id.map(fe); b = b[b.fecha.notna() & b.MOD.notna()].copy()
b["dia"] = pd.to_datetime(b.fecha, utc=True).dt.tz_convert("America/Bogota").dt.strftime("%Y-%m-%d")
# p_pick como picks_probables (M3s recalculado sobre MOD en todos los barridos, para que los viejos usen la misma calibracion)
b["sentido"] = np.where(b.seleccion.astype(str).str.startswith("Under"), "menos", np.where(b.seleccion.astype(str).str.startswith("Over"), "mas", ""))
b["grupo"] = (b.HIS.fillna(b.clase).astype(str) + " " + b.sentido).str.strip()
m = b.mercado_api == "Asian Handicap"
ln = b.loc[m, "apuesta"].str.extract(r"([+-]?[\d.]+)$")[0].astype(float)
b.loc[m, "grupo"] = np.where(ln >= 2, "handicap +2 o mas", np.where(ln > 0, "handicap +0,5 a +1,5", "handicap 0 o menos (favorito)"))
b["p_modelo"] = [cal_m3(p, g) for p, g in zip(b.MOD, b.trk_grupo)]
b["p_modelo"] = b.p_modelo.fillna(b.MOD)
b["tramo"] = [tramo(p) for p in b.p_modelo]
k = list(zip(b.grupo, b.tramo))
b["hist_real"] = [cal.loc[x].real if x in cal.index else np.nan for x in k]
b["hist_n"] = [int(cal.loc[x].n) if x in cal.index else 0 for x in k]
b.loc[[T3N.get((g, t), 0) >= 30 if isinstance(g, str) else False for g, t in zip(b.trk_grupo, b.tramo)], "hist_n"] = 0
b.loc[b.tramo == "<60", "hist_n"] = 0
b["p_pick"] = np.where(b.hist_n >= 10, np.minimum(b.p_modelo, b.hist_real), b.p_modelo)


def _fam(ap):
    mm = re.match(r"^(Handicap: .+?) ([+-]?[\d.]+)$", ap)
    if mm:
        return mm.group(1), float(mm.group(2)), 1
    mm = re.match(r"^(.+): (mas|menos) de ([\d.]+)(.*)$", ap)
    if mm:
        return mm.group(1) + mm.group(2) + mm.group(4), float(mm.group(3)), (1 if mm.group(2) == "menos" else -1)
    return None, np.nan, 0


f = [_fam(str(a)) for a in b.apuesta]
b["_fam"], b["_lin"], b["_dir"] = [z[0] for z in f], [z[1] for z in f], [z[2] for z in f]
for (fid, fam), g in b[b._fam.notna()].groupby(["fixture_id", "_fam"]):
    g = g.sort_values("_lin", ascending=(g._dir.iloc[0] == -1))
    b.loc[g.index, "p_pick"] = g.p_pick.cummin().values

b = b[b.F2_sin_copa & b.p_pick.notna()].copy()
b = b.assign(**L.liquidar(b[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]])[["resultado", "ganancia"]].reset_index(drop=True).set_axis(b.index))
b = b[b.resultado.isin([0, 1])].copy(); b["y"] = b.resultado.astype(float)
CORTE = "2026-12-21"; aj, va = b[b.dia <= CORTE], b[b.dia > CORTE]
lg = lambda p: np.log(np.clip(p, .02, .98) / (1 - np.clip(p, .02, .98))); ex = lambda z: 1 / (1 + np.exp(-z))
def fam(g):
    g = str(g).lower()
    return ("corners" if "corner" in g else "goles_equipo" if ("goles_equipo" in g or "equipo_marca" in g) else "goles" if "goles" in g
            else "tarjetas" if "tarjeta" in g else "ambos" if "ambos" in g else "resultado")
b["fam"] = b.grupo.map(fam); aj, va = b[b.dia <= CORTE], b[b.dia > CORTE]
if os.environ.get("VOLCAR"):
    b.to_csv(os.environ["VOLCAR"], index=False); sys.exit(0)
def logit_fit(X, y, it=50):
    X = np.column_stack([X, np.ones(len(X))]); w = np.zeros(X.shape[1])
    for _ in range(it):
        p = ex(X @ w); H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-6 * np.eye(len(w)); w += np.linalg.solve(H, X.T @ (y - p))
    return w
# B1
off = {g: float(np.log((x.y.sum() + 20 * x.p_pick.mean()) / (len(x) - x.y.sum() + 20 * (1 - x.p_pick.mean()))) - lg(x.p_pick.mean()))
       for g, x in aj.groupby("grupo")}
def B1(t): return ex(lg(t.p_pick) + t.grupo.map(off).fillna(0))
# B2 / B3
cp = aj[aj.PIN.notna()]
wg = logit_fit(np.column_stack([lg(cp.p_pick), lg(cp.PIN)]), cp.y.values)
wf = {f: logit_fit(np.column_stack([lg(x.p_pick), lg(x.PIN)]), x.y.values) for f, x in cp.groupby("fam") if len(x) >= 150}
def B2(t, porfam=False):
    out = t.p_pick.copy(); m = t.PIN.notna()
    for i in t[m].index:
        w = wf.get(t.at[i, "fam"], wg) if porfam else wg
        out[i] = ex(w[0] * lg(t.at[i, "p_pick"]) + w[1] * lg(t.at[i, "PIN"]) + w[2])
    return out
va = va.assign(B0=va.p_pick, B1=B1(va), B2=B2(va), B3=B2(va, True))
def ic(t, fn):
    rng = np.random.default_rng(SEED); dias = t.dia.unique(); g = {d: x for d, x in t.groupby("dia")}
    bs = [fn(pd.concat([g[d] for d in rng.choice(dias, len(dias))])) for _ in range(2000)]
    return [round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)]
br = lambda t, c: float(((t[c] - t.y) ** 2).mean())
out = {"barridos": nf, "lineas_ajuste": len(aj), "lineas_validacion": len(va), "dias_validacion": int(va.dia.nunique()),
       "con_pinnacle_validacion": int(va.PIN.notna().sum()), "coef_B2_modelo_pinnacle_const": [round(x, 3) for x in wg],
       "coef_B3": {f: [round(x, 3) for x in w] for f, w in wf.items()}, "brier": {c: round(br(va, c), 5) for c in ("B0", "B1", "B2", "B3")}}
out["dif_vs_B0_ic90"] = {c: ic(va, lambda x, c=c: br(x, c) - br(x, "B0")) for c in ("B1", "B2", "B3")}
entran = [c for c in ("B1", "B2", "B3") if out["dif_vs_B0_ic90"][c][1] < 0]
if entran:
    mejor = min(entran, key=lambda c: out["brier"][c])
    simples = [c for c in entran if out["brier"][c] - out["brier"][mejor] < 0.0005]
    out["entra"] = simples[0]
else:
    out["entra"] = None
out["solo_con_pinnacle_brier"] = {c: round(br(va[va.PIN.notna()], c), 5) for c in ("B0", "B1", "B2", "B3")}
out["solo_con_pinnacle_pinnacle_solo"] = round(float(((va[va.PIN.notna()].PIN - va[va.PIN.notna()].y) ** 2).mean()), 5)
ET2 = lambda p: tramo(p)
out["tramos_validacion"] = {c: {t: dict(n=len(x), prometido=round(x[c].mean(), 3), real=round(x.y.mean(), 3))
                                for t, x in va.groupby(va[c].map(ET2))} for c in ("B0", "B2", "B3")}
out["por_familia_brier"] = {f: dict(n=len(x), **{c: round(br(x, c), 4) for c in ("B0", "B1", "B2", "B3")}) for f, x in va.groupby("fam")}
la = va[va.cuota_b365.between(1.5, 1.6) & (va.fam != "corners")]
out["lista_A_validacion"] = {c: (lambda s: dict(n=len(s), acierto=round(s.y.mean(), 3) if len(s) else None, prometido=round(s[c].mean(), 3) if len(s) else None))(
    la[la[c] >= .70].sort_values(c, ascending=False).drop_duplicates("fixture_id")) for c in ("B0", "B1", "B2", "B3")}
json.dump(out, open(os.path.join(AQUI, "resultados_calibracion_barridos.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))
