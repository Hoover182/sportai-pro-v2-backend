"""PREREGISTRO_calibracion_rango.md: M0 crudo, M1 TRK (actual), M2 recta en logit por grupo, M3 por (grupo, rango).
Uso: python bt_calibracion_rango.py RUTA_TOP3 [--ajustar-todo]
  sin flag: ajusta con AJUSTE (< 01/12/2026) y evalua en VALIDACION (01/12 al 27/12).
  --ajustar-todo: reajusta el metodo con TODO el historial y escribe calibracion_rango.json (para barrido.py).
"""
import json, os, sys
import numpy as np, pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, ".."))
import filtro_picks as FP  # noqa: E402

SEED, CORTE = 20261227, pd.Timestamp("2026-12-01", tz="UTC")
RANGOS = [0, 0.6, 0.7, 0.8, 0.9, 1.01]
ETQ = ["<60", "60-70", "70-80", "80-90", ">=90"]
K_SHRINK, MIN_RECTA = 50, 150


def lg(p):
    p = np.clip(np.asarray(p, float), 0.02, 0.98); return np.log(p / (1 - p))


def ex(x):
    return 1 / (1 + np.exp(-x))


def rango(p):
    return pd.cut(p, RANGOS, labels=ETQ, right=False).astype(str)


def corr_logit(y, p, it=30):
    """corrimiento o tal que mean(expit(logit p + o)) = mean(y)"""
    l0, o = lg(p), 0.0
    for _ in range(it):
        q = ex(l0 + o); o += (y - q).sum() / max((q * (1 - q)).sum(), 1e-9)
    return float(o)


def recta(y, p, it=50):
    """logistica 1-d: logit p' = a + b logit p (Newton)"""
    x = lg(p); X = np.c_[np.ones_like(x), x]; w = np.array([0.0, 1.0])
    for _ in range(it):
        q = ex(X @ w); g = X.T @ (y - q); H = X.T @ (X * (q * (1 - q))[:, None]) + 1e-6 * np.eye(2)
        w = w + np.linalg.solve(H, g)
    return w.tolist()


def ajustar(a):
    y, p = a.hit.values.astype(float), a.prob.values.astype(float)
    m1 = FP.ajustes(a)                                        # TRK (solo baja al aplicar)
    glob = recta(y, p)
    m2 = {g: recta(x.hit.values.astype(float), x.prob.values) for g, x in a.groupby("grupo") if len(x) >= MIN_RECTA}
    og = corr_logit(y, p)
    m3g, m3 = {}, {}
    for g, x in a.groupby("grupo"):
        n = len(x); m3g[g] = (n / (n + K_SHRINK)) * corr_logit(x.hit.values.astype(float), x.prob.values) + (K_SHRINK / (n + K_SHRINK)) * og
        for r, z in x.groupby("rango"):
            nz = len(z); m3[f"{g}#{r}"] = (nz / (nz + K_SHRINK)) * corr_logit(z.hit.values.astype(float), z.prob.values) + (K_SHRINK / (nz + K_SHRINK)) * m3g[g]
    return dict(m1=m1, m2=m2, m2_global=glob, m3=m3, m3_grupo=m3g, m3_global=og)


def aplicar(par, df, metodo):
    p = df.prob.values.astype(float)
    if metodo == "M0":
        return np.clip(p, 0.02, 0.98)
    if metodo == "M1":
        return np.array([FP.corregir(pp, g, par["m1"]) for pp, g in zip(p, df.grupo)])
    if metodo == "M2":
        ab = np.array([par["m2"].get(g, par["m2_global"]) for g in df.grupo])
        return ex(ab[:, 0] + ab[:, 1] * lg(p))
    o = np.array([par["m3"].get(f"{g}#{r}", par["m3_grupo"].get(g, par["m3_global"])) for g, r in zip(df.grupo, df.rango)])
    return ex(lg(p) + o)


def cargar(ruta):
    m = FP.cargar_top3(ruta)
    m = m[~m.gamma & m.hit.notna()].copy()
    m["prob"] = m.prob.astype(float); m["rango"] = rango(m.prob)
    return m


def boot_dif(df, a, b):
    rng = np.random.default_rng(SEED)
    g = df.assign(d=(a - df.hit) ** 2 - (b - df.hit) ** 2).groupby("fixture_id").d.agg(["sum", "count"])
    s, n = g["sum"].to_numpy(), g["count"].to_numpy(); k = len(g)
    bs = [(lambda i: s[i].sum() / n[i].sum())(rng.integers(0, k, k)) for _ in range(2000)]
    return [round(float(np.percentile(bs, 5)), 5), round(float(np.percentile(bs, 95)), 5)]


def main():
    ruta = sys.argv[1]
    m = cargar(ruta)
    if "--ajustar-todo" in sys.argv:
        par = ajustar(m); par["n"] = len(m); par["hasta"] = str(m.f.max())
        json.dump(par, open(os.path.join(AQUI, "calibracion_rango.json"), "w"), indent=1)
        print("calibracion_rango.json con", len(m), "picks"); return
    a, v = m[m.f < CORTE], m[(m.f >= CORTE)]
    par = ajustar(a)
    out = {"ajuste": len(a), "validacion": len(v)}
    pr = {k: aplicar(par, v, k) for k in ("M0", "M1", "M2", "M3")}
    y = v.hit.values.astype(float)
    for k, q in pr.items():
        q = np.clip(q, 1e-4, 1 - 1e-4)
        out[k] = dict(brier=round(float(((q - y) ** 2).mean()), 5), logloss=round(float(-(y * np.log(q) + (1 - y) * np.log(1 - q)).mean()), 5),
                      media_pred=round(float(q.mean()), 4))
    out["real"] = round(float(y.mean()), 4)
    for k in ("M2", "M3"):
        out[f"{k}-M1_ic90"] = boot_dif(v, pr[k], pr["M1"])
        out[f"{k}_entra"] = bool(out[k]["brier"] < out["M1"]["brier"] and out[f"{k}-M1_ic90"][1] < 0)
    # calibracion por rango en validacion
    tab = []
    for r, idx in v.groupby("rango").groups.items():
        i = v.index.get_indexer(idx)
        tab.append(dict(rango=r, n=len(i), real=round(float(y[i].mean()), 3), **{k: round(float(pr[k][i].mean()), 3) for k in pr}))
    out["por_rango_validacion"] = tab
    grp = []
    for g, idx in v.groupby("grupo").groups.items():
        i = v.index.get_indexer(idx)
        if len(i) >= 100:
            grp.append(dict(grupo=g, n=len(i), real=round(float(y[i].mean()), 3),
                            **{f"brier_{k}": round(float(((pr[k][i] - y[i]) ** 2).mean()), 4) for k in pr}))
    out["grupos_validacion"] = grp
    json.dump(out, open(os.path.join(AQUI, "resultados_calibracion_rango.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: out[k] for k in out if k not in ("grupos_validacion",)}, indent=1, ensure_ascii=False))
    print(pd.DataFrame(grp).to_string())


if __name__ == "__main__":
    main()
