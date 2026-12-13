import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from ankacad.core.cutlist import redovi
from ankacad.core.panel import PanelSpec


def _ploca(**izmene):
    podaci = dict(
        name="E1",
        length=720,
        width=400,
        thickness=18,
        material={"decor_code": "W980", "name": "Hrast"},
        edges={"K1": "22/1 121FS02", "K2": "", "K3": "22/0.5 HDF", "K4": "22/2 W980"},
        assembly="S1",
        grain=0,
    )
    podaci.update(izmene)
    return PanelSpec(**podaci)


class CutlistTest(unittest.TestCase):
    def test_red_bez_okreta(self):
        red = redovi([_ploca()])[0]
        self.assertEqual(red["rb"], "1")
        self.assertEqual(red["oznaka"], "E1")
        self.assertEqual(red["kolicina"], "1")
        self.assertEqual(red["duzina"], "720")
        self.assertEqual(red["sirina"], "400")
        self.assertEqual(red["k1"], "22/1\n121FS02")
        self.assertEqual(red["k2"], "")
        self.assertEqual(red["k3"], "22/0.5\nHDF")
        self.assertEqual(red["k4"], "22/2")
        self.assertEqual(red["debljina"], "18")
        self.assertEqual(red["materijal"], "W980 Hrast")
        self.assertNotIn("sifra", red)
        self.assertEqual(red["sklop"], "S1")

    def test_okret_zice_menja_red(self):
        red = redovi([_ploca(grain=1)])[0]
        self.assertEqual(red["duzina"], "400")
        self.assertEqual(red["sirina"], "720")
        self.assertEqual(red["k1"], "22/0.5\nHDF")
        self.assertEqual(red["k2"], "22/2")
        self.assertEqual(red["k3"], "22/1\n121FS02")
        self.assertEqual(red["k4"], "")

    def test_svaka_ploca_svoj_red(self):
        redovi_liste = redovi([_ploca(name="E1"), _ploca(name="E2", length=100.5)])
        self.assertEqual([red["oznaka"] for red in redovi_liste], ["E1", "E2"])
        self.assertEqual(redovi_liste[1]["rb"], "2")
        self.assertEqual(redovi_liste[1]["duzina"], "100.5")
        self.assertEqual(redovi_liste[0]["kolicina"], "1")

    def test_iste_ploce_jedan_red(self):
        redovi_liste = redovi(
            [
                _ploca(name="Vertikala 1"),
                _ploca(name="Vertikala 1"),
                _ploca(name="Horizontala 2", length=400),
                _ploca(name="Vertikala 1", assembly="S2"),
            ]
        )
        self.assertEqual([red["oznaka"] for red in redovi_liste], ["Vertikala 1", "Horizontala 2", "Vertikala 1"])
        self.assertEqual([red["kolicina"] for red in redovi_liste], ["2", "1", "1"])
        self.assertEqual([red["rb"] for red in redovi_liste], ["1", "2", "3"])
        self.assertEqual(redovi_liste[2]["sklop"], "S2")


if __name__ == "__main__":
    unittest.main()
