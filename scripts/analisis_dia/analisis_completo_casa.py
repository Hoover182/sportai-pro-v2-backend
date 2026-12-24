"""Analisis del domingo: modelo de SportAI Pro (futbol_service de main, datos
frescos de analista-futbol) contra Betano en todos los mercados que se pueden
mapear, mas jugadores (modelo pre-registrado PREREGISTRO_jugadores.md, k=5)
contra Bet365 (la API no trae cuotas de jugador de Betano).

Uso: python analisis_domingo.py <scratchpad> <be_main/app/services> <analista>
"""
import json
import os
import re
import sys
import unicodedata

import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import estilo as ESTILO  # noqa: E402
import pandas as pd

SP, SERV, AN = sys.argv[1:4]
sys.path.insert(0, os.path.join(AN, "picks_v2"))
sys.path.insert(0, SERV)          # el modelo del backend (main) tiene prioridad
os.chdir(SERV)
import data_loader as DL  # noqa: E402
DL.CSV_FUTBOL = os.path.join(AN, "futbol_partidos.csv")
import futbol_service as FS  # noqa: E402
import simulator as SIM  # noqa: E402
from referencia import precios_por_nivel, ORDEN  # noqa: E402
from comun import DECISIVO  # noqa: E402
for _m in (DL, FS, SIM):
    assert os.path.abspath(_m.__file__).startswith(os.path.abspath(SERV)), _m.__file__
print("modelo de:", os.path.dirname(FS.__file__))

# ------------------------------------------------ capturas (como harness_jugadores)
CAP = {}
_og = SIM._grid_dixon_coles


def _grid(*a, **k):
    g = _og(*a, **k)
    CAP["grid"] = g.copy()
    return g


SIM._grid_dixon_coles = _grid
_ospf = FS.simular_partido_futbol


def _spf(*a, **kw):
    clip = lambda x, lo, hi: None if x is None or not np.isfinite(x) else float(np.clip(x, lo, hi))  # noqa: E731
    nombres = ["media_tiros_arco_a", "media_tiros_arco_b", "media_tiros_total_a", "media_tiros_total_b"]
    v = [a[7 + i] if len(a) > 7 + i else kw.get(n) for i, n in enumerate(nombres)]
    CAP["tiros"] = {"arco_l": clip(v[0], SIM.TIROS_ARCO_MIN, SIM.TIROS_ARCO_MAX),
                    "arco_v": clip(v[1], SIM.TIROS_ARCO_MIN, SIM.TIROS_ARCO_MAX),
                    "total_l": clip(v[2], SIM.TIROS_TOTAL_MIN, SIM.TIROS_TOTAL_MAX),
                    "total_v": clip(v[3], SIM.TIROS_TOTAL_MIN, SIM.TIROS_TOTAL_MAX),
                    "k_arco_l": kw.get("k_tiros_arco_a"), "k_arco_v": kw.get("k_tiros_arco_b"),
                    "k_total_l": kw.get("k_tiros_total_a"), "k_total_v": kw.get("k_tiros_total_b")}
    return _ospf(*a, **kw)


FS.simular_partido_futbol = _spf

# ------------------------------------------------ confiabilidad por mercado (backtests)
CONF = {
    "1x2": ("MEDIA", "1X2 paso su backtest, pero no le gana al mercado y subestima favoritos fuertes (~7 pt)"),
    "hcp": ("MEDIA", "handicap sale del 1X2; sin backtest propio"),
    "goles": ("BAJA", "goles O/U NO paso el backtest (oculto en la app)"),
    "ambos": ("BAJA", "ambos marcan NO paso el backtest (el peor mercado)"),
    "goles_eq": ("BAJA", "goles por equipo NO paso el backtest"),
    "1t": ("BAJA", "primer tiempo sin backtest"),
    "corners": ("BAJA", "corners NO paso; en el tracking el over por equipo salio inflado ~11 pt"),
    "tarjetas": ("NO USAR", "el modelo sobreestima tarjetas en nuestros datos y la casa cuenta distinto"),
    "tiros": ("MEDIA", "remates (partido y visitante) pasaron el backtest; tracking: el over sale mejor de lo prometido, el under peor"),
    "arco_total": ("BAJA", "tiros al arco del partido NO paso el backtest (pre-registro abierto, evaluacion marzo)"),
    "2t": ("BAJA", "segundo tiempo sin backtest"),
    "jugador": ("MEDIA-ALTA", "jugador gol / tiro al arco / 2+ tiros pasaron el backtest SOLO con titular confirmado"),
}


def ou(d, linea, lado):
    v = d.get(float(linea)) or d.get(f"{float(linea):.1f}") or d.get(str(linea))
    return None if v is None else v["over" if lado == "Over" else "under"]


def ah(sim, sel):
    """Asian handicap Betano 'Home -1' / 'Away +0.5' -> (p_gana, p_push) con
    la tabla del local de produccion; los de cuarto se saltean."""
    m = re.match(r"(Home|Away) ([+-]?\d+(?:\.\d+)?)$", sel)
    if not m:
        return None
    lado, h = m.group(1), float(m.group(2))
    if abs(h * 2 - round(h * 2)) > 1e-9:   # cuartos (x.25 / x.75)
        return None
    # api-football pone la linea DEL LOCAL en los dos lados ("Home +2" / "Away +2" = local +2 / visitante -2), igual que
    # picks_v2/liquidar.py. Hasta el 21/12 aca se leia "Away +2" como visitante +2 (prob y texto al reves).
    linea = h
    tabla_ah = sim["handicap_asiatico"]
    r = tabla_ah.get(float(linea)) or tabla_ah.get(f"{linea:.1f}")
    if r is None:
        return None
    return (r["cubre"], r["push"]) if lado == "Home" else (r["no_cubre"], r["push"])


def modelo(sim, mercado, sel):
    """(prob, push, clase) del modelo para la seleccion de Betano, o None."""
    pl, pe, pv = sim["prob_local"], sim["prob_empate"], sim["prob_visitante"]
    if mercado == "Match Winner":
        return {"Home": pl, "Draw": pe, "Away": pv}.get(sel), 0, "1x2"
    if mercado == "Double Chance":
        return {"Home/Draw": sim["prob_1x"], "Draw/Away": sim["prob_x2"], "Home/Away": sim["prob_12"]}.get(sel), 0, "1x2"
    # Empate no va y handicaps enteros: probabilidad CONDICIONADA a que no haya
    # devolucion (como el precio justo de referencia.py, 2 vias sin margen);
    # el signo del valor es el mismo: (1 - p_dev) * (q * cuota - 1).
    if mercado == "Home/Away":
        return {"Home": pl / (pl + pv), "Away": pv / (pl + pv)}.get(sel), 0, "1x2"
    if mercado == "Asian Handicap":
        r = ah(sim, sel)
        return (r[0] / (1 - r[1]), 0, "hcp") if r and r[1] < 1 else None
    if mercado == "First Half Winner":
        return {"Home": sim["prob_1t_local"], "Draw": sim["prob_1t_empate"], "Away": sim["prob_1t_visitante"]}.get(sel), 0, "1t"
    if mercado == "Second Half Winner":
        return {"Home": sim["prob_2t_local"], "Draw": sim["prob_2t_empate"], "Away": sim["prob_2t_visitante"]}.get(sel), 0, "2t"
    if mercado == "Both Teams Score":
        p = sim["prob_ambos_marcan"]
        return {"Yes": p, "No": 1 - p}.get(sel), 0, "ambos"
    m = re.match(r"(Over|Under) (\d+(?:\.5))$", sel)
    if not m:
        return None
    lado, linea = m.group(1), m.group(2)
    tabla = {"Goals Over/Under": ("goles_ou", "goles"), "Total - Home": ("goles_ou_local", "goles_eq"),
             "Total - Away": ("goles_ou_visitante", "goles_eq"), "Corners Over Under": ("corners_ou", "corners"),
             "Home Corners Over/Under": ("corners_ou_local", "corners"),
             "Away Corners Over/Under": ("corners_ou_visitante", "corners"),
             "Cards Over/Under": ("tarjetas_ou", "tarjetas"), "Home Team Total Cards": ("tarjetas_ou_local", "tarjetas"),
             "Away Team Total Cards": ("tarjetas_ou_visitante", "tarjetas"),
             # 19/12: estaban en las cuotas de Bet365 y no se leian (auditoria de mercados)
             "Total Shots": ("tiros_total_ou", "tiros"), "Away Player Shots Total": ("tiros_total_ou_visitante", "tiros"),
             "Total ShotOnGoal": ("tiros_arco_ou", "arco_total")}.get(mercado)
    if not tabla:
        return None
    p = ou(sim.get(tabla[0]) or {}, linea, lado)
    return (p, 0, tabla[1]) if p is not None else None


ES = {"Match Winner": "Resultado", "Double Chance": "Doble oportunidad", "Home/Away": "Empate no va",
      "Asian Handicap": "Handicap", "First Half Winner": "Resultado 1er tiempo", "Both Teams Score": "Ambos marcan",
      "Goals Over/Under": "Goles del partido", "Total - Home": "Goles de {L}", "Total - Away": "Goles de {V}",
      "Corners Over Under": "Corners del partido", "Home Corners Over/Under": "Corners de {L}",
      "Away Corners Over/Under": "Corners de {V}", "Total Shots": "Remates del partido",
      "Away Player Shots Total": "Remates de {V}", "Total ShotOnGoal": "Tiros al arco del partido",
      "Second Half Winner": "Resultado 2do tiempo", "Cards Over/Under": "Tarjetas del partido",
      "Home Team Total Cards": "Tarjetas de {L}", "Away Team Total Cards": "Tarjetas de {V}"}


def texto(m, sel, L, V):
    mm = re.match(r"(Home|Away) ([+-]?\d+(?:\.\d+)?)$", str(sel)) if "Handicap" in m else None
    if mm:   # linea del local en los dos lados: el visitante lleva el signo contrario
        h = float(mm.group(2))
        return f"{ES.get(m, m).format(L=L, V=V)}: " + (f"{L} {h:+g}" if mm.group(1) == "Home" else f"{V} {-h:+g}")
    s = (sel.replace("Home/Draw", f"{L} o empate").replace("Draw/Away", f"empate o {V}")
         .replace("Home/Away", f"{L} o {V}").replace("Home", L).replace("Away", V).replace("Draw", "empate")
         .replace("Over", "mas de").replace("Under", "menos de").replace("Yes", "si").replace("No", "no"))
    return f"{ES.get(m, m).format(L=L, V=V)}: {s}"


# ------------------------------------------------ jugadores (PREREGISTRO_jugadores.md, k = 5)
K_JUG, P_MAX, MIN_TIT = 5.0, 0.95, 5
SERIES = {"J-gol": ("goles", "goles", 1), "J-arco": ("tiros_arco", "tiros_arco", 1),
          "J-tiros2": ("tiros_total", "tiros_total", 2)}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", " ", s).split()


def cargar_jugadores(p):
    j = pd.read_csv(os.path.join(AN, "jugadores_partidos.csv"), low_memory=False)
    j["t"] = pd.to_datetime(j["fecha"], errors="coerce", utc=True)
    ahora = pd.Timestamp.now(tz="UTC")
    j = j[(j["minutos"].fillna(0) > 0) & (j["t"] >= ahora - pd.Timedelta(days=365))].copy()
    j["titular"] = j["titular"].astype(str).str.lower().isin(["true", "1"])
    j["pos"] = j["posicion"].fillna("?").astype(str).str[0]
    j["goles"] = j["goles"].fillna(0)
    for col in ("tiros_arco", "tiros_total"):
        hay = j.groupby("fixture_id")[col].transform(lambda x: x.notna().any())
        j[col] = np.where(hay, j[col].fillna(0), np.nan)
    q = p.drop_duplicates("fixture_id").set_index("fixture_id")
    for col in ("goles", "tiros_arco", "tiros_total"):
        loc = j["fixture_id"].map(pd.to_numeric(q[f"{col}_local"], errors="coerce"))
        vis = j["fixture_id"].map(pd.to_numeric(q[f"{col}_visitante"], errors="coerce"))
        j[f"eq_{col}"] = np.where(j["condicion"] == "local", loc, vis)
        if col != "goles":
            j.loc[j[f"eq_{col}"].fillna(0) <= 0, f"eq_{col}"] = np.nan
    tpos = {}
    for pos, g in j.groupby("pos"):
        d = {}
        for s, (cj, ce, u) in SERIES.items():
            ok = g[cj].notna() & g[f"eq_{ce}"].notna()
            e = (g.loc[ok, f"eq_{ce}"] * g.loc[ok, "minutos"] / 90).sum()
            d[s + "_share"] = float(g.loc[ok, cj].sum() / e) if e > 0 else 0.0
            tit = g[ok & g["titular"]]
            d[s + "_rate"] = float((tit[cj] >= u).mean()) if len(tit) else 0.0
        tpos[pos] = d
    return j, tpos


def prob_goles(marg, p):
    n = np.arange(len(marg))
    return float(np.sum(marg * (1 - (1 - p) ** n)))


def prob_nb(mu, k, u):
    if mu is None or not np.isfinite(mu) or mu <= 0:
        return np.nan
    if k is None:
        p0 = np.exp(-mu); p1 = mu * p0
    else:
        q = k / (k + mu); p0 = q ** k; p1 = k * (mu / (k + mu)) * p0
    return float(1 - p0) if u == 1 else float(1 - p0 - p1)


def xi_probable(j, p, equipo, fid_partido):
    """Titulares del ultimo partido del equipo (21 dias). No es la alineacion
    confirmada: se avisa en el informe."""
    pt = p[((p.equipo_local == equipo) | (p.equipo_visitante == equipo)) & p.estado.isin(["FT", "AET", "PEN"])]
    pt = pt[pd.to_datetime(pt.fecha, utc=True) >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=21)]
    for _, r in pt.sort_values("fecha", ascending=False).iterrows():
        cond = "local" if r.equipo_local == equipo else "visitante"
        x = j[(j.fixture_id == r.fixture_id) & (j.condicion == cond) & j.titular]
        if len(x) >= 9:
            return x, r.fecha
    return None, None


def jugadores_partido(j, tpos, p, fila, sim):
    out = []
    grid = CAP.get("grid")
    tir = CAP.get("tiros") or {}
    if grid is None:
        return out
    for lado, equipo in (("l", fila.equipo_local), ("v", fila.equipo_visitante)):
        xi, desde = xi_probable(j, p, equipo, fila.fixture_id)
        if xi is None:
            continue
        marg = grid.sum(axis=1) if lado == "l" else grid.sum(axis=0)
        filas = []
        for _, r in xi.iterrows():
            h = j[j.player_id == r.player_id]
            tit = h[h.titular]
            if len(tit) < MIN_TIT:
                continue
            f = min(tit.sort_values("t").tail(10)["minutos"].mean() / 90, 1.0)
            d = {"jugador": r.jugador, "equipo": equipo, "pos": r.pos, "lado": lado, "xi_de": desde,
                 "n_tit": len(tit)}
            for s, (cj, ce, u) in SERIES.items():
                ok = h[cj].notna() & h[f"eq_{ce}"].notna()
                x = h.loc[ok, cj].sum()
                e = (h.loc[ok, f"eq_{ce}"] * h.loc[ok, "minutos"] / 90).sum()
                tbar = h.loc[ok, f"eq_{ce}"].mean() if ok.any() else np.nan
                spos = tpos.get(r.pos, {}).get(s + "_share", 0.0)
                if not np.isfinite(tbar) or ok[h.titular].sum() < MIN_TIT:
                    d[s + "_parte"] = np.nan
                    continue
                den = e + K_JUG * tbar
                share = (x + K_JUG * spos * tbar) / den if den > 0 else spos
                d[s + "_parte"] = min(share * f, P_MAX)
                d[s + "_hist"] = float((h.loc[ok & h.titular, cj] >= u).mean())
            filas.append(d)
        if not filas:
            continue
        t = pd.DataFrame(filas)
        for s in SERIES:   # enmienda 5: no repartir mas que el equipo
            tot = t[s + "_parte"].sum()
            if tot > 1:
                t[s + "_parte"] = t[s + "_parte"] / tot
        for _, r in t.iterrows():
            d = r.to_dict()
            d["J-gol"] = prob_goles(marg, r["J-gol_parte"]) if np.isfinite(r["J-gol_parte"]) else np.nan
            for s, clave in (("J-arco", "arco"), ("J-tiros2", "total")):
                mu = tir.get(f"{clave}_{lado}")
                d[s] = prob_nb(None if mu is None or not np.isfinite(r[s + "_parte"]) else r[s + "_parte"] * mu,
                               tir.get(f"k_{clave}_{lado}"), SERIES[s][2])
            out.append(d)
    return out


def cuota_jugador(bks, nombre):
    """Cuota de Bet365 'Anytime Goal Scorer' para el jugador (match por apellido + inicial)."""
    b = next((x for x in bks if x["name"] == "Bet365"), None)
    if not b:
        return None
    toks = norm(nombre)
    if not toks:
        return None
    for bet in b["bets"]:
        if bet["name"] != "Anytime Goal Scorer":
            continue
        for v in bet["values"]:
            vt = norm(v["value"])
            if vt and vt[-1] == toks[-1] and vt[0][0] == toks[0][0]:
                return float(v["odd"])
    return None


# ------------------------------------------------ main
def main():
    partidos = pd.read_csv(os.path.join(SP, "dom_partidos.csv")); partidos["fixture_id"] = partidos.fixture_id.astype(int)
    dat = json.load(open(os.path.join(SP, "dom_odds.json")))
    info, odds = dat["info"], dat["odds"]
    df = FS.cargar_df()
    p_all = pd.read_csv(DL.CSV_FUTBOL, low_memory=False)
    j, tpos = cargar_jugadores(p_all)
    filas, jug = [], []
    for _, fila in partidos.iterrows():
        fid = str(fila.fixture_id)
        bks = odds.get(fid, [])
        casas = {b["name"]: {bet["name"]: {str(v["value"]): float(v["odd"]) for v in bet["values"]
                                           if re.match(r"^\d+(\.\d+)?$", str(v["odd"]))} for bet in b["bets"]}
                 for b in bks}
        ronda = info.get(fid, {}).get("ronda", "")
        inicio = pd.Timestamp(fila.fecha)
        inicio = inicio.tz_localize("UTC") if inicio.tzinfo is None else inicio
        hora = inicio.tz_convert("America/Bogota").strftime("%H:%M")
        partido = f"{fila.equipo_local} - {fila.equipo_visitante}"
        contexto = []
        if DECISIVO.search(ronda):
            contexto.append(f"DECISIVO ({ronda})")
        if re.search(r"cup|copa|pokal|beker|ta[cÃ§]a|coupe|coppa|trophy|kupa|kubok|puchar|cupa|kupasi|shield|troph|campeones|campeÃ³n de", fila.liga, re.I):
            contexto.append("copa")
        CAP.clear()
        try:
            sim, sa, sb = FS.simular(df, fila.equipo_local, fila.equipo_visitante)
        except Exception as e:
            print("sin modelo:", partido, e)
            continue
        if sim is None:
            print("sin modelo (simular devolvio vacio):", partido)
            continue
        if not hasattr(FS, "ESTILO"): sim, _ = ESTILO.ajustar_sim(sim, p_all, fila.equipo_local, fila.equipo_visitante, inicio)   # estilo v1+v2 (19-20/12)
        n_min = min(sa.get("n_partidos", 0), sb.get("n_partidos", 0))
        stats_ok = min(sa.get("n_partidos_stats_12m", 0) or 0, sb.get("n_partidos_stats_12m", 0) or 0) >= 3
        if n_min < 10:
            contexto.append(f"poca historia ({n_min} partidos)")
        precios = precios_por_nivel(casas) if casas else {}
        for m, sels in casas.get(os.environ.get("CASA","Betano"), {}).items():
            for sel, cuota in sels.items():
                r = modelo(sim, m, sel)
                if not r or r[0] is None:
                    continue
                pm, push, clase = r
                if clase in ("corners", "tarjetas", "tiros", "arco_total") and not stats_ok:
                    continue
                niv = precios.get((m, sel), {})
                nivel = next((n for n in ORDEN if n in niv), None)
                pj = niv.get(nivel) if nivel else None
                ev_m = pm * cuota + push - 1
                ev_j = None if pj is None else pj * cuota - 1   # el justo ya trata el push como el mercado
                conf, nota = CONF[clase]
                filas.append(dict(hora=hora, liga=fila.liga, partido=partido, ronda=ronda, contexto="; ".join(contexto),
                                  mercado_api=m, seleccion=sel, apuesta=texto(m, sel, fila.equipo_local, fila.equipo_visitante),
                                  clase=clase, confiabilidad=conf, nota_confiabilidad=nota,
                                  prob_modelo=round(pm, 4), push=round(push, 4), cuota_betano=cuota, casa=os.environ.get("CASA","Betano"),
                                  prob_implicita=round(1 / cuota, 4), prob_mercado_justa=None if pj is None else round(pj, 4),
                                  nivel_referencia=nivel, valor_modelo=round(ev_m, 4),
                                  valor_mercado=None if ev_j is None else round(ev_j, 4), fixture_id=int(fid)))
        if not contexto or contexto == ["copa"]:
            for d in jugadores_partido(j, tpos, p_all, fila, sim):
                d.update(hora=hora, liga=fila.liga, partido=partido, contexto="; ".join(contexto),
                         cuota_b365_gol=cuota_jugador(bks, d["jugador"]), fixture_id=int(fid))
                jug.append(d)
    t = pd.DataFrame(filas)
    t.to_csv(os.path.join(SP, "dom_mercados.csv"), index=False)
    pd.DataFrame(jug).to_csv(os.path.join(SP, "dom_jugadores.csv"), index=False)
    print(len(t), "selecciones de Betano comparadas en", t.fixture_id.nunique(), "partidos;", len(jug), "jugadores")


main()

