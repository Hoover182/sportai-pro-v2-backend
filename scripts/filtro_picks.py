"""Filtro de picks para guiones: corrige la probabilidad del modelo con lo que
paso de verdad (tracking Top3 + registro de TikTok) y exige valor positivo.

- Ajuste en logit por mercado (mercado|total o equipo|lado), encogido hacia 0
  con una prior de K=150 picks: pocos datos casi no mueven nada.
- Solo BAJA probabilidades, nunca las sube.
- Pasa si prob corregida > 60% (jugador > 50%) y prob corregida x cuota > 1.
No toca el modelo ni la app. Los picks del tracking son los 3 mas probables
de cada partido: la correccion vale para picks elegidos asi.

Uso:
  python scripts/filtro_picks.py --top3 RUTA --tabla
  python scripts/filtro_picks.py --top3 RUTA --validar
  python scripts/filtro_picks.py --top3 RUTA --picks candidatos.csv   (pick,grupo,prob,cuota)
RUTA = clon actualizado de sportai-top3-registro (git pull antes).
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

K = 150
# Registrados con GAMMA_1X2 = 1,3 (28/11 al 01/12/2026, revertida en #149): otro
# modelo. Quedan afuera de ajustes y validacion; --tabla los informa aparte.
COMMITS_GAMMA = ("aea1202", "0bdc8b1", "cf63c52")
AQUI = os.path.dirname(os.path.abspath(__file__))


def logit(p):
    return np.log(p / (1 - p))


def expit(x):
    return 1 / (1 + np.exp(-x))


def grupo(mercado, ambito, lado):
    amb = "equipo" if str(mercado).endswith("_ou") and ambito in ("local", "visitante") else "total"
    return f"{mercado}|{amb}|{'' if pd.isna(lado) else lado}"


def cargar_top3(ruta):
    sys.path.insert(0, os.path.join(ruta, "registrar"))
    import calibracion as C
    d = os.path.join(ruta, "datos")
    m, _, _ = C.preparar(C.leer_tabla(os.path.join(d, "top3_registro.csv"), C.COLUMNAS_REGISTRO),
                         C.leer_resultados(os.path.join(d, "top3_resultados.csv")),
                         C.cargar_contaminados(os.path.join(d, "top3_contaminados.csv")))
    m["grupo"] = [grupo(a, b, c) for a, b, c in zip(m["mercado_id"], m["ambito"], m["lado"])]
    m["f"] = pd.to_datetime(m["fecha_partido_utc"], utc=True)
    m["rz"] = pd.to_datetime(m["resuelto_en_utc"], utc=True)
    m["cuota"] = pd.to_numeric(m["cuota"], errors="coerce")
    m["gamma"] = m["commit_backend"].str[:7].isin(COMMITS_GAMMA)
    return m


def cargar_tiktok():
    t = pd.read_csv(os.path.join(AQUI, "..", "registro_guiones_tiktok.csv"))
    return t[t["hit"].notna()]


def ajustes(d, k=K):
    """grupo -> desvio en logit (MAP con prior normal de precision k*0,17)."""
    out = {}
    for g, x in d.groupby("grupo"):
        l0, o = logit(np.clip(x["prob"].values.astype(float), 0.02, 0.98)), 0.0
        for _ in range(25):
            q = expit(l0 + o)
            o += ((x["hit"].values - q).sum() - k * 0.17 * o) / ((q * (1 - q)).sum() + k * 0.17)
        out[g] = o
    return out


def corregir(prob, g, aj):
    p = float(np.clip(prob, 0.02, 0.98))
    return float(expit(logit(p) + min(0.0, aj.get(g, 0.0))))


def evaluar(pick, aj):
    q = corregir(pick["prob"], pick["grupo"], aj)
    piso = 0.50 if str(pick["grupo"]).startswith("jugador") else 0.60
    ev = q * pick["cuota"] - 1 if pd.notna(pick["cuota"]) else float("nan")
    motivos = []
    if not q > piso:
        motivos.append(f"prob <= {piso:.0%}")
    if pd.isna(ev):
        motivos.append("sin cuota")
    elif not ev > 0:
        motivos.append("sin valor")
    return q, ev, motivos


def validar(m):
    """Hacia adelante: cada semana se corrige solo con lo ya resuelto antes."""
    s = m["f"].dt.tz_localize(None).dt.to_period("W").dt.start_time.dt.tz_localize("UTC")
    partes = []
    for w in sorted(s.unique())[3:]:
        aj = ajustes(m[m["rz"] < w])
        te = m[s == w].copy()
        te["q"] = [corregir(p, g, aj) for p, g in zip(te["prob"], te["grupo"])]
        partes.append(te)
    return pd.concat(partes)


def roi(x):
    if x.empty:
        return "n=0"
    r = x["hit"] * x["cuota"] - 1
    tot = r.groupby(x["fixture_id"]).agg(["sum", "size"]).values
    g = np.random.default_rng(1)
    b = []
    for _ in range(2000):
        i = g.integers(0, len(tot), len(tot))
        b.append(tot[i, 0].sum() / tot[i, 1].sum())
    return f"n={len(x)} cuota {x['cuota'].mean():.2f} acierto {x['hit'].mean():.1%} ROI {r.mean():+.1%} IC90[{np.quantile(b, .05):+.1%};{np.quantile(b, .95):+.1%}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top3", required=True)
    ap.add_argument("--picks")
    ap.add_argument("--tabla", action="store_true")
    ap.add_argument("--validar", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    m = cargar_top3(a.top3)
    con_gamma, m = m[m["gamma"]], m[~m["gamma"]]
    reg = pd.read_csv(os.path.join(a.top3, "datos", "top3_registro.csv"), dtype=str)
    n_gamma = int(reg["commit_backend"].str[:7].isin(COMMITS_GAMMA).sum())
    print(f"Con gamma 1,3 (aparte): {n_gamma} registrados, {len(con_gamma)} con resultado. Sin gamma: {len(m)} con resultado.")
    todo = pd.concat([m[["grupo", "prob", "hit"]], cargar_tiktok()[["grupo", "prob", "hit"]]])
    aj = ajustes(todo)
    if a.tabla:
        for g, x in sorted(todo.groupby("grupo"), key=lambda z: -len(z[1])):
            p = x["prob"].mean()
            print(f"{g:34s} n={len(x):5d} modelo {p:.1%} real {x['hit'].mean():.1%} -> corregido {corregir(p, g, aj):.1%}")
        if len(con_gamma):
            print("CON GAMMA 1,3 (informativo, no entra al ajuste):")
            for g, x in sorted(con_gamma.groupby("grupo"), key=lambda z: -len(z[1])):
                print(f"{g:34s} n={len(x):5d} modelo {x['prob'].mean():.1%} real {x['hit'].mean():.1%}")
    if a.validar:
        v = validar(m)
        c = v[v["cuota"].notna()]
        print("con cuota:", len(c), "de", len(v), dict(c["fuente_real"].value_counts()))
        print("todos            ", roi(c))
        print("valor crudo      ", roi(c[c["prob"] * c["cuota"] > 1]))
        print("valor corregido  ", roi(c[c["q"] * c["cuota"] > 1]))
        print("corregido, >=1,40", roi(c[(c["q"] * c["cuota"] > 1) & (c["cuota"] >= 1.4)]))
        print("crudo si, corregido no", roi(c[(c["prob"] * c["cuota"] > 1) & (c["q"] * c["cuota"] <= 1)]))
    if a.picks:
        for _, p in pd.read_csv(a.picks).iterrows():
            q, ev, mot = evaluar(p, aj)
            print(f"{'PASA' if not mot else 'NO  '} {p['pick']:32s} {p['prob']:.0%} -> {q:.0%} cuota {p['cuota']} valor {ev:+.0%} {', '.join(mot)}")


if __name__ == "__main__":
    main()
