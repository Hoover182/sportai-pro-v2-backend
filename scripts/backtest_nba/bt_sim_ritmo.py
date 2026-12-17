"""SIM-P (ritmo y eficiencia) y regla de consenso, partes A y B1 de PREREGISTRO_de_futbol.md.

Uso (desde backend/):
  python scripts/backtest_nba/bt_sim_ritmo.py ajuste   # c en 2024-25 -> parametros_sim_ritmo.json (una sola vez)
  python scripts/backtest_nba/bt_sim_ritmo.py evaluar  # 2021-22 -> resultados_sim_ritmo.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

AQUI = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_model as M  # noqa: E402
import bt_equipo as BE  # noqa: E402
import bt_jugadores as BTJ  # noqa: E402
import bt_puntos_equipo as PE  # noqa: E402

CSV = os.path.join(AQUI, "..", "..", "app", "services", "nba_partidos.csv")
CS = np.round(np.arange(0.5, 4.0001, 0.1), 2)
N_SIM, SEMILLA, LOCALIA = 20000, 2026, 0.75
K_TOTAL, K_GANADOR, K_PTS = 1.3, 0.7, 1.15
UMBRAL, B = 0.55, 2000
F_PARAM = os.path.join(AQUI, "parametros_sim_ritmo.json")
F_RES = os.path.join(AQUI, "resultados_sim_ritmo.json")


def posesiones(fga, oreb, tov, fta):
    return fga - oreb + tov + 0.44 * fta


def tabla_ritmo(p: pd.DataFrame) -> pd.DataFrame:
    """Una fila por equipo y partido con ritmo, eficiencia ofensiva y defensiva."""
    pl = posesiones(p.fga_local, p.reb_of_local, p.perdidas_local, p.tl_a_local)
    pv = posesiones(p.fga_visitante, p.reb_of_visitante, p.perdidas_visitante, p.tl_a_visitante)
    ritmo = (pl + pv) / 2
    base = dict(game_id=p.game_id, fecha=p.fecha.astype(str), ritmo=ritmo)
    loc = pd.DataFrame(dict(base, team_id=p.id_local.astype(int), ofe=p.puntos_local / pl, de=p.puntos_visitante / pv))
    vis = pd.DataFrame(dict(base, team_id=p.id_visitante.astype(int), ofe=p.puntos_visitante / pv, de=p.puntos_local / pl))
    return pd.concat([loc, vis], ignore_index=True).sort_values(["fecha", "game_id"], kind="stable").reset_index(drop=True)


def liga_ref(p: pd.DataFrame, fecha: str) -> tuple[float, float]:
    previos = p[p.fecha.astype(str) < fecha]
    f = pd.Timestamp(fecha)
    rec = previos[pd.to_datetime(previos.fecha) >= f - pd.Timedelta(days=60)]
    if len(rec) < 100:
        rec = previos.tail(300)
    pl = posesiones(rec.fga_local, rec.reb_of_local, rec.perdidas_local, rec.tl_a_local)
    pv = posesiones(rec.fga_visitante, rec.reb_of_visitante, rec.perdidas_visitante, rec.tl_a_visitante)
    ritmo = float(((pl + pv) / 2).mean())
    efi = float((rec.puntos_local.sum() + rec.puntos_visitante.sum()) / (pl.sum() + pv.sum()))
    return ritmo, efi


def entradas_sim(p: pd.DataFrame, rt: pd.DataFrame, temporada: str) -> pd.DataFrame:
    """Por partido: ritmo esperado, desvio del ritmo y eficiencias esperadas (solo datos anteriores)."""
    filas = []
    for g in p[p.temporada == temporada].itertuples():
        f = str(g.fecha)
        ul = rt[(rt.team_id == int(g.id_local)) & (rt.fecha < f)].tail(10)
        uv = rt[(rt.team_id == int(g.id_visitante)) & (rt.fecha < f)].tail(10)
        if len(ul) < 10 or len(uv) < 10:
            continue
        r_liga, e_liga = liga_ref(p, f)
        ritmo = ul.ritmo.mean() * uv.ritmo.mean() / r_liga
        sd = float(pd.concat([ul.ritmo, uv.ritmo]).std())
        e_l = ul.ofe.mean() * uv.de.mean() / e_liga
        e_v = uv.ofe.mean() * ul.de.mean() / e_liga
        filas.append(dict(game_id=g.game_id, ritmo=ritmo, sd_ritmo=sd, e_l=e_l, e_v=e_v))
    return pd.DataFrame(filas)


def simular(fila, c: float, lineas: dict, rng_z) -> dict:
    """Probabilidades de SIM-P para un partido con numeros aleatorios comunes (rng_z = (z_pos, z_l, z_v))."""
    zp, zl, zv = rng_z
    pos = np.maximum(fila.ritmo + fila.sd_ritmo * zp, 50.0)
    ml, mv = pos * fila.e_l + LOCALIA, pos * fila.e_v - LOCALIA
    pl = ml + c * np.sqrt(np.maximum(ml, 1.0)) * zl
    pv = mv + c * np.sqrt(np.maximum(mv, 1.0)) * zv
    return dict(total=float(np.mean(pl + pv > lineas["total"])), pts_l=float(np.mean(pl > lineas["pts_l"])),
                pts_v=float(np.mean(pv > lineas["pts_v"])), ganador=float(np.mean(pl > pv)))


def armar(temporada: str):
    p = pd.read_csv(CSV, dtype={"game_id": str})
    largo = M.partidos_por_equipo(p)
    eq = BE.casos(p, largo, temporada).set_index("game_id")
    pe = PE.casos(p, largo, temporada)
    pe_l = pe[pe.lado == "local"].set_index("game_id")
    pe_v = pe[pe.lado == "visitante"].set_index("game_id")
    ent = entradas_sim(p, tabla_ritmo(p), temporada).set_index("game_id")
    ids = [g for g in ent.index if g in eq.index and g in pe_l.index and g in pe_v.index]
    return ent.loc[ids], eq.loc[ids], pe_l.loc[ids], pe_v.loc[ids]


def probs_sim(ent, eq, pe_l, pe_v, c):
    rng = np.random.default_rng(SEMILLA)
    out = []
    for gid in ent.index:
        z = (rng.standard_normal(N_SIM), rng.standard_normal(N_SIM), rng.standard_normal(N_SIM))
        lin = dict(total=eq.at[gid, "linea_tot"], pts_l=pe_l.at[gid, "linea"], pts_v=pe_v.at[gid, "linea"])
        out.append(dict(game_id=gid, **simular(ent.loc[gid], c, lin, z)))
    return pd.DataFrame(out).set_index("game_id")


def brier_medio(s, eq, pe_l, pe_v):
    b_tot = BTJ.brier(s.total, eq.ev_total)
    b_pts = BTJ.brier(np.r_[s.pts_l.to_numpy(), s.pts_v.to_numpy()], np.r_[pe_l.over.to_numpy(), pe_v.over.to_numpy()])
    return (b_tot + b_pts) / 2


def ajuste():
    if os.path.exists(F_PARAM):
        sys.exit("parametros_sim_ritmo.json ya existe: el pre-registro no permite re-ajustar")
    ent, eq, pe_l, pe_v = armar("2024-25")
    bs = {float(c): round(brier_medio(probs_sim(ent, eq, pe_l, pe_v, c), eq, pe_l, pe_v), 6) for c in CS}
    c = min(bs, key=lambda x: (bs[x], x))
    out = dict(temporada_ajuste="2024-25", partidos=int(len(ent)), c=c, borde=c in (float(CS[0]), float(CS[-1])),
               brier_por_c=bs, freq_total=round(float(eq.ev_total.mean()), 4),
               freq_pts=round(float(np.r_[pe_l.over, pe_v.over].mean()), 4), freq_ganador=round(float(eq.ev_ganador.mean()), 4))
    with open(F_PARAM, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print({k: v for k, v in out.items() if k != "brier_por_c"})


def criterios(p, y, gid, freq):
    d = pd.DataFrame(dict(game_id=gid, over=y, p=p, p_fija=freq))
    r = BTJ.resumen(d, "p")
    ic, mej = BTJ.ic_mejora(d, "p_fija", "p")
    gaps = [t["gap"] for t in r["calibracion"] if t["n"] >= 100]
    c0 = bool(ic[0] > 0 and r["brier"] < BTJ.brier(d.p_fija, d.over))
    c2 = bool(gaps) and max(gaps) <= 0.05
    return dict(brier=r["brier"], brier_fija=round(BTJ.brier(d.p_fija, d.over), 5), ic90_mejora=ic, calibracion=r["calibracion"],
                C0=c0, C2=c2, sirve=bool(c0 and c2))


def consenso(p_mod, p_sim, y, gid):
    lado_mod = np.where(p_mod >= UMBRAL, 1, np.where(p_mod <= 1 - UMBRAL, 0, -1))
    lado_sim = np.where(p_sim >= UMBRAL, 1, np.where(p_sim <= 1 - UMBRAL, 0, -1))
    m_mod = lado_mod >= 0
    m_con = m_mod & (lado_sim == lado_mod)
    hit = (lado_mod == y).astype(float)
    gid = np.asarray(gid)
    unicos = np.unique(gid)
    idx_por = {g: np.flatnonzero(gid == g) for g in unicos}
    rng = np.random.default_rng(SEMILLA)
    difs = []
    for _ in range(B):
        sel = np.concatenate([idx_por[g] for g in rng.choice(unicos, len(unicos))])
        mm, mc = m_mod[sel], m_con[sel]
        if mc.sum() and mm.sum():
            difs.append(hit[sel][mc].mean() - hit[sel][mm].mean())
    a_mod, a_con = float(hit[m_mod].mean()), float(hit[m_con].mean()) if m_con.any() else float("nan")
    ic = [round(float(np.percentile(difs, 5)), 4), round(float(np.percentile(difs, 95)), 4)]
    entra = bool(m_con.any() and a_con >= 0.524 and a_con > a_mod and ic[0] > -0.01)
    return dict(picks_modelo=int(m_mod.sum()), acierto_modelo=round(a_mod, 4), picks_consenso=int(m_con.sum()),
                acierto_consenso=round(a_con, 4), ic90_dif=ic, entra=entra)


def evaluar():
    with open(F_PARAM, encoding="utf-8") as f:
        par = json.load(f)
    ent, eq, pe_l, pe_v = armar("2021-22")
    s = probs_sim(ent, eq, pe_l, pe_v, par["c"])
    gid = ent.index.to_numpy()
    mod_tot = norm.sf(eq.linea_tot, eq.mu_tot, K_TOTAL * eq.sigma)
    mod_gan = norm.sf(0.0, eq.mu_mar, K_GANADOR * eq.sigma)
    mod_pl = norm.sf(pe_l.linea, pe_l.mu, K_PTS * pe_l.sigma)
    mod_pv = norm.sf(pe_v.linea, pe_v.mu, K_PTS * pe_v.sigma)
    mercados = {
        "total": (s.total.to_numpy(), mod_tot, eq.ev_total.to_numpy(), gid, par["freq_total"]),
        "ganador": (s.ganador.to_numpy(), mod_gan, eq.ev_ganador.to_numpy(), gid, par["freq_ganador"]),
        "puntos_equipo": (np.r_[s.pts_l, s.pts_v], np.r_[mod_pl, mod_pv], np.r_[pe_l.over, pe_v.over], np.r_[gid, gid], par["freq_pts"]),
    }
    res = dict(c=par["c"], temporada="2021-22", partidos=int(len(ent)), mercados={})
    for m, (ps, pm, y, g, fr) in mercados.items():
        a = criterios(ps, y, g, fr)
        a["brier_modelo_informativo"] = round(BTJ.brier(pm, y), 5)
        a["correlacion_con_modelo"] = round(float(np.corrcoef(ps, pm)[0, 1]), 3)
        a["B1_consenso"] = consenso(np.asarray(pm), ps, y, g) if a["sirve"] else "no aplica: SIM-P no sirve en este mercado"
        res["mercados"][m] = a
        print(m, "| SIM-P brier", a["brier"], "fija", a["brier_fija"], "modelo", a["brier_modelo_informativo"],
              "corr", a["correlacion_con_modelo"], "| C0", a["C0"], "C2", a["C2"], "| B1", a["B1_consenso"], flush=True)
    with open(F_RES, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    {"ajuste": ajuste, "evaluar": evaluar}[sys.argv[1]]()
