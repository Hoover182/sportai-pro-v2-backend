"""Uso: python liquidar_listas.py   (paso 1 de la vuelta diaria)
Liquida las listas registradas hacia adelante (lista_A/G/B_adelante.csv) con sim_liquidar:
resultado 1 gana / 0 pierde / 0.5 devolucion, ganancia por 1 u a la cuota Betano registrada.
Solo completa filas sin resultado; nunca cambia la eleccion ni la cuota registradas.
Imprime el acumulado de cada lista: n, aciertos, % real vs % prometido (p_pick medio) y ROI."""
import os
import sys
import pandas as pd
sys.argv = sys.argv[:1] + ["."]   # sim_liquidar lee argv[1] al importarse
import sim_liquidar as L  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))


def _datos(carpeta):
    d = os.path.join(AQUI, carpeta)
    rk = pd.read_csv(os.path.join(d, "dom_mercados_rank.csv"))[["fixture_id", "apuesta", "mercado_api", "seleccion"]]
    fe = pd.read_csv(os.path.join(d, "dom_partidos.csv"))[["fixture_id", "fecha"]]
    return rk.drop_duplicates(["fixture_id", "apuesta"]), fe.drop_duplicates("fixture_id")


for nom in ("A", "G", "B"):
    f = os.path.join(AQUI, f"lista_{nom}_adelante.csv")
    if not os.path.exists(f):
        continue
    t = pd.read_csv(f)
    for c in ("resultado", "ganancia"):
        if c not in t:
            t[c] = pd.NA
    pend = t[t.resultado.isna()]
    for carpeta, g in pend.groupby("carpeta"):
        rk, fe = _datos(carpeta)
        x = g.reset_index().merge(rk, on=["fixture_id", "apuesta"], how="left").merge(fe, on="fixture_id", how="left")
        x = x.assign(cuota_b365=x.cuota_betano, clase="", partido=x.partido)
        ok = x[x.mercado_api.notna()]
        if ok.empty:
            continue
        r = L.liquidar(ok[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]].reset_index(drop=True))
        for i, res, gan in zip(ok["index"], r.resultado, r.ganancia):
            if res is not None and not pd.isna(res):
                t.loc[i, "resultado"], t.loc[i, "ganancia"] = res, gan
    t.to_csv(f, index=False)
    liq = t[t.resultado.notna()]
    if liq.empty:
        print(f"lista {nom}: {len(t)} registrados, 0 liquidados"); continue
    acierto = (liq.resultado.astype(float) == 1).mean() * 100
    print(f"lista {nom}: {len(liq)}/{len(t)} liquidados | real {acierto:.1f}% vs prometido {liq.p_pick.mean() * 100:.1f}%"
          f" | ROI {liq.ganancia.astype(float).sum() / len(liq) * 100:+.1f}%")
