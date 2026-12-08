import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from ankacad.core.kant import fmt, prikaz, rastavi, ucitaj, zapis
from ankacad.core.panel import (
    PanelSpec,
    dozvoljeni_kant_materijali,
    materijali_elementa,
    ose_teksture,
    proveri,
    sledeca_oznaka,
    velicine,
)
from ankacad import DATA_DIR


class PanelTest(unittest.TestCase):
    def test_smer_teksture(self):
        self.assertEqual(ose_teksture("x", "y", True), ("y", "x"))
        self.assertEqual(ose_teksture("x", "y", True, 1), ("x", "y"))
        self.assertEqual(ose_teksture("z", "y", False), ("z", "y"))
        self.assertEqual(ose_teksture("z", "y", False, 1), ("y", "z"))

    def test_kutija(self):
        spec = PanelSpec("Ploča", 720, 400, 18, edges={"K1": "1"})
        self.assertEqual(velicine(spec), (720, 400, 18))

    def test_odbija_nulu(self):
        with self.assertRaises(ValueError):
            proveri(PanelSpec("Ploča", 0, 400, 18))

    def test_materijali_elementa(self):
        katalog = [
            {"decor_code": "U702", "name": "Kašmir", "thickness": 18},
            {"decor_code": "F206", "name": "Front", "thickness": 18},
            {"decor_code": "HDF", "name": "Beli", "thickness": 3},
        ]
        projekat = {
            "carcass_material": "U702  Kašmir  (18 mm)",
            "front_material": "F206  Front  (18 mm)",
            "extra_materials": ["Leđa: HDF  Beli  (3 mm)"],
        }
        izbor = materijali_elementa(katalog, projekat)
        self.assertEqual([m["decor_code"] for m in izbor], ["U702", "HDF"])

    def test_kant_materijali(self):
        projekat = {
            "carcass_material": "Korpus",
            "front_material": "Front",
            "extra_materials": ["Leđa: HDF", "Sokla"],
        }
        self.assertEqual(
            dozvoljeni_kant_materijali("Korpus", projekat),
            ["Korpus", "Front", "HDF", "Sokla"],
        )
        self.assertEqual(dozvoljeni_kant_materijali("Element", None), ["Element"])
        self.assertEqual(dozvoljeni_kant_materijali("", {"carcass_material": "Korpus"}), ["Korpus"])

    def test_oznaka(self):
        self.assertEqual(sledeca_oznaka([]), "E1")
        self.assertEqual(sledeca_oznaka(["E1", "E2", "Ploča"]), "E3")
        self.assertEqual(sledeca_oznaka(["E1", "E3"]), "E4")

    def test_zapis_ivice(self):
        self.assertEqual(zapis("121FS02  Hladno Bela Kora  (18 mm)", 18, "1"), "22/1 121FS02")
        self.assertEqual(zapis("", 18, ""), "")
        self.assertEqual(rastavi("22/1 121FS02"), ("121FS02", "1"))
        self.assertEqual(rastavi("121FS02 22/1"), ("121FS02", "1"))
        self.assertEqual(rastavi("1"), ("", "1"))
        self.assertEqual(prikaz("22/1 121FS02"), "22/1 121FS02")
        self.assertEqual(prikaz("22/1 121FS02", sifra_elementa="121FS02"), "22/1")
        self.assertEqual(prikaz("121FS02 22/1"), "22/1 121FS02")
        self.assertEqual(prikaz("1", 18), "22/1")

    def test_kant_katalog(self):
        self.assertEqual(fmt("1.0"), "1")
        self.assertEqual(fmt(0), "")
        data = ucitaj(os.path.join(DATA_DIR, "kant.json"))
        self.assertIn("1", data["trake"])
        self.assertEqual(data["podrazumevana"], "1")


if __name__ == "__main__":
    unittest.main()
