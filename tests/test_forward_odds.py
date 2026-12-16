"""Tests de la prueba hacia adelante NBA: indice de nombres y linea principal (anexo 16/12)."""
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "backtest_nba"))
import forward_odds as F  # noqa: E402


def test_normalizar_quita_tildes_puntos_y_sufijos():
    assert F.normalizar("Nikola Jokić") == "nikola jokic"
    assert F.normalizar("Jaren Jackson Jr.") == "jaren jackson"
    assert F.normalizar("De'Aaron Fox") == "deaaron fox"


def test_linea_principal_elige_la_de_mas_casas_y_desempata_por_cercania_a_medio():
    d = pd.DataFrame([
        dict(fecha="2026-12-13", jugador="A", mercado="PRA", linea=30.5, casas=5, p_mkt=0.52),
        dict(fecha="2026-12-13", jugador="A", mercado="PRA", linea=27.5, casas=1, p_mkt=0.50),
        dict(fecha="2026-12-13", jugador="B", mercado="PRA", linea=20.5, casas=2, p_mkt=0.60),
        dict(fecha="2026-12-13", jugador="B", mercado="PRA", linea=21.5, casas=2, p_mkt=0.48),
        dict(fecha="2026-12-13", jugador="B", mercado="P+A", linea=15.5, casas=1, p_mkt=0.70),
    ])
    p = F.linea_principal(d).set_index(["jugador", "mercado"]).linea
    assert p[("A", "PRA")] == 30.5
    assert p[("B", "PRA")] == 21.5
    assert p[("B", "P+A")] == 15.5
    assert len(p) == 3
