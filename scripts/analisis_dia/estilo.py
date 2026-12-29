"""Estilo de juego en el analisis del dia (rama feat/tiros-prereg; NO en produccion sin el si de Hoover).

Correcciones que PASARON su prueba (ajuste jul-dic 2025, evaluacion ene-oct 2026, IC90 de la mejora de Brier > 0):
  v1 (PREREGISTRO_estilo_posesion.md, 19/12)
    remates por equipo        rival   gamma = -0,0511   (+0,0069, IC90 [0,0039; 0,0099], 5.955 partidos)
    tiros al arco por equipo  rival   gamma = -0,0469   (+0,0023, IC90 [0,0012; 0,0034])
  v2 (PREREGISTRO_estilo_v2.md, 20/12)
    E2 remates por equipo     propio  gamma = +0,0207   (+0,0047, IC90 [0,0034; 0,0061], 5.337 partidos)
    E4 goles por equipo       rival   gamma = -0,1185   (+0,0044, IC90 [0,0027; 0,0060], 6.641 partidos)
    E5 corners por equipo     rival   gamma = -0,1148   (+0,0093, IC90 [0,0051; 0,0133], 6.140 partidos)
  choque (PREREGISTRO_estilo_choque.md, 29/12): perfil de 6 medidas en la condicion de hoy -> 4 tipos (k-means de 2025h2),
    celda local x visitante. H2 goles por equipo ENTRA (+0,0098, IC90 [0,0072; 0,0124], 4.138 partidos), sumado a E4.
    H1 remates, H3 corners y H4 tarjetas NO entraron. Parametros en estilo_choque.json.
  NO entraron: E3 (split local/visitante en remates, signo contrario), E6 (pases propios en corners, ~0).
x = (proporcion de pases media en los ultimos 10 partidos en la condicion de hoy - 0,5) * 10, minimo 5 partidos.
"""
import json
import os

import numpy as np
import pandas as pd
from scipy.stats import poisson

G = {"tiros_total": {"rival": -0.0511, "propio": 0.0207, "fav": 0.2959}, "tiros_arco": {"rival": -0.0469, "fav": 0.2432},
     "corners": {"rival": -0.1148, "fav": 0.1712}, "goles": {"rival": -0.1185}}
# "fav" (PREREGISTRO_favorito_reciente.md, 20/12): f = p_gana_equipo - p_gana_rival del 1X2 del modelo.
#   remates +0,2959 (+0,0121, IC90 [0,0058; 0,0182]), arco +0,2432 (+0,0057), corners +0,1712 (+0,0079). Solo se probo
#   junto con el estilo: si al equipo le falta el dominio del rival, tampoco se aplica. F4 (peso a lo reciente) NO entro.


_CH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "estilo_choque.json")
CHOQUE = json.load(open(_CH, encoding="utf-8")) if os.path.exists(_CH) else None
TIPOS = {0: "parejo y friccionado", 1: "dominante", 2: "replegado", 3: "con pelota sin dominar"}


def perfil6(p_all, equipo, local, antes):
    """Perfil de 6 medidas del choque (igual que bt_estilo_choque.historias6/perfil): ultimos 10 con pases en la condicion."""
    yo, el = ("local", "visitante") if local else ("visitante", "local")
    c = p_all[p_all["equipo_" + yo] == equipo]
    t = pd.to_datetime(c.fecha, utc=True, errors="coerce")
    c = c[(t < antes)].assign(_t=t[t < antes]).sort_values("_t")
    num = lambda k: pd.to_numeric(c[k], errors="coerce")  # noqa: E731
    tot = num("pases_total_local") + num("pases_total_visitante")
    c = c[tot > 0]
    if len(c) < 5:
        return None
    tot = tot[tot > 0]
    rp = num("tiros_total_" + yo)
    M = np.column_stack([num("pases_total_" + yo) / tot, rp, num("tiros_total_" + el),
                         np.where(rp > 0, num("tiros_dentro_" + yo) / rp.where(rp > 0), np.nan),
                         num("corners_" + yo), num("faltas_" + yo)])[-10:]
    n = (~np.isnan(M)).sum(0)
    if (n < 5).any():
        return None
    return np.nanmean(M, 0)


def tipo_de(p):
    if p is None or CHOQUE is None:
        return None
    z = (p - np.array(CHOQUE["media"])) / np.array(CHOQUE["desvio"])
    return int(np.argmin(((np.array(CHOQUE["centros_std"]) - z) ** 2).sum(1)))


def _hist(p_all, equipo, local, antes, n=10):
    c = p_all[p_all["equipo_local" if local else "equipo_visitante"] == equipo]
    c = c[pd.to_datetime(c.fecha, utc=True, errors="coerce") < antes]
    return c.tail(n) if n else c


def dominio(p_all, equipo, local, antes):
    c = _hist(p_all, equipo, local, antes, n=0)
    c = c[c.pases_total_local.notna() & c.pases_total_visitante.notna()]
    tot = c.pases_total_local + c.pases_total_visitante
    c, tot = c[tot > 0], tot[tot > 0]
    p = ((c.pases_total_local / tot) if local else (c.pases_total_visitante / tot)).tail(10)
    return float(p.mean()) if len(p) >= 5 else np.nan


def _x(d):
    return (d - 0.5) * 10 if not np.isnan(d) else np.nan


def _escalar_ou(ou, a):
    """Linea L -> prob del modelo en L*e^(-a) (proyeccion x e^a)."""
    if not ou or np.isnan(a) or a == 0:
        return ou
    lineas = np.array(sorted(ou))
    over = np.array([ou[ln]["over"] for ln in lineas])
    return {ln: {"over": round(float(np.interp(ln * np.exp(-a), lineas, over)), 4),
                 "under": round(1 - float(np.interp(ln * np.exp(-a), lineas, over)), 4)} for ln in lineas}


def _goles_ou(ou, mu, a):
    """Goles: mismo corrimiento que en la prueba (Poisson con mu x e^a), sumado a la prob del modelo."""
    if not ou or np.isnan(a) or a == 0 or not mu:
        return ou
    out = {}
    for ln, d in ou.items():
        delta = (1 - poisson.cdf(np.floor(ln), mu * np.exp(a))) - (1 - poisson.cdf(np.floor(ln), mu))
        p = float(np.clip(d["over"] + delta, 0.001, 0.999))
        out[ln] = {"over": round(p, 4), "under": round(1 - p, 4)}
    return out


def ajustar_sim(sim, p_all, local, visitante, inicio):
    """Aplica las correcciones que entraron. Devuelve (sim, info) con x de cada lado."""
    xl_own, xv_own = _x(dominio(p_all, local, True, inicio)), _x(dominio(p_all, visitante, False, inicio))
    # el rival del local es el visitante (jugando de visitante) y viceversa
    tl, tv = tipo_de(perfil6(p_all, local, True, inicio)), tipo_de(perfil6(p_all, visitante, False, inicio))
    celda = f"{tl}x{tv}" if tl is not None and tv is not None else None
    info = dict(x_local=xl_own, x_visitante=xv_own, tipo_local=TIPOS.get(tl), tipo_visitante=TIPOS.get(tv), celda=celda)
    pl, pv = sim.get("prob_local"), sim.get("prob_visitante")
    if pl is not None and pv is not None and (pl > 1 or pv > 1):
        pl, pv = pl / 100, pv / 100
    f_dif = (pl - pv) if pl is not None and pv is not None else np.nan
    a_goles = {}
    for lado, x_rival, x_prop, mu_key, f_eq in (("local", xv_own, xl_own, "goles_local_proj", f_dif),
                                                ("visitante", xl_own, xv_own, "goles_visitante_proj", -f_dif)):
        def a_de(clave):
            g = G[clave]
            a = 0.0
            if "rival" in g:
                if np.isnan(x_rival):
                    return np.nan
                a += g["rival"] * x_rival
            if "propio" in g and not np.isnan(x_prop):
                a += g["propio"] * x_prop
            if "fav" in g and not np.isnan(f_eq):
                a += g["fav"] * f_eq
            return a
        for clave in ("tiros_total", "tiros_arco", "corners"):
            k = f"{clave}_ou_{lado}"
            sim[k] = _escalar_ou(sim.get(k), a_de(clave))
        k = f"goles_ou_{lado}"
        ag = a_de("goles")
        if celda and not np.isnan(ag):   # choque H2: solo junto con E4, como en la prueba
            ag += CHOQUE["goles"][0 if lado == "local" else 1].get(celda, 0.0)
        sim[k] = _goles_ou(sim.get(k), sim.get(mu_key), ag)
        a_goles[lado] = ag
        # choque O4 (PREREGISTRO_estilo_choque_otros.md): tarjetas por equipo, solo el theta de la celda
        if celda and CHOQUE and CHOQUE.get("tarjetas_equipo"):
            k = f"tarjetas_ou_{lado}"
            sim[k] = _escalar_ou(sim.get(k), CHOQUE["tarjetas_equipo"][0 if lado == "local" else 1].get(celda, 0.0))
    # choque O2: handicap +-1,5 con los goles movidos (E4 + H2), mismo corrimiento Poisson que la prueba; otras lineas igual
    sim = _handicap_15(sim, a_goles.get("local"), a_goles.get("visitante"))
    return sim, info


def _handicap_15(sim, al, av):
    tabla, ml, mv = sim.get("handicap_asiatico"), sim.get("goles_local_proj"), sim.get("goles_visitante_proj")
    if not tabla or not ml or not mv or al is None or av is None or np.isnan(al) or np.isnan(av):
        return sim
    k = np.arange(11)

    def dif2(a, b):   # P(local gana por 2+), P(visitante gana por 2+)
        M = np.outer(poisson.pmf(k, a), poisson.pmf(k, b))
        i, j = np.meshgrid(k, k, indexing="ij")
        return float(M[i - j >= 2].sum()), float(M[j - i >= 2].sum())
    l0, v0 = dif2(ml, mv)
    l1, v1 = dif2(ml * np.exp(al), mv * np.exp(av))
    for linea, delta in ((-1.5, l1 - l0), (1.5, -(v1 - v0))):   # local -1,5 cubre si gana por 2+; local +1,5 si no pierde por 2+
        clave = linea if linea in tabla else f"{linea:.1f}" if f"{linea:.1f}" in tabla else None
        if clave is None:
            continue
        c = float(np.clip(tabla[clave]["cubre"] + delta, 0.001, 0.999))
        tabla[clave] = dict(tabla[clave], cubre=round(c, 4), no_cubre=round(1 - c, 4))
    return sim


def perfil(p_all, equipo, local, antes, n=10):
    """Perfil del equipo en su condicion (ultimos n partidos): posesion, pases, precision, remates/arco/corners hechos y concedidos."""
    c = _hist(p_all, equipo, local, antes, n)
    if c.empty:
        return {}
    yo, el = ("local", "visitante") if local else ("visitante", "local")

    def m(col):
        v = pd.to_numeric(c[col], errors="coerce").dropna()
        return round(float(v.mean()), 1) if len(v) >= 3 else np.nan
    pt, pp = pd.to_numeric(c[f"pases_total_{yo}"], errors="coerce"), pd.to_numeric(c[f"pases_precisos_{yo}"], errors="coerce")
    ok = pt.notna() & pp.notna() & (pt > 0)
    return dict(n=len(c), posesion=m(f"posesion_{yo}"), pases=m(f"pases_total_{yo}"),
                precision=round(float((pp[ok] / pt[ok]).mean() * 100), 1) if ok.sum() >= 3 else np.nan,
                remates=m(f"tiros_total_{yo}"), remates_concedidos=m(f"tiros_total_{el}"),
                arco=m(f"tiros_arco_{yo}"), arco_concedidos=m(f"tiros_arco_{el}"),
                corners=m(f"corners_{yo}"), corners_concedidos=m(f"corners_{el}"))


def texto_perfil(nombre, cond, p):
    if not p:
        return f"{nombre} ({cond}): sin datos"
    f = lambda v, s="": "s/d" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:g}{s}"  # noqa: E731
    return (f"{nombre} ({cond}, {p['n']}p): pos {f(p['posesion'], '%')} | pases {f(p['pases'])} ({f(p['precision'], '%')}) | "
            f"remates {f(p['remates'])}/{f(p['remates_concedidos'])} | arco {f(p['arco'])}/{f(p['arco_concedidos'])} | "
            f"corners {f(p['corners'])}/{f(p['corners_concedidos'])}")


def texto_choque(local, visitante, pl, pv):
    """Lectura del cruce (descriptiva, no cambia probabilidades): promedio de lo que uno hace y el otro concede.
    El cruce como variable (xo*xr) NO entro (PREREGISTRO_estilo_cruce.md, 20/12)."""
    if not pl or not pv:
        return "choque: sin datos de uno de los dos"
    ok = lambda *v: all(isinstance(x, (int, float)) and not np.isnan(x) for x in v)  # noqa: E731
    partes = []
    if ok(pl["posesion"], pv["posesion"]):
        e = (pl["posesion"] + 100 - pv["posesion"]) / 2
        tipo = ("los dos quieren la pelota" if pl["posesion"] > 52 and pv["posesion"] > 52 else
                "los dos la ceden" if pl["posesion"] < 48 and pv["posesion"] < 48 else
                f"{local if e >= 50 else visitante} manda")
        partes.append(f"pelota {local} ~{e:.0f}% ({tipo})")
    for k, nom in (("remates", "remates"), ("arco", "al arco"), ("corners", "corners")):
        if ok(pl[k], pv[f"{k}_concedidos"], pv[k], pl[f"{k}_concedidos"]):
            partes.append(f"{nom} ~{(pl[k] + pv[k + '_concedidos']) / 2:.1f}-{(pv[k] + pl[k + '_concedidos']) / 2:.1f}")
    return "choque: " + " | ".join(partes) if partes else "choque: sin datos"


EXTRA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "estadisticas_extra.csv")


def con_extra(c, ruta=EXTRA):
    """Suma estadisticas_extra.csv (ligas que el analista tiene a medias, Hoover 27/12) al historial de partidos:
    en los fixtures que ya estan, solo llena lo que falta; los que no estan se agregan. No cambia ningun valor existente."""
    if not os.path.exists(ruta):
        return c
    e = pd.read_csv(ruta, low_memory=False)
    e = e[[x for x in e.columns if x in c.columns]]
    a = c.set_index("fixture_id")
    e = e.drop_duplicates("fixture_id").set_index("fixture_id")
    comun = a.index.intersection(e.index)
    a.loc[comun] = a.loc[comun].combine_first(e.loc[comun])[a.columns]
    nuevos = e.loc[e.index.difference(a.index)]
    return pd.concat([a, nuevos]).reset_index()
