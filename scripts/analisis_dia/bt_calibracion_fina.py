"""PREREGISTRO_calibracion_fina.md: F1 linea, F2 local/visitante, F3 mercado, encima de M3s. Uso: python bt_calibracion_fina.py RUTA_TOP3"""
import json, os, sys
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import bt_calibracion_rango as BC, bt_calibracion_suave as S  # noqa: E402
MIN = 30
def segundo(a, qa, clave, v, qv):
    o = {}
    for k, idx in a.groupby(clave).groups.items():
        i = a.index.get_indexer(idx)
        if len(i) >= MIN: o[k] = S.corr_suave(a.hit.values[i].astype(float), qa[i])
    return BC.ex(BC.lg(qv) + np.array([o.get(k, 0.0) for k in v[clave]])), o
def mercado(a, qa, v, qv):
    out = qv.copy(); usados = []
    for g, idx in a[a.cuota > 1].groupby("grupo").groups.items():
        i = a.index.get_indexer(idx)
        if len(i) < 150: continue
        X = np.c_[BC.lg(qa[i]), BC.lg(np.clip(1 / a.cuota.values[i], .02, .98))]
        lr = LogisticRegression(C=1.0).fit(X, a.hit.values[i].astype(int))
        j = np.where((v.grupo.values == g) & (v.cuota.values > 1))[0]
        if len(j): out[j] = lr.predict_proba(np.c_[BC.lg(qv[j]), BC.lg(np.clip(1 / v.cuota.values[j], .02, .98))])[:, 1]
        usados.append(dict(grupo=g, n=len(i), coef_modelo=round(float(lr.coef_[0][0]), 3), coef_cuota=round(float(lr.coef_[0][1]), 3)))
    return out, usados
def main(corte=None, fin=None, salida="resultados_calibracion_fina.json"):
    m = BC.cargar(sys.argv[1]).reset_index(drop=True)
    m["linea_k"] = m.grupo + "|" + m.linea.astype(str); m["amb_k"] = m.grupo + "|" + m.ambito.astype(str)
    c = corte or BC.CORTE; v = m[(m.f >= c) & ((m.f < fin) if fin is not None else True)].reset_index(drop=True); a = m[m.f < c].reset_index(drop=True)
    par = S.ajustar_suave(a)
    qa, qv = BC.aplicar(par, a, "M3"), BC.aplicar(par, v, "M3")
    y = v.hit.values.astype(float)
    q = {"M3s": qv}
    q["F1_linea"], _ = segundo(a, qa, "linea_k", v, qv)
    q["F2_local_visit"], _ = segundo(a, qa, "amb_k", v, qv)
    q["F3_mercado"], usados = mercado(a, qa, v, qv)
    out = {"ajuste": len(a), "validacion": len(v), "real": round(float(y.mean()), 4)}
    for k, z in q.items():
        out[k] = dict(brier=S.brier(z, y), media=round(float(z.mean()), 4))
        if k != "M3s": out[k]["dif_vs_M3s_ic90"] = BC.boot_dif(v, z, qv)
    out["F3_grupos"] = usados
    MAR = ["goles_ou|total|under", "tarjetas_ou|total|over", "corners_ou|equipo|over", "atajadas_ou|equipo|under", "doble_oportunidad_x2|total|", "atajadas_ou|equipo|over", "goles_ou|equipo|under"]
    tab = []
    for g in MAR:
        for r in ["70-80", "80-90", ">=90"]:
            i = np.where((v.grupo == g) & (v.rango == r))[0]
            if len(i) < 5: continue
            tab.append(dict(grupo=g, tramo=r, n=len(i), crudo=round(float(v.prob.values[i].mean()), 3), real=round(float(y[i].mean()), 3), **{k: round(float(z[i].mean()), 3) for k, z in q.items()}))
    out["grupos_marcados"] = tab
    json.dump(out, open(os.path.join(AQUI, salida), "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: x for k, x in out.items() if k != "grupos_marcados"}, indent=1, ensure_ascii=False))
    pd.set_option("display.width", 250); print(pd.DataFrame(tab).to_string(index=False))
if __name__ == "__main__":
    if "--noviembre" in sys.argv: main(pd.Timestamp("2026-11-01", tz="UTC"), pd.Timestamp("2026-12-01", tz="UTC"), "resultados_calibracion_fina_B_nov.json")
    else: main()
