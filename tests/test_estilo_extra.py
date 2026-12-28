"""estilo.con_extra: suma estadisticas_extra.csv sin pisar valores del analista."""
import os, sys, tempfile, unittest
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "analisis_dia"))
import estilo  # noqa: E402


class TestConExtra(unittest.TestCase):
    def test_llena_y_agrega_sin_pisar(self):
        c = pd.DataFrame(dict(fixture_id=[1, 2], fecha=["2026-08-01", "2026-08-02"], posesion_local=[60.0, np.nan], pases_total_local=[np.nan, 400.0]))
        e = pd.DataFrame(dict(fixture_id=[1, 2, 3], fecha=["x", "y", "2026-08-03"], posesion_local=[50.0, 55.0, 40.0],
                              pases_total_local=[500.0, 999.0, 300.0], columna_rara=[1, 2, 3]))
        with tempfile.TemporaryDirectory() as d:
            r = os.path.join(d, "e.csv"); e.to_csv(r, index=False)
            o = estilo.con_extra(c, r).set_index("fixture_id")
        self.assertEqual(o.loc[1, "posesion_local"], 60.0)      # no pisa
        self.assertEqual(o.loc[1, "pases_total_local"], 500.0)  # llena
        self.assertEqual(o.loc[2, "pases_total_local"], 400.0)
        self.assertEqual(o.loc[2, "fecha"], "2026-08-02")
        self.assertEqual(o.loc[3, "posesion_local"], 40.0)      # agrega
        self.assertNotIn("columna_rara", o.columns)

    def test_sin_archivo_devuelve_igual(self):
        c = pd.DataFrame(dict(fixture_id=[1]))
        self.assertIs(estilo.con_extra(c, "no_existe.csv"), c)


if __name__ == "__main__":
    unittest.main()
