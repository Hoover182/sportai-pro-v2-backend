"""Datos de futbol al dia para el bot, en la computadora de Hoover.

Hace lo mismo que el sync del backend (.github/workflows/sync-check.yml), pero local: corre
scripts/check_sync.py, que baja de analista-futbol (GitHub, publico, sin clave) el CSV de partidos y
las cuotas de la descarga diaria, y los pone en app/services/. No sube nada ni toca main.
"""
from __future__ import annotations

import csv
import io
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICIOS = os.path.join(RAIZ, "app", "services")
ARCHIVOS = {  # flag de check_sync.py -> archivo en app/services
    "--write-csv": "futbol_partidos.csv",
    "--write-teamids": "cache_team_ids.json",
    "--write-cuotas": "cuotas_cache.json",
    "--write-ligas": "ligas_auto_detectadas.json",
}
MARCA = os.path.join(SERVICIOS, "datos_meta.json")
CSV_PARTIDOS = os.path.join(SERVICIOS, "futbol_partidos.csv")
# Registro de los picks publicados en el canal (picks_v2 de analista-futbol, repo publico).
REGISTRO_URL = "https://raw.githubusercontent.com/Hoover182/analista-futbol/main/picks_v2/registro_picks_v2.csv"
CADA_HORAS = 6


def horas_desde_actualizacion(ahora: float | None = None) -> float | None:
    try:
        with open(MARCA, encoding="utf-8") as f:
            t = datetime.fromisoformat(json.load(f)["datos_actualizados_en"].replace("Z", "+00:00"))
    except (OSError, KeyError, ValueError):
        return None
    return ((ahora or time.time()) - t.timestamp()) / 3600


def actualizar(forzar: bool = False, correr=subprocess.run) -> bool:
    """Baja los datos si pasaron mas de CADA_HORAS horas (o si forzar). True si quedaron al dia."""
    h = horas_desde_actualizacion()
    if not forzar and h is not None and h < CADA_HORAS:
        return True
    args = [sys.executable, os.path.join(RAIZ, "scripts", "check_sync.py")]
    for flag, nombre in ARCHIVOS.items():
        args += [flag, os.path.join(SERVICIOS, nombre + ".new")]
    r = correr(args, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if r.returncode not in (0, 2):  # 0 = sin cambios, 2 = hay datos nuevos
        print("check_sync.py fallo:", (r.stderr or r.stdout)[-2000:])
        return False
    for nombre in ARCHIVOS.values():
        nuevo = os.path.join(SERVICIOS, nombre + ".new")
        if os.path.exists(nuevo):
            os.replace(nuevo, os.path.join(SERVICIOS, nombre))
    with open(MARCA, "w", encoding="utf-8") as f:
        json.dump({"datos_actualizados_en": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, f, indent=2)
        f.write("\n")
    return True


def historial_canal(get=None, partidos=None) -> list[dict]:
    """Picks del canal con su resultado: baja el registro y liquida cada pick con los partidos terminados del CSV
    (liquidar_v2, copia del liquidador del canal). resultado vacio = el partido no termino o falta el dato."""
    import pandas as pd
    import requests

    from bot_telegram.liquidar_v2 import liquidar

    r = (get or requests.get)(REGISTRO_URL, timeout=30)
    r.raise_for_status()
    filas = list(csv.DictReader(io.StringIO(r.text.lstrip("\ufeff"))))
    if partidos is None:
        partidos = pd.read_csv(CSV_PARTIDOS, low_memory=False)
    por_id = {int(f): fila for f, fila in zip(partidos["fixture_id"], partidos.to_dict("records")) if pd.notna(f)}
    for f in filas:
        try:
            fila = por_id.get(int(float(f.get("fixture_id", ""))))
        except ValueError:
            fila = None
        res = liquidar(f.get("mercado", ""), f.get("seleccion", ""), fila)
        f["resultado"] = "" if res is None else res
    return filas


if __name__ == "__main__":
    ok = actualizar(forzar=True)
    print("Datos al dia." if ok else "No se pudieron actualizar los datos.")
    sys.exit(0 if ok else 1)
