"""Barrido completo del dia: TODAS las cuotas (dom_mercados_rank.csv) por TODAS las herramientas y filtros.

Pedido de Hoover (19/12/2026): comparar todas las cuotas contra el historico de miles de partidos,
pasando cada una por cada filtro y herramienta, y que de ahi salgan los mejores picks; usando tambien
el historial de ganadas y perdidas.

Herramientas (columnas):
  MOD  modelo SportAI (futbol_service, historial largo + Elo)           -> dom_mercados_rank.prob_modelo
  MCF  Monte Carlo con forma de los ultimos 8                          -> dossier_tabla.mcf
  MCX  Monte Carlo con xG de los ultimos 8                             -> dossier_tabla.mcx
  MKT  mercado sin margen (Pinnacle / consenso)                        -> prob_mercado_justa
  TRK  correccion del tracking Top3 + TikTok (miles de picks resueltos, filtro_picks.py --tabla):
       baja MOD si en ese mercado el modelo prometio de mas (nunca sube)
  HIS  historial de ganadas y perdidas (historial_picks.csv): alerta por mercado
  BT   confiabilidad del backtest de cada mercado (analisis_completo_casa.py)
Filtros (todos deben pasar):
  F1 cuota 1,25-3,00 (Hoover 27/12: "lo minimo de cuotas siempre 1,25"; antes 1,50 desde 20/12) | F2 sin copa ni partido decisivo | F3 mercado no "NO USAR" (tarjetas)
  F4 >=3 herramientas con dato, todas >= 55 % y a menos de 12 pts entre si
  F5 probabilidad conservadora (minimo de MOD corregido, MCF, MCX, MKT) >= 55 %
  F6 valor conservador: p_cons x cuota >= 0,97 (Bet365 cobra margen; Betano suele pagar algo mas)
  F7 historial: el mercado no esta en ALERTA (si lo esta, queda marcado y baja de lista)
  F10 Pinnacle (Hoover 20/12): en 1X2, doble oportunidad, goles del partido y ambos marcan el modelo NO vota (el cierre
      de Pinnacle le gana: RESULTADO_clv_pinnacle.md) y solo pasa si la casa paga mas que la cuota justa de Pinnacle.
  PIN (todas las filas): prob justa de Pinnacle (misma linea, o derivada de su 1X2 + goles) y clv_pin = cuota x PIN - 1.
Despues, a mano y solo para los finalistas: bajas, cruces, arbitro, instancia del partido.

Uso: python barrido.py <carpeta del dia> <clon sportai-top3-registro> [<backend-futbol-bt>]
Sale: <dia>/barrido.csv (todas las filas con cada herramienta y filtro) y la lista de finalistas.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import historial as H  # noqa: E402

DIA, TOP3 = sys.argv[1:3]
BT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(AQUI, "..", "backend-futbol-bt")


# Regla EN PRUEBA (PREREGISTRO_pinnacle_otros_mercados.md, ad5be60): casa > Pinnacle justo en estos mercados. NO filtra.
P10_MERCADOS = {"corners_total_mas", "corners_total_menos", "corners_equipo_mas", "corners_equipo_menos", "equipo_marca",
                "goles_equipo_mas", "goles_equipo_menos", "tarjetas_mas", "tarjetas_menos", "handicap"}
REG_P10 = os.path.join(AQUI, "prueba_p10.csv")
SIN_MODELO = {"ganador_1x2", "doble_oportunidad", "goles_mas", "goles_menos", "ambos_marcan"}


def pinnacle_dia():
    """{fixture_id: {(mercado, seleccion): {nivel: prob}}} con las cuotas del dia (dom_odds.json)."""
    sys.path.insert(0, os.path.join(AQUI, "..", "analista-finde", "picks_v2"))
    from referencia import precios_por_nivel
    import re as _re
    odds = json.load(open(os.path.join(DIA, "dom_odds.json"), encoding="utf-8"))["odds"]
    out = {}
    for fid, bks in odds.items():
        casas = {b["name"]: {bet["name"]: {str(v["value"]): float(v["odd"]) for v in bet["values"]
                                           if _re.match(r"^\d+(\.\d+)?$", str(v["odd"]))} for bet in b["bets"]}
                 for b in bks}
        out[int(fid)] = precios_por_nivel(casas) if "Pinnacle" in casas else {}
    return out


def lista_8020(b):
    """Sistema aparte en prueba (PREREGISTRO_lista_8020.md, 9e1f7a7): p_mix = 0,8 Pinnacle + 0,2 modelo."""
    p = 0.8 * b.PIN + 0.2 * b.MOD
    est = b.F8_estilo.fillna(True).astype(bool) if "F8_estilo" in b else True
    ok = (b.cuota_b365.between(1.50, 3.00) & b.F2_sin_copa & b.F3_mercado_usable & b.F7_historial & est
          & p.notna() & (p >= 0.55) & (p * b.cuota_b365 >= 1.00))
    return b.assign(p_mix=p, ev_mix=p * b.cuota_b365 - 1, lista_8020=ok.fillna(False))


def registrar_8020(b):
    ahora = pd.Timestamp.now(tz="UTC")
    if os.environ.get("HIST_HASTA") or ahora < pd.Timestamp("2026-12-22", tz="UTC"):
        return
    t = b[b.pasa | b.lista_8020].copy()
    if t.empty:
        return
    pp = pd.read_csv(os.path.join(DIA, "dom_partidos.csv"))[["fixture_id", "fecha"]]
    t = t.merge(pp, on="fixture_id", how="left")
    t = t[pd.to_datetime(t.fecha, utc=True) > ahora]
    t = t.assign(registrado=ahora.isoformat(), nuestra=t.pasa, l8020=t.lista_8020)
    cols = ["registrado", "fecha", "fixture_id", "partido", "liga", "apuesta", "clase", "HIS", "mercado_api", "seleccion",
            "cuota_b365", "PIN", "MOD", "p_mix", "p_cons", "nuestra", "l8020"]
    reg = os.path.join(AQUI, "prueba_8020.csv")
    if os.path.exists(reg):
        viejo = pd.read_csv(reg)
        t = t[~(t.fixture_id.astype(str) + "|" + t.apuesta).isin(viejo.fixture_id.astype(str) + "|" + viejo.apuesta)]
        t[cols].to_csv(reg, mode="a", header=False, index=False)
    else:
        t[cols].to_csv(reg, index=False)


def lista_pinnacle(b):
    """Lista aparte EN PRUEBA (Hoover 27/12, REVISION_FILTROS_2026-12-27.md): la casa paga mas que el justo de Pinnacle.
    Cuota 1,25-3,00 (F1), sin copa, mercado usable, sin alerta de historial, Pinnacle >= 0,45 y cuota > 1/Pinnacle.
    Ventaja >= 2 % y corners quedan como marcas para medir, no como regla."""
    ven = b.cuota_b365 * b.PIN - 1
    ok = (b.F1_cuota & b.F2_sin_copa & b.F3_mercado_usable & b.F7_historial & b.PIN.notna() & (b.PIN >= 0.45) & (ven > 0))
    return b.assign(ventaja_pin=ven, lista_pinnacle=ok.fillna(False),
                    marca_ventaja2=(ven >= 0.02).fillna(False), marca_corner=b.apuesta.str.contains("orner", case=False))


def registrar_pinnacle(b):
    """Registra la lista Pinnacle en prueba_pinnacle.csv desde el 27/12/2026 (stake chico 0,25 u, sin publicar)."""
    ahora = pd.Timestamp.now(tz="UTC")
    if os.environ.get("HIST_HASTA") or ahora < pd.Timestamp("2026-12-27", tz="UTC"):
        return
    t = b[b.lista_pinnacle].copy()
    if t.empty:
        return
    pp = pd.read_csv(os.path.join(DIA, "dom_partidos.csv"))[["fixture_id", "fecha"]]
    t = t.merge(pp, on="fixture_id", how="left")
    t = t[pd.to_datetime(t.fecha, utc=True) > ahora]
    t = t.assign(registrado=ahora.isoformat(), stake_u=0.25, nuestra=t.pasa)
    cols = ["registrado", "fecha", "fixture_id", "partido", "liga", "apuesta", "clase", "HIS", "mercado_api", "seleccion",
            "cuota_b365", "PIN", "ventaja_pin", "marca_ventaja2", "marca_corner", "stake_u", "nuestra"]
    reg = os.path.join(AQUI, "prueba_pinnacle.csv")
    if os.path.exists(reg):
        viejo = pd.read_csv(reg)
        t = t[~(t.fixture_id.astype(str) + "|" + t.apuesta).isin(viejo.fixture_id.astype(str) + "|" + viejo.apuesta)]
        t[cols].to_csv(reg, mode="a", header=False, index=False)
    else:
        t[cols].to_csv(reg, index=False)


def registrar_p10(b):
    """Registro de la prueba P10 (solo corridas reales desde el 22/12, partidos no empezados)."""
    import datetime as _d
    ahora = pd.Timestamp.now(tz="UTC")
    if os.environ.get("HIST_HASTA") or ahora < pd.Timestamp("2026-12-22", tz="UTC"):
        return
    t = b[b.P10_pinnacle_prueba != ""].copy()
    sec = t[["F1_cuota", "F2_sin_copa", "F3_mercado_usable", "F5_prob", "F6_valor", "F7_historial"]].all(axis=1)
    t = t[sec | t.pasa]
    if t.empty:
        return
    pp = pd.read_csv(os.path.join(DIA, "dom_partidos.csv"))[["fixture_id", "fecha"]]
    t = t.merge(pp, on="fixture_id", how="left")
    t = t[pd.to_datetime(t.fecha, utc=True) > ahora]
    t = t.assign(registrado=ahora.isoformat(), muestra=["principal" if x else "secundaria" for x in t.pasa])
    cols = ["registrado", "fecha", "fixture_id", "partido", "liga", "apuesta", "clase", "HIS", "cuota_b365", "PIN",
            "PIN_nivel", "clv_pin", "p_cons", "P10_pinnacle_prueba", "muestra", "mercado_api", "seleccion"]
    if os.path.exists(REG_P10):
        viejo = pd.read_csv(REG_P10)
        t = t[~(t.fixture_id.astype(str) + "|" + t.apuesta).isin(viejo.fixture_id.astype(str) + "|" + viejo.apuesta)]
        t[cols].to_csv(REG_P10, mode="a", header=False, index=False)
    else:
        t[cols].to_csv(REG_P10, index=False)
    print(f"Prueba P10: {len(t)} casos nuevos registrados")


def tabla_tracking():
    out = subprocess.run([sys.executable, os.path.join(BT, "scripts", "filtro_picks.py"), "--top3", TOP3, "--tabla"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
    t = {}
    for ln in out.splitlines():
        if ln.startswith("CON GAMMA"):
            break
        m = re.match(r"(\S+)\s+n=\s*(\d+) modelo ([\d.]+)% real ([\d.]+)% -> corregido ([\d.]+)%", ln)
        if m:
            g, n, mo, re_, co = m.groups()
            t[g] = dict(n=int(n), modelo=float(mo) / 100, real=float(re_) / 100, corr=float(co) / 100)
    return t


_CAL_RUTA = os.path.join(AQUI, "calibracion_rango.json")
CAL = json.load(open(_CAL_RUTA)) if os.path.exists(_CAL_RUTA) else None
RANGOS_CAL = [(0.6, "<60"), (0.7, "60-70"), (0.8, "70-80"), (0.9, "80-90"), (9, ">=90")]


def calibrar_rango(p, grupo, cal=None):
    """M3: logit(p) + corrimiento del (grupo, rango); si falta, el del grupo; si falta, el global."""
    cal = cal or CAL
    r = next(e for t, e in RANGOS_CAL if p < t)
    o = cal["m3"].get(f"{grupo}#{r}", cal["m3_grupo"].get(grupo, cal["m3_global"]))
    q = min(max(p, 0.02), 0.98)
    return float(expit(np.log(q / (1 - q)) + o))


def logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return np.log(p / (1 - p))


def expit(x):
    return 1 / (1 + np.exp(-x))


def claves(r):
    """(clave del dossier, grupo del tracking, mercado del historial)"""
    c, m, s = r.clase, r.mercado_api, str(r.seleccion)
    ln = re.search(r"([\d.]+)$", s)
    ln = ln.group(1) if ln else ""
    over = s.startswith("Over")
    if m == "Match Winner":
        return ({"Home": "1", "Draw": "X", "Away": "2"}[s],
                {"Home": "resultado_local|total|", "Away": "resultado_visitante|total|"}.get(s), "ganador_1x2")
    if m == "Double Chance":
        return ({"Home/Draw": "1X", "Draw/Away": "X2"}.get(s),
                {"Home/Draw": "doble_oportunidad_1x|total|", "Draw/Away": "doble_oportunidad_x2|total|"}.get(s),
                "doble_oportunidad")
    if m == "Goals Over/Under":
        return (("+" if over else "-") + ln, f"goles_ou|total|{'over' if over else 'under'}",
                "goles_mas" if over else "goles_menos")
    if m == "Both Teams Score":
        return ("BTTS" if s == "Yes" else None, "ambos_marcan|total|" if s == "Yes" else None, "ambos_marcan")
    if m in ("Total - Home", "Total - Away"):
        k = ("L" if m.endswith("Home") else "V") + "+" + ln if over else None
        return (k, f"goles_ou|equipo|{'over' if over else 'under'}",
                "equipo_marca" if over and ln == "0.5" else ("goles_equipo_mas" if over else "goles_equipo_menos"))
    if m == "Corners Over Under":
        return ("C+" + ln if over else None, f"corners_ou|total|{'over' if over else 'under'}",
                "corners_total_mas" if over else "corners_total_menos")
    if m in ("Home Corners Over/Under", "Away Corners Over/Under"):
        return (None, f"corners_ou|equipo|{'over' if over else 'under'}",
                "corners_equipo_mas" if over else "corners_equipo_menos")
    if m == "Total Shots":
        return (None, f"tiros_total_ou|total|{'over' if over else 'under'}", "remates_total_mas" if over else "remates_total_menos")
    if m == "Away Player Shots Total":
        return (None, f"tiros_total_ou|equipo|{'over' if over else 'under'}", "remates_equipo_mas" if over else "remates_equipo_menos")
    if m == "Total ShotOnGoal":
        return (None, f"tiros_arco_ou|total|{'over' if over else 'under'}", "arco_total_mas" if over else "arco_total_menos")
    if c == "hcp":
        return (None, None, "handicap")
    if c == "tarjetas":
        return (None, None, "tarjetas_mas" if over else "tarjetas_menos")
    return (None, None, c)


# ------------------------------------------------ correccion de corners (PREREGISTRO_sesgo_corners.md, 9d708e2; resultado
# resultados_sesgo_corners.json: E1, E2 y E3 pasan en las dos familias). MOD de corners = w*modelo + (1-w)*R1, con R1 la
# tasa de esa linea en la liga en los 365 dias anteriores (min 50 partidos, si no la global). TOTAL w=0,3; EQUIPO w=0,6.
# La alerta a mano de corners (historial.ALERTA_MANUAL) sigue hasta que Hoover la levante. MCF/MCX de corners sin probar.
W_CORNERS = {"total": 0.3, "equipo": 0.6}


class TasaCorners:
    def __init__(self):
        an = os.environ.get("ANALISTA", os.path.join(AQUI, "..", "analista-finde"))
        d = pd.read_csv(os.path.join(an, "futbol_partidos.csv"), low_memory=False,
                        usecols=["fecha", "estado", "liga", "corners_local", "corners_visitante"])
        d["t"] = pd.to_datetime(d.fecha, utc=True)
        corte = pd.Timestamp(os.environ.get("HIST_HASTA") or pd.Timestamp.now(tz="UTC"))
        corte = corte.tz_localize("UTC") if corte.tzinfo is None else corte
        d = d[d.estado.isin(["FT", "AET", "PEN"]) & (d.corners_local + d.corners_visitante > 0)
              & (d.t < corte - pd.Timedelta(hours=1)) & (d.t >= corte - pd.Timedelta(days=365))]
        self.d = d.assign(co=d.corners_local + d.corners_visitante)

    def tasa(self, liga, col, ln):
        g = self.d[self.d.liga == liga]
        g = g if len(g) >= 50 else self.d
        return float((g[col] > ln).mean()) if len(g) else np.nan


def corregir_corners(tc, r, mod):
    if pd.isna(mod) or r.mercado_api not in ("Corners Over Under", "Home Corners Over/Under", "Away Corners Over/Under"):
        return mod
    s = str(r.seleccion)
    m = re.search(r"([\d.]+)$", s)
    if not m:
        return mod
    ln = float(m.group(1))
    col, fam = {"Corners Over Under": ("co", "total"), "Home Corners Over/Under": ("corners_local", "equipo"),
                "Away Corners Over/Under": ("corners_visitante", "equipo")}[r.mercado_api]
    r1 = tc.tasa(r.liga, col, ln)
    if pd.isna(r1):
        return mod
    r1 = r1 if s.startswith("Over") else 1 - r1
    w = W_CORNERS[fam]
    return w * mod + (1 - w) * r1


def main():
    t = pd.read_csv(os.path.join(DIA, "dom_mercados_rank.csv"))
    dos = pd.read_csv(os.path.join(DIA, "dossier_tabla.csv"))
    dos = dos.set_index(["fixture_id", "mercado"])
    trk = tabla_tracking()
    his = H.resumen(H.cargar())
    pinn = pinnacle_dia()
    tc = TasaCorners()
    filas = []
    for r in t.itertuples():
        kd, gt, mh = claves(r)
        mod, mkt, cuota = r.prob_modelo, r.prob_mercado_justa, r.cuota_betano
        mod = corregir_corners(tc, r, mod)   # PREREGISTRO_sesgo_corners.md (24/12)
        mcf = mcx = np.nan
        if kd is not None and (r.fixture_id, kd) in dos.index:
            d = dos.loc[(r.fixture_id, kd)]
            mcf, mcx = d.mcf, d.mcx
        # TRK: calibracion por (grupo, rango de prob) si existe calibracion_rango.json
        # (PREREGISTRO_calibracion_rango.md, M3: paso la validacion de dic-26). Si no, el corrimiento viejo del grupo (solo baja).
        tr = trk.get(gt)
        mod_c = mod
        if CAL is not None and gt and not np.isnan(mod):
            mod_c = calibrar_rango(mod, gt)
        elif tr and not np.isnan(mod):
            dl = logit(tr["corr"]) - logit(tr["modelo"])
            mod_c = min(mod, expit(logit(mod) + min(dl, 0)))
        niv = pinn.get(int(r.fixture_id), {}).get((r.mercado_api, str(r.seleccion)), {})
        pin = niv.get("pinnacle", niv.get("pinnacle_marcador", np.nan))
        sin_mod = mh in SIN_MODELO
        if sin_mod:
            mod_c = np.nan   # el modelo no vota en este mercado (Hoover 20/12)
        herr = [x for x in (mod_c, mcf, mcx, mkt) if not pd.isna(x)]
        p_cons = min(herr) if herr else np.nan
        lect = H.lectura_mercado(his, mh)   # incluye las alertas a mano (corners, Hoover 24/12)
        f = {
            "F1_cuota": 1.25 <= cuota <= 3.00 if not pd.isna(cuota) else False,
            "F2_sin_copa": pd.isna(r.contexto) and not re.search(r"final|play.?off|semi|quarter", str(r.ronda), re.I),
            "F3_mercado_usable": r.confiabilidad != "NO USAR",
            "F4_acuerdo": len(herr) >= 3 and min(herr) >= 0.55 and (max(herr) - min(herr)) <= 0.12,
            "F5_prob": not pd.isna(p_cons) and p_cons >= 0.55,
            "F6_valor": not pd.isna(p_cons) and p_cons * cuota >= 0.97,
            "F7_historial": not lect.startswith("ALERTA"),
            "F10_pinnacle": (not pd.isna(pin) and not pd.isna(cuota) and cuota > 1 / pin) if sin_mod else True,
        }
        filas.append(dict(partido=r.partido, liga=r.liga, hora=r.hora, apuesta=r.apuesta, clase=r.clase,
                          BT=r.confiabilidad, MOD=mod, TRK=mod_c, MCF=mcf, MCX=mcx, MKT=mkt, cuota_b365=cuota,
                          PIN=pin, PIN_nivel=next((k for k in ("pinnacle", "pinnacle_marcador") if k in niv), ""),
                          cuota_justa_pin=round(1 / pin, 3) if not pd.isna(pin) and pin > 0 else np.nan,
                          clv_pin=cuota * pin - 1 if not pd.isna(pin) and not pd.isna(cuota) else np.nan,
                          modelo_vota=not sin_mod, trk_grupo=gt, mercado_api=r.mercado_api, seleccion=r.seleccion,
                          P10_pinnacle_prueba=("" if mh not in P10_MERCADOS else "sin dato" if pd.isna(pin) or pd.isna(cuota)
                                               else "pasa" if cuota > 1 / pin else "falla"), trk_n=tr["n"] if tr else 0, trk_real=tr["real"] if tr else np.nan,
                          HIS=mh, HIS_lectura=lect, n_herr=len(herr), p_cons=p_cons,
                          ev_cons=p_cons * cuota - 1 if not pd.isna(p_cons) else np.nan,
                          pasa=all(f.values()), n_filtros=sum(f.values()), **f, fixture_id=r.fixture_id))
    b = pd.DataFrame(filas)
    b = chequeo_estilo(b)
    b = chequeo_discrepancia(b)
    nv = ~b.modelo_vota.astype(bool)
    b.loc[nv, "F9_discrepancia"] = True
    b.loc[nv, "DIS_lectura"] = "modelo no vota (manda Pinnacle)"
    # Hoover 27/12 (REVISION_FILTROS_2026-12-27.md): F5, F8 y F9 salen de la lista; quedan como columnas informativas
    fc = [c for c in b.columns if re.match(r"F\d", c) and c not in ("F5_prob", "F8_estilo", "F9_discrepancia")]
    b["pasa"] = b[fc].all(axis=1)
    b["n_filtros"] = b[fc].sum(axis=1)
    b = lista_8020(b)
    b = lista_pinnacle(b)
    b["prioridad_130"] = b.cuota_b365 >= 1.30   # Hoover 27/12: minimo 1,25, pero lo de 1,30+ va primero en cada lista
    b.to_csv(os.path.join(DIA, "barrido.csv"), index=False)
    registrar_p10(b)
    registrar_8020(b)
    registrar_pinnacle(b)
    print(f"{len(b)} cuotas en {b.fixture_id.nunique()} partidos")
    for k in [c for c in b.columns if c.startswith("F")]:
        print(f"  {k:18s} pasan {int(b[k].sum()):5d}")
    ok = b[b.pasa].sort_values(["prioridad_130", "ev_cons", "p_cons"], ascending=False)
    print(f"PASAN TODOS LOS FILTROS: {len(ok)}")
    print(H.estado_prueba()[2])
    lp = b[b.lista_pinnacle].sort_values(["prioridad_130", "ventaja_pin"], ascending=False)
    print(f"\nLISTA PINNACLE (EN PRUEBA desde 27/12, 0,25 u, sin publicar): {len(lp)} "
          f"(ventaja >= 2 %: {int(lp.marca_ventaja2.sum())}, corners: {int(lp.marca_corner.sum())})")
    if len(lp):
        print(lp[["partido", "apuesta", "cuota_b365", "PIN", "ventaja_pin", "marca_ventaja2", "marca_corner", "pasa"]].head(25).to_string(index=False))
    cols = ["partido", "apuesta", "MOD", "TRK", "MCF", "MCX", "MKT", "PIN", "cuota_b365", "cuota_justa_pin", "clv_pin", "P10_pinnacle_prueba", "p_cons", "ev_cons", "BT", "trk_n", "trk_real", "HIS_lectura", "EST_lectura", "EST_detalle", "EST_perfil", "DIS_lectura", "DIS_detalle"]
    with pd.option_context("display.width", 250, "display.max_colwidth", 45, "display.float_format", "{:.3f}".format):
        print(ok[cols].head(25).to_string(index=False))
        l8 = b[b.lista_8020].sort_values(["prioridad_130", "ev_mix"], ascending=False)
        print(f"\nLISTA 80-20 (sistema aparte EN PRUEBA: 80 % Pinnacle + 20 % modelo; sin picks en remates/jugadores): {len(l8)}")
        print(l8[["partido", "apuesta", "cuota_b365", "PIN", "MOD", "p_mix", "ev_mix", "pasa"]].head(25).to_string(index=False))
        casi = b[(~b.pasa) & (b.n_filtros == len(fc) - 1)].sort_values(["prioridad_130", "ev_cons"], ascending=False)
        print(f"\nA UN FILTRO (top 15 de {len(casi)}):")
        casi = casi.assign(falla=casi[fc].apply(lambda s: ",".join(s.index[~s.astype(bool)]), axis=1))
        print(casi[cols[:13] + ["falla", "EST_lectura", "DIS_lectura"]].head(15).to_string(index=False))
    tiros_mas_y_menos()


def tiros_mas_y_menos(p_min=0.65, p_max=0.80):
    """Hoover 27/12: revisar SIEMPRE los MENOS (y los mas) de remates y tiros al arco, del partido y por equipo.
    Betano no trae estos mercados en api-football: con cuota real solo Bet365 (remates_bet365.csv, pocas ligas);
    el resto sale con la cuota minima que haria falta en Betano (tiros_equipo.csv) para compararla A MANO.
    Muestra lineas con prob corregida (tracking, solo baja) entre p_min y p_max (cuota minima 1,25-1,54), sin copas."""
    fe, fr = os.path.join(DIA, "tiros_equipo.csv"), os.path.join(DIA, "remates_bet365.csv")
    if not os.path.exists(fe):
        return
    t = pd.read_csv(fe)
    t = t[(~t.copa) & t.p_corregida.between(p_min, p_max)].copy()
    t["sentido"] = np.where(t.apuesta.str.contains(": menos de"), "menos", "mas")
    if os.path.exists(fr) and os.path.getsize(fr) > 10:  # 28/12: sin remates de Bet365 el archivo queda vacio
        r = pd.read_csv(fr)
        r = r[r.p_corr >= p_min].assign(cuota_bet365=r.cuota, valor=(r.p_corr * r.cuota - 1).round(3))
        print(f"\nTIROS CON CUOTA REAL (Bet365; Betano no trae tiros en la API): {len(r)} con prob >= {p_min:.0%}")
        if len(r):
            print(r.sort_values("valor", ascending=False)[["fecha", "partido", "mercado", "backtest", "apuesta", "p_corr",
                                                           "p_mercado", "cuota_bet365", "valor"]].head(20).to_string(index=False))
    t.to_csv(os.path.join(DIA, "tiros_mas_y_menos.csv"), index=False)
    print(f"\nTIROS PARA MIRAR EN BETANO (mas y menos, partido y equipo, prob {p_min:.0%}-{p_max:.0%}): {len(t)} "
          f"(menos: {(t.sentido == 'menos').sum()}, mas: {(t.sentido == 'mas').sum()}); hay valor si Betano paga >= cuota minima")
    if len(t):
        # una linea por partido/equipo/mercado/sentido: la mas probable
        u = t.sort_values("p_corregida", ascending=False).drop_duplicates(["partido", "equipo", "mercado", "sentido"])
        print(u.sort_values(["hora", "partido", "sentido", "p_corregida"], ascending=[True, True, True, False])[
            ["hora", "partido", "apuesta", "p_modelo", "p_corregida", "cuota_minima_betano", "trk_real"]].head(60).to_string(index=False))


# ------------------------------------------------ chequeo de ESTILO (Hoover 19/12, caso Barca-Real Sociedad)
# Para picks de remates, tiros al arco, corners y goles (por equipo y del partido): que paso esta temporada en los
# partidos del RIVAL jugando en la misma condicion (local/visitante) y del propio equipo en la suya. Si la tasa real de
# esos partidos queda muy por debajo de la probabilidad de las herramientas, el pick contradice el estilo.
#   >= 12 pts por debajo: "contradice" (baja prioridad)   >= 25 pts por debajo: "CONTRADICE FUERTE" (F8 lo excluye)
# Sin prueba de backtest: es un control de sentido comun como la revision a mano; la prueba formal es
# PREREGISTRO_estilo_posesion.md.
ANALISTA = os.environ.get("ANALISTA", r"C:\Users\hoove\sportai-pro-v2\analista-finde")
TEMPORADA = "2026-07-15"
EST_STAT = {"Remates": "tiros_total", "Tiros al arco": "tiros_arco", "Corners": "corners", "Goles": "goles"}
RX_EQ = re.compile(r"^(Remates|Tiros al arco|Corners|Goles) de (.+): (mas|menos) de ([\d.]+)$")
RX_TOT = re.compile(r"^(Remates|Tiros al arco|Corners|Goles) del partido: (mas|menos) de ([\d.]+)$")


def _tasa(v, sentido, ln):
    v = v.dropna()
    if len(v) < 6:
        return np.nan, len(v)
    return float((v > ln).mean() if sentido == "mas" else (v < ln).mean()), len(v)


def chequeo_estilo(b):
    import estilo as ESTILO
    c = ESTILO.con_extra(pd.read_csv(os.path.join(ANALISTA, "futbol_partidos.csv"), low_memory=False))
    c = c[(c.fecha >= TEMPORADA) & c.estado.isin(["FT", "AET", "PEN"])].sort_values("fecha")
    est, lec, det = [], [], []
    for r in b.itertuples():
        ap = str(r.apuesta)
        loc, vis = str(r.partido).split(" - ", 1) if " - " in str(r.partido) else ("", "")
        m, t = RX_EQ.match(ap), RX_TOT.match(ap)
        if not (m or t) or pd.isna(r.p_cons):
            est.append(np.nan); lec.append(""); det.append(""); continue
        if m:
            stat, eq, sentido, ln = EST_STAT[m.group(1)], m.group(2), m.group(3), float(m.group(4))
            if eq not in (loc, vis):
                est.append(np.nan); lec.append(""); det.append(""); continue
            yo_l = eq == loc
            rival = vis if yo_l else loc
            # rival en su condicion: lo que le hicieron (stat del lado contrario al rival)
            rp = c[c.equipo_visitante == rival] if yo_l else c[c.equipo_local == rival]
            tr, nr = _tasa(rp[f"{stat}_local"] if yo_l else rp[f"{stat}_visitante"], sentido, ln)
            pp = c[c.equipo_local == eq] if yo_l else c[c.equipo_visitante == eq]
            tp, npp = _tasa(pp[f"{stat}_local"] if yo_l else pp[f"{stat}_visitante"], sentido, ln)
            pos = (rp.posesion_visitante if yo_l else rp.posesion_local).mean()
            base = tr
            d = f"rival {rival} ({'visitante' if yo_l else 'local'}): {tr:.0%} de {nr}" if not np.isnan(tr) else f"rival: pocos datos ({nr})"
            d += f" | {eq}: {tp:.0%} de {npp}" if not np.isnan(tp) else f" | {eq}: pocos datos"
            if not np.isnan(pos):
                d += f" | posesion del rival {pos:.0f}%"
        else:
            stat, sentido, ln = EST_STAT[t.group(1)], t.group(2), float(t.group(3))
            hl, av = c[c.equipo_local == loc], c[c.equipo_visitante == vis]
            t1, n1 = _tasa(hl[f"{stat}_local"] + hl[f"{stat}_visitante"], sentido, ln)
            t2, n2 = _tasa(av[f"{stat}_local"] + av[f"{stat}_visitante"], sentido, ln)
            base = np.nanmean([t1, t2]) if not (np.isnan(t1) and np.isnan(t2)) else np.nan
            d = f"{loc} de local: {t1:.0%} de {n1} | {vis} de visitante: {t2:.0%} de {n2}" if not np.isnan(base) else "pocos datos"
        est.append(base)
        if np.isnan(base):
            lec.append("sin datos de estilo")
        elif base <= r.p_cons - 0.25:
            lec.append("CONTRADICE FUERTE")
        elif base <= r.p_cons - 0.12:
            lec.append("contradice")
        else:
            lec.append("ok")
        det.append(d)
    # fila de estilo por partido (perfil de cada equipo en su condicion; hecho/concedido)
    import estilo as ESTILO
    ahora = pd.Timestamp.now(tz="UTC")
    cache, perf = {}, []
    for part in b.partido:
        if part not in cache:
            if " - " in str(part):
                l, v = str(part).split(" - ", 1)
                pl, pv = ESTILO.perfil(c, l, True, ahora), ESTILO.perfil(c, v, False, ahora)
                cache[part] = ESTILO.texto_choque(l, v, pl, pv) + " || " + ESTILO.texto_perfil(l, "local", pl) + \
                    " || " + ESTILO.texto_perfil(v, "visitante", pv)
            else:
                cache[part] = ""
        perf.append(cache[part])
    return b.assign(EST_tasa=est, EST_lectura=lec, EST_detalle=det, EST_perfil=perf,
                    F8_estilo=[x != "CONTRADICE FUERTE" for x in lec])



# ------------------------------------------------ chequeo de DISCREPANCIA (Hoover 20/12, caso Deportivo-Real Madrid:
# "esa es la logica que el sistema tiene que mirar al momento de dar el analisis")
# Cuando el modelo y la casa difieren >= 10 pts en el lado del pick, se buscan explicaciones a favor de la casa:
#   (1) etapa: tasa del pick en los ultimos 5 partidos del equipo (cualquier condicion) vs los 10 anteriores
#   (2) nivel: tasa del equipo contra rivales de Elo parecido al de hoy (+-120) y lo que el rival concede contra
#       equipos de Elo parecido al del equipo
#   (3) sesgo conocido: favorito/local fuerte (corregido en estilo.py desde 20/12; se anota si el equipo es favorito)
#   (4) linea: cuota del mismo pick en corridas anteriores (otras carpetas del dia); si se movio contra el pick
#   (5) bajas de los 3 que mas rematan del equipo (para remates/arco/goles del equipo)
# Decide: evidencia = media de (1) ultimos 5, (2) y (2b). Si la evidencia queda mas cerca de la casa que del modelo,
# o la linea se movio >= 5 pts contra el pick, F9 lo excluye y la tabla dice por que.
# Sin backtest: control de sentido comun (como el de estilo).
DIS_UMBRAL, DIS_ELO, DIS_MOV = 0.10, 120, 0.05


def _elo():
    try:
        e = json.load(open(os.path.join(ANALISTA, "elo_ratings.json"), encoding="utf-8"))
        return {k: v["rating"] for k, v in e.items() if isinstance(v, dict) and "rating" in v}
    except Exception:  # noqa: BLE001
        return {}


def _serie_equipo(c, eq, stat, propia=True):
    """Valores de stat del equipo (o concedidos si propia=False) en todos sus partidos, ordenados, con el rival."""
    l = c[c.equipo_local == eq].assign(v=lambda x: x[f"{stat}_local" if propia else f"{stat}_visitante"], rival=lambda x: x.equipo_visitante)
    v = c[c.equipo_visitante == eq].assign(v=lambda x: x[f"{stat}_visitante" if propia else f"{stat}_local"], rival=lambda x: x.equipo_local)
    return pd.concat([l, v]).sort_values("fecha")[["fecha", "rival", "v"]].dropna(subset=["v"])


def _ok(v, sentido, ln):
    return (v > ln) if sentido == "mas" else (v < ln)


def _movimientos():
    """Cuota por (partido, apuesta) en las corridas anteriores (otras carpetas con dom_mercados.csv)."""
    import glob
    base = os.environ.get("MOV_BASE") or os.path.dirname(os.path.abspath(__file__))   # todas las corridas guardadas
    out = {}
    for f in sorted(glob.glob(os.path.join(base, "**", "dom_mercados.csv"), recursive=True)):
        if os.path.abspath(os.path.dirname(f)) == os.path.abspath(DIA):
            continue
        try:
            m = pd.read_csv(f, usecols=["partido", "apuesta", "cuota_betano"])
        except Exception:  # noqa: BLE001
            continue
        for r in m.itertuples():
            out.setdefault((r.partido, r.apuesta), r.cuota_betano)   # la primera (mas vieja) que aparece
    return out


def chequeo_discrepancia(b):
    import estilo as ESTILO
    c = ESTILO.con_extra(pd.read_csv(os.path.join(ANALISTA, "futbol_partidos.csv"), low_memory=False))
    c = c[(c.fecha >= TEMPORADA) & c.estado.isin(["FT", "AET", "PEN"])].sort_values("fecha")
    elo, movs = _elo(), _movimientos()
    try:
        bajas = json.load(open(os.path.join(DIA, "bajas_todas.json"), encoding="utf-8"))
    except Exception:  # noqa: BLE001
        bajas = {}
    try:
        jug = pd.read_csv(os.path.join(DIA, "dom_jugadores.csv"))
    except Exception:  # noqa: BLE001
        jug = pd.DataFrame()
    lec, det, fil = [], [], []
    for r in b.itertuples():
        mod = r.MOD
        mkt = r.MKT if not pd.isna(r.MKT) else (1 / r.cuota_b365 / 1.05 if not pd.isna(r.cuota_b365) and r.cuota_b365 > 0 else np.nan)
        if pd.isna(mod) or pd.isna(mkt) or abs(mod - mkt) < DIS_UMBRAL:
            lec.append(""); det.append(""); fil.append(True); continue
        partes, evid, contra = [f"modelo {mod:.0%} vs casa {mkt:.0%}"], [], []
        ap = str(r.apuesta)
        loc, vis = str(r.partido).split(" - ", 1) if " - " in str(r.partido) else ("", "")
        m, t = RX_EQ.match(ap), RX_TOT.match(ap)
        if m and m.group(2) in (loc, vis):
            stat, eq, sentido, ln = EST_STAT[m.group(1)], m.group(2), m.group(3), float(m.group(4))
            rival = vis if eq == loc else loc
            s = _serie_equipo(c, eq, stat)
            if len(s) >= 8:
                a5, a10 = _ok(s.v.tail(5), sentido, ln).mean(), _ok(s.v.iloc[-15:-5], sentido, ln).mean()
                evid.append(a5); partes.append(f"(1) etapa {eq}: ultimos 5 {a5:.0%} vs 10 anteriores {a10:.0%} ({s.v.tail(5).astype(int).tolist()})")
            er, ee = elo.get(rival), elo.get(eq)
            if er is not None:
                sp = s[s.rival.map(lambda x: abs(elo.get(x, -9e9) - er) <= DIS_ELO)]
                if len(sp) >= 3:
                    tp = _ok(sp.v, sentido, ln).mean(); evid.append(tp)
                    partes.append(f"(2) {eq} vs rivales del nivel de {rival}: {tp:.0%} de {len(sp)}")
            if ee is not None:
                sr = _serie_equipo(c, rival, stat, propia=False)
                sr = sr[sr.rival.map(lambda x: abs(elo.get(x, -9e9) - ee) <= DIS_ELO)]
                if len(sr) >= 3:
                    tc = _ok(sr.v, sentido, ln).mean(); evid.append(tc)
                    partes.append(f"(2b) {rival} concediendo a equipos del nivel de {eq}: {tc:.0%} de {len(sr)}")
            if er is not None and ee is not None and ee - er >= 150:
                partes.append(f"(3) {eq} favorito claro (Elo +{ee - er:.0f}): sesgo de remates/corners ya corregido; vigilar")
            if stat in ("tiros_total", "tiros_arco", "goles") and not jug.empty:
                top = jug[(jug.equipo == eq) & (jug.partido == r.partido)].sort_values("J-tiros2", ascending=False).jugador.head(3).tolist()
                lista = " ".join(sum((v for v in (bajas.get(str(int(r.fixture_id)), {}) or {}).values()), [])) if not pd.isna(r.fixture_id) else ""
                fuera = [j for j in top if j and j.split()[-1] in lista]
                partes.append(f"(5) bajas de rematadores de {eq}: {', '.join(fuera)}" if fuera else f"(5) los 3 que mas rematan de {eq} estan")
        elif t:
            stat, sentido, ln = EST_STAT[t.group(1)], t.group(2), float(t.group(3))
            tot = []
            for eq in (loc, vis):
                l_ = c[c.equipo_local == eq]; v_ = c[c.equipo_visitante == eq]
                s = pd.concat([l_, v_]).sort_values("fecha")
                s = (s[f"{stat}_local"] + s[f"{stat}_visitante"]).dropna()
                if len(s) >= 5:
                    tot.append(_ok(s.tail(5), sentido, ln).mean())
            if tot:
                evid.append(float(np.mean(tot))); partes.append(f"(1) etapa: ultimos 5 de cada uno {np.mean(tot):.0%}")
        else:
            partes.append("(1)(2) sin chequeo de datos para este mercado")
        c0 = movs.get((r.partido, ap))
        if c0 and not pd.isna(r.cuota_b365) and c0 > 0:
            dmov = 1 / r.cuota_b365 - 1 / c0
            partes.append(f"(4) cuota {c0:.2f} -> {r.cuota_b365:.2f}")
            if (mod > mkt and dmov <= -DIS_MOV) or (mod < mkt and dmov >= DIS_MOV):
                contra.append("la linea se movio contra el pick")
        else:
            partes.append("(4) sin corrida anterior para ver la linea")
        if evid:
            ev = float(np.mean(evid))
            partes.append(f"evidencia {ev:.0%}")
            if abs(ev - mkt) < abs(ev - mod):
                contra.append(f"la evidencia ({ev:.0%}) da la razon a la casa")
        if contra:
            lec.append("A FAVOR DE LA CASA: " + "; ".join(contra)); fil.append(False)
        elif evid:
            lec.append("explica a favor del modelo"); fil.append(True)
        else:
            lec.append("sin evidencia suficiente"); fil.append(True)
        det.append(" | ".join(partes))
    return b.assign(DIS_lectura=lec, DIS_detalle=det, F9_discrepancia=fil)

# ------------------------------------------------ modo SOÑADORA (Hoover 19/12: "los mismos filtros, pero menos exigentes";
# "entre menos combinadas sean y de una cuota alta, mejor": 6 o 7 patas)
# Mismos 7 filtros con umbrales suaves. Razones:
#  S1 cuota 1,50-4,00: con 6-7 patas hace falta ~2,2-2,5 por pata para llegar a 200; debajo de 1,50 la pata suma poca
#     cuota y casi el mismo riesgo; arriba de 4,00 las herramientas ya no tienen datos suficientes (resultados raros)
#  S2 sin copa / S3 sin tarjetas: iguales (no son de exigencia, son de datos que no sirven)
#  S4 acuerdo: >=3 herramientas a menos de 15 pts entre si (barrido: 12 pts y todas >=55 %)
#  S5 prob conservadora >=30 %: con cuotas de 2,5-4 el lado elegido no puede ser "favorito"; lo que se pide es S6
#  S6 valor p_cons x cuota >=0,93 (barrido 0,97): acepta pagar el margen de Bet365 (~5-7 %), no mas
#  S7 historial en ALERTA no excluye: resta (la pata vale como si tuviera 5 pts menos de probabilidad)
# Armado: entre todas las combinaciones de 6 (y de 7) patas, una por partido, con cuota total >= 200, la de MAYOR
# chance conjunta (programacion dinamica). Se prefiere la de 6.
SONADORA = dict(cuota=(1.50, 4.00), prob_min=0.30, rango=0.15, valor=0.93, cuota_objetivo=200, patas=(6, 7),
                castigo_alerta=0.05)


def filtros_sonadora(b):
    s = SONADORA
    herr = b[["TRK", "MCF", "MCX", "MKT"]]
    n = herr.notna().sum(axis=1)
    b = b.assign(S1_cuota=b.cuota_b365.between(*s["cuota"]), S2_sin_copa=b.F2_sin_copa, S3_mercado_usable=b.F3_mercado_usable,
                 S4_acuerdo=(n >= 3) & ((herr.max(axis=1) - herr.min(axis=1)) <= s["rango"]),
                 S5_prob=b.p_cons >= s["prob_min"], S6_valor=b.p_cons * b.cuota_b365 >= s["valor"],
                 S7_alerta=b.HIS_lectura.astype(str).str.startswith("ALERTA"))
    b["pasa_sonadora"] = b[["S1_cuota", "S2_sin_copa", "S3_mercado_usable", "S4_acuerdo", "S5_prob", "S6_valor"]].all(axis=1)
    if "F8_estilo" in b:
        b["pasa_sonadora"] &= b.F8_estilo.fillna(True).astype(bool)
    if "F9_discrepancia" in b:
        b["pasa_sonadora"] &= b.F9_discrepancia.fillna(True).astype(bool)
    if "F10_pinnacle" in b:
        b["pasa_sonadora"] &= b.F10_pinnacle.fillna(True).astype(bool)
    # REGLA de Hoover 31/12 (version suave, reemplaza la estricta del 29/12): cuenta como aprobada la pata que pasa los
    # filtros propios de la sonadora (S1-S6, F8-F10) y no tiene NINGUNA herramienta en contra. "En contra" = una herramienta
    # con dato (TRK, MCF, MCX, MKT) cuya probabilidad por la cuota da menos que el umbral de valor S6 (0,93): esa herramienta
    # dice que la pata no conviene. Nunca una pata elegida solo por p_pick/B2.
    # SONADORA_REGLA=estricta vuelve a la del 29/12 (pasa = True y F4_acuerdo = True).
    if os.environ.get("SONADORA_REGLA", "suave") == "estricta":
        b["pasa_sonadora"] &= b["pasa"].fillna(False).astype(bool) & b["F4_acuerdo"].fillna(False).astype(bool)
    else:
        en_contra = (herr.mul(b.cuota_b365, axis=0) < s["valor"]).any(axis=1)   # NaN no cuenta como en contra
        b["S8_sin_herr_en_contra"] = ~en_contra
        b["pasa_sonadora"] &= b["S8_sin_herr_en_contra"]
    return b


MINI = dict(cuota=(1.50, 2.50), patas=(4, 5, 6), total=(10, 50), max_por_clase=99, top=28)   # Hoover 01/01: sin tope por tipo de mercado, se pueden repetir; manda lo mas probable


def armar_mini(b):
    """Mini sonadora estilo grupos de Telegram: 4-6 patas de 1,30-2,50, cuota total 10-50, una por partido, mercados
    variados (max 2 patas por clase). Mismos filtros suaves (S2-S6); la de mayor chance conjunta, con menos patas a igual
    chance redondeada."""
    import itertools
    c = filtros_sonadora(b)
    c = c[c.pasa_sonadora & c.cuota_b365.between(*MINI["cuota"])].copy()
    c["p_util"] = c.p_cons - np.where(c.S7_alerta, SONADORA["castigo_alerta"], 0)
    c = c.sort_values("p_util", ascending=False).drop_duplicates("partido").head(MINI["top"])
    idx, cu, pu, cl = list(c.index), [float(x) for x in c.cuota_b365], [float(x) for x in c.p_util], list(c.clase)
    lo, hi, mx = MINI["total"][0], MINI["total"][1], MINI["max_por_clase"]
    mejor = None
    for k in MINI["patas"]:
        for comb in itertools.combinations(range(len(idx)), k):
            q = 1.0
            for i in comb:
                q *= cu[i]
            if q < lo or q > hi:
                continue
            p = 1.0
            for i in comb:
                p *= pu[i]
            if mejor is not None and p <= mejor[0] * 1.0001:
                continue
            cnt = {}
            for i in comb:
                cnt[cl[i]] = cnt.get(cl[i], 0) + 1
            if max(cnt.values()) > mx:
                continue
            mejor = (p, [idx[i] for i in comb])
    return (c.loc[mejor[1]].sort_values("hora") if mejor else c.iloc[0:0]), len(c)


def armar_sonadora(b, k):
    """Combinacion de k patas (una por partido) con cuota >= objetivo y maxima chance conjunta (p con castigo de alerta)."""
    c = filtros_sonadora(b)
    c = c[c.pasa_sonadora].copy()
    c["p_util"] = c.p_cons - np.where(c.S7_alerta, SONADORA["castigo_alerta"], 0)
    c = c[c.p_util > 0].sort_values("p_util", ascending=False)
    meta = int(np.ceil(np.log(SONADORA["cuota_objetivo"]) * 100))
    # dp[(j, cuota_en_centesimos_de_log)] = (log p, patas); una pata por partido
    dp = {(0, 0): (0.0, ())}
    for part, g in c.groupby("partido"):
        nuevo = dict(dp)
        for (j, lc), (lp, pt) in dp.items():
            if j >= k:
                continue
            for r in g.itertuples():
                key = (j + 1, min(meta, lc + int(np.floor(np.log(r.cuota_b365) * 100))))
                val = (lp + np.log(r.p_util), pt + (r.Index,))
                if key not in nuevo or val[0] > nuevo[key][0]:
                    nuevo[key] = val
        dp = nuevo
    mejor = dp.get((k, meta))
    return (c.loc[list(mejor[1])].sort_values("hora") if mejor else c.iloc[0:0]), len(c)

# ------------------------------------------------ coherencia de combinadas (Hoover 19/12; sin prueba: es logica)
def _sel(ap):
    """(mercado, sentido, linea) desde el texto de la apuesta: 'Goles del partido: mas de 2.5' -> ('Goles del partido','mas',2.5)"""
    m = re.match(r"(.+?): (mas|menos) de ([\d.]+)", str(ap))
    return (m.group(1), m.group(2), float(m.group(3))) if m else (str(ap).split(":")[0], str(ap).split(": ")[-1], None)


def coherencia(patas):
    """Devuelve (contradicciones, avisos) entre patas del MISMO partido."""
    contra, aviso = [], []
    for part, g in patas.groupby("partido"):
        ss = [(_sel(a), a) for a in g.apuesta]
        for i in range(len(ss)):
            for j in range(i + 1, len(ss)):
                (m1, s1, l1), a1 = ss[i]
                (m2, s2, l2), a2 = ss[j]
                if m1 == m2 and l1 is not None and l2 is not None and s1 != s2:
                    mas, menos = (l1, l2) if s1 == "mas" else (l2, l1)
                    if menos <= mas + 0.5:   # mas de X y menos de Y con Y <= X+0,5: imposibles juntas
                        contra.append(f"{part}: '{a1}' contradice '{a2}'")
                textos = a1 + " | " + a2
                if "Ambos marcan: si" in textos and re.search(r"Goles de .+: menos de 0.5", textos):
                    contra.append(f"{part}: '{a1}' contradice '{a2}'")
                if "Ambos marcan: no" in textos and len(re.findall(r"Goles de .+: mas de 0.5", textos)) >= 1 \
                        and "Goles de" in a1 and "Goles de" in a2:
                    contra.append(f"{part}: '{a1}' contradice '{a2}'")
            # dependen del mismo hecho
        if len(ss) > 1:
            aviso.append(f"{part}: {len(ss)} selecciones del mismo partido (dependen del mismo juego, la chance real es mayor "
                         f"o menor que el producto)")
    return contra, aviso


if __name__ == "__main__":
    if os.environ.get("SONADORA"):
        b = pd.read_csv(os.path.join(DIA, "barrido.csv"))
        desde = os.environ.get("SONADORA_DESDE")   # UTC ISO: solo partidos que empiezan despues
        if desde:
            pp = pd.read_csv(os.path.join(DIA, "dom_partidos.csv"))
            pp["partido"] = pp.equipo_local + " - " + pp.equipo_visitante
            b = b.merge(pp[["partido", "fecha"]].drop_duplicates("partido"), on="partido", how="left")
            b = b[b.fecha.astype(str) > desde]
        mi, n = armar_mini(b)
        if not mi.empty:
            mi.to_csv(os.path.join(DIA, "sonadora_mini.csv"), index=False)
            print(f"\nMINI {len(mi)} PATAS ({n} candidatas): cuota {mi.cuota_b365.prod():.1f}, chance aprox 1 en {1 / mi.p_cons.prod():.0f}")
            with pd.option_context("display.width", 250):
                print(mi[["hora", "partido", "apuesta", "clase", "cuota_b365", "p_cons", "TRK", "MCF", "MCX", "MKT", "S7_alerta"]].to_string(index=False))
        for k in SONADORA["patas"]:
            so, n = armar_sonadora(b, k)
            if so.empty:
                print(f"{k} patas: no se llega a cuota {SONADORA['cuota_objetivo']} con los filtros de sonadora")
                continue
            so.to_csv(os.path.join(DIA, f"sonadora_{k}.csv"), index=False)
            print(f"\n{k} PATAS ({n} candidatas): cuota {so.cuota_b365.prod():.1f}, chance aprox 1 en {1 / so.p_cons.prod():.0f}, "
                  f"mercado 1 en {1 / so.MKT.prod():.0f}")
            with pd.option_context("display.width", 250):
                print(so[["hora", "partido", "apuesta", "cuota_b365", "p_cons", "TRK", "MCF", "MCX", "MKT", "S7_alerta"]].to_string(index=False))
    else:
        main()
