"""PREREGISTRO_obvios_no_marcados.md (29/12): apuestas con racha >= 80 % en los dos equipos que el sistema no eligio.
Solo lee los barrido.csv guardados. Uso: python bt_obvios.py"""
import glob, json, os, re, sys
import numpy as np, pandas as pd
sys.argv = sys.argv[:1] + ["."]
import sim_liquidar as L  # noqa: E402
import bt_desacuerdo as D  # noqa: E402
AQUI = os.path.dirname(os.path.abspath(__file__))
SAL = os.path.join(AQUI, "bloque_2912_obvios")
SEM, N, NMIN, UMB = 20261229, 8, 6, 0.80
GOLES = {"Match Winner", "Double Chance", "Home/Away", "Goals Over/Under", "Both Teams Score", "Total - Home", "Total - Away"}
NEC = {"MOD", "TRK", "PIN", "HIS", "clase", "trk_grupo", "cuota_b365", "fixture_id", "apuesta"}


def cargar():
    fs = sorted(set(glob.glob(os.path.join(AQUI, "2026-12-2*", "barrido.csv")) + glob.glob(os.path.join(AQUI, "2026-12-2*", "*", "barrido.csv"))))
    vistos, partes, saltadas = set(), [], []
    for f in fs:
        d = os.path.dirname(f)
        b = pd.read_csv(f, low_memory=False)
        if not NEC <= set(b.columns) or not os.path.exists(os.path.join(d, "dom_partidos.csv")):
            saltadas.append(os.path.relpath(d, AQUI)); continue
        if "mercado_api" not in b:
            rk = os.path.join(d, "dom_mercados_rank.csv")
            if not os.path.exists(rk):
                saltadas.append(os.path.relpath(d, AQUI)); continue
            rk = pd.read_csv(rk)[["fixture_id", "apuesta", "mercado_api", "seleccion"]].drop_duplicates(["fixture_id", "apuesta"])
            b = b.merge(rk, on=["fixture_id", "apuesta"], how="left")
        for c in ("MCF", "MCX", "F2_sin_copa"):
            if c not in b:
                b[c] = np.nan
        b = b[~b.fixture_id.isin(vistos)]
        vistos |= set(b.fixture_id)
        pp = pd.read_csv(os.path.join(d, "dom_partidos.csv"))[["fixture_id", "fecha", "equipo_local", "equipo_visitante"]].drop_duplicates("fixture_id")
        partes.append(b.merge(pp, on="fixture_id", how="left").assign(carpeta=os.path.relpath(d, AQUI)))
    return pd.concat(partes, ignore_index=True), saltadas


def historia():
    h = pd.read_csv(L.AN, low_memory=False, encoding="utf-8-sig", usecols=["fecha", "estado", "equipo_local", "equipo_visitante", "goles_local", "goles_visitante"])
    h = h[h.estado.isin(["FT", "AET", "PEN"]) & h.goles_local.notna()].copy()
    h["t"] = pd.to_datetime(h.fecha, utc=True, errors="coerce")
    return h.sort_values("t")


def racha(r, h):
    """(fraccion local, fraccion visitante) en que se dio la apuesta, o None."""
    t = pd.to_datetime(r.fecha, utc=True)
    hl = h[(h.equipo_local == r.equipo_local) & (h.t < t)].tail(N)
    hv = h[(h.equipo_visitante == r.equipo_visitante) & (h.t < t)].tail(N)
    if len(hl) < NMIN or len(hv) < NMIN:
        return None
    # local de local: a favor = goles_local; visitante de visitante: a favor = goles_visitante
    Lf, Lc = hl.goles_local.to_numpy(float), hl.goles_visitante.to_numpy(float)
    Vf, Vc = hv.goles_visitante.to_numpy(float), hv.goles_local.to_numpy(float)
    m, s = r.mercado_api, str(r.seleccion)
    num = lambda: float(re.search(r"([\d.]+)$", s).group(1))  # noqa: E731
    if m == "Match Winner":
        f = {"Home": (Lf > Lc, Vf < Vc), "Draw": (Lf == Lc, Vf == Vc), "Away": (Lf < Lc, Vf > Vc)}.get(s)
    elif m == "Double Chance":
        f = {"Home/Draw": (Lf >= Lc, Vf <= Vc), "Draw/Away": (Lf <= Lc, Vf >= Vc), "Home/Away": (Lf != Lc, Vf != Vc)}.get(s)
    elif m == "Home/Away":   # empate no va: entre los que no fueron empate
        a, b = (Lf > Lc, Vf < Vc) if s == "Home" else (Lf < Lc, Vf > Vc)
        nl, nv = Lf != Lc, Vf != Vc
        if nl.sum() < 4 or nv.sum() < 4:
            return None
        return float(a[nl].mean()), float(b[nv].mean())
    elif m == "Both Teams Score":
        f = ((Lf > 0) & (Lc > 0), (Vf > 0) & (Vc > 0)) if s == "Yes" else (~((Lf > 0) & (Lc > 0)), ~((Vf > 0) & (Vc > 0)))
    elif m in ("Goals Over/Under", "Total - Home", "Total - Away"):
        ln = num()
        xl, xv = {"Goals Over/Under": (Lf + Lc, Vf + Vc), "Total - Home": (Lf, Vc), "Total - Away": (Lc, Vf)}[m]
        f = (xl > ln, xv > ln) if s.startswith("Over") else (xl < ln, xv < ln)
    else:
        return None
    if f is None:
        return None
    return float(np.mean(f[0])), float(np.mean(f[1]))


def resumen(t, rng, etq):
    if t.empty:
        return dict(picks=0, partidos=0)
    pr, y = t.p_pick.to_numpy(float), t.y.to_numpy(float)
    g = t.assign(d=y - pr).groupby("fixture_id").d.agg(["sum", "size"])
    bs = []
    for _ in range(2000):
        s = g.sample(len(g), replace=True, random_state=int(rng.integers(1 << 31)))
        bs.append(s["sum"].sum() / s["size"].sum())
    r = dict(picks=int(len(t)), partidos=int(t.fixture_id.nunique()), prometido=round(float(pr.mean()) * 100, 1), real=round(float(y.mean()) * 100, 1),
             real_menos_prometido=round(float((y - pr).mean()) * 100, 1),
             ic90=[round(float(np.percentile(bs, 5)) * 100, 1), round(float(np.percentile(bs, 95)) * 100, 1)], cuota_media=round(float(t.cuota_b365.mean()), 2))
    print(etq, r, flush=True)
    return r


def main():
    os.makedirs(SAL, exist_ok=True)
    b0, saltadas = cargar()
    b = D.p_pick(b0)
    b = b[b.MOD.notna() & (b.cuota_b365 >= 1.25) & b.F2_sin_copa.fillna(True).astype(bool)
          & ~b.HIS.astype(str).str.match(r"^(corners|tarjetas)") & ~b.clase.astype(str).str.contains("corner|tarjeta", case=False)
          & b.p_pick.notna() & b.mercado_api.notna()].copy().reset_index(drop=True)
    print("candidatas", len(b), "partidos", b.fixture_id.nunique(), "saltadas", saltadas)
    r = L.liquidar(b[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]].reset_index(drop=True))
    b["y"] = pd.to_numeric(r.resultado, errors="coerce").to_numpy()
    b = b[b.y.isin([0, 1])].copy()
    elegido = b.sort_values("p_pick", ascending=False).drop_duplicates("fixture_id")
    b["elegido"] = b.index.isin(elegido.index)
    h = historia()
    g = b[b.mercado_api.isin(GOLES)].copy()
    rs = [racha(x, h) for x in g.itertuples()]
    g["racha_local"] = [x[0] if x else np.nan for x in rs]
    g["racha_visitante"] = [x[1] if x else np.nan for x in rs]
    g["obvio"] = (g.racha_local >= UMB) & (g.racha_visitante >= UMB)
    om = g[g.obvio & ~g.elegido]
    rng = np.random.default_rng(SEM)
    res = dict(carpetas=sorted(b.carpeta.unique().tolist()), carpetas_saltadas=saltadas, partidos_liquidados=int(b.fixture_id.nunique()),
               apuestas_de_goles_con_racha=int(g.racha_local.notna().sum()))
    res["Q1_obvias_no_marcadas"] = q1 = resumen(om, rng, "Q1 obvias no marcadas")
    res["Q2_elegidos_mismos_partidos"] = resumen(elegido[elegido.fixture_id.isin(om.fixture_id)], rng, "Q2 elegidos en esos partidos")
    res["Q2_elegidos_todos"] = resumen(elegido, rng, "Q2 elegidos todos")
    res["Q2_obvias_que_si_eran_el_elegido"] = resumen(g[g.obvio & g.elegido], rng, "Q2 obvias elegidas")
    if q1.get("partidos", 0) < 30:
        res["decision"] = f"sin decidir: {q1.get('partidos', 0)} partidos (< 30)"
    elif q1["real_menos_prometido"] > 0 and q1["ic90"][0] > 0:
        res["decision"] = "la racha trae informacion: alerta 'obvio no marcado' en el barrido de la rama"
    else:
        res["decision"] = "la racha no le gana al sistema"
    print("DECISION:", res["decision"])
    cols = ["carpeta", "partido", "apuesta", "cuota_b365", "p_pick", "racha_local", "racha_visitante", "y"]
    om.sort_values(["carpeta", "p_pick"], ascending=[True, False])[cols].to_csv(os.path.join(SAL, "obvias_no_marcadas.csv"), index=False)
    elegido[cols[:5] + ["y"]].to_csv(os.path.join(SAL, "elegidos.csv"), index=False)
    json.dump(res, open(os.path.join(SAL, "resultados_obvios.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
