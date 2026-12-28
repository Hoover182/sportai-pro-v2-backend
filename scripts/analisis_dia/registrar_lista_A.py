"""PREREGISTRO_lista_A_adelante.md. Uso: python registrar_lista_A.py CARPETA_CON_picks_probables.csv
Agrega los 10 picks del dia a lista_A_adelante.csv (no reescribe un dia ya registrado)."""
import os, sys
import pandas as pd
AQUI = os.path.dirname(os.path.abspath(__file__)); REG = os.path.join(AQUI, "lista_A_adelante.csv")
d = os.path.abspath(sys.argv[1]); p = pd.read_csv(os.path.join(d, "picks_probables.csv"))
p = p[~p.grupo.astype(str).str.contains("corner", case=False) & ~p.apuesta.astype(str).str.contains("rner", case=False)]
p = p[(p.copa.astype(str).str.lower() != "true") & (pd.to_numeric(p.cuota_betano, errors="coerce") >= 1.25) & p.p_pick.notna()]
p = p.sort_values(["p_pick", "cuota_betano"], ascending=[False, False]).drop_duplicates("fixture_id").head(10)
hoy = pd.Timestamp.now(tz="America/Bogota")
p = p.assign(dia=hoy.strftime("%Y-%m-%d"), registrado=hoy.strftime("%Y-%m-%d %H:%M"), carpeta=os.path.relpath(d, AQUI))
cols = ["dia", "registrado", "carpeta", "hora", "liga", "partido", "fixture_id", "apuesta", "grupo", "p_pick", "cuota_betano", "cuota_justa_pin"]
if os.path.exists(REG):
    viejo = pd.read_csv(REG)
    if (viejo.dia == p.dia.iloc[0]).any() if len(p) else False:
        sys.exit(f"{p.dia.iloc[0]} ya registrado: no se reescribe")
    pd.concat([viejo, p[cols]]).to_csv(REG, index=False)
else:
    p[cols].to_csv(REG, index=False)
print(p[["hora", "partido", "apuesta", "p_pick", "cuota_betano"]].to_string(index=False))
