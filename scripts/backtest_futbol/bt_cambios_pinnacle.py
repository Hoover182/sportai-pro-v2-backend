"""Backtest de los 3 cambios aprobados tras la medicion CLV (PREREGISTRO_cambios_pinnacle.md).
Uso: python bt_cambios_pinnacle.py <pred_csv> <cierres_dir> <partidos_csv> <picks_v2_dir> <salida_json>
"""
import glob
import json
import sys

import numpy as np
import pandas as pd

PRED, CIERRES, PARTIDOS, PV2, SALIDA = sys.argv[1:6]
sys.path.insert(0, PV2)
from referencia import precios_por_nivel  # noqa: E402

RNG = np.random.default_rng(2026)


def cargar():
    d = pd.concat(pd.read_csv(f) for f in sorted(glob.glob(f"{CIERRES}/*.csv.gz")))
    d = d.sort_values("actualizada").drop_duplicates(["fixture_id", "casa", "mercado", "seleccion"], keep="last")
    casas = {}
    for (fid, casa, m), g in d.groupby(["fixture_id", "casa", "mercado"]):
        casas.setdefault(fid, {}).setdefault(casa, {})[m] = dict(zip(g.seleccion.astype(str), g.cuota))
    return casas


SELS = [("Match Winner", "Home"), ("Match Winner", "Draw"), ("Match Winner", "Away"),
        ("Double Chance", "Home/Draw"), ("Double Chance", "Draw/Away"),
        ("Goals Over/Under", "Over 2.5"), ("Goals Over/Under", "Under 2.5"),
        ("Both Teams Score", "Yes"), ("Both Teams Score", "No")]


def p_mod(r, m, s):
    return {("Match Winner", "Home"): r.p_local, ("Match Winner", "Draw"): r.p_empate,
            ("Match Winner", "Away"): r.p_visitante,
            ("Double Chance", "Home/Draw"): r.p_local + r.p_empate,
            ("Double Chance", "Draw/Away"): r.p_visitante + r.p_empate,
            ("Goals Over/Under", "Over 2.5"): r.p_over25, ("Goals Over/Under", "Under 2.5"): 1 - r.p_over25,
            ("Both Teams Score", "Yes"): r.p_ambos, ("Both Teams Score", "No"): 1 - r.p_ambos}[(m, s)]


def gana(gl, gv, m, s):
    return {("Match Winner", "Home"): gl > gv, ("Match Winner", "Draw"): gl == gv, ("Match Winner", "Away"): gl < gv,
            ("Double Chance", "Home/Draw"): gl >= gv, ("Double Chance", "Draw/Away"): gl <= gv,
            ("Goals Over/Under", "Over 2.5"): gl + gv > 2.5, ("Goals Over/Under", "Under 2.5"): gl + gv < 2.5,
            ("Both Teams Score", "Yes"): gl > 0 and gv > 0, ("Both Teams Score", "No"): not (gl > 0 and gv > 0)}[(m, s)]


def main():
    pred = pd.read_csv(PRED)
    pred = pred[pred.error.isna()].copy()
    pred["fixture_id"] = pred.fixture_id.astype(int)
    par = pd.read_csv(PARTIDOS, low_memory=False)
    par = par[par.estado.isin(["FT", "AET", "PEN"])][["fixture_id", "goles_local", "goles_visitante"]]
    df = pred.merge(par, on="fixture_id")
    casas = cargar()
    filas = []
    for r in df.itertuples():
        c = casas.get(r.fixture_id)
        if not c:
            continue
        casa = "Betano" if "Betano" in c else "Bet365" if "Bet365" in c else None
        if not casa:
            continue
        niv = precios_por_nivel(c)
        for m, s in SELS:
            q = c[casa].get(m, {}).get(s)
            if not q:
                continue
            n = niv.get((m, s), {})
            pin = n.get("pinnacle", n.get("pinnacle_marcador"))
            mkt = next((n[k] for k in ("pinnacle", "pinnacle_marcador", "consenso") if k in n), None)
            if mkt is None:
                continue
            filas.append(dict(fixture_id=r.fixture_id, mercado=m, sel=s, casa=casa, cuota=q, mod=p_mod(r, m, s),
                              mkt=mkt, pin=pin, gana=float(gana(r.goles_local, r.goles_visitante, m, s))))
    t = pd.DataFrame(filas)
    base = (t.cuota.between(1.30, 3.00) & (t["mod"] >= .55) & (t.mkt >= .55) & ((t["mod"] - t.mkt).abs() <= .12)
            & (np.minimum(t["mod"], t.mkt) * t.cuota >= .97))
    a1 = t.cuota.between(1.30, 3.00) & (t.mkt >= .55) & (t.mkt * t.cuota >= .97)
    c2 = t.pin.notna() & (t.cuota > 1 / t.pin.fillna(1))
    c3 = t.cuota.between(1.50, 3.00)
    reglas = {"A0_hoy": base, "A1_sin_modelo": a1, "A2_mas_que_pinnacle": base & c2, "A3_minimo_1_50": base & c3,
              "A123_todo": a1 & c2 & c3}
    res = {"n_selecciones": int(len(t)), "casas": t.casa.value_counts().to_dict(),
           "con_pinnacle": int(t.pin.notna().sum())}
    for k, msk in reglas.items():
        s = t[msk]
        if not len(s):
            res[k] = {"n": 0}
            continue
        g = s.gana * s.cuota - 1
        idx = RNG.integers(0, len(g), (2000, len(g)))
        bs = g.values[idx].mean(1)
        clv = (s.cuota * s.pin - 1).dropna()
        res[k] = {"n": int(len(s)), "acierto": round(float(s.gana.mean()), 3),
                  "cuota_media": round(float(s.cuota.mean()), 2), "roi": round(float(g.mean()), 3),
                  "ic90_roi": [round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)],
                  "clv_medio_vs_pinnacle": round(float(clv.mean()), 3) if len(clv) else None,
                  "por_mercado": {m: int(v) for m, v in s.mercado.value_counts().items()}}
    json.dump(res, open(SALIDA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
