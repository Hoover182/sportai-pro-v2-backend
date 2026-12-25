import json, os, sys, winreg, requests, pandas as pd
D = sys.argv[1]
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
    KEY = os.environ.get("APIFOOTBALL_KEY") or winreg.QueryValueEx(k, "APIFOOTBALL_KEY")[0]
p = pd.read_csv(os.path.join(D, "dom_partidos.csv"))
out = {}
import time, apif
for fid in p.fixture_id.astype(int):
    time.sleep(7)  # plan Free (desde 25/12): 10 pedidos por minuto
    j = apif.get("/injuries", pausa=0, fixture=fid)  # curl; corta con error en vez de anotar 0 bajas en silencio
    r = j["response"]
    d = {}
    for i in r:
        duda = "" if i["player"]["type"] == "Missing Fixture" else ", duda"
        d.setdefault(i["team"]["name"], []).append(f"{i['player']['name']} ({i['player']['reason']}{duda})")
    out[str(fid)] = d
json.dump(out, open(os.path.join(D, "bajas_todas.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(sum(len(v) for d in out.values() for v in d.values()), "bajas en", sum(bool(d) for d in out.values()), "partidos")
