"""PREREGISTRO_tiros_arco_total.md (enmienda 1): ajusta a y b de la contraccion
p_nueva = expit(a * logit(p) + b) SOLO con la eleccion (pred_loc_2025h2_c1.csv), lineas 7.5/8.5/9.5,
filtros comunes de analizar_tiros.preparar, maxima verosimilitud.

Uso (desde este directorio):
  python ajustar_contraccion_tarco.py --servicios RUTA_MAIN/app/services --csv datos_tiros_eea826c.csv \
      --eleccion pred_loc_2025h2_c1.csv --salida contraccion_tarco.json
"""
import argparse
import json
import os
import sys

import numpy as np
from scipy.optimize import minimize

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import analizar as A  # noqa: E402
import analizar_tiros as T  # noqa: E402

LINEAS = (7.5, 8.5, 9.5)


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--servicios", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--eleccion", nargs="+", required=True)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    A.SERVICES = os.path.abspath(a.servicios)
    sys.path.insert(0, A.SERVICES)
    import data_loader as DL
    DL.CSV_FUTBOL = os.path.abspath(a.csv)
    crudo, _, _ = A.cargar_resultados()
    e_all, n_e = T.preparar(a.eleccion, crudo)
    e_all = e_all[(e_all["n_stats12_local"] >= 5) & (e_all["n_stats12_visitante"] >= 5)]  # texto congelado
    n_e["con_n_stats12_5"] = int(len(e_all))
    e = T.de_serie(e_all, "T-arco")
    x = T.real(e, "T-arco").to_numpy(float)
    L, Y = [], []
    for ln in LINEAS:
        p = e[f"o_T-arco_{ln}"].to_numpy(float)
        ok = ~np.isnan(p)
        L.append(logit(p[ok]))
        Y.append((x[ok] > ln).astype(float))
    L, Y = np.concatenate(L), np.concatenate(Y)

    def nll(th):
        z = th[0] * L + th[1]
        return float(np.sum(np.logaddexp(0, z) - Y * z))

    r = minimize(nll, x0=[1.0, 0.0], method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-8})
    a_, b_ = map(float, r.x)
    base = nll([1.0, 0.0])
    res = {"n_partidos_eleccion": int(len(e)), "n_filas_lineas": int(len(Y)), "filtros": n_e,
           "a": round(a_, 4), "b": round(b_, 4), "logloss_media_sin": round(base / len(Y), 5),
           "logloss_media_con": round(r.fun / len(Y), 5),
           "cierre_si_a_mayor_igual_1": a_ >= 1}
    json.dump(res, open(a.salida, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
