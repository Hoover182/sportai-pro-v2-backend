import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest

AQUI = os.path.join(os.path.dirname(__file__), "..", "scripts", "backtest_nba")
sys.path.insert(0, AQUI)

import bt_reciente_jugador as R  # noqa: E402
import bt_sim_ritmo as S  # noqa: E402


def test_posesiones_formula():
    assert S.posesiones(88, 10, 14, 25) == pytest.approx(88 - 10 + 14 + 0.44 * 25)


def test_simular_simetrico_da_mitad():
    rng = np.random.default_rng(1)
    z = tuple(rng.standard_normal(200000) for _ in range(3))
    f = SimpleNamespace(ritmo=100.0, sd_ritmo=4.0, e_l=1.12, e_v=1.12)
    # localia +0,75 / -0,75: la linea del local un punto y medio arriba de la media deja ~0,5 si sumamos 0,75
    p = S.simular(f, 1.5, dict(total=224.0, pts_l=112.75, pts_v=111.25), z)
    assert p["total"] == pytest.approx(0.5, abs=0.01)
    assert p["pts_l"] == pytest.approx(0.5, abs=0.01)
    assert p["pts_v"] == pytest.approx(0.5, abs=0.01)
    assert p["ganador"] > 0.5


def test_consenso_solo_cuenta_coincidencias():
    p_mod = np.array([0.7, 0.7, 0.3, 0.5])
    p_sim = np.array([0.6, 0.4, 0.2, 0.9])
    y = np.array([1, 0, 0, 1])
    r = S.consenso(p_mod, p_sim, y, np.array(["a", "b", "c", "d"]))
    assert r["picks_modelo"] == 3
    assert r["picks_consenso"] == 2
    assert r["acierto_consenso"] == 1.0


def test_media_dec_pesos():
    previos = np.array([10.0, 20.0])  # 20 es el mas reciente
    assert R.media_dec(previos, 1.0) == pytest.approx((20 + 0.5 * 10) / 1.5)
    assert R.media_dec(np.arange(100, dtype=float), 1e9) == pytest.approx(np.arange(60, 100).mean())
