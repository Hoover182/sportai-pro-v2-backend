"""Calibracion por (grupo, rango) del barrido (PREREGISTRO_calibracion_rango.md)."""
import os, sys, unittest
from unittest import mock
import numpy as np

AD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "analisis_dia")
sys.path.insert(0, AD)
with mock.patch.object(sys, "argv", ["barrido.py", "x", "y"]):
    import barrido  # noqa: E402
import bt_calibracion_rango as B  # noqa: E402

CAL = {"m3": {"g|total|over#80-90": -0.5}, "m3_grupo": {"g|total|over": 0.2}, "m3_global": -0.1}


class TestCalibrarRango(unittest.TestCase):
    def test_usa_bin_si_existe(self):
        p = barrido.calibrar_rango(0.85, "g|total|over", CAL)
        self.assertAlmostEqual(p, 1 / (1 + np.exp(-(np.log(0.85 / 0.15) - 0.5))), places=6)
        self.assertLess(p, 0.85)

    def test_cae_al_grupo_y_al_global(self):
        self.assertGreater(barrido.calibrar_rango(0.65, "g|total|over", CAL), 0.65)
        self.assertLess(barrido.calibrar_rango(0.65, "otro|total|", CAL), 0.65)

    def test_bordes_de_rango(self):
        self.assertEqual(B.rango(np.array([0.59, 0.6, 0.7, 0.8, 0.9, 0.97])).tolist(), ["<60", "60-70", "70-80", "80-90", ">=90", ">=90"])

    def test_corr_logit_iguala_media(self):
        y = np.array([1, 1, 0, 1, 0, 1, 1, 1.0]); p = np.full(8, 0.6)
        o = B.corr_logit(y, p)
        self.assertAlmostEqual(float(B.ex(B.lg(p) + o).mean()), y.mean(), places=5)


if __name__ == "__main__":
    unittest.main()
