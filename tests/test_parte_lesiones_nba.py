import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import parte_lesiones_nba as P  # noqa: E402


def test_nba_parte_linea_con_cruce_y_equipo():
    f = P.leer_linea("                CLE@WAS          Cleveland  Cavaliers                      Austin,  Zack                              Out                  G League  - Two-Way")
    assert f == [dict(jugador="Zack Austin", estado="Out", motivo_corto="G League - Two-Way")]


def test_nba_parte_nombre_partido_y_sufijo():
    assert P.leer_linea("            Wagner,   Franz                            Out                  Injury/Illness- LeftAnkle  Sprain")[0]["jugador"] == "Franz Wagner"
    assert P.leer_linea("            Udeh  Jr.,  Ernest                     Questionable     G League")[0]["jugador"] == "Ernest Udeh Jr."


def test_nba_parte_sin_estado_no_es_jugador():
    assert P.leer_linea("                                                   Injury/Illness- Right Partiallytorn") == []
    assert P.leer_linea("12/25/2026   02:30 (ET)   MIA@BOS   Miami Heat      NOT  YETSUBMITTED") == []
