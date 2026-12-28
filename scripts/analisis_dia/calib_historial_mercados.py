"""Calibracion con el historial guardado (pedido de Hoover 28/12): por mercado y tramo de probabilidad,
cuanto prometio el modelo (MOD crudo y TRK calibrado; tiros p_corregida) y cuanto salio de verdad.
Solo fotos tomadas ANTES del inicio de cada partido (barrido.csv / tiros_equipo.csv de 2026-12-*), sin sim_semana.
Es informativo: no cambia ningun modelo. Uso: python calib_historial_mercados.py"""
import glob, os, sys
import numpy as np, pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI)
sys.argv = [sys.argv[0], "."]
import sim_liquidar as L  # noqa: E402
os.chdir(AQUI)
an = pd.read_csv("../analista-finde/futbol_partidos.csv", low_memory=False)
an = an[an.estado.isin(["FT", "AET", "PEN"])].dropna(subset=["fixture_id"]).assign(fixture_id=lambda x: x.fixture_id.astype(int)).drop_duplicates("fixture_id").set_index("fixture_id")
ini = pd.to_datetime(an.fecha, utc=True)
mt = lambda f: pd.Timestamp(os.path.getmtime(f), unit="s", tz="UTC")
arch = lambda n: [f for f in glob.glob(f"2026-12-*/**/{n}", recursive=True) if "viejo" not in f]
TR = [0, .6, .7, .8, .9, 1.01]; ET = ["<60", "60-70", "70-80", "80-90", ">=90"]

def ultimo(fs, claves):
    ps = [pd.read_csv(f).assign(_t=mt(f)) for f in fs if os.path.getsize(f) > 10]
    d = pd.concat(ps, ignore_index=True).dropna(subset=["fixture_id"]); d["fixture_id"] = d.fixture_id.astype(int)
    d = d[d.fixture_id.isin(an.index)]
    return d[d._t < d.fixture_id.map(ini)].sort_values("_t").drop_duplicates(claves, keep="last")

b = ultimo(arch("barrido.csv"), ["fixture_id", "mercado_api", "seleccion"])
b = b[b.MOD.notna() & b.mercado_api.notna()]
lq = L.liquidar(b.assign(fecha=b.fixture_id.map(an.fecha))[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]])
b["gano"] = lq.resultado.values
b["sentido"] = np.where(b.seleccion.astype(str).str.startswith("Under"), "menos", np.where(b.seleccion.astype(str).str.startswith("Over"), "mas", ""))
b["grupo"] = (b.HIS.fillna(b.clase) + " " + b.sentido).str.strip()
m = b.mercado_api == "Asian Handicap"
ln = b.loc[m, "apuesta"].str.extract(r"([+-]?[\d.]+)$")[0].astype(float)
b.loc[m, "grupo"] = np.where(ln >= 2, "handicap +2 o mas", np.where(ln > 0, "handicap +0,5 a +1,5", "handicap 0 o menos (favorito)"))

t = ultimo(arch("tiros_equipo.csv"), ["fixture_id", "apuesta"])
t = t[~t.copa.astype(bool)].copy()
loc = an.equipo_local.to_dict()
t["lado"] = [("partido" if e == "Partido" else "local" if loc.get(f) == e else "visitante") for f, e in zip(t.fixture_id, t.equipo)]
k = np.where(t.mercado.str.contains("arco"), "tiros_arco", "tiros_total")
t["real_v"] = [an.loc[f, f"{kk}_local"] + an.loc[f, f"{kk}_visitante"] if l == "partido" else an.loc[f, f"{kk}_{l}"] for f, kk, l in zip(t.fixture_id, k, t.lado)]
t["sentido"] = np.where(t.apuesta.str.contains(": menos de"), "menos", "mas")
t["gano"] = np.where(t.real_v.isna(), np.nan, np.where(t.sentido == "mas", t.real_v > t.linea, t.real_v < t.linea)).astype(float)
t["grupo"] = t.mercado + " " + np.where(t.lado == "partido", "partido", "equipo") + " " + t.sentido
t = t.assign(MOD=t.p_modelo, TRK=t.p_corregida)

todo = pd.concat([b[["fixture_id", "grupo", "MOD", "TRK", "gano"]], t[["fixture_id", "grupo", "MOD", "TRK", "gano"]]])
todo = todo[todo.gano.notna() & (todo.gano != 0.5)]
todo["tramo"] = pd.cut(todo.TRK.fillna(todo.MOD), TR, labels=ET, right=False)
g = todo.groupby(["grupo", "tramo"], observed=True).agg(n=("gano", "size"), partidos=("fixture_id", "nunique"),
        prometido_mod=("MOD", "mean"), prometido_trk=("TRK", "mean"), real=("gano", "mean")).reset_index()
g["brecha_pts"] = ((g.real - g.prometido_trk.fillna(g.prometido_mod)) * 100).round(1)
g.to_csv("calib_historial_mercados.csv", index=False)
pd.set_option("display.width", 250)
print(f"{todo.fixture_id.nunique()} partidos jugados con foto previa; {len(todo)} lineas liquidadas")
print(g[g.tramo.isin(["60-70", "70-80", "80-90", ">=90"])].round(3).to_string(index=False))
