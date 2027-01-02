"""Registro diario de picks NBA con las reglas del futbol (Hoover 29/12): lo mas probable para acertar, cuotas solo como guia.

Uso (desde wt-nba/):
  python scripts/backtest_nba/picks_nba.py registrar [AAAA-MM-DD]   # despues de odds_nba.py, ANTES de los partidos
  python scripts/backtest_nba/picks_nba.py reconstruir              # una vez: dias pasados desde los snapshots (tomados antes de los partidos)
  python scripts/backtest_nba/picks_nba.py liquidar                 # despues de sync_nba.py
  python scripts/backtest_nba/picks_nba.py calibracion              # % prometido vs % real por mercado y tramo

Guarda TODAS las lineas de la casa del dia, por los dos lados (over/under, local/visitante), en registro_picks_nba.csv:
  jugador: PRA, P+A, R+A (las lineas que se bajan); p_mod = CAL (ultimos 10 partidos ANTES de la fecha),
           p_mkt = mercado sin margen (mediana de casas), p_pick = mezcla provisional modelo+mercado
           (PREREGISTRO_mezcla_mercado_jugador.md, w y c de resultados_mezcla_mercado_jugador.json).
  equipo:  ganador, handicap, total; p_pick = p_mkt (el modelo de equipo no le gano al mercado; el p_mod se agrega al liquidar
           con forward_equipo, que usa solo datos previos al partido).
  cuota = mediana de las casas de The Odds API (no hay Betano en la API: es guia). apta = cuota >= 1,25.
Nunca reescribe un dia ya registrado. Nada se publica (Hoover 29/12: NBA al canal solo cuando el modelo este completo y el diga).
"""
from __future__ import annotations

import glob
import json
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import expit, logit

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from app.services import nba_jugador as J  # noqa: E402
import forward_odds as FO  # noqa: E402

DIR_ODDS = os.path.join(AQUI, "..", "..", "app", "services", "nba_odds")
REG = os.path.join(AQUI, "registro_picks_nba.csv")
ET = ZoneInfo("America/New_York")
BOG = ZoneInfo("America/Bogota")
CUOTA_MIN = 1.25
EPS = 1e-4


def _mezcla_params():
    try:
        a = json.load(open(os.path.join(AQUI, "resultados_mezcla_mercado_jugador.json"), encoding="utf-8"))["ajuste"]
        return float(a["w"]), float(a["c"])
    except Exception:
        return 0.0, 0.0


def _p_pick(p_mod, p_mkt):
    w, c = _mezcla_params()
    return float(expit(w * logit(np.clip(p_mod, EPS, 1 - EPS)) + (1 - w) * logit(np.clip(p_mkt, EPS, 1 - EPS)) + c))


def _ultimo_snapshot(o: pd.DataFrame) -> pd.DataFrame:
    """El ultimo snapshot de cada partido tomado ANTES de que empiece."""
    o = o[pd.to_datetime(o.fecha_snapshot, utc=True) < pd.to_datetime(o.commence_time, utc=True)]
    if o.empty:
        return o
    ult = o.groupby("event_id").fecha_snapshot.transform("max")
    return o[o.fecha_snapshot == ult]


def filas_jugador(o: pd.DataFrame, df: pd.DataFrame) -> list[dict]:
    idx = FO.indice_nombres(df)
    filas = []
    for r in FO.lineas_mercado(_ultimo_snapshot(o)).itertuples():
        if r.mercado not in J.MERCADOS_VALIDADOS:
            continue
        ids = idx.get(FO.normalizar(r.jugador), set())
        if len(ids) != 1:
            continue
        pid = next(iter(ids))
        fecha = pd.Timestamp(r.commence_time).tz_convert(ET).date()
        m = J.analizar_jugador(pid, r.mercado, float(r.linea), fecha=pd.Timestamp(fecha), variante="CAL")
        if m is None:
            continue
        pm, pk = float(m["prob_over"]), float(r.p_over_mkt)
        pp = _p_pick(pm, pk)
        base = dict(fecha=str(fecha), event_id=r.event_id, inicio_utc=r.commence_time, tipo="jugador", sujeto=r.jugador,
                    id_jugador=pid, mercado=r.mercado, linea=float(r.linea), casas=int(r.casas))
        filas.append(base | dict(lado="over", p_mod=pm, p_mkt=pk, p_pick=pp, cuota=float(r.over)))
        filas.append(base | dict(lado="under", p_mod=1 - pm, p_mkt=1 - pk, p_pick=1 - pp, cuota=float(r.under)))
    return filas


def filas_equipo(o: pd.DataFrame) -> list[dict]:
    import forward_equipo as FE
    filas = []
    for eid, ev in _ultimo_snapshot(o).groupby("event_id"):
        r0 = ev.iloc[0]
        fecha = str(pd.Timestamp(r0.commence_time).tz_convert(ET).date())
        partido = f"{r0.visitante} @ {r0.local}"
        for m, mk in FE.mercado_partido(ev).items():
            si_txt = {"ganador": f"gana {r0.local}", "handicap": f"{r0.local} cubre {-mk['linea']:+g}",
                      "total": f"mas de {mk['linea']:g}"}[m]
            no_txt = {"ganador": f"gana {r0.visitante}", "handicap": f"{r0.visitante} cubre {mk['linea']:+g}",
                      "total": f"menos de {mk['linea']:g}"}[m]
            base = dict(fecha=fecha, event_id=eid, inicio_utc=r0.commence_time, tipo="equipo", sujeto=partido,
                        local=r0.local, visitante=r0.visitante, mercado=m, linea=mk["linea"], casas=mk["casas"])
            filas.append(base | dict(lado="si", pick=si_txt, p_mkt=mk["p_mkt"], p_pick=mk["p_mkt"], cuota=mk["cuota_si"]))
            filas.append(base | dict(lado="no", pick=no_txt, p_mkt=1 - mk["p_mkt"], p_pick=1 - mk["p_mkt"], cuota=mk["cuota_no"]))
    return filas


def _armar(dia: str, registrado: str, df) -> pd.DataFrame:
    fj = os.path.join(DIR_ODDS, f"{dia}.csv")
    fe = os.path.join(DIR_ODDS, "equipo", f"{dia}.csv")
    filas = []
    if os.path.exists(fj):
        filas += filas_jugador(pd.read_csv(fj), df)
    if os.path.exists(fe):
        filas += filas_equipo(pd.read_csv(fe))
    t = pd.DataFrame(filas)
    if t.empty:
        return t
    t["pick"] = t.get("pick", pd.Series(index=t.index, dtype=object))
    jug = t.tipo == "jugador"
    t.loc[jug, "pick"] = t[jug].sujeto + " " + t[jug].mercado + np.where(t[jug].lado == "over", " mas de ", " menos de ") + t[jug].linea.astype(str)
    t["apta"] = t.cuota >= CUOTA_MIN
    t["snapshot"], t["registrado"] = dia, registrado
    return t


def _guardar(t: pd.DataFrame) -> None:
    if os.path.exists(REG):
        viejo = pd.read_csv(REG)
        t = pd.concat([viejo, t[~t.snapshot.isin(viejo.snapshot)]], ignore_index=True)
    t.to_csv(REG, index=False)


def registrar(dia: str | None) -> None:
    dia = dia or pd.Timestamp.now(tz=BOG).strftime("%Y-%m-%d")
    if os.path.exists(REG) and (pd.read_csv(REG, usecols=["snapshot"]).snapshot == dia).any():
        print(f"{dia}: ya registrado, no se reescribe")
        return
    t = _armar(dia, pd.Timestamp.now(tz=BOG).strftime("%Y-%m-%d %H:%M"), J.cargar_jugadores())
    if t.empty:
        print(f"{dia}: sin snapshot de lineas (falta odds_nba.py) o sin partidos por jugar")
        return
    _guardar(t)
    print(f"{dia}: {len(t)} picks registrados ({t.apta.sum()} con cuota >= {CUOTA_MIN})")
    top = t[t.apta].sort_values("p_pick", ascending=False)
    top = top.drop_duplicates(["event_id", "sujeto"]).head(10)
    print(top[["tipo", "pick", "cuota", "p_pick", "p_mkt"]].round(3).to_string(index=False))


def reconstruir() -> None:
    df = J.cargar_jugadores()
    ya = set(pd.read_csv(REG, usecols=["snapshot"]).snapshot) if os.path.exists(REG) else set()
    for f in sorted(glob.glob(os.path.join(DIR_ODDS, "2*.csv"))):
        dia = os.path.basename(f)[:-4]
        if dia in ya:
            continue
        t = _armar(dia, "reconstruido (snapshot previo al partido)", df)
        if not t.empty:
            _guardar(t)
            print(dia, len(t))


def liquidar() -> None:
    if not os.path.exists(REG):
        sys.exit("sin registro")
    t = pd.read_csv(REG, low_memory=False)
    for c in ("real", "resultado", "p_mod_equipo"):
        if c not in t:
            t[c] = np.nan
    df = J.cargar_jugadores()
    pend = t.resultado.isna() & (t.tipo == "jugador")
    for i, r in t[pend].iterrows():
        dj = df[(df.id_jugador == r.id_jugador) & (df.fecha.dt.date == pd.Timestamp(r.fecha).date())]
        if dj.empty:
            continue
        real = float(J.estadistica(dj, r.mercado).iloc[0])
        t.loc[i, "real"] = real
        t.loc[i, "resultado"] = 0.5 if real == r.linea else float((real > r.linea) == (r.lado == "over"))
    # equipo: resultado y p_mod con forward_equipo (solo datos previos al partido)
    import forward_equipo as FE
    import bt_equipo as BE
    eq = t[(t.tipo == "equipo") & t.resultado.isna()]
    if len(eq):
        partidos = pd.read_csv(BE.CSV, dtype={"game_id": str})
        odds = pd.concat([pd.read_csv(os.path.join(DIR_ODDS, "equipo", f"{s}.csv")) for s in eq.snapshot.unique()
                          if os.path.exists(os.path.join(DIR_ODDS, "equipo", f"{s}.csv"))], ignore_index=True)
        odds = _ultimo_snapshot(odds)
        d, _ = FE.evaluar(odds, partidos)
        if not d.empty:
            ev_fecha = odds.drop_duplicates("event_id").assign(
                fecha=lambda x: [str(pd.Timestamp(c).tz_convert(ET).date()) for c in x.commence_time])
            for i, r in eq.iterrows():
                x = d[(d.fecha == r.fecha) & (d.mercado == r.mercado) & np.isclose(d.linea, r.linea)]
                # varios partidos el mismo dia: emparejar por p_mkt (mismo snapshot, mismo valor)
                x = x[np.isclose(x.p_mkt, r.p_mkt if r.lado == "si" else 1 - r.p_mkt)]
                if len(x) > 1 and isinstance(r.get("local"), str) and isinstance(r.get("visitante"), str):
                    # 02/01: dos partidos el mismo dia con la misma linea y p_mkt (p. ej. 0,5) quedaban sin liquidar;
                    # se desempata por los equipos del registro
                    g = partidos[(partidos.fecha.astype(str) == r.fecha)
                                 & (partidos.equipo_local.map(FE.apodo) == FE.apodo(r.local))
                                 & (partidos.equipo_visitante.map(FE.apodo) == FE.apodo(r.visitante))]
                    if len(g) == 1:
                        x = x[x.game_id == g.game_id.iloc[0]]
                if len(x) != 1:
                    continue
                si = int(x.si.iloc[0])
                t.loc[i, "real"] = float(x.real.iloc[0])
                t.loc[i, "resultado"] = float(si if r.lado == "si" else 1 - si)
                pm = float(x.p_mod.iloc[0])
                t.loc[i, "p_mod_equipo"] = pm if r.lado == "si" else 1 - pm
            _ = ev_fecha
    t.to_csv(REG, index=False)
    liq = t[t.resultado.isin([0.0, 1.0])]
    print(f"liquidados {len(liq)} de {len(t)} ({liq.fecha.nunique()} fechas)")


def calibracion() -> None:
    t = pd.read_csv(REG, low_memory=False)
    t = t[t.resultado.isin([0.0, 1.0]) & t.apta]
    if t.empty:
        print("nada liquidado todavia")
        return
    t["tramo"] = pd.cut(t.p_pick, [0, .5, .6, .7, .8, 1], labels=["<50", "50-60", "60-70", "70-80", "80+"])
    out = t.groupby(["mercado", "tramo"], observed=True).agg(n=("resultado", "size"), prometido=("p_pick", "mean"),
                                                            real=("resultado", "mean"), cuota=("cuota", "median"))
    out[["prometido", "real"]] = (out[["prometido", "real"]] * 100).round(1)
    print(out.to_string())
    # 'lo mas probable': el pick de mayor p_pick por partido y tipo (uno por jugador / partido)
    top = t.sort_values("p_pick", ascending=False).drop_duplicates(["snapshot", "event_id", "sujeto"])
    r = top.groupby("mercado").agg(n=("resultado", "size"), prometido=("p_pick", "mean"), real=("resultado", "mean"))
    print("\nel mas probable de cada jugador/partido (cuota >= 1,25):")
    print((r.assign(prometido=r.prometido * 100, real=r.real * 100)).round(1).to_string())
    res = {"por_mercado_tramo": out.reset_index().astype({"tramo": str}).to_dict("records"),
           "mas_probable": r.reset_index().to_dict("records"), "fechas": int(t.fecha.nunique())}
    with open(os.path.join(AQUI, "resultados_picks_nba.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2, default=float)


if __name__ == "__main__":
    modo = sys.argv[1] if len(sys.argv) > 1 else "registrar"
    if modo == "registrar":
        registrar(sys.argv[2] if len(sys.argv) > 2 else None)
    elif modo == "reconstruir":
        reconstruir()
    elif modo == "liquidar":
        liquidar()
    elif modo == "calibracion":
        calibracion()
    else:
        sys.exit(__doc__)
