"""Estadisticas de partido de ligas que el analista tiene a medias (Hoover 27/12): Liga de Expansion MX, Premier League
Ukraine y Primera Division Uruguay. Guarda estadisticas_extra.csv con las MISMAS columnas que futbol_partidos.csv
(sin tocar el archivo del analista). Uso: python descargar_estadisticas_extra.py"""
import os, sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apif import get  # noqa: E402
AQUI = os.path.dirname(os.path.abspath(__file__))
SAL = os.path.join(AQUI, "estadisticas_extra.csv")
LIGAS = {263: ("Liga de Expansion MX", 2026), 333: ("Premier League Ukraine", 2026), 268: ("Primera Division Uruguay", 2026)}
DESDE = "2026-07-15"
STAT = {"Ball Possession": "posesion", "Total passes": "pases_total", "Passes accurate": "pases_precisos", "Corner Kicks": "corners",
        "Yellow Cards": "tarjetas", "Red Cards": "tarjetas_rojas", "Shots on Goal": "tiros_arco", "Total Shots": "tiros_total",
        "Shots off Goal": "tiros_fuera", "Shots insidebox": "tiros_dentro", "Blocked Shots": "tiros_bloqueados", "Fouls": "faltas",
        "Offsides": "fuera_juego", "Goalkeeper Saves": "atajadas"}

an = pd.read_csv(os.path.join(AQUI, "..", "analista-finde", "futbol_partidos.csv"), low_memory=False,
                 usecols=["fixture_id", "equipo_local", "equipo_visitante"]).dropna()
an["fixture_id"] = an.fixture_id.astype(int)
previo = pd.read_csv(SAL) if os.path.exists(SAL) else pd.DataFrame(columns=["fixture_id"])
hechos = set(previo.fixture_id.astype(int))
filas, pedidos, nombres = [], 0, {}
for lid, (liga, temp) in LIGAS.items():
    fx = get("/fixtures", league=lid, season=temp)["response"]; pedidos += 1
    fx = [f for f in fx if f["fixture"]["status"]["short"] in ("FT", "AET", "PEN") and f["fixture"]["date"][:10] >= DESDE]
    # nombres del analista por fixture compartido (api -> csv)
    for f in fx:
        a = an[an.fixture_id == f["fixture"]["id"]]
        if len(a):
            nombres[f["teams"]["home"]["name"]] = a.equipo_local.iat[0]; nombres[f["teams"]["away"]["name"]] = a.equipo_visitante.iat[0]
    print(liga, temp, "terminados desde", DESDE, ":", len(fx))
    for f in fx:
        fid = f["fixture"]["id"]
        if fid in hechos:
            continue
        st = get("/fixtures/statistics", fixture=fid)["response"]; pedidos += 1
        hl, ha = f["teams"]["home"]["name"], f["teams"]["away"]["name"]
        r = dict(fixture_id=fid, fecha=f["fixture"]["date"][:19], estado=f["fixture"]["status"]["short"], liga=liga,
                 equipo_local=nombres.get(hl, hl), equipo_visitante=nombres.get(ha, ha),
                 goles_local=f["goals"]["home"], goles_visitante=f["goals"]["away"],
                 goles_90_local=f["score"]["fulltime"]["home"], goles_90_visitante=f["score"]["fulltime"]["away"])
        for eq in st:
            lado = "local" if eq["team"]["id"] == f["teams"]["home"]["id"] else "visitante"
            for s in eq["statistics"]:
                c = STAT.get(s["type"])
                if c is None or s["value"] is None:
                    continue
                v = str(s["value"]).replace("%", "")
                try:
                    r[f"{c}_{lado}"] = float(v)
                except ValueError:
                    pass
        filas.append(r)
nuevo = pd.concat([previo, pd.DataFrame(filas)], ignore_index=True)
nuevo.to_csv(SAL, index=False)
print("filas nuevas", len(filas), "total", len(nuevo), "pedidos", pedidos)
