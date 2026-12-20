import os
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app", "services"))
import estilo_juego as E  # noqa: E402


def partidos(equipo, local, prop, n=10):
    filas = []
    for i in range(n):
        pl = 500 * prop if local else 500 * (1 - prop)
        filas.append(dict(fecha=f"2026-10-{i + 1:02d}T18:00:00", equipo_local=equipo if local else f"R{i}",
                          equipo_visitante=f"R{i}" if local else equipo, pases_total_local=pl, pases_total_visitante=500 - pl))
    return pd.DataFrame(filas)


OU = {"10.5": {"over": 0.6, "under": 0.4}, "11.5": {"over": 0.5, "under": 0.5}, "12.5": {"over": 0.4, "under": 0.6}}


class EstiloJuego(unittest.TestCase):
    def test_dominio_minimo_cinco(self):
        ahora = pd.Timestamp("2026-12-01", tz="UTC")
        self.assertTrue(np.isnan(E.dominio(partidos("A", True, 0.6, 4), "A", True, ahora)))
        self.assertAlmostEqual(E.dominio(partidos("A", True, 0.6, 6), "A", True, ahora), 0.6)
        self.assertAlmostEqual(E.dominio(partidos("B", False, 0.3, 6), "B", False, ahora), 0.3)

    def test_sin_columnas_de_pases_no_toca(self):
        sim = {"tiros_total_ou_local": dict(OU)}
        out, info = E.ajustar_sim(sim, pd.DataFrame({"fecha": [], "equipo_local": [], "equipo_visitante": []}), "A", "B")
        self.assertEqual(out["tiros_total_ou_local"], OU)
        self.assertTrue(np.isnan(info["x_local"]))

    def test_rival_dominante_baja_remates_corners_y_goles(self):
        df = pd.concat([partidos("A", True, 0.5), partidos("B", False, 0.65)])
        sim = {"tiros_total_ou_local": dict(OU), "corners_ou_local": dict(OU),
               "goles_ou_local": {"0.5": {"over": 0.7, "under": 0.3}}, "goles_local_proj": 1.2}
        out, _ = E.ajustar_sim(sim, df, "A", "B", pd.Timestamp("2026-12-01", tz="UTC"))
        self.assertLess(out["tiros_total_ou_local"]["11.5"]["over"], 0.5)
        self.assertLess(out["corners_ou_local"]["11.5"]["over"], 0.5)
        self.assertLess(out["goles_ou_local"]["0.5"]["over"], 0.7)

    def test_poisson_sf(self):
        self.assertAlmostEqual(E._poisson_sf(0.5, 1.0), 1 - np.exp(-1.0))
        self.assertAlmostEqual(E._poisson_sf(1.5, 2.0), 1 - np.exp(-2) * 3)


if __name__ == "__main__":
    unittest.main()
