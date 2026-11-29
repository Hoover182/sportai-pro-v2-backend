"""Harness de la parte B de PREREGISTRO_sesgos_vs_mercado.md (enmienda 2).

Guarda por partido la media final de tarjetas del total y el k de tarjetas
(lo que produccion usa para muestrear el O/U), con la maquinaria de
harness_tiros.py (reloj en inicio - 1 h, datos anteriores).

Uso desde backend/:
  python scripts/backtest_futbol/harness_tarjetas.py --servicios RUTA/app/services \
      --csv datos_tiros_eea826c.csv --ids-archivo ids_tj.txt --salida pred_tj.jsonl
  ... --verificar 30 (con un CSV con partidos proximos)
"""
import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import harness as H  # noqa: E402
import harness_tiros as HT  # noqa: E402

_CAP = {}
_iniciar_tiros = HT._iniciar


def _iniciar():
    _iniciar_tiros()
    FS = H._G["FS"]
    ospf, osim = FS.simular_partido_futbol, FS.simular

    def spf(*a, **kw):
        _CAP["k_tarjetas"] = kw.get("k_tarjetas")
        return ospf(*a, **kw)

    def sim(*a, **kw):
        r = osim(*a, **kw)
        if r is not None and r[0] is not None:
            s = r[0]
            _CAP["tj_media"] = s.get("tarjetas_totales_proj")
            _CAP["tj_o45_prod"] = ((s.get("tarjetas_ou") or {}).get(4.5) or {}).get("over")
        return r

    FS.simular_partido_futbol, FS.simular = spf, sim


HT._iniciar = _iniciar


def correr(fid):
    _CAP.clear()
    out = H.correr_partido(fid)
    out.update(_CAP)
    return out


def _iniciar_pool():
    H.SERVICES = os.environ["SERVICIOS_TIROS"]
    _iniciar()


def verificar(n):
    """Media y k capturados -> O/U 4.5 exacto contra el de produccion."""
    import pandas as pd
    from scipy.stats import nbinom
    _iniciar()
    v = H._G["validas"]
    t = v["fecha"].dt.tz_convert("UTC")
    ahora = pd.Timestamp.now(tz="UTC").floor("s")
    ns = v[(v["estado"] == "NS") & (t > ahora)].sort_values("fecha").head(n * 3)
    FS = H._G["FS"]
    H._AHORA = ahora
    df_cut = v[(v["fecha"] < ahora) | (v["estado"] == "NS")]
    dif, nn = [], 0
    for _, f in ns.iterrows():
        _CAP.clear()
        H._limpiar_caches()
        FS.simular(df_cut, f["equipo_local"], f["equipo_visitante"])
        m, k, p = _CAP.get("tj_media"), _CAP.get("k_tarjetas"), _CAP.get("tj_o45_prod")
        if m is None or k is None or p is None:
            continue
        kk = max(float(k), 0.5)
        exacto = 1 - nbinom.cdf(4, kk, kk / (kk + max(m, 0.1)))
        dif.append(abs(exacto - p))
        nn += 1
        if nn >= n:
            break
    return nn, max(dif) if dif else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--servicios", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--ids-archivo")
    ap.add_argument("--salida")
    ap.add_argument("--procesos", type=int, default=max(os.cpu_count() - 2, 1))
    ap.add_argument("--verificar", type=int, default=0)
    a = ap.parse_args()
    HT._configurar(a.servicios, a.csv)
    if a.verificar:
        ig, di, det, n_h = HT.verificar(a.verificar)
        print(f"verificacion contra main: {ig} iguales, {di} distintos")
        n, dmax = verificar(a.verificar)
        print(f"O/U 4.5 exacto vs produccion: {n} partidos, diferencia maxima {dmax:.4f}")
        return 0
    ids = [int(x) for x in open(a.ids_archivo).read().split(",") if x.strip()]
    print(f"{len(ids)} partidos; {a.procesos} procesos", flush=True)
    t0 = time.time()
    with open(a.salida, "w", encoding="utf-8") as fh, Pool(a.procesos, initializer=_iniciar_pool) as pool:
        for i, r in enumerate(pool.imap_unordered(correr, ids, chunksize=8), 1):
            fh.write(json.dumps(r, default=float) + "\n")
            if i % 1000 == 0 or i == len(ids):
                print(f"  {i}/{len(ids)}  {time.time() - t0:.0f}s", flush=True)
    print("listo:", a.salida)


if __name__ == "__main__":
    sys.exit(main())
