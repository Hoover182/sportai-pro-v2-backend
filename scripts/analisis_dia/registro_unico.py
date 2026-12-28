"""Registro unico de picks de SportAI Picks (etapa 0 'Ordenar' del plan, 22/12/2026 - 04/01/2027).

Une en UN archivo (registro_picks.csv) todo pick publicado, recomendado o en prueba desde el 14/12/2026:
  - historial_picks.csv (canal, videos, analisis)
  - prueba_8020.csv (lista 80-20 y nuestra lista, desde 22/12), si existe
y le agrega lo que el plan pide: hora, cuota tomada, cierre justo de Pinnacle, CLV, stake y resultado.

Uso: python registro_unico.py [--desde 2026-12-14]
No toca la app ni main. Se puede correr todas las veces que haga falta: reescribe el archivo entero.
"""
import argparse, difflib, glob, os, re, unicodedata
import numpy as np, pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
AN = os.environ.get("ANALISTA", os.path.join(RAIZ, "analista-finde"))
SALIDA = os.path.join(AQUI, "registro_picks.csv")

COLS = ["id", "fecha", "hora_publicacion", "origen", "publicado", "recomendada", "partido", "fixture_id", "inicio_utc",
        "liga", "mercado", "pick", "linea", "casa", "cuota_tomada", "prob_modelo", "stake_u", "prob_cierre_pinnacle",
        "cuota_cierre_justa", "clv_pct", "resultado", "ganancia_u", "fuente_cierre", "nota"]


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).strip()


ALIAS = {"hsv": "hamburger sv", "psg": "paris saint germain", "man utd": "manchester united", "depor": "deportivo"}


def parecido(a, b):
    a, b = norm(a), norm(b)
    a, b = ALIAS.get(a, a), ALIAS.get(b, b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 1.0
    ta, tb = set(a.split()), set(b.split())
    if ta & tb - {"fc", "cf", "club", "de", "sc", "sv", "ac", "united", "city"}:
        return 0.9
    return difflib.SequenceMatcher(None, a, b).ratio()


def cargar_partidos():
    d = pd.read_csv(os.path.join(AN, "futbol_partidos.csv"), low_memory=False,
                    usecols=["fecha", "fixture_id", "estado", "liga", "equipo_local", "equipo_visitante", "goles_local",
                             "goles_visitante", "corners_local", "corners_visitante"])
    d["f"] = pd.to_datetime(d.fecha, utc=True, errors="coerce")
    d = d[d.f >= "2026-12-01"].copy()
    extra = os.path.join(AQUI, "resultados_api.csv")  # resultados que el analista todavia no tiene (sim_liquidar.faltantes)
    if os.path.exists(extra):
        e = pd.read_csv(extra).drop_duplicates("fixture_id", keep="last").set_index("fixture_id")
        d = d.set_index("fixture_id")
        m = d.index.isin(e.index) & ~d.estado.isin(["FT", "AET", "PEN"])  # mascara UNA vez, antes de pisar estado
        for c in ("estado", "goles_local", "goles_visitante", "corners_local", "corners_visitante"):
            if c in e.columns:
                d.loc[m, c] = e.loc[d.index[m], c].values
        d = d.reset_index()
    return d


def buscar_fixture(P, fecha, partido):
    if "/" in partido or "-" not in partido:
        return None
    loc, vis = [x.strip() for x in partido.split("-", 1)]
    dia = pd.Timestamp(fecha, tz="UTC")
    c = P[(P.f >= dia - pd.Timedelta(hours=12)) & (P.f <= dia + pd.Timedelta(hours=36))]
    if c.empty:
        return None
    s = c.apply(lambda r: parecido(loc, r.equipo_local) + parecido(vis, r.equipo_visitante), axis=1)
    if s.max() < 1.5:
        return None
    return c.loc[s.idxmax()]


_CIERRES = {}


def cierres(dia):
    if dia not in _CIERRES:
        fs = [os.path.join(AN, "cierres", f"{dia}.csv.gz"), os.path.join(AN, "cierres", "extra", f"{dia}.csv.gz"),
              os.path.join(AQUI, "cierres_extra", f"{dia}.csv.gz")]
        partes = [pd.read_csv(f) for f in fs if os.path.exists(f)]
        c = pd.concat(partes) if partes else pd.DataFrame(columns=["fixture_id", "casa", "mercado", "seleccion", "cuota"])
        c = c[c.casa == "Pinnacle"].drop_duplicates(["fixture_id", "mercado", "seleccion"], keep="last")
        _CIERRES[dia] = c
    return _CIERRES[dia]


def justa(c, fid, mercado, sel, otras):
    """prob justa de `sel` dentro del grupo (sel + otras) en el cierre de Pinnacle, sin margen."""
    g = c[(c.fixture_id == fid) & (c.mercado == mercado)].set_index("seleccion").cuota
    if sel not in g.index or not all(o in g.index for o in otras):
        return np.nan
    inv = 1 / g[[sel] + otras].astype(float)
    return float(inv[sel] / inv.sum())


def lado(equipo, r):
    return "Home" if parecido(equipo, r.equipo_local) >= parecido(equipo, r.equipo_visitante) else "Away"


def cierre_y_resultado(row, r):
    """devuelve (prob justa al cierre, fuente, resultado calculado o nan)."""
    if r is None:
        return np.nan, "", np.nan
    dia = str(r.f.date())
    c = cierres(dia)
    if c.empty:  # partido de madrugada: probar el dia anterior
        c = cierres(str((r.f - pd.Timedelta(days=1)).date()))
    fid, m, pk = int(r.fixture_id), row.mercado, str(row.pick)
    gl, gv, cl, cv = r.goles_local, r.goles_visitante, r.corners_local, r.corners_visitante
    fin = str(r.estado) in ("FT", "AET", "PEN")
    res = np.nan
    try:
        L = float(row.linea)
    except (TypeError, ValueError):
        L = np.nan
    if pd.notna(row.get("mercado_api")):
        return generico(c, fid, row.mercado_api, row.seleccion, r, fin)
    if m in ("goles_mas", "goles_menos") and L == L:
        s = "Over" if m == "goles_mas" else "Under"
        o = "Under" if s == "Over" else "Over"
        p = justa(c, fid, "Goals Over/Under", f"{s} {L:g}", [f"{o} {L:g}"])
        if fin:
            res = int((gl + gv > L) == (s == "Over"))
        return p, "Pinnacle goles", res
    if m in ("corners_total_mas", "corners_total_menos") and L == L:
        s = "Over" if m.endswith("mas") else "Under"
        o = "Under" if s == "Over" else "Over"
        p = justa(c, fid, "Corners Over Under", f"{s} {L:g}", [f"{o} {L:g}"])
        if fin and cl == cl:
            res = int((cl + cv > L) == (s == "Over"))
        return p, "Pinnacle corners", res
    if m in ("tarjetas_menos", "tarjetas_mas") and L == L:
        s = "Under" if m.endswith("menos") else "Over"
        o = "Under" if s == "Over" else "Over"
        return justa(c, fid, "Cards Over/Under", f"{s} {L:g}", [f"{o} {L:g}"]), "Pinnacle tarjetas", np.nan
    if m == "equipo_marca":
        eq = re.sub(r"\s+marca$", "", pk, flags=re.I)
        ld = lado(eq, r)
        p = justa(c, fid, f"Total - {ld}", "Over 0.5", ["Under 0.5"])
        if fin:
            res = int((gl if ld == "Home" else gv) > 0)
        return p, "Pinnacle total del equipo", res
    if m == "doble_oportunidad":
        eq = re.sub(r"\s+o empate$", "", pk, flags=re.I)
        ld = lado(eq, r)
        g = {s: justa(c, fid, "Match Winner", s, [o for o in ("Home", "Draw", "Away") if o != s]) for s in ("Home", "Draw", "Away")}
        p = g[ld] + g["Draw"]
        if fin:
            res = int((gl > gv) if ld == "Home" else (gv > gl)) or int(gl == gv)
        return p, "Pinnacle 1X2", res
    return np.nan, "", np.nan


def otra_punta(sel):
    t = {"Home": "Away", "Away": "Home", "Over": "Under", "Under": "Over"}
    k, _, resto = sel.partition(" ")
    return f"{t[k]} {resto}".strip() if k in t else None


def generico(c, fid, mercado, sel, r, fin):
    otra = otra_punta(sel)
    p = justa(c, fid, mercado, sel, [otra]) if otra else np.nan
    res = np.nan
    if fin:
        gl, gv = float(r.goles_local), float(r.goles_visitante)
        k, _, num = sel.partition(" ")
        try:
            x = float(num)
        except ValueError:
            x = np.nan
        if mercado == "Goals Over/Under" and x == x:
            res = int((gl + gv > x) == (k == "Over"))
        elif mercado == "Asian Handicap" and x == x:
            # api-football pone la linea DEL LOCAL en las dos puntas (8941d35): Away +1 = visitante -1
            m = (gl - gv + x) if k == "Home" else (gv - gl - x)
            cuartos = [m - 0.25, m + 0.25] if abs((x * 4) % 2) == 1 else [m]
            res = float(np.mean([1 if q > 0 else 0.5 if q == 0 else 0 for q in cuartos]))
        elif mercado == "Match Winner":  # 28/12: faltaban 1X2, ambos, goles por equipo y corners
            res = int({"Home": gl > gv, "Draw": gl == gv, "Away": gl < gv}[sel])
        elif mercado == "Both Teams Score":
            res = int((gl > 0 and gv > 0) == (sel == "Yes"))
        elif mercado in ("Total - Home", "Total - Away") and x == x:
            g = gl if mercado.endswith("Home") else gv
            res = int((g > x) == (k == "Over"))
        elif mercado in ("Corners Over Under", "Home Corners Over/Under", "Away Corners Over/Under") and x == x:
            cl, cv = float(r.corners_local), float(r.corners_visitante)
            if cl == cl and cv == cv:
                n = cl + cv if mercado.startswith("Corners") else cl if mercado.startswith("Home") else cv
                res = int((n > x) == (k == "Over"))
    return p, (f"Pinnacle {mercado}" if p == p else ""), res


def desde_historial(desde):
    h = pd.read_csv(os.path.join(AQUI, "historial_picks.csv"))
    h = h[h.fecha >= desde].copy()
    h["publicado"] = ~h.nota.fillna("").str.contains("sin publicar")
    # el historial no guardaba la hora hasta el 24/12: vacio, no se inventa; desde ahi se anota al registrar
    h["hora_publicacion"] = h["hora_publicacion"].fillna("") if "hora_publicacion" in h else ""
    h["casa"] = np.where(h.nota.fillna("").str.contains("Bet365"), "Bet365", "Betano")
    # antes del plan no se anotaba stake: 1 u; desde el 24/12 se anota el de cada pick
    h["stake_u"] = pd.to_numeric(h["stake_u"], errors="coerce").fillna(1.0) if "stake_u" in h else 1.0
    h["recomendada"] = h.recomendada.eq("si")
    return h.rename(columns={"cuota": "cuota_tomada"})


def desde_pinnacle(desde):
    """Lista Pinnacle EN PRUEBA (Hoover 27/12, REVISION_FILTROS_2026-12-27.md): prueba_pinnacle.csv, 0,25 u, sin publicar."""
    f = os.path.join(AQUI, "prueba_pinnacle.csv")
    if not os.path.exists(f):
        return pd.DataFrame()
    p = pd.read_csv(f).drop_duplicates(["fixture_id", "mercado_api", "seleccion"], keep="first")
    reg = pd.to_datetime(p.registrado, utc=True).dt.tz_convert("America/Bogota")
    marcas = np.where(p.marca_ventaja2, "ventaja>=2%", "ventaja<2%") + np.where(p.marca_corner, ", corners", "")
    out = pd.DataFrame(dict(
        fecha=pd.to_datetime(p.fecha).dt.strftime("%Y-%m-%d"), hora_publicacion=reg.dt.strftime("%Y-%m-%d %H:%M"),
        origen="lista_pinnacle", publicado=False, recomendada=False, partido=p.partido.str.replace(" - ", "-", regex=False),
        fixture_id_prueba=p.fixture_id, mercado=p.mercado_api, mercado_api=p.mercado_api, seleccion=p.seleccion,
        pick=p.apuesta, linea=np.nan, casa="Bet365", cuota_tomada=p.cuota_b365,
        prob_modelo=(100 * p.PIN).round(1), stake_u=p.stake_u, resultado=np.nan, nota="prueba Pinnacle (sin publicar): " + marcas))
    return out[out.fecha >= desde]


def desde_pruebas(desde):
    f = os.path.join(AQUI, "prueba_8020.csv")
    if not os.path.exists(f):
        return pd.DataFrame()
    p = pd.read_csv(f)
    p = p.drop_duplicates(["fixture_id", "mercado_api", "seleccion"], keep="first")  # una fila por pick: la primera vez que salio
    reg = pd.to_datetime(p.registrado, utc=True).dt.tz_convert("America/Bogota")
    origen = np.select([p.nuestra & p.l8020, p.nuestra], ["nuestra_lista+8020", "nuestra_lista"], "lista_8020")
    out = pd.DataFrame(dict(
        fecha=pd.to_datetime(p.fecha).dt.strftime("%Y-%m-%d"), hora_publicacion=reg.dt.strftime("%Y-%m-%d %H:%M"),
        origen=origen, publicado=False, recomendada=p.nuestra.astype(bool), partido=p.partido.str.replace(" - ", "-", regex=False),
        fixture_id_prueba=p.fixture_id, mercado=p.mercado_api, mercado_api=p.mercado_api, seleccion=p.seleccion,
        pick=p.apuesta, linea=np.nan, casa="Bet365", cuota_tomada=p.cuota_b365,
        prob_modelo=np.where(p.nuestra, 100 * p.p_cons, 100 * p.p_mix).round(1), stake_u=1.0,
        resultado=np.nan, nota="prueba (sin publicar)"))
    return out[out.fecha >= desde]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", default="2026-12-14")
    a = ap.parse_args()
    P = cargar_partidos()
    base = pd.concat([desde_historial(a.desde), desde_pruebas(a.desde), desde_pinnacle(a.desde)], ignore_index=True)
    filas = []
    for i, row in base.iterrows():
        fidp = row.get("fixture_id_prueba")
        if pd.notna(fidp) and (P.fixture_id == fidp).any():
            r = P[P.fixture_id == fidp].iloc[0]
        else:
            r = buscar_fixture(P, row.fecha, str(row.partido))
        p, fuente, res_calc = cierre_y_resultado(row, r)
        res = row.get("resultado")
        res = res_calc if (pd.isna(res) or res == "") else float(res)
        cuota = pd.to_numeric(row.get("cuota_tomada"), errors="coerce")
        cj = 1 / p if p == p and p > 0 else np.nan
        gan = np.nan
        if res == res and cuota == cuota:
            # res: 1 gana, 0 pierde, 0.5 devuelve (empate de handicap), 0.75/0.25 medio ganado/medio perdido
            frac = {1: cuota - 1, 0: -1, 0.5: 0, 0.75: 0.5 * (cuota - 1), 0.25: -0.5}
            gan = row.stake_u * frac[res]
        nota = str(row.get("nota", "") if pd.notna(row.get("nota", "")) else "")
        if r is None and "/" not in str(row.partido):
            nota += " | sin fixture"
        filas.append(dict(
            id=f"{row.fecha}-{i:03d}", fecha=row.fecha, hora_publicacion=row.get("hora_publicacion", ""),
            origen=row.origen, publicado=bool(row.publicado), recomendada=bool(row.recomendada), partido=row.partido,
            fixture_id=None if r is None else int(r.fixture_id), inicio_utc=None if r is None else r.f.isoformat(),
            liga=None if r is None else r.liga, mercado=row.mercado, pick=row.pick, linea=row.get("linea"),
            casa=row.casa, cuota_tomada=cuota, prob_modelo=row.get("prob_modelo"), stake_u=row.stake_u,
            prob_cierre_pinnacle=None if p != p else round(p, 4), cuota_cierre_justa=None if cj != cj else round(cj, 3),
            clv_pct=None if (cj != cj or cuota != cuota) else round(100 * (cuota / cj - 1), 1),
            resultado=res, ganancia_u=gan, fuente_cierre=fuente if p == p else "", nota=nota.strip(" |")))
    out = pd.DataFrame(filas, columns=COLS)
    out.to_csv(SALIDA, index=False)
    con = out[out.resultado.notna() & out.cuota_tomada.notna()]
    print(f"{len(out)} picks -> {SALIDA}")
    print(f"con resultado y cuota: {len(con)} | ganados {int(con.resultado.sum())} | unidades {con.ganancia_u.sum():+.2f}")
    print(f"con cierre de Pinnacle: {out.clv_pct.notna().sum()} | CLV medio {out.clv_pct.mean():+.1f} %")
    print(f"sin fixture: {(out.nota.str.contains('sin fixture')).sum()}")


if __name__ == "__main__":
    main()
