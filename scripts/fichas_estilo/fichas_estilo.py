"""Ficha de estilo de juego por equipo (pedido de Hoover, 27/12/2026). Rama feat/fichas-estilo: NO va a la app sin su si.

Solo con datos que ya tenemos (futbol_partidos.csv del analista, api-football): ultimos 20 partidos terminados de cada
equipo en los ultimos 12 meses. Por equipo: goles, remates, al arco, dentro del area, corners, tarjetas, faltas,
posesion, precision de pases, xG, formacion mas usada, goles por tiempo, local y visitante, y forma de los ultimos 5.
Las etiquetas comparan al equipo con la media de SU liga (misma ventana), no son juicios de video.

Uso:  python scripts/fichas_estilo/fichas_estilo.py <futbol_partidos.csv> [carpeta de salida]
Sale: fichas_estilo.csv (una fila por equipo), fichas_estilo.json (con el texto de la ficha) y cobertura.json.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

N_ULTIMOS, MIN_PARTIDOS, MIN_STAT = 20, 5, 5
COPA = r"(?i)cup|copa|pokal|beker|ta[cç]a|coupe|coppa|trophy|shield|friendl|supercopa|super cup|mundial|world|champions|europa|conference|libertadores|sudamericana|nations"
STATS = {  # nombre en la ficha: columna base (se toma _local/_visitante)
    "goles": "goles", "remates": "tiros_total", "al_arco": "tiros_arco", "dentro_area": "tiros_dentro",
    "corners": "corners", "tarjetas": "tarjetas", "faltas": "faltas", "posesion": "posesion",
    "pases": "pases_total", "pases_precisos": "pases_precisos", "xg": "xg",
}


def por_equipo(d: pd.DataFrame) -> pd.DataFrame:
    """Una fila por (partido, equipo) con lo propio (_fav) y lo del rival (_con)."""
    filas = []
    for lado, otro in (("local", "visitante"), ("visitante", "local")):
        x = pd.DataFrame({"fixture_id": d.fixture_id, "f": d.f, "liga": d.liga, "equipo": d[f"equipo_{lado}"],
                          "rival": d[f"equipo_{otro}"], "condicion": lado, "formacion": d[f"formacion_{lado}"]})
        for k, c in STATS.items():
            x[f"{k}_fav"] = pd.to_numeric(d[f"{c}_{lado}"], errors="coerce")
            x[f"{k}_con"] = pd.to_numeric(d[f"{c}_{otro}"], errors="coerce")
        g1, g2 = pd.to_numeric(d[f"goles_{lado}_1t"], errors="coerce"), pd.to_numeric(d[f"goles_{lado}_2t"], errors="coerce")
        x["goles_1t"], x["goles_2t"] = g1, g2
        filas.append(x)
    e = pd.concat(filas, ignore_index=True)
    e.loc[e.posesion_fav <= 0, ["posesion_fav", "posesion_con"]] = np.nan  # 0 = sin dato en api-football
    for k in ("remates", "corners", "pases"):  # 0 remates y 0 corners a la vez = stats vacias
        e.loc[(e.remates_fav == 0) & (e.corners_fav == 0) & (e.remates_con == 0), [f"{k}_fav", f"{k}_con"]] = np.nan
    e["resultado"] = np.select([e.goles_fav > e.goles_con, e.goles_fav == e.goles_con], ["G", "E"], "P")
    return e.sort_values("f")


def media(s: pd.Series):
    s = s.dropna()
    return (round(float(s.mean()), 2), int(len(s))) if len(s) >= MIN_STAT else (None, int(len(s)))


def etiquetas(r: dict, liga: dict) -> list[str]:
    """Rasgos donde el equipo se aparta de la media de su liga (>= 15 %, o >= 5 pts de posesion)."""
    t = []

    def rel(k):
        v, m = r.get(k), liga.get(k)
        return None if v is None or not m else v / m - 1

    pos = r.get("posesion_fav")
    if pos is not None:
        t.append("tiene la pelota (posesión alta)" if pos >= 55 else "juega sin la pelota (posesión baja)" if pos <= 45 else None)
    for k, si, no in (("remates_fav", "remata mucho", "remata poco"), ("remates_con", "le rematan mucho", "concede pocos remates"),
                      ("goles_fav", "hace muchos goles", "hace pocos goles"), ("goles_con", "le hacen muchos goles", "defensa sólida"),
                      ("corners_fav", "saca muchos córners", "saca pocos córners"), ("tarjetas_fav", "juega duro (muchas tarjetas)", "juega limpio (pocas tarjetas)")):
        x = rel(k)
        if x is not None and abs(x) >= 0.15:
            t.append(si if x > 0 else no)
    da, rm = r.get("dentro_area_fav"), r.get("remates_fav")
    if da is not None and rm:
        t.append("remata desde adentro del área" if da / rm >= 0.70 else "remata mucho de afuera" if da / rm <= 0.55 else None)
    pp, pt = r.get("pases_precisos_fav"), r.get("pases_fav")
    if pp is not None and pt:
        t.append("pase preciso (≥ 85 %)" if pp / pt >= 0.85 else "juego directo (precisión < 75 %)" if pp / pt < 0.75 else None)
    g1, g2 = r.get("goles_1t"), r.get("goles_2t")
    if g1 is not None and g2 is not None and g1 + g2 >= 1:
        t.append("mete más en el 2.º tiempo" if g2 >= 1.5 * g1 and g2 - g1 >= 0.4 else "arranca fuerte (más goles en el 1.er tiempo)" if g1 >= 1.5 * g2 and g1 - g2 >= 0.4 else None)
    return [x for x in t if x]


def ficha_equipo(g: pd.DataFrame) -> dict:
    u = g.tail(N_ULTIMOS)
    ligas = u.liga[~u.liga.str.contains(COPA, na=False)]  # la liga del equipo, no la copa que jugo
    r = dict(equipo=u.equipo.iloc[-1], liga=(ligas if len(ligas) else u.liga).mode().iloc[0], partidos=len(u),
             desde=u.f.iloc[0].strftime("%Y-%m-%d"), hasta=u.f.iloc[-1].strftime("%Y-%m-%d"))
    for k in STATS:
        for s in ("fav", "con"):
            r[f"{k}_{s}"], r[f"n_{k}"] = media(u[f"{k}_{s}"])
    r["goles_1t"], _ = media(u.goles_1t)
    r["goles_2t"], _ = media(u.goles_2t)
    for cond in ("local", "visitante"):
        c = u[u.condicion == cond]
        r[f"{cond}_partidos"] = len(c)
        r[f"{cond}_puntos_pp"] = round(float(((c.resultado == "G") * 3 + (c.resultado == "E")).mean()), 2) if len(c) else None
        r[f"{cond}_goles_fav"], _ = media(c.goles_fav) if len(c) >= MIN_STAT else (None, 0)
        r[f"{cond}_goles_con"], _ = media(c.goles_con) if len(c) >= MIN_STAT else (None, 0)
        r[f"{cond}_remates_fav"], _ = media(c.remates_fav) if len(c) >= MIN_STAT else (None, 0)
        r[f"{cond}_posesion"], _ = media(c.posesion_fav) if len(c) >= MIN_STAT else (None, 0)
    f5 = u.tail(5)
    for k in ("posesion", "pases", "remates", "goles"):  # como jugo en los ultimos 5 (minimo 3 con dato)
        x = f5[f"{k}_fav"].dropna()
        r[f"{k}_ult5"] = round(float(x.mean()), 1) if len(x) >= 3 else None
    r["forma_5"] = "".join(f5.resultado)
    r["forma_5_goles"] = f"{int(f5.goles_fav.sum())}-{int(f5.goles_con.sum())}"
    fo = u.formacion.dropna()
    r["formacion"] = fo.mode().iloc[0] if len(fo) else None
    r["formacion_veces"] = f"{int((fo == r['formacion']).sum())} de {len(fo)}" if len(fo) else ""
    return r


def texto(r: dict) -> str:
    def v(k, suf=""):
        return "s/d" if r.get(k) is None else f"{r[k]:g}{suf}"
    lin = [f"{r['equipo']} ({r['liga']}) · últimos {r['partidos']} partidos ({r['desde']} a {r['hasta']})",
           f"Estilo: {', '.join(r['etiquetas']) if r['etiquetas'] else 'sin rasgos marcados frente a su liga'}",
           f"Goles {v('goles_fav')} a favor / {v('goles_con')} en contra · remates {v('remates_fav')} / {v('remates_con')} · "
           f"al arco {v('al_arco_fav')} / {v('al_arco_con')}",
           f"Córners {v('corners_fav')} / {v('corners_con')} · tarjetas {v('tarjetas_fav')} · posesión {v('posesion_fav', ' %')} · "
           f"formación {r['formacion'] or 's/d'} {('(' + r['formacion_veces'] + ')') if r['formacion_veces'] else ''}",
           f"Local: {r['local_partidos']} PJ, {v('local_puntos_pp')} pts/PJ · Visitante: {r['visitante_partidos']} PJ, "
           f"{v('visitante_puntos_pp')} pts/PJ · Forma (últ. 5): {r['forma_5']} ({r['forma_5_goles']})",
           f"Últimos 5: posesión {v('posesion_ult5', ' %')} · pases {v('pases_ult5')} · remates {v('remates_ult5')} · goles {v('goles_ult5')}"]
    if r["faltan"]:
        lin.append(f"Faltan datos de: {', '.join(r['faltan'])}")
    return "\n".join(lin)


def main():
    csv = sys.argv[1]
    sal = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
    d = pd.read_csv(csv, low_memory=False)
    d["f"] = pd.to_datetime(d.fecha, utc=True, errors="coerce")
    hasta = d.loc[d.estado.isin(["FT", "AET", "PEN"]), "f"].max()
    d = d[d.estado.isin(["FT", "AET", "PEN"]) & (d.f > hasta - pd.Timedelta(days=365))]
    e = por_equipo(d)
    fichas, pocos = [], []
    for _, g in e.groupby("equipo"):
        if len(g) < MIN_PARTIDOS:
            pocos.append(g.equipo.iloc[0])
            continue
        fichas.append(ficha_equipo(g))
    F = pd.DataFrame(fichas)
    cols_liga = [c for c in F.columns if c.endswith(("_fav", "_con")) and not c.startswith(("local_", "visitante_"))]
    medias_liga = F.groupby("liga")[cols_liga].mean().to_dict("index")
    clave = {"remates": "remates_fav", "corners": "corners_fav", "tarjetas": "tarjetas_fav", "posesión": "posesion_fav",
             "pases": "pases_fav", "xG": "xg_fav", "formación": "formacion"}
    out = []
    for r in F.to_dict("records"):
        r = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in r.items()}
        r["etiquetas"] = etiquetas(r, medias_liga.get(r["liga"], {}))
        r["faltan"] = [n for n, k in clave.items() if r.get(k) is None]
        r["completa"] = not {"remates", "corners", "tarjetas", "posesión"} & set(r["faltan"])
        r["ficha"] = texto(r)
        out.append(r)
    os.makedirs(sal, exist_ok=True)
    pd.DataFrame(out).drop(columns=["ficha"]).assign(etiquetas=lambda x: x.etiquetas.str.join("; "),
                                                     faltan=lambda x: x.faltan.str.join("; ")) \
        .to_csv(os.path.join(sal, "fichas_estilo.csv"), index=False)
    json.dump(out, open(os.path.join(sal, "fichas_estilo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    falt = pd.Series([x for r in out for x in r["faltan"]]).value_counts().to_dict()
    cob = dict(datos_hasta=hasta.strftime("%Y-%m-%d"), equipos_en_ventana=int(e.equipo.nunique()),
               con_ficha=len(out), completas=sum(r["completa"] for r in out),
               sin_ficha_menos_de_5_partidos=len(pocos), falta_por_dato=falt,
               ligas_con_fichas_incompletas=pd.Series([r["liga"] for r in out if not r["completa"]]).value_counts().head(25).to_dict())
    json.dump(cob, open(os.path.join(sal, "cobertura.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(cob, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
