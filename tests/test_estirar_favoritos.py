"""Estiramiento de favoritos del 1X2 (PREREGISTRO_sesgos_vs_mercado.md, parte A;
aplicado por decision del usuario el 28/11/2026 y revertido el 01/12/2026)."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app", "services"))
import simulator as S  # noqa: E402


def sim(gamma, elo=True):
    viejo = S.GAMMA_1X2
    S.GAMMA_1X2 = gamma
    try:
        np.random.seed(7)
        kw = dict(elo_local=1800, elo_visitante=1550, peso_elo=0.4) if elo else {}
        return S.simular_partido_futbol(2.1, 0.7, 1.0, 1.0, 5.0, 4.0, 4.0, 5.0, 3.5, 14.0, 10.0,
                                        k_corners_a=10, k_corners_b=10, k_tarjetas=10, **kw)
    finally:
        S.GAMMA_1X2 = viejo


class EstirarFavoritos(unittest.TestCase):
    def test_apagado(self):
        self.assertEqual(S.GAMMA_1X2, 1.0)

    def test_formula_y_suma(self):
        for elo in (True, False):
            a, b = sim(1.0, elo), sim(1.3, elo)
            q = np.array([a["prob_local"], a["prob_empate"], a["prob_visitante"]]) ** 1.3
            q = q / q.sum()
            self.assertTrue(np.allclose(q, [b["prob_local"], b["prob_empate"], b["prob_visitante"]], atol=1e-12))
            self.assertGreater(b["prob_local"], a["prob_local"])      # el favorito sube
            self.assertAlmostEqual(b["prob_1x"], b["prob_local"] + b["prob_empate"], places=12)

    def test_handicaps_coherentes_con_el_1x2(self):
        b = sim(1.3)
        for lin in ("m1", "p1", "m2", "p2", "m3", "p3"):
            tot = b[f"prob_hcp_local_{lin}"] + b[f"prob_hcp_empate_{lin}"] + b[f"prob_hcp_visit_{lin}"]
            self.assertAlmostEqual(tot, 1.0, places=9)

    def test_resto_de_mercados_igual(self):
        a, b = sim(1.0), sim(1.3)
        for k in ("goles_ou", "corners_ou", "tarjetas_ou", "prob_ambos_marcan", "goles_local_proj"):
            self.assertEqual(str(a.get(k)), str(b.get(k)), k)


if __name__ == "__main__":
    unittest.main()
