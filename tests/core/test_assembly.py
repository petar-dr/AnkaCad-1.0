import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from ankacad.core.assembly import izvestaj, odnos, primeni_os, sledeca_oznaka


def _el(ident, pocetak, duzina, flex, mera):
    return {"id": ident, "min": pocetak, "size": duzina, "flex": flex, "mera": mera}


class SklopTest(unittest.TestCase):
    def test_oznaka(self):
        self.assertEqual(sledeca_oznaka([]), "S1")
        self.assertEqual(sledeca_oznaka(["S1", "S2", "E1"]), "S3")
        self.assertEqual(sledeca_oznaka(["S1", "S3"]), "S4")
        self.assertEqual(sledeca_oznaka(["Sklop", "S12x"]), "S1")

    def test_dodir_i_prolaz(self):
        self.assertEqual(odnos(0.0, 0.0), "dodir")
        self.assertEqual(odnos(0.1, 0.0), "dodir")
        self.assertEqual(odnos(0.2, 0.0), "razmak")
        self.assertEqual(odnos(0.0, 1.0), "dodir")
        self.assertEqual(odnos(0.0, 18.0), "prolaz")

    def test_povezan_graf(self):
        self.assertTrue(izvestaj(["A", "B", "C"], [(0, 1, "dodir"), (1, 2, "dodir")])[0])
        u_redu, poruka = izvestaj(["A", "B", "C"], [(0, 1, "dodir"), (0, 2, "razmak"), (1, 2, "razmak")])
        self.assertFalse(u_redu)
        self.assertIn("C", poruka)
        self.assertNotIn("prolaze", poruka)

    def test_prolaz_pre_razmaka(self):
        u_redu, poruka = izvestaj(["A", "B"], [(0, 1, "prolaz")])
        self.assertFalse(u_redu)
        self.assertIn("prolaze", poruka)
        self.assertIn("A", poruka)
        self.assertIn("B", poruka)

    def test_dva_odvojena_para(self):
        u_redu, poruka = izvestaj(
            ["A", "B", "C", "D"],
            [(0, 1, "dodir"), (2, 3, "dodir")],
        )
        self.assertFalse(u_redu)
        self.assertIn("C", poruka)
        self.assertIn("D", poruka)

    def test_dve_ploce_u_nizu(self):
        rezultat = primeni_os(
            [_el("A", 0, 400, True, "length"), _el("B", 400, 400, True, "length")],
            1000,
        )
        self.assertAlmostEqual(rezultat["A"]["size"], 500)
        self.assertAlmostEqual(rezultat["A"]["min"], 0)
        self.assertAlmostEqual(rezultat["B"]["min"], 500)
        self.assertAlmostEqual(rezultat["B"]["size"], 500)

    def test_bokovi_ostaju_debljine(self):
        rezultat = primeni_os(
            [
                _el("L", 0, 18, False, "thickness"),
                _el("D", 18, 564, True, "length"),
                _el("R", 582, 18, False, "thickness"),
            ],
            700,
        )
        self.assertAlmostEqual(rezultat["L"]["size"], 18)
        self.assertAlmostEqual(rezultat["L"]["min"], 0)
        self.assertAlmostEqual(rezultat["D"]["min"], 18)
        self.assertAlmostEqual(rezultat["D"]["size"], 664)
        self.assertAlmostEqual(rezultat["R"]["min"], 682)
        self.assertAlmostEqual(rezultat["R"]["size"], 18)

    def test_police_jedna_pored_druge_mere(self):
        rezultat = primeni_os(
            [
                _el("L", 0, 18, False, "thickness"),
                _el("P1", 18, 564, True, "length"),
                _el("P2", 18, 564, True, "width"),
                _el("R", 582, 18, False, "thickness"),
            ],
            700,
        )
        self.assertAlmostEqual(rezultat["P1"]["size"], 664)
        self.assertAlmostEqual(rezultat["P2"]["size"], 664)
        self.assertAlmostEqual(rezultat["P1"]["min"], 18)
        self.assertAlmostEqual(rezultat["R"]["min"], 682)

    def test_ledja_preko_bokova(self):
        rezultat = primeni_os(
            [
                _el("L", 0, 18, False, "thickness"),
                _el("D", 18, 564, True, "length"),
                _el("R", 582, 18, False, "thickness"),
                _el("B", 0, 600, True, "width"),
            ],
            700,
        )
        self.assertAlmostEqual(rezultat["B"]["size"], 700)
        self.assertAlmostEqual(rezultat["B"]["min"], 0)
        self.assertAlmostEqual(rezultat["D"]["size"], 664)
        self.assertAlmostEqual(rezultat["R"]["min"], 682)

    def test_pregrada(self):
        rezultat = primeni_os(
            [
                _el("A", 0, 300, True, "length"),
                _el("M", 300, 18, False, "thickness"),
                _el("B", 318, 300, True, "length"),
            ],
            718,
        )
        self.assertAlmostEqual(rezultat["A"]["size"], 350)
        self.assertAlmostEqual(rezultat["M"]["min"], 350)
        self.assertAlmostEqual(rezultat["M"]["size"], 18)
        self.assertAlmostEqual(rezultat["B"]["min"], 368)
        self.assertAlmostEqual(rezultat["B"]["size"], 350)

    def test_sidro_nije_nula(self):
        rezultat = primeni_os(
            [_el("A", 100, 200, True, "length"), _el("B", 300, 200, True, "width")],
            500,
        )
        self.assertAlmostEqual(rezultat["A"]["min"], 100)
        self.assertAlmostEqual(rezultat["A"]["size"], 250)
        self.assertAlmostEqual(rezultat["B"]["min"], 350)
        self.assertAlmostEqual(rezultat["B"]["size"], 250)

    def test_odbiti_kad_nema_sta_da_raste(self):
        self.assertIsNone(
            primeni_os(
                [_el("A", 0, 18, False, "thickness"), _el("B", 18, 18, False, "thickness")],
                50,
            )
        )

    def test_odbiti_skupljanje_do_nule(self):
        self.assertIsNone(
            primeni_os(
                [_el("A", 0, 100, True, "length"), _el("B", 100, 100, True, "length")],
                0,
            )
        )


if __name__ == "__main__":
    unittest.main()
