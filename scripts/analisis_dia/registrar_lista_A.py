"""Uso: python registrar_lista_A.py CARPETA_CON_picks_probables.csv  (antes del primer partido del dia)
Registra dos listas, sin reescribir nunca un dia ya registrado:
- lista A (PREREGISTRO_lista_A_150_160.md): cuota Betano 1,50-1,60, p_pick >= 0,70, hasta 10 -> lista_A_adelante.csv
- lista G (PREREGISTRO_lista_A_adelante.md, antes 'lista A'): cuota >= 1,25, top 10 por p_pick -> lista_G_adelante.csv
- lista B (29/12, p_pick = B2): cuota >= 1,25, top 10 por p_b2 -> lista_B_adelante.csv (en esa lista la columna p_pick es p_b2)"""
import os, sys
import pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__))
d = os.path.abspath(sys.argv[1]); p = pd.read_csv(os.path.join(d, "picks_probables.csv"))
p = p[~p.grupo.astype(str).str.contains("corner", case=False) & ~p.apuesta.astype(str).str.contains("rner", case=False)]
p["cuota_betano"] = pd.to_numeric(p.cuota_betano, errors="coerce")
p = p[(p.copa.astype(str).str.lower() != "true") & p.p_pick.notna() & p.cuota_betano.notna()]
# 29/12: p_pick pasa a B2 en la vuelta; A y G siguen con la definicion pre-registrada (M3s) para no cambiar la prueba a mitad.
# Se agrega lista B = top 10 por p_b2 con cuota >= 1,25 (lo mas probable segun B2), solo registro.
if "p_pick_m3s" in p.columns: p["p_pick"] = p.p_pick_m3s
hoy = pd.Timestamp.now(tz="America/Bogota")
cols = ["dia", "registrado", "carpeta", "hora", "liga", "partido", "fixture_id", "apuesta", "grupo", "p_pick", "cuota_betano", "cuota_justa_pin"] + (["p_b2"] if "p_b2" in p.columns else [])
LISTAS = {"A": p[p.cuota_betano.between(1.50, 1.60) & (p.p_pick >= 0.70)], "G": p[p.cuota_betano >= 1.25]}
if "p_b2" in p.columns: LISTAS["B"] = p[p.cuota_betano >= 1.25].assign(p_pick=lambda t: t.p_b2)
for nom, x in LISTAS.items():
    reg = os.path.join(AQUI, f"lista_{nom}_adelante.csv")
    x = x.sort_values(["p_pick", "cuota_betano"], ascending=[False, False]).drop_duplicates("fixture_id").head(10)
    x = x.assign(dia=hoy.strftime("%Y-%m-%d"), registrado=hoy.strftime("%Y-%m-%d %H:%M"), carpeta=os.path.relpath(d, AQUI))
    if os.path.exists(reg):
        viejo = pd.read_csv(reg)
        if (viejo.dia == hoy.strftime("%Y-%m-%d")).any():
            print(f"lista {nom}: {hoy:%Y-%m-%d} ya registrado, no se reescribe"); continue
        x = pd.concat([viejo, x[cols]])
    else:
        x = x[cols]
    x.to_csv(reg, index=False)
    print(f"lista {nom}:"); print(x[x.dia == hoy.strftime("%Y-%m-%d")][["hora", "partido", "apuesta", "p_pick", "cuota_betano"]].to_string(index=False))
