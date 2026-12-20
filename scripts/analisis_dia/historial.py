"""Historial de picks ganados y perdidos, por mercado (regla de Hoover, 18/12/2026).

Se usa en cada analisis de probabilidades como una herramienta mas: dice que mercados
nos vienen acertando o fallando y si el modelo prometio de mas. Con tan pocos picks
es una ALERTA, no una correccion: no mueve probabilidades.

Uso:
  python historial.py                       # tabla por mercado
  python historial.py goles_mas equipo_marca  # solo esos mercados (para los candidatos del dia)

Los picks nuevos se agregan a historial_picks.csv con resultado vacio y se completan despues
(1 = acierto, 0 = fallo).

Picks de Hoover (20/12, "Si, armalo"): columna autor = sistema | hoover. El filtro F7 del barrido y la tabla
por mercado usan SOLO los del sistema. Comparacion lado a lado:
  python historial.py comparar
  python historial.py agregar hoover 2026-12-21 "Local-Visitante" ganador_1x2 "Local gana" 1.85 [resultado]
Recomendadas del sistema EN PRUEBA hasta 50 con resultado: hasta entonces, poca plata o solo anotadas.
"""
import csv
import os
import sys
from collections import defaultdict

RUTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "historial_picks.csv")
MIN_N = 5          # por debajo, solo se informa
ALERTA_PUNTOS = 15  # acierto real por debajo de lo prometido por mas de esto -> alerta


PRUEBA_N = 50


def cargar(ruta=RUTA, autor="sistema"):
    """Filas del autor pedido (None = todas). Filas viejas sin autor cuentan como sistema."""
    with open(ruta, encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    return [r for r in filas if autor is None or (r.get("autor") or "sistema") == autor]


def estado_prueba(ruta=RUTA):
    """(n, ok, texto) de las recomendadas del sistema con resultado."""
    rec = [r for r in cargar(ruta) if r["recomendada"] == "si" and r["resultado"] != ""]
    n, ok = len(rec), sum(int(float(r["resultado"])) for r in rec)
    if n >= PRUEBA_N:
        return n, ok, f"Recomendadas: {ok} de {n} ({100*ok/n:.0f} %). Prueba de {PRUEBA_N} cumplida."
    return n, ok, (f"EN PRUEBA: van {n} de {PRUEBA_N} recomendadas ({ok} acertadas). Hasta llegar a {PRUEBA_N}, "
                   f"jugar con muy poca plata o solo anotarlas.")


def _lado(filas):
    n = ok = cc = 0
    u = 0.0
    for r in filas:
        if r["resultado"] == "":
            continue
        res = int(float(r["resultado"]))
        n += 1; ok += res
        if r["cuota"]:
            cc += 1; u += (float(r["cuota"]) - 1) if res else -1
    return n, ok, cc, u


def comparar():
    todas = cargar(autor=None)
    sis = [r for r in todas if (r.get("autor") or "sistema") == "sistema"]
    hoo = [r for r in todas if r.get("autor") == "hoover"]
    sis_rec = [r for r in sis if r["recomendada"] == "si"]
    print(f"{'':24} {'SISTEMA (todos)':>22} {'SISTEMA (recomendadas)':>24} {'HOOVER':>22}")
    def fmt(t):
        n, ok, cc, u = t
        if not n:
            return "-"
        roi = f"ROI {100*u/cc:+.0f}%({cc})" if cc else "sin cuota"
        return f"{ok}/{n} {100*ok/n:.0f}% {roi}"
    for m in sorted({r["mercado"] for r in todas}):
        f = lambda L: [r for r in L if r["mercado"] == m]  # noqa: E731
        print(f"{m:24} {fmt(_lado(f(sis))):>22} {fmt(_lado(f(sis_rec))):>24} {fmt(_lado(f(hoo))):>22}")
    print(f"{'TOTAL':24} {fmt(_lado(sis)):>22} {fmt(_lado(sis_rec)):>24} {fmt(_lado(hoo)):>22}")
    print("\n" + estado_prueba()[2])


def agregar(autor, fecha, partido, mercado, pick, cuota="", resultado=""):
    with open(RUTA, encoding="utf-8") as f:
        campos = next(csv.reader(f))
    fila = {c: "" for c in campos}
    fila.update(fecha=fecha, origen=autor, partido=partido, mercado=mercado, pick=pick, cuota=cuota,
                recomendada="no", resultado=resultado, autor=autor)
    with open(RUTA, "a", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=campos).writerow(fila)
    print("agregado:", fila)


def resumen(filas):
    g = defaultdict(lambda: {"n": 0, "ok": 0, "probs": [], "pend": 0, "u": 0.0, "con_cuota": 0})
    for r in filas:
        m = g[r["mercado"]]
        if r["resultado"] == "":
            m["pend"] += 1
            continue
        res = int(float(r["resultado"]))
        m["n"] += 1
        m["ok"] += res
        p = r["prob_modelo"] or r["prob_mercado"]
        if p:
            m["probs"].append(float(p))
        if r["cuota"]:
            m["con_cuota"] += 1
            m["u"] += (float(r["cuota"]) - 1) if res else -1
    return g


def lectura(m):
    if m["n"] == 0:
        return "sin resultados"
    real = 100 * m["ok"] / m["n"]
    if not m["probs"]:
        return f"{real:.0f} % de acierto, sin prob anotada; muestra chica" if m["n"] < MIN_N else f"{real:.0f} % de acierto, sin prob anotada"
    prom = sum(m["probs"]) / len(m["probs"])
    dif = real - prom
    if m["n"] < MIN_N:
        return f"muestra chica ({m['n']}): {'va bien' if dif >= 0 else 'viene flojo'}, no concluye"
    if dif <= -ALERTA_PUNTOS:
        return f"ALERTA: el modelo prometio de mas ({dif:+.0f} pts)"
    if dif >= 0:
        return "va bien"
    return f"algo por debajo ({dif:+.0f} pts)"


def main(argv):
    if len(argv) > 1 and argv[1] == "comparar":
        return comparar()
    if len(argv) > 1 and argv[1] == "agregar":
        return agregar(*argv[2:])
    filas = cargar()
    g = resumen(filas)
    pedidos = argv[1:] or sorted(g, key=lambda k: -g[k]["n"])
    print(f"{'mercado':22} {'n':>3} {'ok':>3} {'real%':>6} {'prom%':>6} {'u':>6} pend  lectura")
    for k in pedidos:
        m = g.get(k)
        if m is None:
            print(f"{k:22} sin historial")
            continue
        real = f"{100*m['ok']/m['n']:.0f}" if m["n"] else "-"
        prom = f"{sum(m['probs'])/len(m['probs']):.0f}" if m["probs"] else "-"
        u = f"{m['u']:+.2f}" if m["con_cuota"] else "-"
        print(f"{k:22} {m['n']:>3} {m['ok']:>3} {real:>6} {prom:>6} {u:>6} {m['pend']:>4}  {lectura(m)}")
    n = sum(m["n"] for m in g.values())
    ok = sum(m["ok"] for m in g.values())
    probs = [p for m in g.values() for p in m["probs"]]
    print(f"\nTotal: {ok} de {n} ({100*ok/n:.0f} %); prob prometida media {sum(probs)/len(probs):.0f} % "
          f"(solo picks con prob anotada). Es alerta, no correccion.")
    print(estado_prueba()[2])


if __name__ == "__main__":
    main(sys.argv)
