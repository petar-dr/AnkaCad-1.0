import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from ankacad.core.korpus import delovi, dzep_falca, parovi_falca, sledeca_oznaka, tip_iz_polozaja, uloga_iz_natpisa
from ankacad.core.panel import PanelSpec, velicine


def _kutija(deo):
    sx, sy, sz = velicine(
        PanelSpec(
            deo.naziv,
            deo.duzina,
            deo.sirina,
            deo.debljina,
            axis_length=deo.osa_duzine,
            axis_width=deo.osa_sirine,
        )
    )
    return (deo.x, deo.y, deo.z, deo.x + sx, deo.y + sy, deo.z + sz)


def _preklop(a, b):
    return min(
        min(a[3], b[3]) - max(a[0], b[0]),
        min(a[4], b[4]) - max(a[1], b[1]),
        min(a[5], b[5]) - max(a[2], b[2]),
    )


class KorpusTest(unittest.TestCase):
    def _u_gabaritu(self, ploce, sirina, dubina, visina):
        kutije = [_kutija(deo) for deo in ploce]
        self.assertEqual(len(kutije), 5)
        self.assertAlmostEqual(min(k[0] for k in kutije), 0)
        self.assertAlmostEqual(min(k[1] for k in kutije), 0)
        self.assertAlmostEqual(min(k[2] for k in kutije), 0)
        self.assertAlmostEqual(max(k[3] for k in kutije), sirina)
        self.assertAlmostEqual(max(k[4] for k in kutije), dubina)
        self.assertAlmostEqual(max(k[5] for k in kutije), visina)
        for i in range(len(kutije)):
            for j in range(i + 1, len(kutije)):
                self.assertLessEqual(_preklop(kutije[i], kutije[j]), 0.01)

    def test_gornji_uvucena(self):
        ploce = delovi("gornji", "uvucena", 800, 320, 720, 18, 3)
        self._u_gabaritu(ploce, 800, 320, 720)
        po_imenu = {deo.naziv: deo for deo in ploce}
        self.assertEqual(po_imenu["Leva stranica"].duzina, 720)
        self.assertEqual(po_imenu["Donja ploča"].duzina, 764)
        self.assertEqual(po_imenu["Leđa"].duzina, 684)
        self.assertEqual(po_imenu["Leđa"].sirina, 764)
        self.assertAlmostEqual(po_imenu["Leđa"].y, 317)

    def test_gornji_preklopna(self):
        ploce = delovi("gornji", "preklopna", 800, 320, 720, 18, 3)
        self._u_gabaritu(ploce, 800, 320, 720)
        po_imenu = {deo.naziv: deo for deo in ploce}
        self.assertEqual(po_imenu["Leva stranica"].sirina, 317)
        self.assertEqual(po_imenu["Leđa"].duzina, 720)
        self.assertEqual(po_imenu["Leđa"].sirina, 800)
        self.assertAlmostEqual(po_imenu["Leđa"].y, 317)

    def test_donji_uvucena(self):
        ploce = delovi("donji", "uvucena", 800, 560, 720, 18, 3)
        self._u_gabaritu(ploce, 800, 560, 720)
        po_imenu = {deo.naziv: deo for deo in ploce}
        self.assertEqual(po_imenu["Donja ploča"].duzina, 800)
        self.assertEqual(po_imenu["Leva stranica"].duzina, 702)
        self.assertAlmostEqual(po_imenu["Leva stranica"].z, 18)
        self.assertEqual(po_imenu["Gornja ploča"].duzina, 764)
        self.assertEqual(po_imenu["Leđa"].duzina, 684)

    def test_donji_preklopna(self):
        ploce = delovi("donji", "preklopna", 600, 560, 800, 18, 3)
        self._u_gabaritu(ploce, 600, 560, 800)
        po_imenu = {deo.naziv: deo for deo in ploce}
        self.assertEqual(po_imenu["Donja ploča"].sirina, 557)
        self.assertEqual(po_imenu["Leđa"].sirina, 600)
        self.assertEqual(po_imenu["Leđa"].duzina, 800)

    def test_razlicite_debljine(self):
        ploce = delovi("gornji", "uvucena", 800, 320, 720, 18, 3, donja=18, gornja=16, leva=18, desna=25)
        self._u_gabaritu(ploce, 800, 320, 720)
        po_imenu = {deo.naziv: deo for deo in ploce}
        self.assertEqual(po_imenu["Donja ploča"].duzina, 757)
        self.assertAlmostEqual(po_imenu["Donja ploča"].x, 18)
        self.assertAlmostEqual(po_imenu["Desna stranica"].x, 775)
        self.assertAlmostEqual(po_imenu["Gornja ploča"].z, 704)

    def test_uloga_i_tip(self):
        self.assertEqual(uloga_iz_natpisa("Donja ploča 2"), "Donja ploča")
        self.assertEqual(uloga_iz_natpisa("Leđa"), "Leđa")
        self.assertEqual(uloga_iz_natpisa("E1"), "")
        self.assertEqual(tip_iz_polozaja(800, 720, 800, 0, 720, 800), ("donji", "preklopna"))
        self.assertEqual(tip_iz_polozaja(800, 720, 764, 18, 684, 764), ("gornji", "uvucena"))

    def test_oznaka(self):
        self.assertEqual(sledeca_oznaka([]), "K1")
        self.assertEqual(sledeca_oznaka(["K1", "K2", "S3"]), "K3")
        self.assertEqual(sledeca_oznaka(["K1", "K4"]), "K5")

    def test_gornji_ufalcovana_sve_strane(self):
        ploce = delovi("gornji", "ufalcovana", 800, 320, 720, 18, 3)
        po_imenu = {deo.naziv: deo for deo in ploce}
        self.assertEqual(po_imenu["Leva stranica"].sirina, 320)
        self.assertEqual(po_imenu["Donja ploča"].sirina, 320)
        ledja = po_imenu["Leđa"]
        self.assertAlmostEqual(ledja.x, 10)
        self.assertAlmostEqual(ledja.y, 302)
        self.assertAlmostEqual(ledja.z, 10)
        self.assertEqual(ledja.duzina, 700)
        self.assertEqual(ledja.sirina, 780)
        self.assertAlmostEqual(_kutija(ledja)[4], 305)
        self._falc_ostaje_u_gabaritu(ploce, 800, 320, 720)
        self.assertGreater(_preklop(_kutija(ledja), _kutija(po_imenu["Leva stranica"])), 1)

    def test_donji_ufalcovana_bez_leve(self):
        ploce = delovi(
            "donji",
            "ufalcovana",
            800,
            560,
            720,
            18,
            3,
            falc={"Leva stranica": False},
        )
        po_imenu = {deo.naziv: deo for deo in ploce}
        self.assertEqual(po_imenu["Leva stranica"].sirina, 545)
        self.assertEqual(po_imenu["Desna stranica"].sirina, 560)
        self.assertEqual(po_imenu["Donja ploča"].sirina, 560)
        ledja = po_imenu["Leđa"]
        self.assertAlmostEqual(ledja.x, 18)
        self.assertAlmostEqual(ledja.y, 542)
        self.assertAlmostEqual(_kutija(ledja)[3], 790)
        self.assertLessEqual(_preklop(_kutija(ledja), _kutija(po_imenu["Leva stranica"])), 0.01)
        self.assertGreater(_preklop(_kutija(ledja), _kutija(po_imenu["Desna stranica"])), 1)
        self.assertGreater(_preklop(_kutija(ledja), _kutija(po_imenu["Donja ploča"])), 1)
        self._falc_ostaje_u_gabaritu(ploce, 800, 560, 720)

    def test_dzep_falca(self):
        ploce = delovi("gornji", "ufalcovana", 800, 320, 720, 18, 3)
        po_imenu = {deo.naziv: deo for deo in ploce}
        leva = dzep_falca(po_imenu["Leva stranica"], 15, 4, 8)
        desna = dzep_falca(po_imenu["Desna stranica"], 15, 4, 8)
        donja = dzep_falca(po_imenu["Donja ploča"], 15, 4, 8)
        gornja = dzep_falca(po_imenu["Gornja ploča"], 15, 4, 8)
        self.assertEqual(leva.polozaj, (18, 301, 720))
        self.assertEqual(leva.okret, "y90")
        self.assertEqual((leva.duzina, leva.sirina, leva.dubina), (720, 4, 8))
        self.assertEqual(desna.polozaj, (0, 301, 0))
        self.assertEqual(desna.okret, "y-90")
        self.assertEqual(donja.polozaj, (0, 301, 18))
        self.assertEqual(donja.okret, "")
        self.assertEqual((donja.duzina, donja.sirina, donja.dubina), (764, 4, 8))
        self.assertEqual(gornja.polozaj, (0, 305, 0))
        self.assertEqual(gornja.okret, "x180")
        self.assertIsNone(dzep_falca(po_imenu["Leđa"], 15, 4, 8))

    def test_ufalcovana_odbija_predubok_falc(self):
        with self.assertRaises(ValueError):
            delovi("gornji", "ufalcovana", 800, 320, 720, 18, 3, dubina_falca=18)
        with self.assertRaises(ValueError):
            delovi("donji", "ufalcovana", 800, 20, 720, 18, 3, pozicija_falca=18)
        self.assertEqual(len(parovi_falca({"strane": {"Leva stranica": False}})), 3)

    def _falc_ostaje_u_gabaritu(self, ploce, sirina, dubina, visina):
        kutije = [_kutija(deo) for deo in ploce]
        self.assertEqual(len(kutije), 5)
        self.assertGreaterEqual(min(k[0] for k in kutije), -0.01)
        self.assertGreaterEqual(min(k[1] for k in kutije), -0.01)
        self.assertGreaterEqual(min(k[2] for k in kutije), -0.01)
        self.assertLessEqual(max(k[3] for k in kutije), sirina + 0.01)
        self.assertLessEqual(max(k[4] for k in kutije), dubina + 0.01)
        self.assertLessEqual(max(k[5] for k in kutije), visina + 0.01)

    def test_odbija_tijesan_gabarit(self):
        with self.assertRaises(ValueError):
            delovi("gornji", "uvucena", 30, 320, 720, 18, 3)
        with self.assertRaises(ValueError):
            delovi("donji", "preklopna", 800, 3, 720, 18, 3)
