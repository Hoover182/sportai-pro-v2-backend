"""Capa de estilos local/visitante (Hoover 28/12): como juega cada uno y que pasa cuando dos estilos se enfrentan.
Perfil SIN mirar el futuro: ultimos 10 partidos del equipo en la misma condicion (local de local, visitante de visitante),
minimo 5, contra la media movil de la liga (ultimos 150 partidos de esa liga antes del partido).
  ataque = goles a favor / media de goles de la liga en esa condicion; defensa = goles en contra / media del rival en esa condicion
  goleador: ataque >= 1,25 | poco gol: ataque <= 0,80 | defensivo: defensa <= 0,80 | permeable: defensa >= 1,25
  estilo: completo (goleador y defensivo), ofensivo (goleador), defensivo, debil (poco gol y permeable), abierto (permeable sin
  poco gol), cerrado (poco gol sin permeable), medio. Pelota: >= 55 % de posesion media, contra: <= 45 % (si hay datos).
A) Que pasa en cada cruce (partidos desde 01/08/2025): goles, mas de 2,5, ambos marcan, gana local, corners, tiros, contra la liga.
B) Si el modelo ya lo captura: picks Top3 desde 18/09/2026 por cruce y mercado, prometido vs real.
Informativo: no cambia ningun modelo. Uso: python bt_choque_estilos.py RUTA_CSV_ANALISTA RUTA_TOP3 CARPETA_SALIDA"""
import os, sys
import numpy as np, pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(AQUI, ".."))
CSV, TOP3, OUT = sys.argv[1:4]
a = pd.read_csv(CSV, low_memory=False)
a = a[a.estado.isin(["FT", "AET", "PEN"])].copy()
a["f"] = pd.to_datetime(a.fecha, utc=True, errors="coerce")
a = a.dropna(subset=["f", "goles_local", "goles_visitante"]).sort_values("f").reset_index(drop=True)
gl, gv = a.goles_local.astype(float), a.goles_visitante.astype(float)
# media movil de la liga (sin el partido)
for c, s in (("ml", gl), ("mv", gv)):
    a[c] = s.groupby(a.liga).transform(lambda x: x.shift(1).rolling(150, min_periods=40).mean())
def rol(s, by):
    return s.groupby(by).transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())
a["L_gf"], a["L_gc"] = rol(gl, a.equipo_local), rol(gv, a.equipo_local)
a["V_gf"], a["V_gc"] = rol(gv, a.equipo_visitante), rol(gl, a.equipo_visitante)
pos_l = pd.to_numeric(a.posesion_local.astype(str).str.replace("%", ""), errors="coerce")
pos_v = pd.to_numeric(a.posesion_visitante.astype(str).str.replace("%", ""), errors="coerce")
a["L_pos"] = pos_l.groupby(a.equipo_local).transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())
a["V_pos"] = pos_v.groupby(a.equipo_visitante).transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())
def estilo(gf, gc, m_gf, m_gc):
    at, de = gf / m_gf, gc / m_gc
    g, p, d, pe = at >= 1.25, at <= 0.80, de <= 0.80, de >= 1.25
    return np.select([g & d, g, d & ~p, d & p, p & pe, pe, p], ["completo", "ofensivo", "defensivo", "cerrado", "debil", "abierto", "cerrado"], "medio")
ok = a[["L_gf", "V_gf", "ml", "mv"]].notna().all(axis=1)
a["est_L"] = np.where(ok, estilo(a.L_gf, a.L_gc, a.ml, a.mv), None)   # local: a favor vs media local, en contra vs media visitante
a["est_V"] = np.where(ok, estilo(a.V_gf, a.V_gc, a.mv, a.ml), None)
pel = lambda p: np.where(p.isna(), "s/d", np.where(p >= 55, "pelota", np.where(p <= 45, "contra", "mixto")))
a["pel_L"], a["pel_V"] = pel(a.L_pos), pel(a.V_pos)
a["cruce"] = a.est_L.astype(str) + " vs " + a.est_V.astype(str)
a["goles"] = gl + gv; a["o25"] = (a.goles > 2.5).astype(float); a["btts"] = ((gl > 0) & (gv > 0)).astype(float)
a["gana_l"] = (gl > gv).astype(float); a["corners"] = a.corners_local + a.corners_visitante
a["tiros"] = a.tiros_total_local + a.tiros_total_visitante
a["esp_goles"] = a.ml + a.mv
# A) cruces desde 01/08/2025
A = a[ok & (a.f >= "2025-08-01")]
base_o25 = A.groupby("liga").o25.transform("mean"); base_btts = A.groupby("liga").btts.transform("mean"); base_gl = A.groupby("liga").gana_l.transform("mean")
A = A.assign(d_goles=A.goles - A.esp_goles, d_o25=A.o25 - base_o25, d_btts=A.btts - base_btts, d_gana_l=A.gana_l - base_gl)
tab = A.groupby("cruce").agg(partidos=("goles", "size"), goles=("goles", "mean"), dif_goles_vs_liga=("d_goles", "mean"),
                             mas_2_5=("o25", "mean"), dif_o25=("d_o25", "mean"), ambos=("btts", "mean"), dif_ambos=("d_btts", "mean"),
                             gana_local=("gana_l", "mean"), dif_gana_local=("d_gana_l", "mean"), corners=("corners", "mean"), tiros=("tiros", "mean"))
tab = tab[tab.partidos >= 60].sort_values("dif_goles_vs_liga")
ee = np.sqrt(0.25 / tab.partidos)
tab["lectura_o25"] = np.where(tab.dif_o25 >= 2 * ee, "MAS goles que la liga", np.where(tab.dif_o25 <= -2 * ee, "MENOS goles que la liga", "como la liga"))
tab.round(3).to_csv(os.path.join(OUT, "choque_estilos_A.csv"))
pel_tab = A[(A.pel_L != "s/d") & (A.pel_V != "s/d")].assign(pc=lambda d: d.pel_L + " vs " + d.pel_V).groupby("pc").agg(
    partidos=("goles", "size"), dif_goles=("d_goles", "mean"), dif_o25=("d_o25", "mean"), dif_gana_local=("d_gana_l", "mean"), corners=("corners", "mean"), tiros=("tiros", "mean"))
pel_tab.round(3).to_csv(os.path.join(OUT, "choque_posesion_A.csv"))
# B) picks Top3 desde 18/09/2026: el modelo, ya ve el cruce?
import filtro_picks as FP  # noqa: E402
m = FP.cargar_top3(TOP3); m = m[m.hit.notna() & ~m.gamma].copy()
m["fixture_id"] = m.fixture_id.astype(int); m["prob"] = m.prob.astype(float); m["hit"] = m.hit.astype(float)
cr = a.dropna(subset=["fixture_id"]).assign(fixture_id=lambda d: d.fixture_id.astype(int)).drop_duplicates("fixture_id").set_index("fixture_id")
m["cruce"] = m.fixture_id.map(cr.cruce); m = m[m.cruce.notna() & ~m.cruce.str.contains("None")]
fam = m.grupo.str.replace(r"\|(total|equipo)\|", lambda x: "|" + x.group(1) + "|", regex=True)
m["familia"] = np.select([m.grupo.str.startswith("goles_ou|total|over"), m.grupo.str.startswith("goles_ou|total|under"),
                          m.grupo.str.startswith("goles_ou|equipo"), m.grupo.str.startswith("ambos"), m.grupo.str.startswith("doble"),
                          m.grupo.str.startswith("tiros"), m.grupo.str.startswith("corners"), m.grupo.str.startswith("tarjetas")],
                         ["goles mas", "goles menos", "goles equipo", "ambos marcan", "doble oportunidad", "tiros", "corners", "tarjetas"], "otros")
B = m.groupby(["familia", "cruce"]).agg(n=("hit", "size"), partidos=("fixture_id", "nunique"), prometido=("prob", "mean"), real=("hit", "mean")).reset_index()
B["brecha_pts"] = ((B.real - B.prometido) * 100).round(1)
B["ee_pts"] = (100 * np.sqrt(B.real.clip(0.05, 0.95) * (1 - B.real.clip(0.05, 0.95)) / B.partidos)).round(1)
B = B[B.n >= 30]
B["lectura"] = np.where(B.brecha_pts <= -2 * B.ee_pts, "el modelo PROMETE DE MAS en este cruce",
               np.where(B.brecha_pts >= 2 * B.ee_pts, "el modelo promete de menos en este cruce", "el modelo ya lo captura"))
B.round(3).to_csv(os.path.join(OUT, "choque_estilos_B_modelo.csv"), index=False)
pd.set_option("display.width", 250)
print("A) cruces desde 01/08/2025 (>= 60 partidos)\n", tab.round(2).to_string())
print("\nposesion\n", pel_tab.round(2).to_string())
print("\nB) picks Top3 por cruce (n >= 30)\n", B.sort_values("brecha_pts").to_string(index=False))
