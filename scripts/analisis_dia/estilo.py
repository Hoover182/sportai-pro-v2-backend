"""Correccion por estilo del rival (PREREGISTRO_estilo_posesion.md, ENTRO el 19/12/2026, feat/tiros-prereg).

Dominio del rival D = proporcion de pases media del rival en sus ultimos 10 partidos en la misma condicion (min 5).
x = (D - 0,5) * 10. Proyeccion del equipo x e^(gamma*x); prob en la linea L = la del modelo en L*e^(-gamma*x).
gamma congelado (ajustado en jul-dic 2025, evaluado ene-oct 2026):
  remates por equipo   gamma = -0,0511  (mejora Brier +0,0069, IC90 [0,0039; 0,0099], 5.955 partidos)
  tiros al arco equipo gamma = -0,0469  (mejora Brier +0,0023, IC90 [0,0012; 0,0034])
"""
import numpy as np
import pandas as pd

GAMMA = {"tiros_total": -0.0511, "tiros_arco": -0.0469}


def dominio(p_all, equipo, local, antes):
    """Proporcion de pases media del equipo en sus 10 partidos previos jugando de local (local=True) o de visitante."""
    c = p_all[(p_all["equipo_local" if local else "equipo_visitante"] == equipo)
              & p_all.pases_total_local.notna() & p_all.pases_total_visitante.notna()]
    c = c[pd.to_datetime(c.fecha, utc=True, errors="coerce") < antes]
    tot = c.pases_total_local + c.pases_total_visitante
    c, tot = c[tot > 0], tot[tot > 0]
    p = (c.pases_total_local / tot) if local else (c.pases_total_visitante / tot)
    p = p.tail(10)
    return float(p.mean()) if len(p) >= 5 else np.nan


def _ajustar_ou(ou, x, gamma):
    if not ou or np.isnan(x):
        return ou
    lineas = np.array(sorted(ou))
    over = np.array([ou[ln]["over"] for ln in lineas])
    nuevo = {}
    for ln in lineas:
        p = float(np.interp(ln * np.exp(-gamma * x), lineas, over))
        nuevo[ln] = {"over": round(p, 4), "under": round(1 - p, 4)}
    return nuevo


def ajustar_sim(sim, p_all, local, visitante, inicio):
    """Corrige en el sim las lineas por equipo de remates y tiros al arco. Devuelve (sim, x_rival_local, x_rival_visit)."""
    d_vis = dominio(p_all, visitante, False, inicio)   # rival del local, jugando de visitante
    d_loc = dominio(p_all, local, True, inicio)        # rival del visitante, jugando de local
    x_l = (d_vis - 0.5) * 10 if not np.isnan(d_vis) else np.nan
    x_v = (d_loc - 0.5) * 10 if not np.isnan(d_loc) else np.nan
    for clave, g in GAMMA.items():
        sim[f"{clave}_ou_local"] = _ajustar_ou(sim.get(f"{clave}_ou_local"), x_l, g)
        sim[f"{clave}_ou_visitante"] = _ajustar_ou(sim.get(f"{clave}_ou_visitante"), x_v, g)
    return sim, x_l, x_v
