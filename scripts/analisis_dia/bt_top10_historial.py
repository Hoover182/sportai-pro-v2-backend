"""PREREGISTRO_top10_historial.md. Uso: python bt_top10_historial.py RUTA_TOP3"""
import glob, os, re, sys
import numpy as np, pandas as pd
TOP3 = sys.argv[1]
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "..", "wt-tiros-prereg", "scripts", "analisis_dia"))
import bt_calibracion_rango as BC  # noqa: E402
sys.path.insert(0, AQUI)
for _m in ("bt_filtros", "sim_liquidar"):
    sys.modules.pop(_m, None)
import bt_filtros as BF  # noqa: E402  (cambia argv y cwd)
import sim_liquidar as L  # noqa: E402
os.chdir(AQUI)
SIN_MODELO = {"Match Winner", "Double Chance", "Goals Over/Under", "Both Teams Score"}
m = BC.cargar(TOP3); par = BC.ajustar(m[m.f < BC.CORTE])
def p_sis(r):
    if r.mercado_api in SIN_MODELO:
        return r.PIN
    if pd.isna(r.MOD) or pd.isna(r.trk_grupo):
        return np.nan
    o = par["m3"].get(f"{r.trk_grupo}#{BC.rango(np.array([r.MOD]))[0]}", par["m3_grupo"].get(r.trk_grupo, par["m3_global"]))
    return float(BC.ex(BC.lg(r.MOD) + o))

an = pd.read_csv("../analista-finde/futbol_partidos.csv", low_memory=False)
an = an[an.estado.isin(["FT", "AET", "PEN"])].dropna(subset=["fixture_id"]).assign(fixture_id=lambda x: x.fixture_id.astype(int)).drop_duplicates("fixture_id").set_index("fixture_id")
ini = pd.to_datetime(an.fecha, utc=True)

def archivos(nombre):
    fs = glob.glob(f"2026-12-*/**/{nombre}", recursive=True) + glob.glob(f"sim_semana_1412/2026-12-*/{nombre}")
    return [f for f in fs if "viejo" not in f]

def mt(f):
    return pd.Timestamp(os.path.getmtime(f), unit="s", tz="UTC")

# ---------- barrido (archivo mas nuevo antes del inicio)
partes = []
for f in archivos("barrido.csv"):
    b = pd.read_csv(f)
    if not {"mercado_api", "seleccion", "fixture_id", "F7_historial"} <= set(b.columns):
        continue
    partes.append(b.assign(_t=mt(f), _arch=f))
b = pd.concat(partes, ignore_index=True).dropna(subset=["fixture_id"]); b["fixture_id"] = b.fixture_id.astype(int)
b = b[b.fixture_id.isin(an.index)]
b = b[b._t < b.fixture_id.map(ini)].sort_values("_t").drop_duplicates(["fixture_id", "mercado_api", "seleccion"], keep="last")
for c in ("F2_sin_copa", "F3_mercado_usable", "F7_historial"):
    b[c] = b[c].fillna(False).astype(bool)
b["F8_estilo"] = b.F8_estilo.fillna(True).astype(bool) if "F8_estilo" in b else True
b["p"] = [p_sis(r) for r in b.itertuples()]
c = b[b.cuota_b365.between(1.25, 3.0) & b.F2_sin_copa & b.F3_mercado_usable & b.F7_historial & b.F8_estilo & (b.p * b.cuota_b365 >= 0.97)].copy()
c = c.assign(cuota=c.cuota_b365, tipo="real", fuente="Betano", mercado=c.clase,
             fam=c.mercado_api + "|" + c.seleccion.astype(str).str.split().str[0])
lq = L.liquidar(c.assign(fecha=c.fixture_id.map(an.fecha))[["fixture_id", "fecha", "mercado_api", "seleccion", "cuota_b365", "apuesta", "clase", "partido"]])
c["gano"] = lq.resultado.values

# ---------- tiros: liquidacion con stats del analista
def tiros_real(fid, equipo, merc, lado_txt):
    r = an.loc[fid]; k = "tiros_arco" if "arco" in merc else "tiros_total"
    if lado_txt == "partido":
        return r[f"{k}_local"] + r[f"{k}_visitante"]
    return r[f"{k}_local"] if lado_txt == "local" else r[f"{k}_visitante"]

partes = []
for f in archivos("tiros_equipo.csv"):
    t = pd.read_csv(f)
    partes.append(t.assign(_t=mt(f), _arch=f))
t = pd.concat(partes, ignore_index=True); t["fixture_id"] = t.fixture_id.astype(int)
t = t[t.fixture_id.isin(an.index)]
t = t[t._t < t.fixture_id.map(ini)].sort_values("_t")
t = t.drop_duplicates(["fixture_id", "apuesta"], keep="last")
t = t[(~t.copa.astype(bool)) & t.p_corregida.between(0.65, 0.80)].copy()
t["sentido"] = np.where(t.apuesta.str.contains(": menos de"), "menos", "mas")
loc = an.equipo_local.to_dict()
t["lado"] = [("partido" if e == "Partido" else "local" if loc.get(fid) == e else "visitante") for fid, e in zip(t.fixture_id, t.equipo)]
t["real_v"] = [tiros_real(fid, e, mm, l) for fid, e, mm, l in zip(t.fixture_id, t.equipo, t.mercado, t.lado)]
t["gano"] = np.where(t.real_v.isna(), np.nan, np.where(t.sentido == "mas", t.real_v > t.linea, t.real_v < t.linea)).astype(float)
t = t.assign(cuota=t.cuota_minima_betano, p=t.p_corregida, tipo="minima", fuente="cuota minima",
             mercado=t.mercado + " " + np.where(t.lado == "partido", "partido", "equipo") + " " + t.sentido,
             fam=t.equipo + "|" + t.mercado + "|" + t.sentido, partido=t.partido)

# ---------- remates con cuota real Bet365
partes = []
for f in [x for x in archivos("remates_bet365.csv") if os.path.getsize(x) > 10]:
    r = pd.read_csv(f)
    if len(r):
        partes.append(r.assign(_t=mt(f), _arch=f))
r = pd.concat(partes, ignore_index=True)
idx = {(p, str(fe)[:10]): fid for fid, p, fe in zip(an.index, an.equipo_local + " - " + an.equipo_visitante, an.fecha)}
r["fixture_id"] = [idx.get((p, str(fe)[:10])) for p, fe in zip(r.partido, r.fecha)]
r = r.dropna(subset=["fixture_id"]); r["fixture_id"] = r.fixture_id.astype(int)
r = r[r._t < r.fixture_id.map(ini)].sort_values("_t").drop_duplicates(["fixture_id", "mercado", "apuesta"], keep="last")
r = r[(r.p_corr >= 0.60) & (r.p_corr * r.cuota >= 0.97)].copy()
r["sentido"] = r.apuesta.str.split().str[0]
r["lado"] = np.where(r.mercado.str.contains("visitante"), "visitante", "partido")
r["linea"] = r.apuesta.str.extract(r"([\d.]+)")[0].astype(float)
r["real_v"] = [tiros_real(fid, None, mm, l) for fid, mm, l in zip(r.fixture_id, r.mercado, r.lado)]
r["gano"] = np.where(r.real_v.isna(), np.nan, np.where(r.sentido == "mas", r.real_v > r.linea, r.real_v < r.linea)).astype(float)
eqv = an.equipo_visitante.to_dict()
r = r.assign(p=r.p_corr, tipo="real", fuente="Bet365", mercado=np.where(r.mercado.str.contains("arco"), "tiros al arco", "remates") + " " +
             np.where(r.lado == "partido", "partido", "equipo") + " " + r.sentido,
             fam=np.where(r.lado == "partido", "Partido", r.fixture_id.map(eqv)) + "|" + np.where(r.mercado.str.contains("arco"), "tiros al arco", "remates") + "|" + r.sentido,
             apuesta=r.mercado + ": " + r.apuesta)

cols = ["fixture_id", "partido", "apuesta", "mercado", "cuota", "p", "tipo", "fuente", "fam", "gano", "_arch"]
todo = pd.concat([c[cols], r[cols], t[cols]], ignore_index=True)
todo["p130"] = todo.cuota >= 1.30
todo = todo.sort_values(["fixture_id", "tipo"], ascending=[True, False])  # a igual fam, la de cuota real primero
todo = todo.sort_values(["p130", "p"], ascending=False, kind="stable").drop_duplicates(["fixture_id", "fam"])
top = todo.groupby("fixture_id", group_keys=False).apply(lambda x: x.head(10))
top["simulado"] = top._arch.str.startswith("sim_semana")
top = top[top.gano.notna()]
top.to_csv("resultados_top10_historial.csv", index=False)
for sim, g in top.groupby("simulado"):
    print(f"\n=== {'SIMULADO sim_semana_1412' if sim else 'CORRIDO ANTES DEL PARTIDO'}: {g.fixture_id.nunique()} partidos, {len(g)} picks")
    pp = g.groupby("fixture_id").gano.agg(["sum", "size"])
    print(f"aciertos por partido (de lo que hay, hasta 10): media {pp['sum'].mean():.1f} de {pp['size'].mean():.1f}; total {int(g.gano.sum())}/{len(g)} = {g.gano.mean():.1%}; prob media prometida {g.p.mean():.1%}")
    for tp, h in g.groupby("tipo"):
        s = f"  {tp}: {int(h.gano.sum())}/{len(h)} = {h.gano.mean():.1%} (prometido {h.p.mean():.1%})"
        if tp == "real":
            gan = (h.gano * h.cuota - 1).sum(); s += f" | ganancia stake 1: {gan:+.2f} u, ROI {gan / len(h):+.1%}"
        print(s)
    mk = g.groupby(["tipo", "mercado"]).agg(n=("gano", "size"), acierto=("gano", "mean"), prometido=("p", "mean"))
    print(mk[mk.n >= 5].round(3).to_string())
