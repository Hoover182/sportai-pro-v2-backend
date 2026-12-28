"""PREREGISTRO_mas_probables_jugador.md. Uso (desde wt-nba): python scripts/backtest_nba/bt_mas_probables_jugador.py"""
from __future__ import annotations
import json, os, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_jugador as J  # noqa: E402
import forward_odds as FO  # noqa: E402
CORTE = "2026-12-20"
lg = lambda p: np.log(np.clip(p, .01, .99) / (1 - np.clip(p, .01, .99)))

def contexto(d, box, par):
    idx = FO.indice_nombres(box)
    box = box.sort_values("fecha")
    # partidos por equipo (sigla) con fecha, para b2b/descanso, defensa y ritmo del rival
    loc = par.rename(columns={"sigla_local": "equipo", "sigla_visitante": "riv", "puntos_local": "pf", "puntos_visitante": "pc"})
    vis = par.rename(columns={"sigla_visitante": "equipo", "sigla_local": "riv", "puntos_visitante": "pf", "puntos_local": "pc"})
    eqp = pd.concat([loc[["fecha", "equipo", "riv", "pf", "pc"]], vis[["fecha", "equipo", "riv", "pf", "pc"]]]).sort_values("fecha")
    eqp["fecha"] = pd.to_datetime(eqp.fecha)
    pra_perm = box.assign(pra=box.pts + box.reb + box.ast).groupby(["fecha", "rival"]).pra.sum().reset_index()  # lo que el rival permitio
    filas = []
    for r in d.itertuples():
        ids = idx.get(FO.normalizar(r.jugador), set())
        if len(ids) != 1:
            filas.append({}); continue
        pid = next(iter(ids)); f = pd.Timestamp(r.fecha)
        h = box[(box.id_jugador == pid) & (box.fecha < f)].tail(10)
        hoy = box[(box.id_jugador == pid) & (box.fecha.dt.date == f.date())]
        if h.empty or hoy.empty:
            filas.append({}); continue
        eq, riv = hoy.sigla_equipo.iloc[0], hoy.rival.iloc[0]
        prev = eqp[(eqp.equipo == eq) & (eqp.fecha < f)].fecha
        desc = min((f - prev.iloc[-1]).days - 1, 3) if len(prev) else 3
        pr = pra_perm[(pra_perm.rival == riv) & (pra_perm.fecha < f)].tail(15).pra.mean()
        rt = eqp[(eqp.equipo == riv) & (eqp.fecha < f)].tail(15); ritmo = (rt.pf + rt.pc).mean()
        st = J.estadistica(h, r.mercado)
        filas.append(dict(b2b=int(desc == 0), descanso=desc, def_riv=pr, ritmo_riv=ritmo,
                          tend_min=h.minutos.tail(3).mean() - h.minutos.mean(), titular=int(h.titular.iloc[-1]),
                          dist=(r.linea - st.mean()) / max(st.std(), 1.0)))
    c = pd.DataFrame(filas, index=d.index)
    for k in ("def_riv", "ritmo_riv"):
        c[k] = (c[k] - c[k].mean()) / c[k].std()
    return c

def boot(d, a, b, seed=2026):
    rng = np.random.default_rng(seed); g = d.assign(x=(a - d.over) ** 2 - (b - d.over) ** 2).groupby("fecha").x.agg(["sum", "count"])
    s, n = g["sum"].values, g["count"].values; k = len(g)
    bs = [(lambda i: s[i].sum() / n[i].sum())(rng.integers(0, k, k)) for _ in range(2000)]
    return [round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)]

def main():
    d = pd.read_csv(os.path.join(AQUI, "filas_forward_odds.csv"))
    box = J.cargar_jugadores(); box["fecha"] = pd.to_datetime(box.fecha)
    par = pd.read_csv(os.path.join(AQUI, "..", "..", "app", "services", "nba_partidos.csv"), dtype={"game_id": str})
    d = d.join(contexto(d, box, par)).dropna(subset=["dist", "def_riv", "ritmo_riv"]).reset_index(drop=True)
    for m in ("PRA", "P+A", "R+A"):
        d[f"m_{m}"] = (d.mercado == m).astype(int)
    a, v = d[d.fecha <= CORTE], d[d.fecha > CORTE]
    X1 = lambda x: np.c_[lg(x.p_mkt), lg(x.p_mod)]
    CTX = ["b2b", "descanso", "def_riv", "ritmo_riv", "tend_min", "titular", "dist", "m_P+A", "m_R+A"]
    X2 = lambda x: np.c_[X1(x), x[CTX].values]
    mez = LogisticRegression(C=1.0).fit(X1(a), a.over); ctx = LogisticRegression(C=1.0, max_iter=2000).fit(X2(a), a.over)
    P = {"MKT": v.p_mkt.values, "MOD": v.p_mod.values, "MEZ": mez.predict_proba(X1(v))[:, 1], "CTX": ctx.predict_proba(X2(v))[:, 1]}
    y = v.over.values
    out = dict(ajuste=len(a), validacion=len(v), fechas_validacion=sorted(v.fecha.unique().tolist()),
               coef_MEZ=dict(zip(["mkt", "mod"], np.round(mez.coef_[0], 3).tolist())),
               coef_CTX=dict(zip(["mkt", "mod"] + CTX, np.round(ctx.coef_[0], 3).tolist())))
    for k, p in P.items():
        out[k] = dict(brier=round(float(((p - y) ** 2).mean()), 5))
        if k != "MKT":
            out[k]["dif_vs_MKT_ic90"] = boot(v, p, P["MKT"]); out[k]["le_agrega"] = out[k]["dif_vs_MKT_ic90"][1] < 0
    # lista de mas probables: lado con p >= 0,70; cuota del lado ~ 1/p_mkt del lado (mediana sin margen como guia, >= 1,25)
    lista = {}
    for k, p in P.items():
        lado_over = p >= 0.5; pl = np.where(lado_over, p, 1 - p); pm = np.where(lado_over, v.p_mkt, 1 - v.p_mkt)
        ok = (pl >= 0.70) & (1 / pm >= 1.25)
        gano = np.where(lado_over, y, 1 - y)[ok]
        lista[k] = dict(n=int(ok.sum()), prometido=round(float(pl[ok].mean()), 3) if ok.any() else None,
                        acierto=round(float(gano.mean()), 3) if ok.any() else None, fechas=int(v.fecha[ok].nunique()))
    out["lista_mas_probables_validacion"] = lista
    json.dump(out, open(os.path.join(AQUI, "resultados_mas_probables_jugador.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))

if __name__ == "__main__":
    main()
