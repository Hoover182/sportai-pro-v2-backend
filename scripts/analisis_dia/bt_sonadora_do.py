"""Backtest pre-registrado (PREREGISTRO_sonadora_doble_oportunidad.md, commit c3132ad):
soñadora de 6 piernas solo doble oportunidad (DO) vs mercados mezclados (MIX), con cierres de Betano y Pinnacle.

Uso: python bt_sonadora_do.py      -> resultados_sonadora_do.json y sonadoras_do_filas.csv
"""
import glob, json, os, re, sys
import numpy as np, pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
AN = os.path.join(AQUI, "..", "analista-finde")
DESDE, HASTA = "2026-11-29", "2026-12-24"
COPA = re.compile(r"cup|copa|pokal|beker|ta[cç]a|coupe|coppa|trophy|shield|friendl|supercopa|super cup", re.I)
N_PIERNAS, STAKE, SEMILLA, B = 6, 0.1, 2026, 2000
TIPOS = {  # nombre: (mercados permitidos, cuota minima, cuota maxima, exigir F10)
    "DO": ({"DO"}, 1.20, 4.00, False),
    "MIX": ({"1X2", "DO", "OU"}, 1.50, 4.00, False),
    "DO-150": ({"DO"}, 1.50, 4.00, False),
    "DO+F10": ({"DO"}, 1.20, 4.00, True),
    "MIX+F10": ({"1X2", "DO", "OU"}, 1.50, 4.00, True),
}


def cargar():
    fs = [f for f in glob.glob(os.path.join(AN, "cierres", "*.csv.gz")) if DESDE <= os.path.basename(f)[:10] <= HASTA]
    c = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    c = c[c.casa.isin(["Betano", "Pinnacle"])]
    c = c.sort_values("actualizada").drop_duplicates(["fixture_id", "casa", "mercado", "seleccion"], keep="last")
    return c


def resultados(ids):
    r = pd.read_csv(os.path.join(AN, "futbol_partidos.csv"), low_memory=False,
                    usecols=["fixture_id", "estado", "goles_local", "goles_visitante"])
    r = r[r.estado.isin(["FT", "AET", "PEN"])].drop_duplicates("fixture_id").set_index("fixture_id")
    falta = [int(i) for i in ids if i not in r.index]
    if falta:
        sys.argv = sys.argv[:1] + ["x"]
        import sim_liquidar as L
        ex = L.faltantes(falta)
        if ex:
            r = pd.concat([r, pd.DataFrame(ex.values()).set_index("fixture_id")[["goles_local", "goles_visitante"]]])
    return r[["goles_local", "goles_visitante"]].astype(float), len(falta)


DO_SEL = {"Home/Draw": "1X", "Draw/Home": "1X", "Draw/Away": "X2", "Away/Draw": "X2"}


def piernas(c, res):
    """Todas las piernas candidatas: (fixture, dia, liga, mercado, seleccion, cuota Betano, p Pinnacle, gana)."""
    out = []
    for fid, g in c.groupby("fixture_id"):
        if fid not in res.index or COPA.search(str(g.liga.iloc[0])):
            continue
        gl, gv = res.loc[fid]
        pin = g[g.casa == "Pinnacle"]
        bet = g[g.casa == "Betano"]
        mw = pin[pin.mercado == "Match Winner"].set_index("seleccion").cuota
        if bet.empty or not {"Home", "Draw", "Away"} <= set(mw.index):
            continue
        inv = 1 / mw[["Home", "Draw", "Away"]]
        p1x2 = (inv / inv.sum()).to_dict()
        dia = pd.Timestamp(g.inicio.iloc[0]).tz_convert("America/Bogota").strftime("%Y-%m-%d")
        base = dict(fixture_id=fid, dia=dia, liga=g.liga.iloc[0])
        res1x2 = "Home" if gl > gv else "Away" if gv > gl else "Draw"
        for r in bet.itertuples():
            if r.mercado == "Match Winner" and r.seleccion in p1x2:
                out.append(dict(base, mercado="1X2", seleccion=r.seleccion, cuota=r.cuota, p=p1x2[r.seleccion],
                                gana=int(res1x2 == r.seleccion)))
            elif r.mercado == "Double Chance" and r.seleccion in DO_SEL:
                s = DO_SEL[r.seleccion]
                p = p1x2["Home"] + p1x2["Draw"] if s == "1X" else p1x2["Draw"] + p1x2["Away"]
                out.append(dict(base, mercado="DO", seleccion=s, cuota=r.cuota, p=p,
                                gana=int(res1x2 != ("Away" if s == "1X" else "Home"))))
            elif r.mercado == "Goals Over/Under":
                m = re.match(r"(Over|Under) (\d+\.5)$", str(r.seleccion))
                if not m:
                    continue
                lado, L = m.group(1), m.group(2)
                otro = ("Under " if lado == "Over" else "Over ") + L
                po = pin[(pin.mercado == "Goals Over/Under") & pin.seleccion.isin([r.seleccion, otro])].set_index("seleccion").cuota
                if len(po) != 2:
                    continue
                p = (1 / po[r.seleccion]) / (1 / po[r.seleccion] + 1 / po[otro])
                out.append(dict(base, mercado="OU", seleccion=r.seleccion, cuota=r.cuota, p=p,
                                gana=int((gl + gv > float(L)) == (lado == "Over"))))
    return pd.DataFrame(out)


def armar(P, tipo):
    mercados, cmin, cmax, f10 = TIPOS[tipo]
    q = P[P.mercado.isin(mercados) & P.cuota.between(cmin, cmax)]
    if f10:
        q = q[q.cuota > 1 / q.p]
    filas = []
    for dia, g in q.groupby("dia"):
        mejor = g.sort_values("p", ascending=False).drop_duplicates("fixture_id")
        if len(mejor) < N_PIERNAS:
            continue
        s = mejor.head(N_PIERNAS)
        cuota = float(s.cuota.prod())
        gana = int(s.gana.all())
        filas.append(dict(tipo=tipo, dia=dia, cuota=cuota, p_esperada=float(s.p.prod()), gana=gana,
                          piernas_ganadas=int(s.gana.sum()), p_pierna=float(s.p.mean()),
                          ev=float((s.p * s.cuota).prod() - 1), ganancia=STAKE * (cuota - 1) if gana else -STAKE,
                          detalle=" | ".join(f"{r.seleccion}@{r.cuota:.2f}({'ok' if r.gana else 'x'})" for r in s.itertuples())))
    return pd.DataFrame(filas)


def boot(x, f):
    rng = np.random.default_rng(SEMILLA)
    v = [f(x[rng.integers(0, len(x), len(x))]) for _ in range(B)]
    return [round(float(np.percentile(v, 5)), 4), round(float(np.percentile(v, 95)), 4)]


def main():
    c = cargar()
    res, bajados = resultados(c.fixture_id.unique())
    P = piernas(c, res)
    out = {"partidos_con_piernas": int(P.fixture_id.nunique()), "dias": int(P.dia.nunique()),
           "resultados_bajados_de_la_api": bajados,
           "margen_medio_betano_por_pierna": {m: round(float((1 - g.p * g.cuota).mean()), 4) for m, g in P.groupby("mercado")}}
    S = pd.concat([armar(P, t) for t in TIPOS], ignore_index=True)
    S.to_csv(os.path.join(AQUI, "sonadoras_do_filas.csv"), index=False)
    for t, g in S.groupby("tipo", sort=False):
        out[t] = dict(sonadoras=len(g), acierto=round(float(g.gana.mean()), 3), acierto_esperado=round(float(g.p_esperada.mean()), 3),
                      cuota_media=round(float(g.cuota.mean()), 2), cuota_mediana=round(float(g.cuota.median()), 2),
                      acierto_pierna=round(float(g.piernas_ganadas.sum() / (N_PIERNAS * len(g))), 3),
                      acierto_pierna_esperado=round(float(g.p_pierna.mean()), 3),
                      unidades=round(float(g.ganancia.sum()), 2), roi=round(float(g.ganancia.sum() / (STAKE * len(g))), 3),
                      ev_medio=round(float(g.ev.mean()), 4), ev_ic90=boot(g.ev.to_numpy(), np.mean))
    a, b = S[S.tipo == "DO"].set_index("dia").ev, S[S.tipo == "MIX"].set_index("dia").ev
    dias = a.index.intersection(b.index)
    d = (a[dias] - b[dias]).to_numpy()
    out["DO_menos_MIX"] = dict(dias_pareados=len(dias), dif_ev_media=round(float(d.mean()), 4), ic90=boot(d, np.mean))
    out["DO_mejor_que_MIX"] = bool(d.mean() > 0 and out["DO_menos_MIX"]["ic90"][0] > 0)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    json.dump(out, open(os.path.join(AQUI, "resultados_sonadora_do.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
