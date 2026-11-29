"""Harness point-in-time de PREREGISTRO_jugadores.md (congelado 103c1ad).

Corre el modelo de EQUIPO de produccion tal cual (main, en un worktree
aparte) con la maquinaria de harness.py / harness_tiros.py (reloj en
inicio - 1 h, datos anteriores, Elo puntual, caches vaciados) y guarda, por
partido, lo que el modelo de jugadores necesita para repartir:

- grid: grilla de goles local x visitante SIN reescalar (la que usan los
  mercados de goles de produccion) -> "el jugador marca";
- grid_elo: la reescalada por Elo (grid_handicap, la del 1X2) -> combinada
  "gana el equipo y marca" (C6), coherente con el 1X2 de la app;
- tiros: media (con la correccion del local y los topes) y k de tiros
  totales y al arco de cada equipo, tal como entran al muestreo.

Aca no se mira ningun dato de jugador: la parte del jugador se calcula en
analizar_jugadores.py con jugadores_partidos.csv.

Uso desde backend/ (este worktree):
  python scripts/backtest_futbol/harness_jugadores.py --servicios RUTA_MAIN/app/services \
      --csv datos_jug_partidos.csv --ids-archivo ids_jug.txt --salida pred_jug.jsonl
  python ... --servicios ... --csv CSV_CON_PROXIMOS --verificar 30
"""
import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import harness as H  # noqa: E402
import harness_tiros as HT  # noqa: E402

_CAP = {}


def instalar_capturas():
    """Envuelve (sin cambiar resultados) la grilla de goles, su reescalado por
    Elo y la llamada a simular_partido_futbol."""
    FS = H._G["FS"]
    SIM = sys.modules["simulator"]
    og, oe = SIM._grid_dixon_coles, SIM._reescalar_grid_por_elo

    def grid(*a, **kw):
        g = og(*a, **kw)
        _CAP["grid"] = g.copy()
        return g

    def elo(*a, **kw):
        g = oe(*a, **kw)
        _CAP["grid_elo"] = g.copy()
        return g

    SIM._grid_dixon_coles, SIM._reescalar_grid_por_elo = grid, elo
    ospf = FS.simular_partido_futbol

    def spf(*a, **kw):
        _CAP.pop("grid", None)
        _CAP.pop("grid_elo", None)
        r = ospf(*a, **kw)

        def clip(x, lo, hi):
            return None if x is None or not np.isfinite(x) else float(np.clip(x, lo, hi))

        _CAP["tiros"] = {
            "arco_l": clip(a[7], SIM.TIROS_ARCO_MIN, SIM.TIROS_ARCO_MAX),
            "arco_v": clip(a[8], SIM.TIROS_ARCO_MIN, SIM.TIROS_ARCO_MAX),
            "total_l": clip(a[9], SIM.TIROS_TOTAL_MIN, SIM.TIROS_TOTAL_MAX),
            "total_v": clip(a[10], SIM.TIROS_TOTAL_MIN, SIM.TIROS_TOTAL_MAX),
            "k_arco_l": kw.get("k_tiros_arco_a"), "k_arco_v": kw.get("k_tiros_arco_b"),
            "k_total_l": kw.get("k_tiros_total_a"), "k_total_v": kw.get("k_tiros_total_b"),
        }
        if r is not None:
            _CAP["p1x2"] = (r.get("prob_local"), r.get("prob_empate"), r.get("prob_visitante"))
        return r

    FS.simular_partido_futbol = spf


_iniciar_tiros = HT._iniciar


def _iniciar():
    _iniciar_tiros()        # setup de harness_tiros (usa CSV_TIROS)
    instalar_capturas()


HT._iniciar = _iniciar      # tambien para HT.verificar y los procesos hijos


def resumen():
    g = _CAP.get("grid")
    if g is None:
        return {}
    ge = _CAP.get("grid_elo")   # sin Elo, grid_handicap == grid_goles
    return {"grid": np.round(g, 7).tolist(), "grid_elo": np.round(ge if ge is not None else g, 7).tolist(),
            "tiros": _CAP.get("tiros"), "p1x2": _CAP.get("p1x2")}


def correr(fid):
    """Partidos de ligas que produccion no considera validas (no estan en
    `validas`) se anotan y no se corren: el modelo de equipo no los cubre.
    Se guarda tambien el filtro de produccion (datos_ok_*, 3+ partidos con
    stats en 12 meses) que calcula la captura de harness_tiros."""
    v = H._G["validas"]
    if not (v["fixture_id"] == fid).any():
        return {"fixture_id": fid, "error": "liga fuera de validas"}
    _CAP.clear()
    HT._CAP.clear()
    out = H.correr_partido(fid)
    out.update({k: HT._CAP.get(k) for k in ("datos_ok_local", "datos_ok_visitante",
                                              "n_stats12_local", "n_stats12_visitante")})
    out.update(resumen())
    return out


def _iniciar_pool():
    H.SERVICES = os.environ["SERVICIOS_TIROS"]
    _iniciar()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--servicios", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--ids-archivo")
    ap.add_argument("--salida")
    ap.add_argument("--procesos", type=int, default=max(os.cpu_count() - 2, 1))
    ap.add_argument("--verificar", type=int, default=0)
    a = ap.parse_args()
    HT._configurar(a.servicios, a.csv)

    if a.verificar:
        ig, di, det, n_h = HT.verificar(a.verificar)
        print(f"verificacion: {ig} iguales, {di} distintos (harness con tiros: {n_h})")
        for d in det:
            print("  DISTINTO", d)
        return 0 if di == 0 and ig >= a.verificar else 1

    ids = [int(x) for x in open(a.ids_archivo).read().split(",") if x.strip()]
    print(f"{len(ids)} partidos; {a.procesos} procesos", flush=True)
    t0 = time.time()
    with open(a.salida, "w", encoding="utf-8") as fh, Pool(a.procesos, initializer=_iniciar_pool) as pool:
        for i, r in enumerate(pool.imap_unordered(correr, ids, chunksize=8), 1):
            fh.write(json.dumps(r, default=float) + "\n")
            if i % 500 == 0 or i == len(ids):
                print(f"  {i}/{len(ids)}  {time.time() - t0:.0f}s", flush=True)
    print("listo:", a.salida)


if __name__ == "__main__":
    sys.exit(main())
