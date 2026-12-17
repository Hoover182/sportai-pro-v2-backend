"""Logica del bot (sin Telegram): traer los picks del dia, elegir 3 + el recomendado,
darles formato y resumir el historial. Todo puro para poder testearlo sin red.

Fuente de picks: el backend de SportAI, GET {SPORTAI_API_URL}/futbol/partidos-hoy?casa=betano.
Cada partido trae su "top3" con {"mercado", "prob" (en %), "cuota"}.
"""
from __future__ import annotations

import csv
import os
from dataclasses import dataclass

import requests

URL_POR_DEFECTO = "http://localhost:8000"
CUOTA_MIN = 1.40  # sin cuotas "chichipatas"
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

    @property
    def valor(self) -> float | None:
        """Valor esperado por unidad: prob x cuota - 1 (None sin cuota)."""
        if not self.cuota:
            return None
        return self.prob / 100 * self.cuota - 1


def traer_partidos(url_base: str | None = None, casa: str = "betano", get=requests.get) -> list[dict]:
    url = (url_base or os.environ.get("SPORTAI_API_URL") or URL_POR_DEFECTO).rstrip("/")
    r = get(f"{url}/futbol/partidos-hoy", params={"casa": casa}, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json().get("partidos", [])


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
                            mercado=str(t.get("mercado", "")), prob=prob, cuota=_cuota(t.get("cuota"))))
    return out


def elegir(picks: list[Pick], n: int = MAX_PICKS) -> tuple[list[Pick], Pick | None]:
    """Los n de mayor probabilidad, uno por partido y con cuota >= 1,40 (o sin cuota conocida).
    Recomendado: el de mayor valor entre los elegidos que tienen cuota; si ninguno tiene, el mas probable."""
    validos = [p for p in picks if p.cuota is None or p.cuota >= CUOTA_MIN]
    validos.sort(key=lambda p: p.prob, reverse=True)
    elegidos, vistos = [], set()
    for p in validos:
        if p.partido in vistos:
            continue
        vistos.add(p.partido)
        elegidos.append(p)
        if len(elegidos) == n:
            break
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
    titulo = f"⚽ Picks del día{(' ' + fecha) if fecha else ''}"
    lineas = [titulo, ""]
    for i, p in enumerate(elegidos, 1):
        cuota = f"cuota {_num(p.cuota)}" if p.cuota else "cuota sin confirmar"
        hora = f" · {p.hora}" if p.hora else ""
        lineas += [f"{i}. {p.partido}{hora}", f"   {p.mercado}", f"   Modelo {_num(p.prob, 1)} % · {cuota}", ""]
    if recomendado:
        lineas.append(f"⭐ Recomendado: {recomendado.mercado} ({recomendado.partido})")
    lineas.append("1 unidad por pick, por separado. Sin combinadas.")
    return "\n".join(lineas)


# ------------------------------------------------------------------ historial

ETIQUETA = {1.0: "✅", 0.5: "✅½", 0.0: "↩️", -0.5: "❌½", -1.0: "❌"}


def leer_historial(ruta: str | None = None) -> list[dict]:
    ruta = ruta or os.environ.get("HISTORIAL_CSV", "")
    if not ruta or not os.path.exists(ruta):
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
        unidades = 0.0
        for f, r in liquidados:
            cuota = _cuota(f.get("cuota_tomada") or f.get("cuota")) or 0
            unidades += r * (cuota - 1) if r > 0 else r
        lineas.append(f"{ganados} ganados · {perdidos} perdidos de {len(liquidados)} liquidados")
        lineas.append(f"Saldo: {'+' if unidades >= 0 else ''}{_num(unidades)} unidades")
        lineas.append("")
        lineas.append(f"Últimos {min(ultimos, len(liquidados))}:")
        for f, r in liquidados[-ultimos:]:
            lineas.append(f"{ETIQUETA[r]} {f.get('partido', '')}: {f.get('pick', '')} ({f.get('cuota_tomada', '') or f.get('cuota', '')})")
    else:
        lineas.append("Ningún pick liquidado todavía.")
    if pendientes:
        lineas += ["", f"Pendientes de resultado: {pendientes}"]
    return "\n".join(lineas)
