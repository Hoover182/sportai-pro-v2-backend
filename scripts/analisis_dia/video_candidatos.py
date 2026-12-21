"""Candidatos para el video de probabilidades (Datos del Futbol), a partir de
analisis_completo.py (dom_mercados_rank.csv / dom_jugadores.csv del dia).

Uso: python video_candidatos.py <carpeta del dia> <analista> <wt-guion/scripts>
"""
import os
import sys

import numpy as np
import pandas as pd

DIA, AN, GUION = sys.argv[1:4]
sys.path.insert(0, GUION)
import guion_tiktok as G  # noqa: E402

LIGAS_TOP = {"Premier League": 1.0, "La Liga": 1.0, "Serie A": 0.95, "Bundesliga": 0.9, "Ligue 1": 0.8,
             "Primeira Liga": 0.6, "Eredivisie": 0.6, "Pro League Belgica": 0.5, "Super Lig Turquia": 0.6,
             "Liga Colombia": 0.9, "Liga Profesional Argentina": 0.8}

t = pd.read_csv(os.path.join(DIA, "dom_mercados_rank.csv"))
j = pd.read_csv(os.path.join(DIA, "dom_jugadores.csv"))
hist = pd.read_csv(os.path.join(AN, "futbol_partidos.csv"), low_memory=False)
hist["f"] = pd.to_datetime(hist["fecha"], errors="coerce", utc=True)
hist = hist[hist["f"] < pd.Timestamp.now(tz="UTC")]
jp = pd.read_csv(os.path.join(AN, "jugadores_partidos.csv"), low_memory=False,
                 usecols=["fixture_id", "jugador", "fecha", "titular", "minutos", "goles", "tiros_total", "tiros_arco"])

dec = t.contexto.fillna("").str.contains("DECISIVO|poca")
corner_eq_over = t.mercado_api.str.contains("Home Corners|Away Corners") & t.seleccion.str.startswith("Over")
ok = (~dec) & (t.confiabilidad != "NO USAR") & ~corner_eq_over & t.liga.isin(LIGAS_TOP)
cand = t[ok & (t.cuota_betano >= 1.50) & (t.p_min >= 0.60)].copy()
cand["tiene_valor"] = cand.valor_cons > 0

jj = j[~j.contexto.fillna("").str.contains("DECISIVO|poca") & j.liga.isin(LIGAS_TOP)].copy()
filas_j = []
for _, r in jj.iterrows():
    for s, txt, umbral in (("J-gol", "marca", 0.40), ("J-arco", "1+ tiro al arco", 0.65), ("J-tiros2", "2+ tiros", 0.70)):
        p, h = r[s], r.get(s + "_hist")
        if np.isfinite(p) and p >= umbral and (not np.isfinite(h) or h >= p - 0.10):
            filas_j.append(dict(fixture_id=r.fixture_id, hora=r.hora, partido=r.partido, jugador=r.jugador,
                                equipo=r.equipo, mercado=txt, prob=p, hist_tit=h, cuota_min=round(1 / p, 2),
                                b365=r.cuota_b365_gol if s == "J-gol" else np.nan))
J = pd.DataFrame(filas_j)


def ultimos_jugador(nombre, n=5):
    x = jp[(jp.jugador == nombre) & (jp.titular.astype(str).str.lower().isin(["true", "1"]))]
    x = x.sort_values("fecha").tail(n)
    return {"n": len(x), "goles": int(x.goles.fillna(0).sum()),
            "arco": x.tiros_arco.fillna(0).astype(int).tolist(), "tiros": x.tiros_total.fillna(0).astype(int).tolist()}


partidos = []
for fid, g in cand.groupby("fixture_id"):
    p0 = g.iloc[0]
    L, V = p0.partido.split(" - ", 1)
    picks = g.sort_values(["tiene_valor", "p_min"], ascending=False).drop_duplicates("clase").head(3)
    jug = J[J.fixture_id == fid].sort_values("prob", ascending=False).head(1) if len(J) else pd.DataFrame()
    puntaje = LIGAS_TOP[p0.liga] + 0.2 * len(picks) + 0.3 * picks.tiene_valor.sum() + 0.2 * (len(jug) > 0) \
        + 0.1 * (picks.cuota_betano >= 1.40).sum()
    partidos.append((puntaje, fid, p0, L, V, picks, jug))

partidos.sort(key=lambda x: -x[0])
for puntaje, fid, p0, L, V, picks, jug in partidos[:8]:
    sl, sv = G.stats_equipo(hist, L), G.stats_equipo(hist, V)
    hh = G.h2h(hist, L, V)
    cur = G.datos_curiosos(hist, L, V, sl, sv, hh)
    print(f"\n### {p0.hora} | {p0.liga} | {p0.partido} | puntaje {puntaje:.2f} | {p0.ronda}")
    print(f"  forma (ult. 5): {L} {sl.get('forma5')} gf {sl.get('gf', 0):.1f} gc {sl.get('gc', 0):.1f} | "
          f"{V} {sv.get('forma5')} gf {sv.get('gf', 0):.1f} gc {sv.get('gc', 0):.1f}")
    for _, c in enumerate(cur[:4]):
        print("  dato:", c[1])
    for _, r in picks.iterrows():
        print(f"  PICK {r.apuesta} | modelo {r.prob_modelo:.1%} | mercado {r.p_ref:.1%} | Betano {r.cuota_betano} "
              f"| implicita {r.prob_implicita:.1%} | valor {'SI' if r.tiene_valor else 'no'} ({r.valor_cons:+.1%}) | {r.confiabilidad}")
    for _, r in jug.iterrows():
        u = ultimos_jugador(r.jugador)
        print(f"  JUGADOR {r.jugador} {r.mercado} | modelo {r.prob:.1%} | como titular {r.hist_tit:.0%} | cuota min {r.cuota_min} "
              f"| B365 gol {r.b365} | ult {u['n']} titularidades: goles {u['goles']}, al arco {u['arco']}, tiros {u['tiros']}")
