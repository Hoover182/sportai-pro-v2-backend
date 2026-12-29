"""Uso: python registro_todos.py   (paso 1 de la vuelta diaria; Hoover 29/12: "en el futbol tambien es igual con todos")
Junta TODOS los picks del analisis de cada dia (picks_probables.csv de <dia>/manana, guardado antes de los partidos: todos los
mercados, con p_pick, p_b2, MOD, cuota Betano y Pinnacle justo) en registro_todos_futbol.csv, liquida los que ya terminaron y
muestra la calibracion: % prometido (p_pick) vs % real por grupo de mercado y tramo, con cuota >= 1,25.
Solo agrega dias nuevos y completa resultados que falten; nunca cambia lo registrado."""
import glob
import os
import sys
import pandas as pd
sys.argv = sys.argv[:1] + ["."]   # sim_liquidar lee argv[1] al importarse
import sim_liquidar as L  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
REG = os.path.join(AQUI, "registro_todos_futbol.csv")
COLS = ["dia", "hora", "liga", "partido", "fixture_id", "fecha", "apuesta", "grupo", "mercado_api", "seleccion", "MOD", "p_pick",
        "p_b2", "p_corner_c2", "cuota_betano", "cuota_justa_pin", "aviso", "copa", "registrado"]

reg = pd.read_csv(REG, low_memory=False) if os.path.exists(REG) else pd.DataFrame(columns=COLS + ["resultado"])
nuevos = []
NEC = ("picks_probables.csv", "dom_mercados_rank.csv", "dom_partidos.csv")
for dd in sorted(glob.glob(os.path.join(AQUI, "202[6-9]-*"))):
    dia = os.path.basename(dd)
    cand = [d for d in sorted(glob.glob(os.path.join(dd, "manana*"))) if all(os.path.exists(os.path.join(d, x)) for x in NEC)]
    if dia in set(reg.dia.astype(str)) or not cand:
        continue
    d = cand[0]   # 'manana' antes que 'manana_betano'
    f = os.path.join(d, "picks_probables.csv")
    p = pd.read_csv(f)
    rk = pd.read_csv(os.path.join(d, "dom_mercados_rank.csv"))[["fixture_id", "apuesta", "mercado_api", "seleccion"]].drop_duplicates(["fixture_id", "apuesta"])
    fe = pd.read_csv(os.path.join(d, "dom_partidos.csv"))[["fixture_id", "fecha"]].drop_duplicates("fixture_id")
    p = p.merge(rk, on=["fixture_id", "apuesta"], how="left").merge(fe, on="fixture_id", how="left")
    p["dia"] = dia
    p["registrado"] = pd.Timestamp(os.path.getmtime(f), unit="s", tz="UTC").tz_convert("America/Bogota").strftime("%Y-%m-%d %H:%M")
    nuevos.append(p.reindex(columns=COLS))
if nuevos:
    reg = pd.concat([reg] + nuevos, ignore_index=True)
if "resultado" not in reg:
    reg["resultado"] = pd.NA
reg["cuota_betano"] = pd.to_numeric(reg.cuota_betano, errors="coerce")
pend = reg[reg.resultado.isna() & reg.mercado_api.notna()]
if len(pend):
    r = L.liquidar(pend.assign(cuota_b365=pend.cuota_betano.fillna(1.0), clase="")[
        ["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]].reset_index(drop=True))
    for i, res in zip(pend.index, r.resultado):
        if res is not None and not pd.isna(res):
            reg.loc[i, "resultado"] = res
reg.to_csv(REG, index=False)

t = reg[reg.resultado.isin([0.0, 1.0]) & (reg.cuota_betano >= 1.25)].copy()
print(f"registro: {len(reg)} lineas de {reg.dia.nunique()} dias; liquidadas con cuota >= 1,25: {len(t)}")
if len(t):
    t["tramo"] = pd.cut(t.p_pick.astype(float), [0, .6, .7, .8, .9, 1], labels=["<60", "60-70", "70-80", "80-90", "90+"])
    t["mercado"] = t.grupo.astype(str).str.split().str[0]
    out = t[t.p_pick.astype(float) >= .6].groupby(["mercado", "tramo"], observed=True).agg(
        n=("resultado", "size"), prometido=("p_pick", "mean"), real=("resultado", "mean"))
    out = out[out.n >= 5]
    out[["prometido", "real"]] = (out[["prometido", "real"]].astype(float) * 100).round(1)
    print(out.to_string())
