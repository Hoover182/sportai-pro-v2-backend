"""Cuotas de Betano que api-football NO trae (remates, tiros al arco, atajadas; total y por equipo), leidas de la
pagina PUBLICA de betano.co (mismo JSON que carga el navegador; sin sesion, solo lectura). Hoover 27/12: guardar
cuotas para que el historial crezca y medir si los picks de tiros dejan plata.
Uso: python capturar_betano_web.py <carpeta del dia> <AAAA-MM-DD> [<AAAA-MM-DD> ...]
Agrega a cuotas_betano_web.csv (fecha_captura, fixture_id, partido, mercado, linea, sentido, cuota, fuente)."""
import difflib, json, os, re, sys, time, unicodedata
import urllib.request
import pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__))
SAL = os.path.join(AQUI, "cuotas_betano_web.csv")
BASE = "https://www.betano.co"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"}
PAIS = {"England": "inglaterra/1", "Egypt": "egipto/11485", "Saudi-Arabia": "arabia-saudita/11462", "Portugal": "portugal/11382",
        "Spain": "espana/2", "Italy": "italia/87", "Germany": "alemania/24", "France": "francia/23", "Netherlands": "paises-bajos/11376",
        "Turkey": "turquia/11384", "Scotland": "escocia/91", "Belgium": "belgica/11324", "Greece": "grecia/90",
        "Mexico": "mexico/11375", "Argentina": "argentina/11319", "Brazil": "brasil/10004", "Colombia": "colombia/11333"}
QUIERO = re.compile(r"(Remates totales|Tiros al Arco|Atajadas)$")


def get(path):
    time.sleep(1.5)
    with urllib.request.urlopen(urllib.request.Request(BASE + "/api" + path, headers=UA), timeout=30) as r:
        return json.load(r)


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\b(fc|sc|cf|club|al|el|de|the)\b|[^a-z0-9 ]", " ", s).split()


def parecido(a, b):
    return difflib.SequenceMatcher(None, " ".join(norm(a)), " ".join(norm(b))).ratio()


def main():
    dia, fechas = sys.argv[1], set(sys.argv[2:])
    p = pd.read_csv(os.path.join(dia, "dom_partidos.csv"))
    meta = json.load(open(os.path.join(dia, "dom_odds.json"), encoding="utf-8"))
    meta = next((v for v in meta.values() if isinstance(v, dict) and all(isinstance(x, dict) and "pais" in x for x in list(v.values())[:3])), {})
    p["pais"] = p.fixture_id.astype(int).astype(str).map(lambda k: (meta.get(k) or {}).get("pais", "?"))
    p["ini"] = pd.to_datetime(p.fecha, utc=True)
    p = p[p.ini.dt.tz_convert("America/Bogota").dt.strftime("%Y-%m-%d").isin(fechas)]
    ahora = pd.Timestamp.now(tz="UTC")
    filas, faltan = [], []
    for pais, g in p.groupby("pais"):
        if pais not in PAIS:
            faltan += [f"{x} (pais {pais} sin mapa)" for x in g.equipo_local + " - " + g.equipo_visitante]; continue
        s = json.dumps(get(f"/sport/futbol/campeonatos/{PAIS[pais]}/"), ensure_ascii=False)
        evs = re.findall(r'"name": ?"([^"]+)", ?"startTime": ?(\d+), ?"url": ?"(/cuotas-de-partido/[^"]+)"', s)
        for _, f in g.iterrows():
            nom = f"{f.equipo_local} - {f.equipo_visitante}"
            cand = [(parecido(nom, n), n, u) for n, t, u in evs
                    if abs(pd.Timestamp(int(t), unit="ms", tz="UTC") - f.ini) <= pd.Timedelta(minutes=20)]
            cand = sorted(cand, reverse=True)
            if not cand or cand[0][0] < 0.45:
                faltan.append(nom); continue
            _, nb, url = cand[0]
            ev = get(url + "?bt=6")["data"]["event"]
            for m in ev.get("markets", []):
                tl = m.get("tableLayout") or {}
                tit = tl.get("title", "")
                if not QUIERO.search(tit) or tit.startswith(("Primer", "Rangos", "Hándicap")):
                    continue
                for row in tl.get("rows", []):
                    for gs in row.get("groupSelections", []):
                        for sel in gs.get("selections", []):
                            sentido = "mas" if sel["name"].startswith("Más") else "menos" if sel["name"].startswith("Menos") else None
                            if sentido is None:
                                continue
                            filas.append(dict(fecha_captura=ahora.isoformat(timespec="minutes"), inicio=f.ini.isoformat(),
                                              fixture_id=int(f.fixture_id), partido=nom, partido_betano=nb, mercado=tit,
                                              linea=float(sel["handicap"]), sentido=sentido, cuota=float(sel["price"]),
                                              fuente=BASE + url + "?bt=6"))
    t = pd.DataFrame(filas)
    if len(t):
        t.to_csv(SAL, mode="a", header=not os.path.exists(SAL), index=False)
    print(f"{len(t)} cuotas de {t.fixture_id.nunique() if len(t) else 0} partidos guardadas en {SAL}")
    if faltan:
        print("sin encontrar en Betano:", "; ".join(faltan))
    if len(t):
        print(t.groupby(["partido", "mercado"]).size().to_string())


if __name__ == "__main__":
    main()
