"""PREREGISTRO_lista_A_150_160.md: lista A (cuota Betano 1,50-1,60, p_pick >= 0,70) medida con los barridos 14-28/12.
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
sin_corner = ~b.grupo.str.contains("corner", case=False) & ~b.apuesta.astype(str).str.contains("rner", case=False)
base = b[b.F2_sin_copa & sin_corner & b.cuota_b365.between(1.50, 1.60)].copy()
base = base.assign(**L.liquidar(base[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]])[["resultado", "ganancia"]].reset_index(drop=True).set_axis(base.index))


def lista(t, col="p_pick", umbral=0.70, pin=None):
    t = t[t[col] >= umbral]
    if pin is not None:
        t = t[t.PIN >= pin]
    t = t.sort_values(col, ascending=False).drop_duplicates("fixture_id")
    return t.groupby("dia", group_keys=False).apply(lambda x: x.head(10))


def ic(t, fn):
    rng = np.random.default_rng(SEED); dias = t.dia.unique(); g = {d: x for d, x in t.groupby("dia")}
    bs = [fn(pd.concat([g[d] for d in rng.choice(dias, len(dias))])) for _ in range(2000)]
    return [round(float(np.percentile(bs, 5)), 4), round(float(np.percentile(bs, 95)), 4)]


def medir(t, col="p_pick"):
    s = t[t.resultado.isin([0, 1])].copy()
    if s.empty:
        return dict(picks=len(t), liquidados=0)
    s["hit"] = s.resultado.astype(float)
    r = dict(picks=len(t), liquidados=len(s), dias=int(s.dia.nunique()), acierto=round(s.hit.mean(), 4), prometido=round(s[col].mean(), 4),
             pinnacle_justo=round(s.PIN.mean(), 4), cuota_media=round(s.cuota_b365.mean(), 3), roi=round(s.ganancia.mean(), 4))
    if s.dia.nunique() >= 3:
        r["acierto_menos_prometido_ic90"] = ic(s, lambda x: x.hit.mean() - x[col].mean())
        r["roi_ic90"] = ic(s, lambda x: x.ganancia.mean())
    r["por_grupo"] = {g: dict(n=len(x), acierto=round(x.hit.mean(), 3), prometido=round(x[col].mean(), 3), pin=round(x.PIN.mean(), 3))
                      for g, x in s.groupby("grupo")}
    return r


out = {"barridos": nf, "base_1_50_1_60_sin_corners_copas": medir(base.assign(p_pick=base.p_pick))}
A = lista(base)
out["A_principal_p070"] = medir(A)
out["var_p066"] = medir(lista(base, umbral=0.66))
out["var_p075"] = medir(lista(base, umbral=0.75))
out["var_sin_tope_historial_p070"] = medir(lista(base, col="p_modelo"), col="p_modelo")
out["var_p070_y_pinnacle_062"] = medir(lista(base, pin=0.62))
out["por_tramo_base"] = {t: dict(n=int(x.resultado.isin([0, 1]).sum()), acierto=round(x[x.resultado.isin([0, 1])].resultado.astype(float).mean(), 3),
                                 prometido=round(x[x.resultado.isin([0, 1])].p_pick.mean(), 3))
                         for t, x in base.groupby(base.p_pick.map(tramo))}
A.to_csv(os.path.join(AQUI, "lista_A_150_160_historial.csv"), index=False,
         columns=["dia", "hora", "liga", "partido", "fixture_id", "apuesta", "grupo", "MOD", "p_modelo", "p_pick", "PIN", "cuota_b365", "resultado", "ganancia"])
json.dump(out, open(os.path.join(AQUI, "resultados_lista_A_150_160.json"), "w"), indent=1, ensure_ascii=False)
print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "por_grupo"} if isinstance(v, dict) else v for k, v in out.items()}, indent=1, ensure_ascii=False))
