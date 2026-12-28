"""Arreglo 28/12 de M3 (calibracion por grupo y rango): con tramos chicos que salen 100 % o 0 %, corr_logit se dispara
(ej. goles_ou|equipo|over#>=90 +5,05 con 13 casos; resultado_local#70-80 +4,36 con 11; corners equipo under >=90 +1,60 con 4:
Arsenal menos de 8,5 corners 91 % -> 98 %, fallo con 9 corners el 27/12).
M3s = M3 con A=5 casos ficticios al nivel que promete el modelo en cada ajuste (objetivo = (sum y + A*mean p)/(n + A)).
Compara M3 vs M3s en la misma particion del PREREGISTRO_calibracion_rango.md (ajuste < 01/12, validacion 01/12-27/12).
Uso: python bt_calibracion_suave.py RUTA_TOP3 [--escribir]  (--escribir: calibracion_rango.json con M3s y TODO el historial)"""
import json, os, sys
import numpy as np, pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
import bt_calibracion_rango as BC  # noqa: E402
A = 5.0
def corr_suave(y, p, it=60):
    l0, o = BC.lg(p), 0.0
    obj = (y.sum() + A * BC.ex(l0).mean()) / (len(y) + A)
    for _ in range(it):
        q = BC.ex(l0 + o); o += (obj - q.mean()) * len(q) / max((q * (1 - q)).sum(), 1e-9)
    return float(o)
def ajustar_suave(a):
    viejo = BC.corr_logit
    BC.corr_logit = corr_suave
    try:
        return BC.ajustar(a)
    finally:
        BC.corr_logit = viejo
def brier(q, y):
    return round(float(((q - y) ** 2).mean()), 5)
def main():
    m = BC.cargar(sys.argv[1])
    if "--escribir" in sys.argv:
        par = ajustar_suave(m); par["n"] = len(m); par["hasta"] = str(m.f.max()); par["metodo"] = f"M3s (A={A:g}), 28/12"
        json.dump(par, open(os.path.join(AQUI, "calibracion_rango.json"), "w"), indent=1)
        ext = sorted(par["m3"].items(), key=lambda kv: -abs(kv[1]))[:8]
        print("calibracion_rango.json M3s con", len(m), "picks; corrimientos mas grandes:", [(k, round(v, 2)) for k, v in ext]); return
    a, v = m[m.f < BC.CORTE], m[m.f >= BC.CORTE]
    p3, p3s = BC.ajustar(a), ajustar_suave(a)
    y = v.hit.values.astype(float)
    q = {"M1": BC.aplicar(p3, v, "M1"), "M3": BC.aplicar(p3, v, "M3"), "M3s": BC.aplicar(p3s, v, "M3")}
    out = {"ajuste": len(a), "validacion": len(v), "real": round(float(y.mean()), 4)}
    for k, z in q.items():
        out[k] = dict(brier=brier(z, y), media=round(float(z.mean()), 4))
    out["M3s-M3_ic90"] = BC.boot_dif(v, q["M3s"], q["M3"])
    out["M3s-M1_ic90"] = BC.boot_dif(v, q["M3s"], q["M1"])
    tab = []
    for r, idx in v.groupby("rango").groups.items():
        i = v.index.get_indexer(idx)
        tab.append(dict(rango=r, n=len(i), real=round(float(y[i].mean()), 3), **{k: round(float(z[i].mean()), 3) for k, z in q.items()}))
    out["por_rango"] = tab
    ext = lambda par: {k: round(x, 2) for k, x in par["m3"].items() if abs(x) > 1}
    out["corrimientos_mayores_a_1_M3"], out["corrimientos_mayores_a_1_M3s"] = ext(p3), ext(p3s)
    json.dump(out, open(os.path.join(AQUI, "resultados_calibracion_suave.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))
if __name__ == "__main__":
    main()
