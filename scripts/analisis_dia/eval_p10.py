"""Estado de la prueba P10 (PREREGISTRO_pinnacle_otros_mercados.md): conteos y, con resultado, acierto/ROI/CLV de cierre
por grupo. Antes de llegar al tamano pre-registrado SOLO informa conteos (no concluye).
Uso: python eval_p10.py"""
import glob
import os
import sys

import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0], AQUI]
import sim_liquidar as L  # noqa: E402

REG = os.path.join(AQUI, "prueba_p10.csv")
EXTRA = os.path.join(AQUI, "..", "analista-finde", "cierres", "extra")


def cierre_pin(t):
    fs = sorted(glob.glob(os.path.join(EXTRA, "*.csv.gz")))
    if not fs:
        return pd.Series([None] * len(t), index=t.index)
    c = pd.concat(pd.read_csv(f) for f in fs)
    c = c[c.casa == "Pinnacle"].sort_values("actualizada").drop_duplicates(["fixture_id", "mercado", "seleccion"], keep="last")
    q = c.set_index(["fixture_id", "mercado", "seleccion"]).cuota
    out = []
    for r in t.itertuples():
        sel = str(r.seleccion)
        otro = sel.replace("Over", "#").replace("Under", "Over").replace("#", "Under")
        if sel.startswith(("Home ", "Away ")):   # handicap: el otro lado
            lado, h = sel.split(" ", 1)
            h = float(h)
            otro = ("Away " if lado == "Home" else "Home ") + (f"{-h:+g}" if h else "0")
        a, b = q.get((r.fixture_id, r.mercado_api, sel)), q.get((r.fixture_id, r.mercado_api, otro))
        out.append(None if a is None or b is None else (1 / a) / (1 / a + 1 / b))
    return pd.Series(out, index=t.index)


def main():
    if not os.path.exists(REG):
        print("Prueba P10: sin casos todavia")
        return
    t = pd.read_csv(REG).drop_duplicates(["fixture_id", "apuesta"])
    t = t.rename(columns={"cuota_b365": "cuota_b365"})
    liq = L.liquidar(t.assign(clase=t.clase))
    liq["pin_cierre"] = cierre_pin(liq)
    liq["clv_cierre"] = liq.cuota_b365 * liq.pin_cierre - 1
    liq.to_csv(os.path.join(AQUI, "prueba_p10_liquidada.csv"), index=False)
    n_sec = liq.resultado.notna().sum()
    n_pri = liq[(liq.muestra == "principal") & liq.resultado.notna()].shape[0]
    print(f"Prueba P10: {len(liq)} casos ({n_sec} con resultado; principal {n_pri}). Evaluacion pre-registrada con "
          f">=150 secundaria y >=30 principal, o el 28/02/2027.")
    g = liq.groupby(["muestra", "P10_pinnacle_prueba"]).agg(n=("apuesta", "size"), con_resultado=("resultado", "count"))
    print(g.to_string())
    if n_sec >= 150 and n_pri >= 30:
        print("\nTAMANO ALCANZADO: correr la evaluacion pre-registrada (una sola vez).")


if __name__ == "__main__":
    main()
