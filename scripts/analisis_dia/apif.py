"""Pedidos a api-football con curl (25/12/2026: Python/OpenSSL recibe SSLEOFError del servidor y curl no).
La clave va por stdin (curl -K -), nunca en la linea de comandos. Plan Free: 10 pedidos por minuto."""
import json, os, subprocess, time, urllib.parse, winreg

with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
    KEY = os.environ.get("APIFOOTBALL_KEY") or winreg.QueryValueEx(k, "APIFOOTBALL_KEY")[0]
B = "https://v3.football.api-sports.io"


def get(ruta, intentos=5, pausa=6.5, **p):
    err = None
    for i in range(intentos):
        time.sleep(pausa if i == 0 else 10 * i)
        url = B + ruta + ("?" + urllib.parse.urlencode(p) if p else "")
        r = subprocess.run(["curl", "-s", "-m", "40", "-K", "-", url], input=f'header = "x-apisports-key: {KEY}"\n',
                           capture_output=True, text=True, encoding="utf-8")
        if r.returncode == 0 and r.stdout:
            try:
                j = json.loads(r.stdout)
            except ValueError:
                err = r.stdout[:200]; continue
            if not j.get("errors"):
                return j
            err = j["errors"]
            if "rateLimit" not in str(err):
                break
        else:
            err = f"curl {r.returncode}"
    raise RuntimeError(f"{ruta} {err}")
