"""PREREGISTRO_desacuerdo_herramientas.md (29/12): actual vs (a) la mas baja >= 65 %, (b) linea donde coinciden, (c) saltar.
Solo lee los barrido.csv guardados (no reescribe nada de los dias). Uso: python bt_desacuerdo.py"""
import glob, json, os, sys
import numpy as np, pandas as pd
sys.argv = sys.argv[:1] + ["."]
import sim_liquidar as L  # noqa: E402
AQUI = os.path.dirname(os.path.abspath(__file__))
M3 = json.load(open(os.path.join(AQUI, "calibracion_rango.json")))
B2 = json.load(open(os.path.join(AQUI, "calibracion_barridos.json")))
CAL = pd.read_csv(os.path.join(AQUI, "calib_historial_mercados.csv")).set_index(["grupo", "tramo"])
T3 = pd.read_csv(os.path.join(AQUI, "bloque_2812", "calib_top3_desde_sep.csv"))
T3N = {(g, t): n for g, t, n in zip(T3.grupo, T3.tramo, T3.n)}
ET = ["<60", "60-70", "70-80", "80-90", ">=90"]
lg = lambda p: np.log(np.clip(p, .02, .98) / (1 - np.clip(p, .02, .98)))  # noqa: E731
tramo = lambda p: ET[int(np.searchsorted([.6, .7, .8, .9], p, side="right"))]  # noqa: E731
SEM = 20261229


def cal_m3(p, g):
    if pd.isna(p) or not isinstance(g, str):
        return np.nan
    o = M3["m3"].get(f"{g}#{tramo(p)}", M3["m3_grupo"].get(g, M3["m3_global"]))
    return float(1 / (1 + np.exp(-(lg(p) + o))))


# Enmienda 1: codigo del dossier -> (mercado_api, seleccion del lado "si"/over, seleccion contraria o None)
MAPA = {"1": ("Match Winner", "Home", None), "X": ("Match Winner", "Draw", None), "2": ("Match Winner", "Away", None),
        "1X": ("Double Chance", "Home/Draw", None), "X2": ("Double Chance", "Draw/Away", None),
        "+1.5": ("Goals Over/Under", "Over 1.5", "Under 1.5"), "+2.5": ("Goals Over/Under", "Over 2.5", "Under 2.5"),
        "+3.5": ("Goals Over/Under", "Over 3.5", "Under 3.5"), "BTTS": ("Both Teams Score", "Yes", "No"),
        "L+0.5": ("Total - Home", "Over 0.5", "Under 0.5"), "L+1.5": ("Total - Home", "Over 1.5", "Under 1.5"),
        "V+0.5": ("Total - Away", "Over 0.5", "Under 0.5"), "V+1.5": ("Total - Away", "Over 1.5", "Under 1.5")}


def mc_dossier(b, ruta):
    if not os.path.exists(ruta):
        return b
    d = pd.read_csv(ruta)
    filas = []
    for r in d.itertuples():
        m = MAPA.get(str(r.mercado))
        if not m:
            continue
        filas.append((r.fixture_id, m[0], m[1], r.mcf, r.mcx))
        if m[2]:
            filas.append((r.fixture_id, m[0], m[2], 1 - r.mcf if pd.notna(r.mcf) else np.nan, 1 - r.mcx if pd.notna(r.mcx) else np.nan))
    x = pd.DataFrame(filas, columns=["fixture_id", "mercado_api", "seleccion", "_mcf", "_mcx"]).drop_duplicates(["fixture_id", "mercado_api", "seleccion"])
    b = b.merge(x, on=["fixture_id", "mercado_api", "seleccion"], how="left")
    b["MC_del_dossier"] = b.MCF.isna() & b._mcf.notna()
    b["MCF"], b["MCX"] = b.MCF.fillna(b._mcf), b.MCX.fillna(b._mcx)
    return b.drop(columns=["_mcf", "_mcx"])


def cargar():
    fs = sorted(glob.glob(os.path.join(AQUI, "2026-12-*", "*", "barrido.csv")))
    vistos, partes = set(), []
    for f in fs:
        d = os.path.dirname(f)
        b = pd.read_csv(f, low_memory=False)
        if not {"MOD", "MCF", "MCX", "mercado_api", "seleccion", "fixture_id"} <= set(b.columns):
            continue
        b = b[~b.fixture_id.isin(vistos)]
        vistos |= set(b.fixture_id)
        pp = pd.read_csv(os.path.join(d, "dom_partidos.csv"))[["fixture_id", "fecha"]].drop_duplicates("fixture_id")
        b = mc_dossier(b, os.path.join(d, "dossier_tabla.csv"))
        partes.append(b.merge(pp, on="fixture_id", how="left").assign(carpeta=os.path.relpath(d, AQUI)))
    return pd.concat(partes, ignore_index=True)


def p_pick(b):
    b = b.copy()
    sent = np.where(b.seleccion.astype(str).str.startswith("Under"), "menos", np.where(b.seleccion.astype(str).str.startswith("Over"), "mas", ""))
    b["grupo"] = (b.HIS.fillna(b.clase).astype(str) + " " + sent).str.strip()
    m = b.mercado_api == "Asian Handicap"
    ln = b.loc[m, "apuesta"].astype(str).str.extract(r"([+-]?[\d.]+)$")[0].astype(float)
    b.loc[m, "grupo"] = np.where(ln >= 2, "handicap +2 o mas", np.where(ln > 0, "handicap +0,5 a +1,5", "handicap 0 o menos (favorito)"))
    pm = b.TRK.copy()
    sin = pm.isna() & b.trk_grupo.notna()
    pm[sin] = [cal_m3(p, g) for p, g in zip(b.MOD[sin], b.trk_grupo[sin])]
    pm = pm.fillna(b.MOD)
    tr = [tramo(p) for p in pm]
    hr = np.array([CAL.loc[(g, t)].real if (g, t) in CAL.index else np.nan for g, t in zip(b.grupo, tr)])
    hn = np.array([CAL.loc[(g, t)].n if (g, t) in CAL.index else 0 for g, t in zip(b.grupo, tr)], float)
    t3 = np.array([T3N.get((g, t), 0) if isinstance(g, str) else 0 for g, t in zip(b.trk_grupo, tr)])
    hn[(t3 >= 30) | (np.array(tr) == "<60")] = 0
    pk = np.where(hn >= 10, np.minimum(pm, hr), pm)
    pin = pd.to_numeric(b.PIN, errors="coerce")
    b["p_pick"] = np.where(pin.notna(), 1 / (1 + np.exp(-(B2["a"] * lg(pk) + B2["b"] * lg(pin.fillna(.5)) + B2["c"]))), pk)
    return b


def resumen(t, rng, etq):
    if t.empty:
        return dict(picks=0)
    pr, y = t.prom.to_numpy(float), t.y.to_numpy(float)
    d = y - pr
    bs = [rng.choice(d, len(d)).mean() for _ in range(2000)]
    r = dict(picks=int(len(t)), prometido=round(float(pr.mean()) * 100, 1), real=round(float(y.mean()) * 100, 1),
             real_menos_prometido=round(float(d.mean()) * 100, 1), ic90=[round(float(np.percentile(bs, 5)) * 100, 1), round(float(np.percentile(bs, 95)) * 100, 1)],
             brier=round(float(((pr - y) ** 2).mean()), 4), cuota_media=round(float(t.cuota_b365.mean()), 2))
    print(etq, r, flush=True)
    return r


def main():
    b = p_pick(cargar())
    b = b[b.MOD.notna() & (b.cuota_b365 >= 1.25) & b.F2_sin_copa.fillna(True).astype(bool)
          & ~b.HIS.astype(str).str.match(r"^(corners|tarjetas)") & ~b.clase.astype(str).str.contains("corner|tarjeta", case=False)
          & b.p_pick.notna()].copy()
    mc = b[["MCF", "MCX"]].notna().any(axis=1)
    b["con_mc"] = mc
    b["desac"] = (np.fmax((b.MOD - b.MCF).abs().fillna(0), (b.MOD - b.MCX).abs().fillna(0)) > 0.10)
    print("candidatas", len(b), "partidos", b.fixture_id.nunique(), "con MC", int(mc.sum()), "con desacuerdo", int(b.desac.sum()))
    # liquidar todas las candidatas de una vez
    r = L.liquidar(b[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]].reset_index(drop=True))
    b = b.reset_index(drop=True)
    b["y"] = pd.to_numeric(r.resultado, errors="coerce").to_numpy()
    b = b[b.y.isin([0, 1])].copy()   # devoluciones fuera
    print("liquidadas", len(b), "partidos", b.fixture_id.nunique())
    herr = b[["p_pick", "MOD", "MCF", "MCX", "PIN"]].apply(pd.to_numeric, errors="coerce")
    b["p_baja"] = herr.min(axis=1)

    act = b.sort_values("p_pick", ascending=False).drop_duplicates("fixture_id").assign(prom=lambda t: t.p_pick)
    flag = set(act[act.desac].fixture_id)
    a = b.assign(sc=np.where(b.desac, b.p_baja, b.p_pick))
    a = a[~a.desac | (a.p_baja >= 0.65)].sort_values("sc", ascending=False).drop_duplicates("fixture_id").assign(prom=lambda t: t.sc)
    alt = b[b.con_mc & ~b.desac].sort_values("p_pick", ascending=False).drop_duplicates("fixture_id")
    bb = pd.concat([act[~act.fixture_id.isin(flag)], alt[alt.fixture_id.isin(flag)]]).assign(prom=lambda t: t.p_pick)
    c = act[~act.fixture_id.isin(flag)]
    rng = np.random.default_rng(SEM)
    res = dict(partidos=int(act.fixture_id.nunique()), partidos_con_desacuerdo=int(len(flag)), carpetas=sorted(b.carpeta.unique().tolist()))
    for k, t in (("actual", act), ("a_mas_baja_65", a), ("b_linea_que_coincide", bb), ("c_saltar", c)):
        res[k] = dict(todo=resumen(t, rng, k), en_partidos_con_desacuerdo=resumen(t[t.fixture_id.isin(flag)], rng, k + " [desac]"))
    ok = {k: v["todo"] for k, v in res.items() if isinstance(v, dict) and "todo" in v and v["todo"].get("picks")}
    cand = {k: v for k, v in ok.items() if v["real"] >= v["prometido"] - 3}
    if len(flag) < 30:
        res["ganador"] = f"sin decidir: {len(flag)} partidos con desacuerdo (< 30)"
    elif not cand:
        res["ganador"] = "ninguna cumple real >= prometido - 3"
    else:
        top = max(v["real"] for v in cand.values())
        cerca = {k: v for k, v in cand.items() if top - v["real"] < 1}
        res["ganador"] = max(cerca, key=lambda k: cerca[k]["picks"])
    print("GANADOR:", res["ganador"])
    for k in ("actual", "a_mas_baja_65", "b_linea_que_coincide", "c_saltar"):
        t = {"actual": act, "a_mas_baja_65": a, "b_linea_que_coincide": bb, "c_saltar": c}[k]
        t[t.fixture_id.isin(flag)][["carpeta", "partido", "apuesta", "MOD", "MCF", "MCX", "PIN", "p_pick", "prom", "cuota_b365", "y"]].to_csv(
            os.path.join(AQUI, "bloque_2912_desacuerdo", f"desac_{k}.csv"), index=False)
    json.dump(res, open(os.path.join(AQUI, "bloque_2912_desacuerdo", "resultados_desacuerdo.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    os.makedirs(os.path.join(AQUI, "bloque_2912_desacuerdo"), exist_ok=True)
    main()
