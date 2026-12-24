"""Plantillas fijas del canal (Plan de SportAI Picks, etapa 0). Leen SOLO de registro_picks.csv.

  python plantillas.py dia <AAAA-MM-DD>              -> post de picks del dia (o "Hoy no hay pick con valor")
  python plantillas.py resumen <desde> <hasta>       -> resumen del domingo (aciertos, fallos, anulados, unidades, ROI, CLV)

Solo arma el texto: no publica nada. Publicar en Telegram o TikTok necesita el si de Hoover.
"""
import os, sys
import pandas as pd

AQUI = os.path.dirname(os.path.abspath(__file__))
PIE = "Probabilidades, no garantías. Solo mayores de 18. Juega con responsabilidad."


def cargar():
    return pd.read_csv(os.path.join(AQUI, "registro_picks.csv"))


def fmt_pct(x):
    return "s/d" if pd.isna(x) else f"{float(x):.0f} %"


def dia(fecha):
    d = cargar()
    # picks retirados a mano (nota "RETIRADO", p. ej. corners del 24/12): fuera del post, tambien su copia de las pruebas
    ret = d[d.nota.fillna("").str.contains("RETIRADO")]
    fuera = set(zip(ret.fecha, ret.partido))
    d = d[(d.fecha == fecha) & d.recomendada.astype(bool) & ~d.nota.fillna("").str.contains("RETIRADO")]
    d = d[[(f, p) not in fuera for f, p in zip(d.fecha, d.partido)]]
    dd = pd.Timestamp(fecha).strftime("%d/%m")
    if d.empty:
        return f"⚽ PICKS SportAI | {dd}\n\nHoy no hay pick con valor: nada pasó todos los filtros.\n\n{PIE}"
    lin = [f"⚽ PICKS SportAI | {dd}", ""]
    for i, r in enumerate(d.itertuples(), 1):
        lin.append(f"{i}. {r.partido} · {r.pick} · cuota {r.cuota_tomada:.2f} · modelo {fmt_pct(r.prob_modelo)} · {r.stake_u:g} u")
    mejor = d.assign(ev=d.cuota_tomada * pd.to_numeric(d.prob_modelo, errors="coerce") / 100).sort_values("ev").iloc[-1]
    lin += ["", f"⭐ YO RECOMIENDO: {mejor.pick} ({mejor.partido}) a {mejor.cuota_tomada:.2f} en {mejor.casa} (captura)",
            "Por qué: [una línea con el dato que lo explica]", "", PIE]
    return "\n".join(lin)


def resumen(desde, hasta):
    d = cargar()
    d = d[(d.fecha >= desde) & (d.fecha <= hasta) & d.publicado.astype(bool) & d.cuota_tomada.notna()]
    con = d[d.resultado.notna()]
    g, p = int((con.resultado == 1).sum()), int((con.resultado == 0).sum())
    pend = len(d) - len(con)
    u = con.ganancia_u.sum()
    stake = con.stake_u.sum()
    roi = 100 * u / stake if stake else float("nan")
    clv = d.clv_pct.dropna()
    a, b = pd.Timestamp(desde).strftime("%d/%m"), pd.Timestamp(hasta).strftime("%d/%m")
    t = [f"📊 RESUMEN SportAI | {a} al {b}", "",
         f"Picks: {len(d)} · ganados {g} · perdidos {p} · pendientes/anulados {pend}",
         f"Unidades: {u:+.2f} u · ROI {roi:+.1f} %",
         f"Contra el cierre de Pinnacle: {'s/d' if clv.empty else f'{clv.mean():+.1f} % en promedio ({len(clv)} picks medidos)'}",
         "", "Todos los picks quedan en el registro, ganados y perdidos.", "", PIE]
    return "\n".join(t)


if __name__ == "__main__":
    if sys.argv[1] == "dia":
        print(dia(sys.argv[2]))
    else:
        print(resumen(sys.argv[2], sys.argv[3]))
