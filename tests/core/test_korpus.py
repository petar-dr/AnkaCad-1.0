import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from ankacad.core.korpus import delovi, sledeca_oznaka, tip_iz_polozaja, uloga_iz_natpisa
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

    def test_odbija_tijesan_gabarit(self):
        with self.assertRaises(ValueError):
            delovi("gornji", "uvucena", 30, 320, 720, 18, 3)
        with self.assertRaises(ValueError):
            delovi("donji", "preklopna", 800, 3, 720, 18, 3)
