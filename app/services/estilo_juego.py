"""Estilo de juego (posesion via proporcion de pases) sobre las probabilidades por equipo.

Solo entran las correcciones que pasaron su prueba pre-registrada (rama feat/tiros-prereg,
scripts/backtest_futbol/PREREGISTRO_estilo_posesion.md y PREREGISTRO_estilo_v2.md; ajuste jul-dic 2025,
evaluacion ene-oct 2026, IC90 de la mejora de Brier > 0):
    remates por equipo        rival  -0,0511   y  propio +0,0207
    tiros al arco por equipo  rival  -0,0469
    goles por equipo          rival  -0,1185
    corners por equipo        rival  -0,1148
No entraron: split local/visitante en remates, pases propios en corners, cruce xo*xr.
x = (proporcion de pases media de los ultimos 10 partidos del equipo en la condicion de hoy - 0,5) * 10, minimo 5.
Si a un equipo le faltan datos, ese lado queda sin tocar.
"""
import math

import numpy as np
import pandas as pd

G = {"tiros_total": {"rival": -0.0511, "propio": 0.0207}, "tiros_arco": {"rival": -0.0469},
     "corners": {"rival": -0.1148}, "goles": {"rival": -0.1185}}
_COLS = ("pases_total_local", "pases_total_visitante")


def dominio(df, equipo, local, antes):
    if df is None or not all(c in df.columns for c in _COLS):
        return np.nan
    c = df[df["equipo_local" if local else "equipo_visitante"] == equipo]
    c = c[pd.to_datetime(c.fecha, utc=True, errors="coerce") < antes]
    pl = pd.to_numeric(c.pases_total_local, errors="coerce")
    pv = pd.to_numeric(c.pases_total_visitante, errors="coerce")
    tot = pl + pv
    ok = pl.notna() & pv.notna() & (tot > 0)
    c, pl, pv, tot = c[ok], pl[ok], pv[ok], tot[ok]
    orden = pd.to_datetime(c.fecha, utc=True, errors="coerce").argsort().to_numpy()
    p = ((pl / tot) if local else (pv / tot)).to_numpy(float)[orden][-10:]
    return float(p.mean()) if len(p) >= 5 else np.nan


def _x(d):
    return (d - 0.5) * 10 if not np.isnan(d) else np.nan


def _escalar_ou(ou, a):
    """Linea L -> prob en L*e^(-a) (proyeccion x e^a), interpolando entre las lineas del modelo."""
    if not ou or a is None or np.isnan(a) or a == 0:
        return ou
    lineas = np.array(sorted(ou, key=float), dtype=float)
    claves = sorted(ou, key=float)
    over = np.array([ou[k]["over"] for k in claves], dtype=float)
    out = {}
    for k, ln in zip(claves, lineas):
        p = float(np.interp(ln * math.exp(-a), lineas, over))
        out[k] = {"over": round(p, 4), "under": round(1 - p, 4)}
    return out


def _poisson_sf(n, mu):
    """P(X > n) para Poisson(mu)."""
    n = int(math.floor(n))
    if n < 0:
        return 1.0
    term, acum = math.exp(-mu), 0.0
    for k in range(n + 1):
        if k:
            term *= mu / k
        acum += term
    return max(0.0, 1.0 - acum)


def _goles_ou(ou, mu, a):
    """Mismo corrimiento que en la prueba: Poisson(mu*e^a) - Poisson(mu), sumado a la prob del modelo."""
    if not ou or a is None or np.isnan(a) or a == 0 or not mu:
        return ou
    out = {}
    for k, d in ou.items():
        ln = float(k)
        delta = _poisson_sf(ln, mu * math.exp(a)) - _poisson_sf(ln, mu)
        p = float(np.clip(d["over"] + delta, 0.001, 0.999))
        out[k] = {"over": round(p, 4), "under": round(1 - p, 4)}
    return out


def ajustar_sim(sim, df, local, visitante, inicio=None):
    """Aplica las correcciones de estilo a sim (en el lugar). Devuelve (sim, info)."""
    inicio = pd.Timestamp.now(tz="UTC") if inicio is None else inicio
    xl, xv = _x(dominio(df, local, True, inicio)), _x(dominio(df, visitante, False, inicio))
    for lado, x_rival, x_prop, mu_key in (("local", xv, xl, "goles_local_proj"), ("visitante", xl, xv, "goles_visitante_proj")):
        def a_de(clave):
            g = G[clave]
            if np.isnan(x_rival):
                return np.nan
            a = g["rival"] * x_rival
            if "propio" in g and not np.isnan(x_prop):
                a += g["propio"] * x_prop
            return a
        for clave in ("tiros_total", "tiros_arco", "corners"):
            k = f"{clave}_ou_{lado}"
            if sim.get(k):
                sim[k] = _escalar_ou(sim[k], a_de(clave))
        k = f"goles_ou_{lado}"
        if sim.get(k):
            sim[k] = _goles_ou(sim[k], sim.get(mu_key), a_de("goles"))
    return sim, {"x_local": xl, "x_visitante": xv}
