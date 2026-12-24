"""Cierres de los mercados que el cron NO guarda (corners, tarjetas, remates, goles por equipo, handicap, jugadores),
para medirlos despues contra Pinnacle (pedido de Hoover 20/12). Reusa cuotas_cierre.py del analista con otra lista
de mercados y guarda aparte, en analisis_probabilidades/cierres_extra/AAAA-MM-DD.csv.gz (no toca el repo ni main).
api-football borra las cuotas ~7 dias despues: correrlo al menos una vez por semana (la vuelta diaria lo corre).

Uso: python cierres_extra.py [AAAA-MM-DD ...]   (sin fechas: los ultimos 3 dias, UTC)
"""
import datetime as dt
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
ANALISTA = os.path.join(AQUI, "..", "analista-finde")
if not os.environ.get("APIFOOTBALL_KEY"):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
        os.environ["APIFOOTBALL_KEY"] = winreg.QueryValueEx(k, "APIFOOTBALL_KEY")[0]
os.chdir(ANALISTA)          # cuotas_cierre usa rutas relativas al analista (CSV de partidos seguidos)
sys.path.insert(0, ANALISTA)
import cuotas_cierre as C  # noqa: E402

EXTRA = re.compile(r"Corner|Card|Shot|Player|^Total - (Home|Away)$|^Asian Handicap$|^Home/Away$", re.I)
PRIMER_T = re.compile(r"First Half|1st Half|Second Half|2nd Half", re.I)


class Extra(set):
    def __contains__(self, nombre):
        return bool(EXTRA.search(nombre)) and not PRIMER_T.search(nombre)


C.MERCADOS = Extra()
C.CARPETA = os.path.join(AQUI, "cierres_extra")
C.COMPLETOS = os.path.join(C.CARPETA, "completos")
C.EXTRA_DIR = os.path.join(C.CARPETA, "_extra_del_cron")   # el cron nuevo separa otra tabla: aca no se usa, que no toque el repo
C.REGISTRO = os.path.join(C.CARPETA, "no_existe.csv")   # sin json completos

if __name__ == "__main__":
    hoy = dt.datetime.now(dt.timezone.utc).date()
    C.main(sys.argv[1:] or [(hoy - dt.timedelta(days=d)).isoformat() for d in (3, 2, 1)])
