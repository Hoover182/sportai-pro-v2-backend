"""Tests de la binomial negativa para PTS/REB/AST/P+R (PREREGISTRO_sueltos_nb.md)."""
import os
import sys

import numpy as np
import pytest
from scipy.stats import nbinom, poisson

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "backtest_nba"))
import bt_sueltos_nb as NB  # noqa: E402


def test_phi_uno_es_poisson():
    p = NB.p_over_nb([10.0], 1.0, [9.5])
    assert p[0] == pytest.approx(poisson.sf(9, 10.0))


def test_media_y_varianza_de_la_nb():
    mu, phi = 12.0, 4.0
    n, p = mu / (phi - 1.0), 1.0 / phi
    assert nbinom.mean(n, p) == pytest.approx(mu)
    assert nbinom.var(n, p) == pytest.approx(phi * mu)


def test_over_cuenta_desde_el_entero_siguiente_a_la_linea():
    # linea 9.5 -> over = X >= 10 ; linea 10 (entera) se trata igual que 10.x: over = X >= 11
    p95 = NB.p_over_nb([10.0], 3.0, [9.5])[0]
    p10 = NB.p_over_nb([10.0], 3.0, [10.0])[0]
    assert p95 > p10


def test_sesgo_mediana_debajo_de_la_media():
    # con linea = media - 0.5 la normal da > 0.5, la NB sesgada debe dar menos que la normal
    from scipy.stats import norm
    mu, phi = 20.0, 6.0
    p_nb = NB.p_over_nb([mu], phi, [19.5])[0]
    p_norm = norm.sf(19.5, mu, np.sqrt(phi * mu))
    assert p_nb < p_norm


def test_media_cero_no_rompe():
    p = NB.p_over_nb([0.0], 5.0, [0.5])
    assert 0.0 <= p[0] < 0.01


def test_criterios_con_datos_sinteticos():
    import pandas as pd
    rng = np.random.default_rng(0)
    n = 4000
    media = rng.uniform(5, 25, n)
    linea = np.floor(media) + 0.5
    real = rng.poisson(media)
    ev = pd.DataFrame(dict(fecha=["2026-12-17"] * n, game_id=np.arange(n) // 20, mercado="PTS", linea=linea,
                           over=(real > linea).astype(int), media=media, std10=np.sqrt(media)))
    r = NB.evaluar(ev, {"c": 1.0, "phi": 1.0}, float(ev.over.mean()), "PTS")
    for k in ("C0", "C1", "C2", "C3", "C4", "pasa", "brier_CAL_normal"):
        assert k in r
    assert r["n"] == n and r["fechas"] == 1
