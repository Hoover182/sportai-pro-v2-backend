# Copia de analista-futbol/picks_v2/liquidar.py (main, 17/12/2026) para que el bot liquide el registro del canal
# sin depender de ese repo. Si cambia alla, actualizar esta copia.
"""Liquida un pick con los datos del CSV. Devuelve el factor del resultado:
1 gana, 0.5 medio gana, 0 devuelve, -0.5 medio pierde, -1 pierde; None si el
CSV no tiene el dato (se mide solo el CLV)."""
import math
import re

import pandas as pd

_OU = re.compile(r"^(Over|Under) ([\d.]+)$")
_AH = re.compile(r"^(Home|Away) ([+-]?[\d.]+)$")


def _mitades(linea):
    """Linea de cuarto (2.25) -> dos medias apuestas (2.0 y 2.5)."""
    if abs(linea * 4 - round(linea * 4)) < 1e-9 and round(linea * 4) % 2 == 1:
        return [linea - 0.25, linea + 0.25]
    return [linea]


def _signo(x):
    return 1 if x > 1e-9 else (-1 if x < -1e-9 else 0)


def over_under(total, sel):
    lado, linea = _OU.match(sel).groups()
    partes = [_signo(total - L) * (1 if lado == "Over" else -1) for L in _mitades(float(linea))]
    return sum(partes) / len(partes)


def handicap(dif_local, sel):
    lado, h = _AH.match(sel).groups()
    partes = [_signo(dif_local + L) * (1 if lado == "Home" else -1) for L in _mitades(float(h))]
    return sum(partes) / len(partes)


def _res(a, b):
    return "Home" if a > b else ("Draw" if a == b else "Away")


def _num(v):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else int(v)


def datos(fila):
    g = lambda c: _num(fila.get(c))  # noqa: E731
    gl = g("goles_90_local") if g("goles_90_local") is not None else g("goles_local")
    gv = g("goles_90_visitante") if g("goles_90_visitante") is not None else g("goles_visitante")
    d = {"ft": (gl, gv), "ht": (g("goles_local_1t"), g("goles_visitante_1t")),
         "corners": (g("corners_local"), g("corners_visitante"))}
    tl, tv, rl, rv = g("tarjetas_local"), g("tarjetas_visitante"), g("tarjetas_rojas_local"), g("tarjetas_rojas_visitante")
    d["tarjetas"] = (None, None) if None in (tl, tv) else (tl + (rl or 0), tv + (rv or 0))
    a, b = d["ft"]; x, y = d["ht"]
    d["st"] = (None, None) if None in (a, b, x, y) else (a - x, b - y)
    return d


def _por_marcador(m, sel, a, b):
    if m in ("Match Winner", "First Half Winner", "Second Half Winner", "Corners 1x2"):
        return 1 if _res(a, b) == sel else -1
    if m.startswith("Double Chance"):
        return 1 if _res(a, b) in sel.split("/") else -1
    if m in ("Home/Away", "Draw No Bet (1st Half)", "Draw No Bet (2nd Half)"):
        return 0 if a == b else (1 if _res(a, b) == sel else -1)
    if m.startswith("Both Teams") :
        return 1 if (a > 0 and b > 0) == (sel == "Yes") else -1
    if m in ("Odd/Even", "Corners. Odd/Even"):
        return 1 if ((a + b) % 2 == 1) == (sel == "Odd") else -1
    if m.startswith("Exact Goals Number"):
        t = a + b
        return 1 if (str(t) == sel or (sel.startswith("more") and t >= int(sel.split()[1]))) else -1
    if m in ("Exact Score", "Correct Score - First Half"):
        return 1 if sel == f"{a}:{b}" else -1
    if m == "Results/Both Teams Score":
        r, y = sel.split("/")
        return 1 if (_res(a, b) == r and (a > 0 and b > 0) == (y == "Yes")) else -1
    if m in ("Home Team Exact Goals Number", "Away Team Exact Goals Number"):
        t = a if m.startswith("Home") else b
        return 1 if (str(t) == sel or (sel.startswith("more") and t >= int(sel.split()[1]))) else -1
    if _OU.match(sel):
        if "Home" in m and "Total Goals" in m or m in ("Total - Home", "Home Corners Over/Under", "Home Team Total Cards"):
            return over_under(a, sel)
        if "Away" in m and "Total Goals" in m or m in ("Total - Away", "Away Corners Over/Under", "Away Team Total Cards"):
            return over_under(b, sel)
        return over_under(a + b, sel)
    if _AH.match(sel):
        return handicap(a - b, sel)
    return None


FUENTE = [  # (prefijo o nombre del mercado, dato que usa)
    ("Corners", "corners"), ("Home Corners", "corners"), ("Away Corners", "corners"),
    ("Cards", "tarjetas"), ("Home Team Total Cards", "tarjetas"), ("Away Team Total Cards", "tarjetas"),
    ("Second Half", "st"), ("Goals Over/Under - Second Half", "st"), ("Double Chance - Second Half", "st"),
    ("Draw No Bet (2nd Half)", "st"), ("Both Teams To Score - Second Half", "st"),
    ("Home Team Total Goals(2nd Half)", "st"), ("Away Team Total Goals(2nd Half)", "st"),
    ("First Half", "ht"), ("Goals Over/Under First Half", "ht"), ("Correct Score - First Half", "ht"),
    ("Double Chance - First Half", "ht"), ("Draw No Bet (1st Half)", "ht"), ("Both Teams Score - First Half", "ht"),
    ("Exact Goals Number - First Half", "ht"), ("Asian Handicap First Half", "ht"),
    ("Home Team Total Goals(1st Half)", "ht"), ("Away Team Total Goals(1st Half)", "ht"),
]
NO_LIQUIDABLE = ("Total Corners (1st Half)", "First 10 min", "1x2 - 30", "1x2 - 60", "Highest Scoring Half",
                 "HT/FT", "win both halves", "score in both halves", "To Score in Both Halves", "To Win Either Half", "Own Goal")


def liquidar(mercado, sel, fila):
    if fila is None or str(fila.get("estado")) not in ("FT", "AET", "PEN"):
        return None
    if any(t in mercado for t in NO_LIQUIDABLE):
        return None
    d = datos(fila)
    fuente = "ft"
    for pref, f in sorted(FUENTE, key=lambda x: -len(x[0])):
        if mercado == pref or mercado.startswith(pref) or (pref in mercado and len(pref) > 12):
            fuente = f
            break
    a, b = d[fuente]
    if a is None or b is None:
        return None
    try:
        return _por_marcador(mercado, str(sel), a, b)
    except (ValueError, AttributeError):
        return None
