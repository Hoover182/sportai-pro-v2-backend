"""Picks mas probables para el bot (pedido de Hoover 28/12: 'implementar este sistema que lo tenga el chatbot').

Lee el picks_probables.csv mas nuevo de la vuelta diaria (calibracion M3s + historial + coherencia de lineas).
Idea principal: lo mas probable segun el modelo; la cuota Betano es solo guia (minimo 1,25, primero 1,30+).
Corners fuera mientras siga la alerta de Hoover (24/12). Carpeta: PICKS_DIR (por defecto ../analisis_probabilidades).
"""
from __future__ import annotations

import csv
import glob
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone

BOGOTA = timezone(timedelta(hours=-5))
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CUOTA_MIN, CUOTA_PRIMERO = 1.25, 1.30


def carpeta() -> str:
    return os.environ.get("PICKS_DIR") or os.path.join(RAIZ, "analisis_probabilidades")


def _f(x):
    try:
        return float(str(x).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _fecha_de(ruta: str) -> str | None:
    m = re.search(r"(\d{4}-\d{2}-\d{2})", ruta.replace("\\", "/"))
    return m.group(1) if m else None


def archivo_mas_nuevo(base: str | None = None) -> str | None:
    base = base or carpeta()
    fs = glob.glob(os.path.join(base, "*", "picks_probables.csv")) + glob.glob(os.path.join(base, "*", "*", "picks_probables.csv"))
    return max(fs, key=os.path.getmtime) if fs else None


def leer(ruta: str | None = None) -> tuple[list[dict], str | None]:
    ruta = ruta or archivo_mas_nuevo()
    if not ruta or not os.path.exists(ruta):
        return [], None
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        filas = list(csv.DictReader(fh))
    fecha = _fecha_de(ruta)
    for r in filas:
        r["_p"] = _f(r.get("p_pick"))
        r["_cuota"] = _f(r.get("cuota_betano"))
        r["_fecha"] = fecha
    return filas, fecha


def es_corner(r: dict) -> bool:
    return "corner" in (str(r.get("grupo", "")) + str(r.get("apuesta", ""))).lower()


def ya_empezo(r: dict, ahora: datetime) -> bool:
    """La carpeta es del dia de la vuelta; 'hora' es de Bogota. Sin fecha u hora clara: no se descarta."""
    try:
        h, m = map(int, str(r.get("hora", "")).split(":")[:2])
        d = datetime.strptime(r["_fecha"], "%Y-%m-%d").replace(hour=h, minute=m, tzinfo=BOGOTA)
    except (TypeError, ValueError, KeyError):
        return False
    return d <= ahora


def _orden(r):
    return (0 if (r["_cuota"] or 0) >= CUOTA_PRIMERO else 1, -(r["_p"] or 0))


def mas_probables(filas: list[dict], ahora: datetime | None = None, n: int = 5, por_partido: int = 1) -> list[dict]:
    ahora = ahora or datetime.now(BOGOTA)
    ok = [r for r in filas if r["_p"] is not None and (r["_cuota"] or 0) >= CUOTA_MIN and not es_corner(r)
          and str(r.get("copa", "")).lower() != "true" and not ya_empezo(r, ahora)]
    ok.sort(key=lambda r: -r["_p"])
    vistos, out = {}, []
    for r in ok:
        k = r.get("fixture_id") or r.get("partido")
        if vistos.get(k, 0) < por_partido:
            vistos[k] = vistos.get(k, 0) + 1; out.append(r)
    return sorted(out, key=_orden)[:n]


def _pct(p):
    return f"{round(p * 100)} %"


def _cuota_txt(c):
    return f"{c:.2f}".replace(".", ",") if c else "sin cuota"


def _linea(i, r):
    return f"{i}. {r.get('hora', '')} · {r.get('partido', '')}\n   {r.get('apuesta', '')} · cuota Betano {_cuota_txt(r['_cuota'])} · {_pct(r['_p'])}"


PIE = "Probabilidades del modelo, no garantías. Las cuotas son solo guía. Juega con responsabilidad, +18."


def texto_hoy(filas=None, ahora=None) -> str:
    if filas is None:
        filas, _ = leer()
    if not filas:
        return "Todavía no hay análisis del día. Probá más tarde."
    sel = mas_probables(filas, ahora)
    if not sel:
        return "No quedan picks para hoy con cuota 1,25 o más (o ya empezaron los partidos).\n\n" + PIE
    fecha = sel[0].get("_fecha") or ""
    cab = f"🔥 Los más probables de hoy ({fecha[8:10]}/{fecha[5:7]})" if fecha else "🔥 Los más probables de hoy"
    return "\n\n".join([cab] + [_linea(i, r) for i, r in enumerate(sel, 1)] + [PIE])


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s)


VACIAS = {"vs", "contra", "que", "como", "ves", "del", "los", "las", "partido", "hoy", "para", "pick", "picks", "fc", "cf", "cd", "sc"}


def buscar_partido(filas: list[dict], pregunta: str) -> str | None:
    """Devuelve el nombre del partido con mas palabras de la pregunta (>= 3 letras) en comun; None si no hay."""
    pal = {w for w in _norm(pregunta).split() if len(w) >= 3 and w not in VACIAS}
    if not pal:
        return None
    mejor, puntos = None, 0
    for nombre in {r.get("partido", "") for r in filas}:
        ws = set(_norm(nombre).split())
        s = sum(1 for w in pal if any(x.startswith(w) or w.startswith(x) for x in ws if len(x) >= 3))
        if s > puntos:
            mejor, puntos = nombre, s
    return mejor


def texto_partido(pregunta: str, filas=None, n: int = 5) -> str | None:
    if filas is None:
        filas, _ = leer()
    nombre = buscar_partido(filas, pregunta)
    if not nombre:
        return None
    rs = [r for r in filas if r.get("partido") == nombre and r["_p"] is not None and (r["_cuota"] or 0) >= CUOTA_MIN and not es_corner(r)]
    rs.sort(key=lambda r: -r["_p"])
    if not rs:
        return f"De {nombre} no tengo picks con cuota 1,25 o más."
    r0 = rs[0]
    lin = [f"⚽ {nombre} · {r0.get('hora', '')} ({r0.get('liga', '')})", "Lo más probable según el modelo:"]
    lin += [f"• {r.get('apuesta', '')} · {_cuota_txt(r['_cuota'])} · {_pct(r['_p'])}" for r in rs[:n]]
    if any(str(r.get("copa", "")).lower() == "true" for r in rs[:1]):
        lin.append("Ojo: es copa; en copas el modelo acierta menos.")
    return "\n".join(lin + ["", PIE])


# ---------- historial real (analisis_probabilidades/historial_picks.csv: resultado 1 = acierto, 0 = fallo) ----------
def historial_real(ruta: str | None = None) -> list[dict]:
    ruta = ruta or os.path.join(carpeta(), "historial_picks.csv")
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        filas = [r for r in csv.DictReader(fh) if "RETIRADO" not in str(r.get("nota", ""))
                 and not str(r.get("pick", "")).lower().startswith("la mia")]
    for r in filas:  # al formato del bot: 1 gana, -1 pierde, vacio pendiente
        v = _f(r.get("resultado"))
        r["resultado"] = "" if v is None else ("1" if v >= 1 else "-1" if v == 0 else r["resultado"])
    return filas
