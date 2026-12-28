"""Logica del bot (sin Telegram): traer los picks del dia, elegir 3 + el recomendado,
darles formato y resumir el historial. Todo puro para poder testearlo sin red.

Fuente de picks: el modelo de SportAI (futbol_service.get_partidos_hoy, casa Betano), corrido aca mismo con
los datos del dia (modo local, ver datos.py) o pedido a un backend andando (SPORTAI_API_URL).
Cada partido trae su "top3" con {"mercado", "prob" (en %), "cuota"}.
"""
from __future__ import annotations

import csv
import os
import re
from dataclasses import dataclass

import requests

CUOTA_MIN = 1.40  # sin cuotas "chichipatas"
CUOTA_MAX = 3.50  # mismas reglas que el canal (picks_v2 de analista-futbol)
VALOR_MAX = 0.10  # mas de 10 % de valor = sospecha (error de cuota o partido raro): se descarta
PROB_MIN = 55.0   # el modelo tiene que darle al menos 55 %
SIN_MERCADO_EN_BETANO = re.compile(r"tiros totales", re.I)  # Betano no ofrece tiros totales (pedido de Hoover)
COPA = re.compile(r"cup|copa|pokal|beker|ta[cç]a|coupe|coppa|trophy|shield|friendl|supercopa|super cup", re.I)
MAX_PICKS = 3
TIMEOUT = 60


@dataclass
class Pick:
    liga: str
    partido: str
    hora: str
    mercado: str
    prob: float          # probabilidad del modelo, en %
    cuota: float | None  # cuota de la casa, si hay
    casa: str = ""       # de que casa sale la cuota (Betano primero)
    fecha: str = ""      # dd/mm del partido

    @property
    def valor(self) -> float | None:
        """Valor esperado por unidad: prob x cuota - 1 (None sin cuota)."""
        if not self.cuota:
            return None
        return self.prob / 100 * self.cuota - 1


def traer_partidos(url_base: str | None = None, casa: str = "betano", get=requests.get) -> list[dict]:
    """Con SPORTAI_API_URL (o url_base): le pregunta a un backend andando. Sin eso: modo local, baja los
    datos del dia de analista-futbol (cada 6 h) y corre el modelo aca mismo, sin levantar el backend."""
    url = url_base or os.environ.get("SPORTAI_API_URL")
    if not url:
        return partidos_local(casa)
    url = url.rstrip("/")
    r = get(f"{url}/futbol/partidos-hoy", params={"casa": casa}, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json().get("partidos", [])


def partidos_local(casa: str = "betano", ahora=None) -> list[dict]:
    """Partidos que todavia no empezaron, del primer dia (hora Bogota) que tenga alguno: hoy, y si hoy ya se
    jugo todo, manana. Top3 del modelo (calcular_top3) con la cuota buscada primero en Betano."""
    from bot_telegram import datos
    datos.actualizar()
    import pandas as pd
    from app.services import futbol_service as F  # import tardio: carga pandas y el modelo

    df = F.cargar_df()
    ahora = ahora or pd.Timestamp.now(tz="America/Bogota")
    ns = df[(df["estado"] == "NS") & (df["fecha"] > ahora)]
    out = []
    for dia in (ahora.date(), (ahora + pd.Timedelta(days=1)).date()):
        del_dia = ns[ns["fecha"].dt.date == dia].sort_values("fecha")
        cuotas = F._cargar_cuotas_cache()
        for _, r in del_dia.iterrows():
            sim, a, b = F.simular(df, r["equipo_local"], r["equipo_visitante"])
            if sim is None:
                continue
            top3 = F.calcular_top3(sim, r.get("fixture_id"), a, b, r["equipo_local"], r["equipo_visitante"]) or []
            try:
                entry = cuotas.get(str(int(r["fixture_id"])), {})
            except (TypeError, ValueError):
                entry = {}
            for t in top3:
                t["cuota"], t["casa"] = F._resolver_cuota_mercado(entry, t["mercado"], casa_preferida="Betano")
            top3 += con_cuota(F, sim, entry, {t["mercado"] for t in top3})
            out.append(dict(liga=r["liga"], local=r["equipo_local"], visitante=r["equipo_visitante"],
                            fecha=r["fecha"].strftime("%d/%m"), hora=r["fecha"].strftime("%H:%M"), top3=top3))
        if any(p["top3"] for p in out):
            break
    return out


def con_cuota(F, sim, entry: dict, ya: set) -> list[dict]:
    """Mercados del modelo con cuota en el cache (1X2 y goles), con cuota >= 1,40: Betano primero y, si Betano
    todavia no cotiza el partido, la otra casa (queda marcado). Respeta lo que la app oculta
    (_candidato_oculto). Probabilidades del mismo sim que el top3."""
    if not entry:
        return []
    probs = [("Gana local", sim["prob_local"], "resultado_local"), ("Empate", sim["prob_empate"], "resultado_empate"),
             ("Gana visitante", sim["prob_visitante"], "resultado_visitante")]
    for linea in (1.5, 2.5, 3.5):
        for lado in ("over", "under"):
            probs.append((f"{lado.capitalize()} {linea} goles", sim["goles_ou"][linea][lado], "goles_ou"))
    out = []
    for nombre, prob, mercado in probs:
        valor, casa = F._resolver_cuota_mercado(entry, nombre, casa_preferida="Betano")
        cuota = _cuota(valor)
        if nombre in ya or cuota is None or cuota < CUOTA_MIN or F._candidato_oculto(F.Candidato(nombre, prob, mercado, None)):
            continue
        out.append(dict(mercado=nombre, prob=round(prob * 100, 1), cuota=cuota, casa=casa or ""))
    return out


def _cuota(x) -> float | None:
    try:
        c = float(x)
    except (TypeError, ValueError):
        return None
    return c if c > 1 else None


def candidatos(partidos: list[dict]) -> list[Pick]:
    out = []
    for p in partidos:
        partido = f"{p.get('local', '?')} vs {p.get('visitante', '?')}"
        for t in p.get("top3") or []:
            try:
                prob = float(t["prob"])
            except (KeyError, TypeError, ValueError):
                continue
            out.append(Pick(liga=str(p.get("liga", "")), partido=partido, hora=str(p.get("hora", "") or ""),
                            mercado=str(t.get("mercado", "")), prob=prob, cuota=_cuota(t.get("cuota")),
                            casa=str(t.get("casa") or ""), fecha=str(p.get("fecha", "") or "")))
    return out


def elegir(picks: list[Pick], n: int = MAX_PICKS) -> tuple[list[Pick], Pick | None]:
    """Reglas del canal: sin copas, modelo >= 55 %, cuota entre 1,40 y 3,50 y valor <= 10 %. Sin cuota conocida,
    solo si el modelo da <= 71,4 % (si no, la cuota real queda seguro debajo de 1,40).
    Los n de mayor probabilidad, uno por partido: primero los que tienen cuota >= 1,40; si no alcanzan,
    se completa con los de cuota sin confirmar (nunca con cuota < 1,40).
    Recomendado: el de mayor valor entre los elegidos que tienen cuota; si ninguno tiene, el mas probable."""
    picks = [p for p in picks if p.prob >= PROB_MIN and not COPA.search(p.liga) and not SIN_MERCADO_EN_BETANO.search(p.mercado)
             and ((p.cuota is None and p.prob <= 100 / CUOTA_MIN)  # sin cuota: solo si la justa ya pasa 1,40
                  or (p.cuota is not None and p.cuota <= CUOTA_MAX and p.valor <= VALOR_MAX))]
    por_prob = sorted(picks, key=lambda p: p.prob, reverse=True)
    elegidos, vistos = [], set()
    for grupo in ([p for p in por_prob if p.cuota is not None and p.cuota >= CUOTA_MIN],
                  [p for p in por_prob if p.cuota is None]):
        for p in grupo:
            if len(elegidos) == n:
                break
            if p.partido in vistos:
                continue
            vistos.add(p.partido)
            elegidos.append(p)
    if not elegidos:
        return [], None
    con_cuota = [p for p in elegidos if p.valor is not None]
    recomendado = max(con_cuota, key=lambda p: p.valor) if con_cuota else elegidos[0]
    return elegidos, recomendado


def _num(x: float, dec: int = 2) -> str:
    return f"{x:.{dec}f}".replace(".", ",")


def formato_hoy(elegidos: list[Pick], recomendado: Pick | None, fecha: str = "") -> str:
    if not elegidos:
        return "Hoy no hay picks del modelo que cumplan las reglas. No apostar también es una decisión."
    fecha = elegidos[0].fecha or fecha
    titulo = f"⚽ Picks del día{(' ' + fecha) if fecha else ''}"
    lineas = [titulo, ""]
    for i, p in enumerate(elegidos, 1):
        cuota = f"cuota {_num(p.cuota)}" if p.cuota else "cuota sin confirmar"
        if p.cuota and p.casa and p.casa != "Betano":
            cuota += f" ({p.casa}, no Betano)"
        hora = f" · {p.hora}" if p.hora else ""
        lineas += [f"{i}. {p.partido}{hora}", f"   {p.mercado}", f"   Modelo {_num(p.prob, 1)} % · {cuota}", ""]
    if recomendado:
        lineas.append(f"⭐ Recomendado: {recomendado.mercado} ({recomendado.partido})")
    lineas.append("1 unidad por pick, por separado. Sin combinadas.")
    return "\n".join(lineas)


# ------------------------------------------------------------------ historial

ETIQUETA = {1.0: "✅", 0.5: "✅½", 0.0: "↩️", -0.5: "❌½", -1.0: "❌"}


def leer_historial(ruta: str | None = None, canal=None) -> list[dict]:
    """HISTORIAL_CSV (o ruta) si esta puesto; si no, el registro del canal liquidado con los datos del dia."""
    ruta = ruta or os.environ.get("HISTORIAL_CSV", "")
    if not ruta:
        try:
            if canal is None:
                from bot_telegram import datos
                datos.actualizar()
                canal = datos.historial_canal
            return canal()
        except Exception:
            return []
    if not os.path.exists(ruta):
        return []
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _factor(fila: dict) -> float | None:
    """Columna 'resultado': 1 gana, 0.5 medio gana, 0 devuelve, -0.5 medio pierde, -1 pierde; vacio = pendiente."""
    try:
        v = float(str(fila.get("resultado", "")).replace(",", "."))
    except ValueError:
        return None
    return v if v in ETIQUETA else None


def formato_historial(filas: list[dict], ultimos: int = 10) -> str:
    if not filas:
        return "Todavía no hay historial de picks registrado."
    liquidados = [(f, _factor(f)) for f in filas if _factor(f) is not None]
    pendientes = len(filas) - len(liquidados)
    lineas = ["📒 Historial de picks", ""]
    if liquidados:
        ganados = sum(1 for _, r in liquidados if r > 0)
        perdidos = sum(1 for _, r in liquidados if r < 0)
        unidades, con_cuota = 0.0, 0
        for f, r in liquidados:
            cuota = _cuota(f.get("cuota_tomada") or f.get("cuota"))
            if not cuota:  # sin cuota (picks de video): cuenta en aciertos, no en el saldo
                continue
            con_cuota += 1
            unidades += r * (cuota - 1) if r > 0 else r
        lineas.append(f"{ganados} ganados · {perdidos} perdidos de {len(liquidados)} liquidados")
        extra = f" (sobre {con_cuota} con cuota)" if con_cuota < len(liquidados) else ""
        lineas.append(f"Saldo: {'+' if unidades >= 0 else ''}{_num(unidades)} unidades{extra}")
        lineas.append("")
        lineas.append(f"Últimos {min(ultimos, len(liquidados))}:")
        for f, r in liquidados[-ultimos:]:
            lineas.append(f"{ETIQUETA[r]} {f.get('partido', '')}: {f.get('pick', '')} ({f.get('cuota_tomada', '') or f.get('cuota', '')})")
    else:
        lineas.append("Ningún pick liquidado todavía.")
    if pendientes:
        lineas += ["", f"Pendientes de resultado: {pendientes}"]
    return "\n".join(lineas)
