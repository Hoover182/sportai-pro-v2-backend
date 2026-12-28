"""Que equipos tienen estilo (>=5 partidos con pases en su condicion, cualquier competicion) en la temporada actual.
Cada equipo se asigna a su liga mas jugada. Uso: python cobertura_estilo.py [salida.csv]"""
import sys, os
import pandas as pd
A = os.environ.get("ANALISTA", "C:/Users/hoove/sportai-pro-v2/analista-finde")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import estilo as ESTILO  # noqa: E402
c = ESTILO.con_extra(pd.read_csv(os.path.join(A, "futbol_partidos.csv"), low_memory=False))
c = c[(c.fecha >= "2026-07-15") & c.estado.isin(["FT", "AET", "PEN"])]
c["cp"] = c.pases_total_local.notna() & c.pases_total_visitante.notna()
filas = []
for cond, col in (("local", "equipo_local"), ("visitante", "equipo_visitante")):
    g = c.groupby(col).agg(partidos=("cp", "size"), con_pases=("cp", "sum"), liga=("liga", lambda s: s.mode().iat[0]))
    g["condicion"] = cond; filas.append(g.reset_index().rename(columns={col: "equipo"}))
t = pd.concat(filas); t["con_estilo"] = t.con_pases >= 5
liga_eq = pd.concat([c[["equipo_local", "liga"]].rename(columns={"equipo_local": "e"}), c[["equipo_visitante", "liga"]].rename(columns={"equipo_visitante": "e"})]).groupby("e").liga.agg(lambda s: s.mode().iat[0])
t["liga"] = t.equipo.map(liga_eq)
t.to_csv(sys.argv[1] if len(sys.argv) > 1 else "cobertura_estilo.csv", index=False)
t = t[t.partidos >= 5]  # equipos con temporada real
L = t.groupby("liga").agg(n=("equipo", "size"), con_estilo=("con_estilo", "sum"))
L["pct"] = (L.con_estilo / L.n * 100).round(0)
print(f"Equipo-condicion con >=5 partidos: {len(t)} | con estilo: {int(t.con_estilo.sum())} ({t.con_estilo.mean()*100:.0f}%)")
print("\nCOMPLETAS (>=80%):", ", ".join(L[L.pct >= 80].index))
print("\nPARCIALES:"); print(L[(L.pct > 0) & (L.pct < 80)].sort_values("pct").to_string())
print("\nSIN ESTILO (0%):", ", ".join(L[L.pct == 0].sort_values("n", ascending=False).index))
