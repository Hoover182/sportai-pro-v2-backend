"""Tests de puntos por equipo (PREREGISTRO_puntos_equipo.md) y Platt de sueltos (PREREGISTRO_sueltos_platt.md)."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "backtest_nba"))
import bt_puntos_equipo as PE  # noqa: E402
import bt_sueltos_platt as PL  # noqa: E402


def test_prob_puntos_equipo_es_normal_con_k():
    d = pd.DataFrame(dict(linea=[110.5], mu=[110.5], sigma=[10.0]))
    assert PE.prob(d, 1.0)[0] == pytest.approx(0.5)
    d2 = pd.DataFrame(dict(linea=[100.5], mu=[110.5], sigma=[10.0]))
    assert PE.prob(d2, 2.0)[0] < PE.prob(d2, 1.0)[0]  # k mas grande -> menos confianza


def test_evaluar_puntos_equipo_sintetico():
    rng = np.random.default_rng(1)
    n = 800
    mu = rng.uniform(100, 125, n)
    linea = np.floor(mu + rng.normal(0, 3, n)) + 0.5
    real = rng.normal(mu, 11)
    ev = pd.DataFrame(dict(game_id=np.arange(n) // 2, fecha=["2026-12-17"] * n, lado="local", mu=mu, sigma=11.0,
                           linea=linea, real=real, over=(real > linea).astype(int)))
    r = PE.evaluar(ev, 1.0, 0.5)
    assert r["partidos"] == n // 2 and r["fechas"] == 1
    for k in ("C0", "C1", "C2", "C3", "pasa"):
        assert k in r


def test_platt_identidad():
    p = np.array([0.2, 0.5, 0.8])
    assert PL.platt(p, 0.0, 1.0) == pytest.approx(p)


def test_platt_recupera_parametros_conocidos():
    rng = np.random.default_rng(2)
    p = rng.uniform(0.05, 0.95, 40000)
    verdad = PL.platt(p, -0.2, 0.6)
    y = (rng.uniform(size=p.size) < verdad).astype(int)
    a, b = PL.ajustar_platt(p, y)
    assert a == pytest.approx(-0.2, abs=0.05)
    assert b == pytest.approx(0.6, abs=0.05)


def test_platt_recorta_extremos():
    assert np.isfinite(PL.platt(np.array([0.0, 1.0]), 0.1, 0.9)).all()
