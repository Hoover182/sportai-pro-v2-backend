"""Arma dom_partidos.csv + dom_odds.json para analisis_completo.py (rango en UTC por argumento).
Uso: python bajar_cuotas.py <carpeta salida> <futbol_partidos.csv> <desde UTC> <hasta UTC>"""
import json, os, sys, time
import pandas as pd, requests

SAL, CSV, DESDE, HASTA = sys.argv[1:5]
KEY = os.environ.get("APIFOOTBALL_KEY", "")
if not KEY:
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
        KEY = winreg.QueryValueEx(k, "APIFOOTBALL_KEY")[0]
H = {"x-apisports-key": KEY}
B = "https://v3.football.api-sports.io"


from apif import get  # noqa: E402  (curl; ver apif.py)


st = get("/status")["response"]
print("plan", st["subscription"]["plan"], "vence", st["subscription"]["end"], "usados hoy", st["requests"]["current"])
d = pd.read_csv(CSV, low_memory=False)
f = pd.to_datetime(d.fecha, utc=True)
p = d[(f >= DESDE) & (f < HASTA) & (d.estado == "NS")].copy()  # jueves y viernes, hora Colombia
p[["fixture_id", "fecha", "liga", "equipo_local", "equipo_visitante"]].to_csv(os.path.join(SAL, "dom_partidos.csv"), index=False)
info, odds = {}, {}
ids = [str(int(x)) for x in p.fixture_id]
for dia in sorted(set(pd.to_datetime(p.fecha, utc=True).dt.strftime("%Y-%m-%d"))):  # plan Free: sin ids; un pedido por dia
    for fx in [x for x in get("/fixtures", date=dia, timezone="UTC")["response"] if str(x["fixture"]["id"]) in ids]:
        info[str(fx["fixture"]["id"])] = dict(ronda=fx["league"]["round"], estadio=fx["fixture"]["venue"]["name"],
                                              arbitro=fx["fixture"]["referee"], liga=fx["league"]["name"],
                                              pais=fx["league"]["country"], estado=fx["fixture"]["status"]["short"])
for fid in ids:
    r = get("/odds", fixture=fid)["response"]
    odds[fid] = r[0]["bookmakers"] if r else []
json.dump({"info": info, "odds": odds}, open(os.path.join(SAL, "dom_odds.json"), "w", encoding="utf-8"))
con_betano = sum(any(b["name"] == "Betano" for b in v) for v in odds.values())
print(len(ids), "partidos;", sum(bool(v) for v in odds.values()), "con cuotas;", con_betano, "con Betano")
