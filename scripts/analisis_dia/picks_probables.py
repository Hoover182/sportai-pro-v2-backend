"""Picks MAS PROBABLES del dia (idea principal de Hoover, 27/12: 'predecir si puede pasar o no'; las cuotas son guia).
p_pick = prob del modelo calibrada (TRK; en mercados sin calibracion, MOD) y, si el historial guardado de ese mercado
y tramo tiene >= 10 lineas liquidadas, el MINIMO entre esa prob y lo que salio de verdad (calib_historial_mercados.csv).
Betano y Pinnacle van al lado como guia; no sacan picks. Uso: python picks_probables.py <carpeta del dia (Betano)>"""
import os, re, sys
import numpy as np, pandas as pd
D = sys.argv[1]
AQUI = os.path.dirname(os.path.abspath(__file__))
import json
M3 = json.load(open(os.path.join(AQUI, "calibracion_rango.json")))   # M3s desde 28/12 (historial Top3 desde 18/09)
T3 = pd.read_csv(os.path.join(AQUI, "bloque_2812", "calib_top3_desde_sep.csv"))
T3N = {(g, t): n for g, t, n in zip(T3.grupo, T3.tramo, T3.n)}
def cal_m3(p, g):
    if pd.isna(p) or not isinstance(g, str):
        return np.nan
    r = ["<60", "60-70", "70-80", "80-90", ">=90"][int(np.searchsorted([.6, .7, .8, .9], p, side="right"))]
    o = M3["m3"].get(f"{g}#{r}", M3["m3_grupo"].get(g, M3["m3_global"]))
    q = min(max(p, 0.02), 0.98)
    return float(1 / (1 + np.exp(-(np.log(q / (1 - q)) + o))))
cal = pd.read_csv(os.path.join(AQUI, "calib_historial_mercados.csv"))
cal = cal.set_index(["grupo", "tramo"])
TR = [0, .6, .7, .8, .9, 1.01]; ET = ["<60", "60-70", "70-80", "80-90", ">=90"]
tramo = lambda p: ET[np.searchsorted(TR, p, side="right") - 1]

b = pd.read_csv(os.path.join(D, "barrido.csv"))
b = b[b.MOD.notna()].copy()
b["sentido"] = np.where(b.seleccion.astype(str).str.startswith("Under"), "menos", np.where(b.seleccion.astype(str).str.startswith("Over"), "mas", ""))
b["grupo"] = (b.HIS.fillna(b.clase) + " " + b.sentido).str.strip()
m = b.mercado_api == "Asian Handicap"
ln = b.loc[m, "apuesta"].str.extract(r"([+-]?[\d.]+)$")[0].astype(float)
b.loc[m, "grupo"] = np.where(ln >= 2, "handicap +2 o mas", np.where(ln > 0, "handicap +0,5 a +1,5", "handicap 0 o menos (favorito)"))
b["g_m3"] = b.trk_grupo
b["p_modelo"] = b.TRK
sin = b.p_modelo.isna() & b.trk_grupo.notna()   # mercados donde el barrido no vota el modelo: igual se calibran (28/12)
b.loc[sin, "p_modelo"] = [cal_m3(p, g) for p, g in zip(b.MOD[sin], b.trk_grupo[sin])]
b["p_modelo"] = b.p_modelo.fillna(b.MOD)
b["cuota_betano"] = b.cuota_b365
choque = b.groupby("fixture_id").EST_perfil.agg(lambda s: next((str(x).split("||")[0].replace("choque: ", "").strip() for x in s if pd.notna(x)), ""))
b["estilo"] = b.fixture_id.map(choque)
b["aviso"] = np.where(b.HIS.astype(str).str.startswith("corners"), "corners en ALERTA (no se publica)",
              np.where(b.HIS.astype(str).str.startswith("tarjetas"), "tarjetas F3: no usar", ""))
b["herr"] = [" ".join(f"{k} {v:.0%}" for k, v in (("MCF", r.MCF), ("MCX", r.MCX)) if pd.notna(v)) for r in b.itertuples()]
b["copa"] = ~b.F2_sin_copa.astype(bool)
b = b[["hora", "liga", "partido", "fixture_id", "apuesta", "grupo", "MOD", "p_modelo", "herr", "cuota_betano", "PIN", "cuota_justa_pin",
       "estilo", "DIS_lectura", "HIS_lectura", "aviso", "copa", "g_m3"]].assign(fuente="barrido")

t = pd.read_csv(os.path.join(D, "tiros_equipo.csv"))
loc = {f: p.split(" - ")[0] for f, p in zip(t.fixture_id, t.partido)}
t["lado"] = np.where(t.equipo == "Partido", "partido", "equipo")
t["sentido"] = np.where(t.apuesta.str.contains(": menos de"), "menos", "mas")
t["g_m3"] = np.where(t.mercado.str.contains("arco"), "tiros_arco_ou", "tiros_total_ou") + "|" + np.where(t.lado == "partido", "total", "equipo") + "|" + np.where(t.sentido == "mas", "over", "under")
t = t.assign(grupo=t.mercado + " " + t.lado + " " + t.sentido, MOD=t.p_modelo, p_modelo=[cal_m3(p, g) for p, g in zip(t.p_modelo, t.g_m3)], herr="",
             cuota_betano=np.nan, PIN=np.nan, cuota_justa_pin=np.nan, estilo=t.fixture_id.map(choque), DIS_lectura="",
             HIS_lectura="", aviso="", fuente="tiros")
web = os.path.join(AQUI, "cuotas_betano_web.csv")
if os.path.exists(web):  # cuotas de tiros leidas de la web publica de Betano
    w = pd.read_csv(web).drop_duplicates(["fixture_id", "mercado", "linea", "sentido"], keep="last")
    # (sin cruce automatico por nombre de mercado: hoy no hay tiros de estos partidos en la web)
t = t[["hora", "liga", "partido", "fixture_id", "apuesta", "grupo", "MOD", "p_modelo", "herr", "cuota_betano", "PIN", "cuota_justa_pin",
       "estilo", "DIS_lectura", "HIS_lectura", "aviso", "copa", "fuente", "cuota_minima_betano", "g_m3"]]

x = pd.concat([b, t], ignore_index=True)
x = x[~x.copa.astype(bool) & x.p_modelo.notna()]
x["tramo"] = [tramo(p) for p in x.p_modelo]
def hist(r):
    k = (r.grupo, r.tramo)
    if k in cal.index:
        c = cal.loc[k]
        return pd.Series(dict(hist_real=c.real, hist_n=int(c.n), hist_partidos=int(c.partidos)))
    return pd.Series(dict(hist_real=np.nan, hist_n=0, hist_partidos=0))
x = pd.concat([x.reset_index(drop=True), x.reset_index(drop=True).apply(hist, axis=1)], axis=1)
x["top3_n"] = [T3N.get((g, t), 0) if isinstance(g, str) else 0 for g, t in zip(x.g_m3, x.tramo)]
x.loc[x.top3_n >= 30, "hist_n"] = 0   # ya calibrado con el historial grande desde septiembre
x.loc[x.tramo == "<60", "hist_n"] = 0  # el tramo <60 mezcla de todo: no sirve de tope
x["p_pick"] = np.where(x.hist_n >= 10, np.minimum(x.p_modelo, x.hist_real), x.p_modelo)
# B2 (28/12, PREREGISTRO_calibracion_barridos.md): mezcla con Pinnacle justo; validacion Brier 0,1492 vs 0,1561. El peso cae casi todo en Pinnacle.
_B2 = json.load(open(os.path.join(AQUI, "calibracion_barridos.json")))
_lg = lambda p: np.log(np.clip(p, .02, .98) / (1 - np.clip(p, .02, .98)))
x["p_b2"] = np.where(x.PIN.notna(), 1 / (1 + np.exp(-(_B2["a"] * _lg(x.p_pick) + _B2["b"] * _lg(x.PIN.astype(float).fillna(.5)) + _B2["c"]))), x.p_pick)
if os.environ.get("P_PICK_B2", "1") != "0":   # 29/12 Hoover: "Si a B2" -> p_pick = B2 por defecto en la vuelta diaria; P_PICK_B2=0 vuelve a M3s
    x["p_pick_m3s"] = x.p_pick; x["p_pick"] = x.p_b2
# C2 corners (PREREGISTRO_corners_mix.md, 29/12): solo columna para la prueba hacia adelante; no cambia p_pick
_C2 = json.load(open(os.path.join(AQUI, "calibracion_corners.json")))
_cb = pd.to_numeric(x.cuota_betano, errors="coerce")
_esc = x.grupo.astype(str).str.contains("corner", case=False) & (_cb >= 1.25) & x.MOD.notna()
x["p_corner_c2"] = np.where(_esc, 1 / (1 + np.exp(-(_C2["a"] * _lg(x.MOD.astype(float).fillna(.5)) + _C2["b"] * _lg((1 / _cb).fillna(.5)) + _C2["c"]))), np.nan)
# coherencia entre lineas (28/12): Nacional +2,5 no puede ser mas probable que Nacional +3; menos de 3,5 <= menos de 4,5
def _fam(ap):
    m = re.match(r"^(Handicap: .+?) ([+-]?[\d.]+)$", ap)
    if m:
        return m.group(1), float(m.group(2)), 1     # mas linea -> mas probable
    m = re.match(r"^(.+): (mas|menos) de ([\d.]+)(.*)$", ap)
    if m:
        return m.group(1) + m.group(2) + m.group(4), float(m.group(3)), (1 if m.group(2) == "menos" else -1)
    return None, np.nan, 0
f = [_fam(a) for a in x.apuesta]
x["_fam"], x["_lin"], x["_dir"] = [z[0] for z in f], [z[1] for z in f], [z[2] for z in f]
x["p_sin_orden"] = x.p_pick
for (fid, fam), g in x[x._fam.notna()].groupby(["fixture_id", "_fam"]):
    g = g.sort_values("_lin", ascending=(g._dir.iloc[0] == -1))   # de la linea mas facil a la mas dificil
    x.loc[g.index, "p_pick"] = g.p_pick.cummin().values
x["coherencia"] = np.where(x.p_pick < x.p_sin_orden - 1e-9, "bajada por una linea mas facil del mismo mercado", "")
x["calibracion"] = np.where(x.hist_n >= 10, [f"historial {r:.0%} de {n} lineas ({p} partidos)" for r, n, p in zip(x.hist_real, x.hist_n, x.hist_partidos)],
                            np.where(x.top3_n >= 30, [f"calibrado con Top3 desde sep ({n} casos)" for n in x.top3_n],
                            np.where(x.hist_n > 0, "historial chico (<10 lineas): no se usa", "SIN historial en este mercado y tramo")))
x["cuota_minima"] = (1 / x.p_pick).round(2)  # cuota justa segun la prob final del pick
cu = x.cuota_betano.fillna(x.cuota_minima)
x["cuota_guia"] = cu
x["valor_modelo"] = (x.p_pick * x.cuota_betano - 1).round(3)
x["error_cuota"] = np.where(x.cuota_betano.isna(), "", np.where(x.cuota_betano > x.cuota_justa_pin * 1.02, "Betano paga mas que Pinnacle justo (+2 %)",
                     np.where(x.valor_modelo > 0.10, "modelo ve valor > 10 % (Pinnacle no lo confirma)", "")))

# capa de estilos (28/12, bt_choque_estilos.py): etiqueta de cada equipo hoy y que paso historicamente en ese cruce
def _cruces(fixtures):
    a = pd.read_csv(os.path.join(AQUI, "..", "analista-finde", "futbol_partidos.csv"), low_memory=False)
    a["f"] = pd.to_datetime(a.fecha, utc=True, errors="coerce")
    j = a[a.estado.isin(["FT", "AET", "PEN"])].dropna(subset=["goles_local", "goles_visitante"]).sort_values("f")
    def est(gf, gc, mgf, mgc):
        if min(len(gf), 1) == 0 or pd.isna(mgf):
            return None
        at, de = gf.mean() / mgf, gc.mean() / mgc
        g, pc, d, pe = at >= 1.25, at <= 0.80, de <= 0.80, de >= 1.25
        return ("completo" if g and d else "ofensivo" if g else "defensivo" if d and not pc else "cerrado" if d and pc else
                "debil" if pc and pe else "abierto" if pe else "cerrado" if pc else "medio")
    out = {}
    for fid, loc_, vis, liga in fixtures:
        lg = j[j.liga == liga].tail(150)
        ml, mv = lg.goles_local.mean(), lg.goles_visitante.mean()
        hl = j[j.equipo_local == loc_].tail(10); hv = j[j.equipo_visitante == vis].tail(10)
        eL = est(hl.goles_local, hl.goles_visitante, ml, mv) if len(hl) >= 5 and len(lg) >= 40 else None
        eV = est(hv.goles_visitante, hv.goles_local, mv, ml) if len(hv) >= 5 and len(lg) >= 40 else None
        out[fid] = (eL, eV)
    return out
_CA = pd.read_csv(os.path.join(AQUI, "bloque_2812", "choque_estilos_A.csv")).set_index("cruce")
_pp = pd.read_csv(os.path.join(D, "dom_partidos.csv"))
_cr = _cruces([(int(r.fixture_id), r.equipo_local, r.equipo_visitante, r.liga) for r in _pp.itertuples()])
def _txt_cruce(fid):
    eL, eV = _cr.get(int(fid), (None, None))
    if not eL or not eV:
        return "sin datos para el cruce"
    k = f"{eL} vs {eV}"
    if k not in _CA.index:
        return f"{eL} (local) vs {eV} (visitante): menos de 60 partidos de historial"
    c = _CA.loc[k]
    return (f"{eL} (local) vs {eV} (visitante): {int(c.partidos)} partidos desde ago-25, {c.goles:.2f} goles "
            f"({c.dif_goles_vs_liga:+.2f} vs liga), mas de 2,5 {c.mas_2_5:.0%}, ambos {c.ambos:.0%}, gana local {c.gana_local:.0%} ({c.lectura_o25})")
x["cruce_estilos"] = [_txt_cruce(f) for f in x.fixture_id]
x.to_csv(os.path.join(D, "picks_probables.csv"), index=False)
print(len(x), "lineas")
