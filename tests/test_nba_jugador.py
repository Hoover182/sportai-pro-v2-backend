import numpy as np
import pandas as pd

from app.services import nba_jugador as J


def _u10(pts, minutos=None):
    n = len(pts)
    return pd.DataFrame({"minutos": minutos or [30.0] * n, "pts": pts, "reb": [5] * n, "ast": [3] * n})


def test_prob_over_es_la_normal():
    assert abs(J.prob_over(20, 5, 20) - 0.5) < 1e-12
    assert abs(J.prob_over(20, 5, 25) - 0.158655) < 1e-5


def test_desvio_minimo_uno():
    assert J.normalizar_std(0.2) == 1.0
    assert J.normalizar_std(float("nan")) == 1.0


def test_minutos_ponderados_el_nuevo_pesa_mas():
    m = J.predecir_minutos(np.array([40] + [20] * 9))
    assert abs(m - (40 * 10 + 20 * 45) / 55) < 1e-9


def test_tendencia():
    assert J.detectar_tendencia(np.array([30, 30, 30] + [20] * 7)) == 1.08
    assert J.detectar_tendencia(np.array([10, 10, 10] + [20] * 7)) == 0.92
    assert J.detectar_tendencia(np.array([20] * 10)) == 1.0


def test_m0_y_m2():
    u = _u10([20] * 10)
    assert J.proyectar(u, "PTS", "M0") == (20.0, 1.0)
    media, std = J.proyectar(u, "PTS", "M2")
    assert abs(media - 20) < 1e-9 and std == 1.0
    media, _ = J.proyectar(u, "PRA", "M2")
    assert abs(media - 28) < 1e-9


def test_m2_tendencia_hot():
    u = _u10([30, 30, 30] + [20] * 7)
    media10 = 23.0
    pred = 230 / 300 * 30 * 1.08
    media, _ = J.proyectar(u, "PTS", "M2")
    assert abs(media - (pred + media10) / 2) < 1e-9


def test_ultimos_jugados_no_ve_el_futuro():
    df = pd.DataFrame({"fecha": pd.to_datetime(["2025-01-01", "2025-01-03", "2025-01-05"]), "pts": [1, 2, 3]})
    u = J.ultimos_jugados(df, "2025-01-05")
    assert list(u["pts"]) == [2, 1]


def test_cal_usa_desvio_calibrado():
    u = _u10([20] * 10)
    media, std = J.proyectar(u, "PRA", "CAL")
    assert abs(media - 28) < 1e-9
    assert abs(std - J.CALIBRACION_A["PRA"] * 28 ** 0.5) < 1e-9
