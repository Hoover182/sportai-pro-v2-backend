"""Tiros al arco y remates POR EQUIPO: probabilidad del modelo (pasaron su backtest: L-arco, V-arco,
L-tiros, V-tiros, resultados_tiros.json 14/11) y la cuota minima que haria falta en Betano para que
haya valor. La fuente de cuotas (api-football) no trae estos mercados: se comparan A MANO en Betano.

Correccion del tracking (filtro_picks.py --tabla, solo baja): tiros_arco_ou|equipo|under y
tiros_total_ou|equipo|under prometen de mas; los over salen mejor de lo prometido (no se suben).

Uso: python tiros_equipo.py <carpeta del dia> <be/app/services> <analista> [<clon top3> <backend-futbol-bt>]
Sale: <dia>/tiros_equipo.csv y una tabla por partido. NO es pick hasta que Hoover confirme la cuota
en Betano y el pick pase F1-F7 del barrido.
"""
import os
import re
import sys

import numpy as np
import pandas as pd

DIA, SERV, AN = sys.argv[1:4]
TOP3 = sys.argv[4] if len(sys.argv) > 4 else r"C:\Users\hoove\sportai-top3-registro"
BT = sys.argv[5] if len(sys.argv) > 5 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend-futbol-bt")
sys.path.insert(0, SERV)
os.chdir(SERV)
import data_loader as DL  # noqa: E402
DL.CSV_FUTBOL = os.path.join(AN, "futbol_partidos.csv")
import futbol_service as FS  # noqa: E402

sys.argv = [sys.argv[0], DIA, TOP3, BT]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from barrido import tabla_tracking, logit, expit  # noqa: E402
import estilo as ESTILO  # noqa: E402

COPA = re.compile(r"cup|copa|pokal|beker|ta[cç]a|coupe|coppa|trophy|kupa|kubok|puchar|cupa|kupasi|shield|troph|campeones|campe[oó]n de", re.I)


def main():
    partidos = pd.read_csv(os.path.join(DIA, "dom_partidos.csv"))
    trk = tabla_tracking()
    df = FS.cargar_df()
    p_all = pd.read_csv(DL.CSV_FUTBOL, low_memory=False)
    filas = []
    for _, f in partidos.iterrows():
        try:
            sim, sa, sb = FS.simular(df, f.equipo_local, f.equipo_visitante)
        except Exception:
            continue
        inicio0 = pd.Timestamp(f.fecha)
        inicio0 = inicio0.tz_localize("UTC") if inicio0.tzinfo is None else inicio0
        if sim is None:
            continue
        if not hasattr(FS, "ESTILO"): sim, _ = ESTILO.ajustar_sim(sim, p_all, f.equipo_local, f.equipo_visitante, inicio0)   # estilo v1+v2 (19-20/12)
        n_min = min(sa.get("n_partidos", 0), sb.get("n_partidos", 0))
        stats = min(sa.get("n_partidos_stats_12m", 0) or 0, sb.get("n_partidos_stats_12m", 0) or 0)
        if n_min < 10 or stats < 5:   # equipos sin historia o sin stats: el modelo cae al promedio
            continue
        inicio = pd.Timestamp(f.fecha)
        inicio = inicio.tz_localize("UTC") if inicio.tzinfo is None else inicio
        hora = inicio.tz_convert("America/Bogota").strftime("%d/%m %H:%M")
        for clave, nombre in (("tiros_arco", "tiros al arco"), ("tiros_total", "remates")):
            # por equipo y, desde 27/12 (Hoover: "nunca me dices menos de tiros"), tambien el total del partido
            for lado, eq in (("local", f.equipo_local), ("visitante", f.equipo_visitante), ("partido", "Partido")):
                ou = sim.get(f"{clave}_ou" if lado == "partido" else f"{clave}_ou_{lado}") or {}
                for linea, d in ou.items():
                    for sentido in ("over", "under"):
                        p = d.get(sentido)
                        if p is None or not np.isfinite(p):
                            continue
                        g = trk.get(f"{clave}_ou|{'total' if lado == 'partido' else 'equipo'}|{sentido}")
                        pc = p
                        if g:
                            pc = min(p, expit(logit(p) + min(logit(g["corr"]) - logit(g["modelo"]), 0)))
                        filas.append(dict(hora=hora, liga=f.liga, partido=f"{f.equipo_local} - {f.equipo_visitante}",
                                          copa=bool(COPA.search(str(f.liga))), equipo=eq, mercado=nombre, linea=float(linea),
                                          apuesta=f"{eq}: {'mas' if sentido == 'over' else 'menos'} de {linea} {nombre}",
                                          p_modelo=round(p, 4), p_corregida=round(pc, 4),
                                          cuota_minima_betano=round(1 / pc, 2) if pc > 0 else np.nan,
                                          trk_real=g["real"] if g else np.nan, trk_n=g["n"] if g else 0,
                                          fixture_id=int(f.fixture_id)))
    t = pd.DataFrame(filas)
    t.to_csv(os.path.join(DIA, "tiros_equipo.csv"), index=False)
    # para mirar en Betano: lineas con prob corregida entre 60 y 75 % (cuota minima 1,33-1,67), sin copas
    v = t[(~t.copa) & t.p_corregida.between(0.60, 0.75)].sort_values(["hora", "partido", "p_corregida"], ascending=[True, True, False])
    print(f"{len(t)} lineas de tiros por equipo en {t.fixture_id.nunique()} partidos; {len(v)} para mirar en Betano (60-75 %, sin copas)")
    with pd.option_context("display.width", 200, "display.max_rows", 200):
        print(v[["hora", "partido", "apuesta", "p_modelo", "p_corregida", "cuota_minima_betano"]].to_string(index=False))


if __name__ == "__main__":
    main()
