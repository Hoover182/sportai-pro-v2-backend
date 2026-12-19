"""Tiros de jugador: modelo de jugador (PREREGISTRO_jugadores.md, k=5; J-arco y J-tiros2 pasaron
su backtest) contra las cuotas de Bet365 que trae api-football.

Mercados de Bet365 que se usan:
  "Home Player Shots" / "Away Player Shots"   valor "Nombre - N"  -> N o mas remates (totales)
  "Home/Away Player Shots On Target Total"    valor "Nombre"      -> semantica a verificar (1+ al arco?)

Control de plantel: el jugador cuenta solo si Bet365 lo lista en el MISMO lado (local/visitante) del
partido. Asi se descartan los jugadores mal asignados de jugadores_partidos.csv (ej. Bruno Guimaraes
en Arsenal). Los descartados se informan.

Uso: python jugadores_tiros.py <carpeta del dia>
     (necesita dom_jugadores.csv y dom_odds.json de analisis_completo_casa.py)
Sale: <dia>/jugadores_tiros.csv y un resumen con el chequeo de semantica.
"""
import json
import os
import re
import sys
import unicodedata

import numpy as np
import pandas as pd

DIA = sys.argv[1]


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", " ", s).split()


def mismo(a, b):
    """Apellido igual + primera inicial igual (como cuota_jugador del analisis)."""
    ta, tb = norm(a), norm(b)
    return bool(ta and tb and ta[-1] == tb[-1] and ta[0][0] == tb[0][0])


def ofertas(bks):
    b = next((x for x in bks if x.get("name") == "Bet365"), None)
    out = []
    if not b:
        return out
    for bet in b["bets"]:
        n = bet["name"]
        lado = "l" if n.startswith("Home Player") else ("v" if n.startswith("Away Player") else None)
        if lado is None:
            continue
        if n.endswith("Player Shots"):
            for v in bet["values"]:
                m = re.match(r"(.+?) - (\d+)$", str(v["value"]).strip())
                if m:
                    out.append(dict(lado=lado, mercado="tiros", n=int(m.group(2)), nombre=m.group(1), cuota=float(v["odd"])))
        elif n.endswith("Player Shots On Target Total"):
            for v in bet["values"]:
                out.append(dict(lado=lado, mercado="arco?", n=1, nombre=str(v["value"]).strip(), cuota=float(v["odd"])))
    return out


def main():
    j = pd.read_csv(os.path.join(DIA, "dom_jugadores.csv"))
    odds = json.load(open(os.path.join(DIA, "dom_odds.json")))["odds"]
    filas, fuera = [], []
    for fid, g in j.groupby("fixture_id"):
        of = ofertas(odds.get(str(fid), []))
        if not of:
            continue
        for r in g.itertuples():
            mios = [o for o in of if mismo(o["nombre"], r.jugador)]
            otros = [o for o in mios if o["lado"] != r.lado]
            mios = [o for o in mios if o["lado"] == r.lado]
            if not mios:
                fuera.append(dict(partido=r.partido, jugador=r.jugador, equipo=r.equipo,
                                  motivo="lo lista el otro equipo" if otros else "Bet365 no lo lista"))
                continue
            for o in mios:
                filas.append(dict(partido=r.partido, liga=r.liga, hora=r.hora, jugador=r.jugador, equipo=r.equipo,
                                  pos=r.pos, n_tit=r.n_tit, mercado=o["mercado"], n=o["n"], cuota=o["cuota"],
                                  p_casa=1 / o["cuota"], fixture_id=fid))
    t = pd.DataFrame(filas)
    jj = j.set_index(["fixture_id", "jugador"])
    t["J_arco"] = [jj.loc[(f, n), "J-arco"] if (f, n) in jj.index else np.nan for f, n in zip(t.fixture_id, t.jugador)]
    t["J_tiros2"] = [jj.loc[(f, n), "J-tiros2"] if (f, n) in jj.index else np.nan for f, n in zip(t.fixture_id, t.jugador)]
    # prob del modelo segun el mercado (solo los que el modelo cubre)
    t["p_modelo"] = np.where((t.mercado == "tiros") & (t.n == 2), t.J_tiros2,
                             np.where(t.mercado == "arco?", t.J_arco, np.nan))
    t["valor"] = t.p_modelo * t.cuota - 1
    t.to_csv(os.path.join(DIA, "jugadores_tiros.csv"), index=False)
    fu = pd.DataFrame(fuera)
    fu.to_csv(os.path.join(DIA, "jugadores_fuera_plantel.csv"), index=False)
    print(f"{t.jugador.nunique()} jugadores con cuota de tiros en {t.fixture_id.nunique()} partidos; "
          f"{len(fu)} descartados por control de plantel "
          f"({(fu.motivo == 'lo lista el otro equipo').sum() if len(fu) else 0} listados en el otro equipo)")
    print("\nCHEQUEO DE SEMANTICA (prob de la casa vs modelo; si coinciden en nivel y orden, el mercado es el que creemos):")
    for (m, n), g in t.groupby(["mercado", "n"]):
        mod = g.J_tiros2 if m == "tiros" else g.J_arco
        ok = mod.notna()
        if ok.sum() >= 10:
            c = np.corrcoef(g.p_casa[ok], mod[ok])[0, 1]
            print(f"  {m:6s} {n}+  n={ok.sum():4d}  casa media {g.p_casa[ok].mean():.3f}  "
                  f"modelo ({'2+ tiros' if m == 'tiros' else '1+ arco'}) {mod[ok].mean():.3f}  corr {c:+.2f}")
    v = t[t.p_modelo.notna()].sort_values("valor", ascending=False)
    with pd.option_context("display.width", 220, "display.float_format", "{:.3f}".format):
        print("\nTOP por valor (modelo x cuota - 1), SOLO INFORMATIVO hasta que pase la prueba hacia adelante:")
        print(v[["partido", "jugador", "equipo", "mercado", "n", "cuota", "p_casa", "p_modelo", "valor"]].head(15).to_string(index=False))
    if len(fu):
        print("\nDescartados por plantel (muestra):")
        print(fu[fu.motivo == "lo lista el otro equipo"].head(15).to_string(index=False))


if __name__ == "__main__":
    main()
