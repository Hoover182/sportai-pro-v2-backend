"""Picks MAS PROBABLES del dia (idea principal de Hoover, 27/12: 'predecir si puede pasar o no'; las cuotas son guia).
p_pick = prob del modelo calibrada (TRK; en mercados sin calibracion, MOD) y, si el historial guardado de ese mercado
y tramo tiene >= 10 lineas liquidadas, el MINIMO entre esa prob y lo que salio de verdad (calib_historial_mercados.csv).
Betano y Pinnacle van al lado como guia; no sacan picks. Uso: python picks_probables.py <carpeta del dia (Betano)>"""
import os, re, sys
import numpy as np, pandas as pd
D = sys.argv[1]
AQUI = os.path.dirname(os.path.abspath(__file__))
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
b["p_modelo"] = b.TRK.fillna(b.MOD)
b["cuota_betano"] = b.cuota_b365
choque = b.groupby("fixture_id").EST_perfil.agg(lambda s: next((str(x).split("||")[0].replace("choque: ", "").strip() for x in s if pd.notna(x)), ""))
b["estilo"] = b.fixture_id.map(choque)
b["aviso"] = np.where(b.HIS.astype(str).str.startswith("corners"), "corners en ALERTA (no se publica)",
              np.where(b.HIS.astype(str).str.startswith("tarjetas"), "tarjetas F3: no usar", ""))
b["herr"] = [" ".join(f"{k} {v:.0%}" for k, v in (("MCF", r.MCF), ("MCX", r.MCX)) if pd.notna(v)) for r in b.itertuples()]
b["copa"] = ~b.F2_sin_copa.astype(bool)
b = b[["hora", "liga", "partido", "fixture_id", "apuesta", "grupo", "MOD", "p_modelo", "herr", "cuota_betano", "PIN", "cuota_justa_pin",
       "estilo", "DIS_lectura", "HIS_lectura", "aviso", "copa"]].assign(fuente="barrido")

t = pd.read_csv(os.path.join(D, "tiros_equipo.csv"))
loc = {f: p.split(" - ")[0] for f, p in zip(t.fixture_id, t.partido)}
t["lado"] = np.where(t.equipo == "Partido", "partido", "equipo")
t["sentido"] = np.where(t.apuesta.str.contains(": menos de"), "menos", "mas")
t = t.assign(grupo=t.mercado + " " + t.lado + " " + t.sentido, MOD=t.p_modelo, p_modelo=t.p_corregida, herr="",
             cuota_betano=np.nan, PIN=np.nan, cuota_justa_pin=np.nan, estilo=t.fixture_id.map(choque), DIS_lectura="",
             HIS_lectura="", aviso="", fuente="tiros")
web = os.path.join(AQUI, "cuotas_betano_web.csv")
if os.path.exists(web):  # cuotas de tiros leidas de la web publica de Betano
    w = pd.read_csv(web).drop_duplicates(["fixture_id", "mercado", "linea", "sentido"], keep="last")
    # (sin cruce automatico por nombre de mercado: hoy no hay tiros de estos partidos en la web)
t = t[["hora", "liga", "partido", "fixture_id", "apuesta", "grupo", "MOD", "p_modelo", "herr", "cuota_betano", "PIN", "cuota_justa_pin",
       "estilo", "DIS_lectura", "HIS_lectura", "aviso", "copa", "fuente", "cuota_minima_betano"]]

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
x.loc[x.tramo == "<60", "hist_n"] = 0  # el tramo <60 mezcla de todo: no sirve de tope
x["p_pick"] = np.where(x.hist_n >= 10, np.minimum(x.p_modelo, x.hist_real), x.p_modelo)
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
                            np.where(x.hist_n > 0, "historial chico (<10 lineas): no se usa", "SIN historial en este mercado y tramo"))
cu = x.cuota_betano.fillna(x.get("cuota_minima_betano"))
x["cuota_guia"] = cu
x["valor_modelo"] = (x.p_pick * x.cuota_betano - 1).round(3)
x["error_cuota"] = np.where(x.cuota_betano.isna(), "", np.where(x.cuota_betano > x.cuota_justa_pin * 1.02, "Betano paga mas que Pinnacle justo (+2 %)",
                     np.where(x.valor_modelo > 0.10, "modelo ve valor > 10 % (Pinnacle no lo confirma)", "")))
x.to_csv(os.path.join(D, "picks_probables.csv"), index=False)
print(len(x), "lineas")
