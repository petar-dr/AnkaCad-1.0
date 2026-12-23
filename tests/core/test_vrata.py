import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from ankacad.core.vrata import (
    materijali_vrata,
    mere_vrata,
    proveri_korpuse,
    sledeca_oznaka,
    spojeni_gabarit,
    spojeni_otvor,
    centar_sarke_x,
    linije_otvaranja,
    podrazumevani_razmaci_sarki,
    polozaji_sarki,
    proveri_sarke,
    razmaci_sarki,
    sacuvaj_prikaz_otvaranja,
    staje_u_dubinu,
    ucitaj_prikaz_otvaranja,
)


class VrataTest(unittest.TestCase):
    def test_oznaka(self):
        self.assertEqual(sledeca_oznaka([]), "Vrata1")
        self.assertEqual(sledeca_oznaka(["Vrata1", "K2", "Vrata3"]), "Vrata4")

    def test_materijal_frontova_prvi(self):
        katalog = [
            {"decor_code": "U702", "name": "Kašmir", "thickness": 18},
            {"decor_code": "F206", "name": "Front", "thickness": 18},
            {"decor_code": "HDF", "name": "Beli", "thickness": 3},
        ]
        projekat = {
            "carcass_material": "U702  Kašmir  (18 mm)",
            "front_material": "F206  Front  (18 mm)",
            "extra_materials": ["Sokla: HDF  Beli  (3 mm)"],
        }
        izbor = materijali_vrata(katalog, projekat)
        self.assertEqual([m["decor_code"] for m in izbor], ["F206", "U702", "HDF"])

    def test_prikaz_otvaranja_se_pamti(self):
        import tempfile

        putanja = os.path.join(tempfile.mkdtemp(), "vrata.json")
        self.assertTrue(ucitaj_prikaz_otvaranja(putanja))
        sacuvaj_prikaz_otvaranja(putanja, False)
        self.assertFalse(ucitaj_prikaz_otvaranja(putanja))
        sacuvaj_prikaz_otvaranja(putanja, True)
        self.assertTrue(ucitaj_prikaz_otvaranja(putanja))

    def test_sarke_leve_i_desne(self):
        self.assertAlmostEqual(centar_sarke_x(600, 35, 4, "leva"), 21.5)
        self.assertAlmostEqual(centar_sarke_x(600, 35, 4, "desna"), 578.5)

    def test_dve_sarke_na_100(self):
        razmaci = podrazumevani_razmaci_sarki(720, 2)
        self.assertEqual(razmaci, [100, 520, 100])
        polozaji = proveri_sarke(600, 720, 18, 2, 35, 13, 4, razmaci)
        self.assertEqual(polozaji, [100, 620])
        self.assertEqual(razmaci_sarki(polozaji), [520])

    def test_tri_sarke_jednak_razmak(self):
        razmaci = podrazumevani_razmaci_sarki(720, 3)
        self.assertEqual(razmaci, [100, 260, 260, 100])
        polozaji = polozaji_sarki(720, 3, 100, 100)
        self.assertEqual(polozaji, [100, 360, 620])
        self.assertEqual(razmaci_sarki(polozaji), [260, 260])

    def test_razmaci_ceo_broj(self):
        razmaci = podrazumevani_razmaci_sarki(721, 3)
        self.assertEqual(razmaci, [100, 261, 260, 100])
        self.assertEqual(polozaji_sarki(721, 3, 100, 100), [100, 360, 621])
        self.assertEqual(sum(razmaci), 721)

    def test_jedna_sarka(self):
        with self.assertRaises(ValueError):
            polozaji_sarki(720, 1, 100, 100)

    def test_preduboka_sarka(self):
        with self.assertRaises(ValueError):
            proveri_sarke(600, 720, 18, 2, 35, 18, 4, [100, 520, 100])

    def test_linije_desnih_vrata(self):
        linije = linije_otvaranja(600, 720, "desna")
        self.assertEqual(linije[0], ((600, 0.0, 720), (0.0, 0.0, 360.0)))
        self.assertEqual(linije[1], ((0.0, 0.0, 360.0), (600, 0.0, 0.0)))

    def test_linije_levih_vrata(self):
        linije = linije_otvaranja(600, 720, "leva")
        self.assertEqual(linije[0], ((0.0, 0.0, 720), (600, 0.0, 360.0)))
        self.assertEqual(linije[1], ((600, 0.0, 360.0), (0.0, 0.0, 0.0)))

    def test_jedan_korpus_razmak_2(self):
        mere = mere_vrata((0, 0, 0, 600, 560, 720), 2, 18)
        self.assertAlmostEqual(mere["x"], 0)
        self.assertAlmostEqual(mere["y"], 0)
        self.assertAlmostEqual(mere["z"], 0)
        self.assertAlmostEqual(mere["sirina"], 600)
        self.assertAlmostEqual(mere["duzina"], 720)
        self.assertAlmostEqual(mere["uvlacenje"], 20)
        self.assertEqual(mere["osa_duzine"], "z")
        self.assertEqual(mere["osa_sirine"], "x")

    def test_zazori_smanjuju_i_povecavaju(self):
        mere = mere_vrata((0, 0, 0, 600, 560, 720), 2, 18, levo=2, desno=-3, dole=4, gore=-1)
        self.assertAlmostEqual(mere["x"], 2)
        self.assertAlmostEqual(mere["z"], 4)
        self.assertAlmostEqual(mere["sirina"], 601)
        self.assertAlmostEqual(mere["duzina"], 717)

    def test_dva_korpusa_pored(self):
        levi = (0, 0, 0, 600, 560, 720)
        desni = (600, 0, 0, 1200, 560, 720)
        proveri_korpuse([("K1", levi), ("K2", desni)])
        gabarit = spojeni_gabarit([levi, desni])
        mere = mere_vrata(gabarit, 2, 18, levo=2, desno=2)
        self.assertAlmostEqual(mere["sirina"], 1196)
        self.assertAlmostEqual(mere["x"], 2)

    def test_dva_korpusa_jedan_na_drugom(self):
        donji = (0, 0, 0, 600, 560, 720)
        gornji = (0, 0, 720, 600, 560, 1440)
        proveri_korpuse([("K1", donji), ("K2", gornji)])
        gabarit = spojeni_gabarit([donji, gornji])
        mere = mere_vrata(gabarit, 2, 18, dole=2, gore=2)
        self.assertAlmostEqual(mere["duzina"], 1436)
        self.assertAlmostEqual(mere["z"], 2)

    def test_grupa_pored_i_na(self):
        levi = (0, 0, 0, 600, 560, 720)
        desni = (600, 0, 0, 1200, 560, 720)
        gornji = (0, 0, 720, 600, 560, 1440)
        proveri_korpuse([("K1", levi), ("K2", desni), ("K3", gornji)])

    def test_samo_ugao(self):
        with self.assertRaises(ValueError):
            proveri_korpuse(
                [
                    ("K1", (0, 0, 0, 600, 560, 720)),
                    ("K2", (600, 0, 720, 1200, 560, 1440)),
                ]
            )

    def test_razdvojeni_korpusi(self):
        with self.assertRaises(ValueError):
            proveri_korpuse(
                [
                    ("K1", (0, 0, 0, 600, 560, 720)),
                    ("K2", (620, 0, 0, 1220, 560, 720)),
                ]
            )

    def test_prevelik_razmak(self):
        with self.assertRaises(ValueError):
            staje_u_dubinu([(0, 0, 0, 600, 560, 720)], 550, 18)

    def test_upadajuca_od_unutrasnjih_ivica(self):
        otvor = (18, 0, 18, 582, 560, 702)
        mere = mere_vrata(otvor, 0, 18, levo=3, desno=3, dole=3, gore=3, tip="upadajuca")
        self.assertAlmostEqual(mere["x"], 21)
        self.assertAlmostEqual(mere["z"], 21)
        self.assertAlmostEqual(mere["sirina"], 558)
        self.assertAlmostEqual(mere["duzina"], 678)
        self.assertAlmostEqual(mere["uvlacenje"], 0)
        self.assertAlmostEqual(mere["y"], 0)

    def test_upadajuca_dva_otvora(self):
        otvor = spojeni_otvor(
            [
                (18, 0, 18, 582, 560, 702),
                (618, 0, 18, 1182, 560, 702),
            ]
        )
        self.assertAlmostEqual(otvor[0], 18)
        self.assertAlmostEqual(otvor[3], 1182)
        mere = mere_vrata(otvor, 0, 18, levo=3, desno=3, dole=3, gore=3, tip="upadajuca")
        self.assertAlmostEqual(mere["sirina"], 1158)

    def test_upadajuca_ne_sme_preko_otvora(self):
        with self.assertRaises(ValueError):
            mere_vrata((18, 0, 18, 582, 560, 702), 0, 18, levo=-1, tip="upadajuca")

    def test_preveliki_zazor(self):
        with self.assertRaises(ValueError):
            mere_vrata((0, 0, 0, 600, 560, 720), 2, 18, levo=300, desno=300)


if __name__ == "__main__":
    unittest.main()
