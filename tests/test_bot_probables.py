import csv
from datetime import datetime

from bot_telegram import probables as Q

COLS = ["hora", "liga", "partido", "fixture_id", "apuesta", "grupo", "p_pick", "cuota_betano", "copa"]


def _csv(tmp_path, filas, fecha="2026-12-28"):
    d = tmp_path / fecha / "manana"; d.mkdir(parents=True)
    with open(d / "picks_probables.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, COLS); w.writeheader(); w.writerows(filas)
    return str(d / "picks_probables.csv")


F = [
    dict(hora="15:45", liga="Primeira", partido="FC Porto - Nacional", fixture_id=1, apuesta="Goles del partido: menos de 4.5", grupo="goles_ou|total|under", p_pick=0.88, cuota_betano=1.44, copa="False"),
    dict(hora="15:45", liga="Primeira", partido="FC Porto - Nacional", fixture_id=1, apuesta="Goles de FC Porto: menos de 4.5", grupo="goles_ou|equipo|under", p_pick=0.94, cuota_betano=1.20, copa="False"),
    dict(hora="13:00", liga="Egipto", partido="Al Ahly - Al Ittihad", fixture_id=2, apuesta="Goles del partido: mas de 1.5", grupo="goles_ou|total|over", p_pick=0.80, cuota_betano=1.30, copa="False"),
    dict(hora="13:00", liga="Egipto", partido="Al Ahly - Al Ittihad", fixture_id=2, apuesta="Corners del partido: mas de 7.5", grupo="corners_ou|total|over", p_pick=0.95, cuota_betano=1.40, copa="False"),
    dict(hora="08:00", liga="Saudi", partido="Temprano - Otro", fixture_id=3, apuesta="Goles del partido: mas de 0.5", grupo="goles_ou|total|over", p_pick=0.97, cuota_betano=1.30, copa="False"),
    dict(hora="18:00", liga="Copa", partido="Copa A - Copa B", fixture_id=4, apuesta="Goles del partido: mas de 1.5", grupo="goles_ou|total|over", p_pick=0.90, cuota_betano=1.35, copa="True"),
]


def test_hoy_reglas(tmp_path):
    filas, fecha = Q.leer(_csv(tmp_path, F))
    sel = Q.mas_probables(filas, datetime(2026, 12, 28, 10, 0, tzinfo=Q.BOGOTA))
    assert fecha == "2026-12-28"
    assert [r["apuesta"] for r in sel] == ["Goles del partido: menos de 4.5", "Goles del partido: mas de 1.5"]  # sin cuota<1,25, corners, copa ni empezados


def test_texto_partido(tmp_path):
    filas, _ = Q.leer(_csv(tmp_path, F))
    t = Q.texto_partido("¿Porto vs Nacional?", filas)
    assert "FC Porto - Nacional" in t and "88 %" in t and "1,20" not in t
    assert Q.texto_partido("Barcelona Real Madrid", filas) is None


def test_historial_real(tmp_path):
    p = tmp_path / "historial_picks.csv"
    p.write_text("partido,pick,cuota,recomendada,resultado,nota\nA-B,Mas de 1.5,1.4,si,1,\nC-D,Mas de 8.5 corners,1.8,si,0,\nE-F,La mia: x,2,si,1,\nG-H,y,1.5,si,,RETIRADO\nI-J,z,1.3,no,,\n", encoding="utf-8")
    h = Q.historial_real(str(p))
    assert [r["resultado"] for r in h] == ["1", "-1", ""]
