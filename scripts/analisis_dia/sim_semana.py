"""Simulacion de una semana pasada con el sistema de hoy (Hoover 20/12: "imagina que el domingo de la semana pasada
integramos Pinnacle"). Para cada dia D corre el pipeline diario completo como si fueran las 06:00 de Colombia de ese dia:
- datos del analista recortados: solo partidos terminados antes de D 11:00 UTC; los de la ventana quedan NS sin goles ni
  stats; Elo recalculado con esos datos; jugadores recortados igual;
- tracking Top3 recortado (solo resultados resueltos antes del corte), historial de picks recortado (HIST_HASTA);
- movimientos de cuota solo entre corridas de la simulacion (MOV_BASE).
Limites (se informan): las cuotas son las ultimas que guarda api-football (cierre, ~1 h antes), no las de las 06:00;
el reloj del modelo no se congela (los pesos por dias del cara a cara corren hasta 7 dias); TikTok del tracking sin recortar.

Uso: python sim_semana.py <AAAA-MM-DD primer dia> <n dias> <carpeta salida>
"""
import datetime as dt
import json
import os
import shutil
import subprocess
import sys

import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, ".."))
AN_REAL = os.path.join(RAIZ, "analista-finde")
SERV = os.path.join(RAIZ, "wt-telegram-bot", "app", "services")
TOP3 = r"C:\Users\hoove\sportai-top3-registro"
BT = os.path.join(RAIZ, "backend-futbol-bt")
IDENT = ["fecha", "fixture_id", "estado", "liga", "equipo_local", "equipo_visitante"]


def preparar_analista(an, corte, hasta):
    os.makedirs(an, exist_ok=True)
    if not os.path.exists(os.path.join(an, "picks_v2")):
        shutil.copytree(os.path.join(AN_REAL, "picks_v2"), os.path.join(an, "picks_v2"),
                        ignore=shutil.ignore_patterns("estudio", "*.csv", "*.gz", "__pycache__"))
    d = pd.read_csv(os.path.join(AN_REAL, "futbol_partidos.csv"), low_memory=False)
    f = pd.to_datetime(d.fecha, utc=True)
    antes = d[f < corte]
    ventana = d.loc[(f >= corte) & (f < hasta), IDENT].copy()
    ventana["estado"] = "NS"
    t = pd.concat([antes, ventana], ignore_index=True)[d.columns]
    t.to_csv(os.path.join(an, "futbol_partidos.csv"), index=False)
    j = pd.read_csv(os.path.join(AN_REAL, "jugadores_partidos.csv"), low_memory=False)
    j[pd.to_datetime(j.fecha, utc=True) < corte].to_csv(os.path.join(an, "jugadores_partidos.csv"), index=False)
    sys.path.insert(0, SERV)
    import data_loader as DL
    import elo_ranking as E
    r = E.calcular_elo(DL.filtrar_ligas_validas(t[t.estado.isin(["FT", "AET", "PEN"])].copy()))
    r = r[0] if isinstance(r, tuple) else r
    json.dump({k: {"rating": round(v["rating"], 2), "n_partidos": v["n_partidos"]} for k, v in r.items()},
              open(os.path.join(an, "elo_ratings.json"), "w", encoding="utf-8"), ensure_ascii=False)


def preparar_top3(dst, corte):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(os.path.join(TOP3, "registrar"), os.path.join(dst, "registrar"))
    os.makedirs(os.path.join(dst, "datos"))
    for n in os.listdir(os.path.join(TOP3, "datos")):
        shutil.copy(os.path.join(TOP3, "datos", n), os.path.join(dst, "datos", n))
    p = os.path.join(dst, "datos", "top3_resultados.csv")
    r = pd.read_csv(p, dtype=str)
    r[pd.to_datetime(r.resuelto_en_utc, utc=True) < corte].to_csv(p, index=False)


def correr(args, env, log):
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(f"\n$ {' '.join(args)}\n")
        fh.flush()
        r = subprocess.run([sys.executable] + args, env=env, stdout=fh, stderr=subprocess.STDOUT, cwd=AQUI)
    if r.returncode:
        print("  FALLO", args[0], "(ver", log, ")")
    return r.returncode


def main():
    d0, n, sal = sys.argv[1], int(sys.argv[2]), os.path.abspath(sys.argv[3])
    os.makedirs(sal, exist_ok=True)
    for i in range(n):
        dia = (pd.Timestamp(d0) + pd.Timedelta(days=i)).strftime("%Y-%m-%d")
        corte = pd.Timestamp(f"{dia}T11:00:00Z")
        hasta = corte + pd.Timedelta(days=1)
        D = os.path.join(sal, dia)
        an, t3 = os.path.join(D, "an"), os.path.join(D, "top3")
        os.makedirs(D, exist_ok=True)
        log = os.path.join(D, "log.txt")
        print(dia, "preparando datos hasta", corte)
        preparar_analista(an, corte, hasta)
        preparar_top3(t3, corte)
        env = dict(os.environ, ANALISTA=an, HIST_HASTA=dia, MOV_BASE=sal, PYTHONIOENCODING="utf-8")
        if correr(["bajar_cuotas.py", D, os.path.join(an, "futbol_partidos.csv"), corte.isoformat(), hasta.isoformat()], env, log):
            continue
        odds = json.load(open(os.path.join(D, "dom_odds.json"), encoding="utf-8"))["odds"]
        nb = sum(any(b["name"] == "Betano" for b in v) for v in odds.values())
        n3 = sum(any(b["name"] == "Bet365" for b in v) for v in odds.values())
        env["CASA"] = "Betano" if nb >= n3 else "Bet365"
        print(f"  {len(odds)} partidos, Betano en {nb}, Bet365 en {n3} -> casa {env['CASA']}")
        pasos = [["analisis_completo_casa.py", D, SERV, an], ["rank.py", D], ["bajas_todas.py", D],
                 ["dossier.py", D, SERV, an], ["remates_bet365.py", D, SERV, an, t3, BT],
                 ["tiros_equipo.py", D, SERV, an, t3, BT], ["barrido.py", D, t3, BT]]
        for p in pasos:
            correr(p, env, log)
        print("  listo", dia)


if __name__ == "__main__":
    main()
