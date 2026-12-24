"""Arbitros por API (api-football, campo fixture.referee) para los partidos de una carpeta de corrida.

Uso: python arbitros_dia.py <carpeta con dom_partidos.csv> <futbol_partidos.csv del analista>
Guarda <carpeta>/arbitros_api.json y dice, por partido, el arbitro o "sin arbitro en la API".
Si hay arbitro: sus partidos y tarjetas promedio del ultimo año contra la media de su liga (solo informativo:
el arbitro no entra al modelo de tarjetas, C5 empato con R1 el 06/11; tarjetas = F3 NO USAR).
Pedido de Hoover 24/12: bajar los arbitros por la API en cada rechequeo, no dar por hecho que no hay."""
import json, os, sys, winreg
import pandas as pd, requests

DIA, CSV = sys.argv[1:3]
KEY = os.environ.get("APIFOOTBALL_KEY") or winreg.QueryValueEx(
    winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment"), "APIFOOTBALL_KEY")[0]


def bajar(ids):
    out = {}
    for i in range(0, len(ids), 20):
        r = requests.get("https://v3.football.api-sports.io/fixtures", headers={"x-apisports-key": KEY},
                         params={"ids": "-".join(map(str, ids[i:i + 20]))}, timeout=30).json()
        if r.get("errors"):
            sys.exit(f"api-football: {r['errors']}")
        for f in r["response"]:
            fx = f["fixture"]
            out[fx["id"]] = dict(referee=fx.get("referee"), status=fx["status"]["short"], ronda=f["league"]["round"],
                                 partido=f"{f['teams']['home']['name']} - {f['teams']['away']['name']}")
    return out


def nombre(s):
    return str(s or "").split(",")[0].strip().lower()


def main():
    p = pd.read_csv(os.path.join(DIA, "dom_partidos.csv"))
    ids = [int(i) for i in p.fixture_id.dropna()]
    arb = bajar(ids)
    json.dump(arb, open(os.path.join(DIA, "arbitros_api.json"), "w", encoding="utf8"), ensure_ascii=False, indent=1)
    h = pd.read_csv(CSV, low_memory=False, usecols=lambda c: c in ("fecha", "liga", "arbitro", "tarjetas_local", "tarjetas_visitante"))
    h["fecha"] = pd.to_datetime(h.fecha, errors="coerce", utc=True)
    h = h[h.fecha >= pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=365)].dropna(subset=["tarjetas_local", "tarjetas_visitante"])
    h["tj"] = h.tarjetas_local + h.tarjetas_visitante
    h["arb"] = h.arbitro.map(nombre)
    con = 0
    for _, f in p.sort_values("fecha").iterrows():
        a = arb.get(int(f.fixture_id), {})
        ref = a.get("referee")
        txt = f"{str(f.fecha)[:16]} | {f.liga} | {f.equipo_local} - {f.equipo_visitante} | "
        if not ref:
            print(txt + f"sin arbitro en la API ({a.get('status', 'sin dato')})")
            continue
        con += 1
        g = h[h.arb == nombre(ref)]
        liga = h[h.liga == f.liga].tj.mean()
        print(txt + f"{ref}: {len(g)} partidos en 12 meses, {g.tj.mean():.1f} tarjetas/partido (liga {liga:.1f})"
              if len(g) else txt + f"{ref}: sin partidos en el CSV del analista")
    print(f"con arbitro en la API: {con} de {len(p)}")


if __name__ == "__main__":
    main()
