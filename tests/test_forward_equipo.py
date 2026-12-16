"""Tests de la prueba hacia adelante de equipo NBA (lineas sinteticas, sin red)."""
import os
import sys

import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts", "backtest_nba"))
import forward_equipo as F  # noqa: E402


def _ev(local="Boston Celtics", visit="Washington Wizards", t="2026-12-17T00:10:00Z", snap="2026-12-16T20:00:00+00:00"):
    base = dict(fecha_snapshot=snap, event_id="e1", commence_time=t, local=local, visitante=visit, last_update="x")
    filas = []
    for casa, (cl, cv), (hp, hc1, hc2), (tp, o, u) in (
            ("a", (1.25, 4.0), (-11.5, 1.9, 1.9), (225.5, 1.9, 1.9)),
            ("b", (1.25, 4.0), (-11.5, 1.95, 1.85), (225.5, 1.85, 1.95)),
            ("c", (1.30, 3.6), (-10.5, 1.9, 1.9), (226.5, 1.9, 1.9))):
        filas += [dict(base, casa=casa, mercado="ganador", lado=local, linea=None, cuota=cl),
                  dict(base, casa=casa, mercado="ganador", lado=visit, linea=None, cuota=cv),
                  dict(base, casa=casa, mercado="handicap", lado=local, linea=hp, cuota=hc1),
                  dict(base, casa=casa, mercado="handicap", lado=visit, linea=-hp, cuota=hc2),
                  dict(base, casa=casa, mercado="total", lado="Over", linea=tp, cuota=o),
                  dict(base, casa=casa, mercado="total", lado="Under", linea=tp, cuota=u)]
    return pd.DataFrame(filas)


def test_mercado_partido_linea_principal_y_devig():
    m = F.mercado_partido(_ev())
    assert m["ganador"]["casas"] == 3
    assert m["ganador"]["p_mkt"] == pytest.approx(0.7619, abs=1e-3)  # mediana de 0.7619, 0.7619, 0.7347
    assert m["handicap"]["linea"] == 11.5 and m["handicap"]["casas"] == 2  # local -11.5 -> margen > 11.5
    assert m["total"]["linea"] == 225.5 and m["total"]["casas"] == 2


def test_ultimo_snapshot_se_queda_con_el_mas_cercano():
    o = pd.concat([_ev(snap="2026-12-15T20:00:00+00:00"), _ev()])
    assert set(F.ultimo_snapshot(o).fecha_snapshot) == {"2026-12-16T20:00:00+00:00"}


def test_apodo_cruza_clippers_y_blazers():
    assert F.apodo("LA Clippers") == F.apodo("Los Angeles Clippers")
    assert F.apodo("Portland Trail Blazers") == "blazers"
