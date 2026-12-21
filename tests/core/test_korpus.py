import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from ankacad.core.korpus import (
    delovi,
    dozvoljen_materijal_ledja,
    dzep_falca,
    horizontale,
    izmeri_razmake,
    jednaki_razmaci,
    komadi_po_poljima,
    parovi_falca,
    polja_izmedju,
    proveri_polja,
    prosiri_kolicine,
    razmaci_po_plocama,
    segmenti_u_poljima,
    podrazumevana_automatika,
    preracunaj_razmake,
    raspodeli_razmake,
    sledeca_oznaka,
    tip_iz_polozaja,
    uklopi_razmake,
    vlasnici_polja,
    vlasnici_razmaka,
    uloga_iz_natpisa,
    unutrasnjost,
    vertikale,
)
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

    def test_uvucena_ledja_ne_izlaze_iz_dubine(self):
        with self.assertRaises(ValueError):
            delovi("gornji", "uvucena", 800, 2, 720, 18, 3)
        ploce = delovi("gornji", "uvucena", 800, 4, 720, 18, 3)
        ledja = {deo.naziv: deo for deo in ploce}["Leđa"]
        self.assertGreaterEqual(ledja.y, 0)
        self.assertLessEqual(ledja.y + ledja.debljina, 4)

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

    def test_materijal_ledja(self):
        hdf = {"panel_type": "HDF"}
        univer = {"panel_type": " Univer "}
        self.assertFalse(dozvoljen_materijal_ledja("uvucena", hdf))
        self.assertTrue(dozvoljen_materijal_ledja("uvucena", univer))
        self.assertTrue(dozvoljen_materijal_ledja("ufalcovana", hdf))
        self.assertFalse(dozvoljen_materijal_ledja("ufalcovana", univer))
        self.assertTrue(dozvoljen_materijal_ledja("preklopna", hdf))
        self.assertTrue(dozvoljen_materijal_ledja("preklopna", univer))
        self.assertTrue(dozvoljen_materijal_ledja("uvucena", {}))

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
        self.assertEqual(po_imenu["Leva stranica"].sirina, 541)
        self.assertEqual(po_imenu["Desna stranica"].sirina, 560)
        self.assertEqual(po_imenu["Donja ploča"].sirina, 560)
        ledja = po_imenu["Leđa"]
        self.assertAlmostEqual(ledja.x, 0)
        self.assertAlmostEqual(ledja.y, 542)
        self.assertAlmostEqual(_kutija(ledja)[3], 790)
        self.assertLessEqual(_kutija(po_imenu["Leva stranica"])[0], ledja.x)
        self.assertGreaterEqual(_kutija(ledja)[3], _kutija(po_imenu["Leva stranica"])[3])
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
        self.assertEqual(len(parovi_falca({"strane": {"Leva stranica": False}})), 4)

    def _falc_ostaje_u_gabaritu(self, ploce, sirina, dubina, visina):
        kutije = [_kutija(deo) for deo in ploce]
        self.assertEqual(len(kutije), 5)
        self.assertGreaterEqual(min(k[0] for k in kutije), -0.01)
        self.assertGreaterEqual(min(k[1] for k in kutije), -0.01)
        self.assertGreaterEqual(min(k[2] for k in kutije), -0.01)
        self.assertLessEqual(max(k[3] for k in kutije), sirina + 0.01)
        self.assertLessEqual(max(k[4] for k in kutije), dubina + 0.01)
        self.assertLessEqual(max(k[5] for k in kutije), visina + 0.01)

    def test_vertikala_u_sredini(self):
        ploce = delovi("gornji", "uvucena", 800, 320, 720, 18, 3)
        vert = vertikale("gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3, 18, 1)
        self.assertEqual(len(vert), 1)
        v = vert[0]
        self.assertEqual(v.naziv, "Vertikala 1")
        self.assertEqual((v.osa_duzine, v.osa_sirine), ("z", "y"))
        self.assertAlmostEqual(v.duzina, 684)
        self.assertAlmostEqual(v.sirina, 317)
        self.assertAlmostEqual(v.x, 18 + (764 - 18) / 2)
        self.assertAlmostEqual(v.y, 0)
        self.assertAlmostEqual(v.z, 18)
        self._bez_prolaza(ploce + vert)

    def test_vlasnici_razmaka_ne_mesaju_ploce(self):
        self.assertEqual(vlasnici_razmaka([1]), [0, 0])
        self.assertEqual(vlasnici_razmaka([1, 1]), [0, 1, 1])
        self.assertEqual(vlasnici_razmaka([2, 1]), [0, 0, 1, 1])
        self.assertEqual(vlasnici_polja([2, 1]), [0, 0, 0, 1, 1])
        self.assertEqual(razmaci_po_plocama([10, 20, 30, 40, 50], [2, 1]), [[10, 20, 30], [40, 50]])
        self.assertEqual(razmaci_po_plocama([1, 2, 3], [2, 1]), [None, None])
        vlasnici = vlasnici_razmaka([1, 1])
        automatski = [vlasnik == 0 for vlasnik in vlasnici]
        novi = raspodeli_razmake([100, 40, 80], automatski, 300, None)
        self.assertEqual(novi[1], 40)
        self.assertEqual(novi[2], 80)
        self.assertEqual(novi[0], 180)

    def test_dve_iste_vertikale(self):
        vert = vertikale(
            "donji",
            "preklopna",
            800,
            560,
            720,
            18,
            18,
            18,
            18,
            3,
            18,
            2,
            nazivi=prosiri_kolicine(["Vertikala 1"], [2]),
        )
        self.assertEqual([deo.naziv for deo in vert], ["Vertikala 1", "Vertikala 1"])
        self.assertLess(vert[0].x, vert[1].x)
        razmak = (764 - 36) / 3
        self.assertAlmostEqual(vert[0].x, 18 + razmak)
        self.assertAlmostEqual(vert[1].x, 18 + 2 * razmak + 18)

    def test_dve_vertikale_i_uvlacenje(self):
        vert = vertikale(
            "donji",
            "preklopna",
            800,
            560,
            720,
            18,
            18,
            18,
            18,
            3,
            18,
            2,
            prednje=20,
            zadnje=10,
            nazivi=["Sredina", "Kraj"],
        )
        self.assertEqual([deo.naziv for deo in vert], ["Sredina", "Kraj"])
        razmak = (764 - 36) / 3
        self.assertAlmostEqual(vert[0].x, 18 + razmak)
        self.assertAlmostEqual(vert[1].x, 18 + 2 * razmak + 18)
        self.assertAlmostEqual(vert[0].y, 20)
        self.assertAlmostEqual(vert[0].sirina, 557 - 20 - 10)
        self.assertAlmostEqual(vert[0].z, 18)
        self.assertAlmostEqual(vert[0].duzina, 684)
        ploce = delovi("donji", "preklopna", 800, 560, 720, 18, 3)
        self._bez_prolaza(ploce + vert)

    def test_vertikala_do_ufalcovanih_ledja(self):
        vert = vertikale("gornji", "ufalcovana", 800, 320, 720, 18, 18, 18, 18, 3, 18, 1)
        self.assertAlmostEqual(vert[0].y + vert[0].sirina, 302)

    def test_razmaci_od_stranica_i_izmedju(self):
        razmaci = [100, 200, 428]
        vert = vertikale(
            "donji",
            "preklopna",
            800,
            560,
            720,
            18,
            18,
            18,
            18,
            3,
            18,
            2,
            razmaci=razmaci,
        )
        self.assertAlmostEqual(vert[0].x, 118)
        self.assertAlmostEqual(vert[1].x, 336)
        self.assertAlmostEqual(800 - 18 - (vert[1].x + 18), 428)
        ploce = delovi("donji", "preklopna", 800, 560, 720, 18, 3)
        self._bez_prolaza(ploce + vert)

    def test_jedna_strana_preracunava_ostatak(self):
        slobodno = 746
        self.assertEqual(sum(jednaki_razmaci(slobodno, 2)), slobodno)
        self.assertEqual(preracunaj_razmake([373, 373], 0, 200, slobodno), [200, 546])
        self.assertEqual(preracunaj_razmake([373, 373], 1, 100, slobodno), [646, 100])
        tri = jednaki_razmaci(728, 3)
        self.assertEqual(sum(tri), 728)
        self.assertLessEqual(max(tri) - min(tri), 1)
        novi = preracunaj_razmake(tri, 0, 100, 728)
        self.assertEqual(novi[0], 100)
        self.assertEqual(novi[1], novi[2])
        self.assertEqual(sum(novi), 728)
        self.assertEqual(uklopi_razmake([100, 200, 428], 758), [104, 208, 446])
        self.assertEqual(sum(uklopi_razmake([100, 200, 428], 758)), 758)
        self.assertEqual(izmeri_razmake(18, [118, 336], [18, 18], 782), [100, 200, 428])

    def test_kvacica_bira_sta_se_racuna(self):
        self.assertEqual(raspodeli_razmake([0, 0], [True, True], 746), [373, 373])
        self.assertEqual(raspodeli_razmake([200, 0], [False, True], 746), [200, 546])
        self.assertEqual(raspodeli_razmake([100, 0, 150], [False, True, False], 728), [100, 478, 150])
        self.assertEqual(raspodeli_razmake([900, 10], [False, True], 746, indeks=0), [746, 0])
        self.assertEqual(raspodeli_razmake([100, 200], [False, False], 746), [100, 646])
        self.assertEqual(podrazumevana_automatika([373, 373]), [True, True])
        self.assertEqual(podrazumevana_automatika([100, 200, 428]), [False, False, True])

    def test_razmaci_odbijaju_visak(self):
        with self.assertRaises(ValueError):
            vertikale(
                "gornji",
                "uvucena",
                800,
                320,
                720,
                18,
                18,
                18,
                18,
                3,
                18,
                1,
                razmaci=[100, 100],
            )

    def test_horizontala_i_polje(self):
        hor = horizontale("gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3, 18, 1)
        self.assertEqual((hor[0].osa_duzine, hor[0].osa_sirine), ("x", "y"))
        self.assertAlmostEqual(hor[0].z, 18 + (684 - 18) / 2)
        self.assertAlmostEqual(hor[0].duzina, 764)
        self.assertAlmostEqual(hor[0].sirina, 317)
        vert = vertikale("gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3, 18, 1)
        x0, x1, z0, z1 = unutrasnjost("gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3)
        kolone = polja_izmedju(x0, [(deo.x, deo.debljina) for deo in vert], x1)
        self.assertEqual(len(kolone), 2)
        u_levom = horizontale(
            "gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3, 18, 1, opsezi=[kolone[0]]
        )
        self.assertAlmostEqual(u_levom[0].x, kolone[0][0])
        self.assertAlmostEqual(u_levom[0].duzina, kolone[0][1] - kolone[0][0])
        redovi = polja_izmedju(z0, [(deo.z, deo.debljina) for deo in hor], z1)
        u_donjem = vertikale(
            "gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3, 18, 1, opsezi=[redovi[0]]
        )
        self.assertAlmostEqual(u_donjem[0].z, redovi[0][0])
        self.assertAlmostEqual(u_donjem[0].duzina, redovi[0][1] - redovi[0][0])
        ploce = delovi("gornji", "uvucena", 800, 320, 720, 18, 3)
        self._bez_prolaza(ploce + vert + u_levom)
        self._bez_prolaza(ploce + hor + u_donjem)
        with self.assertRaises(ValueError):
            proveri_polja([0, 0], 2)
        self.assertEqual(proveri_polja([1, 0], 2), [[1], [0]])
        self.assertEqual(proveri_polja([[0, 1], [2]], 3), [[0, 1], [2]])
        oba = segmenti_u_poljima(hor, [kolone], "x")
        self.assertEqual(len(oba), 2)
        self.assertAlmostEqual(oba[0].z, hor[0].z)
        self.assertAlmostEqual(oba[1].z, hor[0].z)
        self.assertAlmostEqual(oba[0].x, kolone[0][0])
        self.assertAlmostEqual(oba[1].x, kolone[1][0])
        self._bez_prolaza(ploce + vert + oba)

    def test_horizontala_u_svom_polju(self):
        args = ("gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3)
        vert = vertikale(*args, 18, 1)
        x0, x1, z0, z1 = unutrasnjost(*args)
        kolone = polja_izmedju(x0, [(vert[0].x, vert[0].debljina)], x1)
        uzorak = horizontale(*args, 18, 1)[0]
        otvor = z1 - z0
        slobodno_dve = otvor - 36
        slobodno_jedna = otvor - 18
        komadi = komadi_po_poljima(
            uzorak,
            ["Horizontala 1", "Horizontala 2"],
            [2, 1],
            [[0], [1]],
            kolone,
            z0,
            z1,
            "z",
            [[100, 200, slobodno_dve - 300], [slobodno_jedna / 2, slobodno_jedna / 2]],
        )
        levo = [deo for deo in komadi if deo.naziv == "Horizontala 1"]
        desno = [deo for deo in komadi if deo.naziv == "Horizontala 2"]
        self.assertEqual(len(levo), 2)
        self.assertEqual(len(desno), 1)
        self.assertAlmostEqual(levo[0].x, kolone[0][0])
        self.assertAlmostEqual(levo[1].x, kolone[0][0])
        self.assertAlmostEqual(desno[0].x, kolone[1][0])
        self.assertAlmostEqual(levo[0].z, z0 + 100)
        self.assertAlmostEqual(levo[1].z, z0 + 100 + 18 + 200)
        self.assertAlmostEqual(desno[0].z, z0 + (otvor - 18) / 2)
        razmak_tri = (otvor - 54) / 4
        treci = z0 + 3 * razmak_tri + 36
        self.assertGreater(abs(desno[0].z - treci), 1)
        ploce = delovi("gornji", "uvucena", 800, 320, 720, 18, 3)
        self._bez_prolaza(ploce + vert + komadi)
        redovi = polja_izmedju(z0, [(levo[0].z, 18), (levo[1].z, 18)], z1)
        uspravne = komadi_po_poljima(
            vert[0],
            ["Vertikala 2"],
            [1],
            [[1]],
            redovi,
            x0,
            x1,
            "x",
        )
        self.assertEqual(len(uspravne), 1)
        self.assertAlmostEqual(uspravne[0].x, x0 + (x1 - x0 - 18) / 2)
        self.assertAlmostEqual(uspravne[0].z, redovi[1][0])

    def test_vertikala_odbija_tesko_mesto(self):
        self.assertEqual(vertikale("gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3, 18, 0), [])
        with self.assertRaises(ValueError):
            vertikale("gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3, 18, 1, prednje=400)
        with self.assertRaises(ValueError):
            vertikale("gornji", "uvucena", 800, 320, 720, 18, 18, 18, 18, 3, 18, 50)

    def _bez_prolaza(self, ploce):
        kutije = [_kutija(deo) for deo in ploce]
        for i in range(len(kutije)):
            for j in range(i + 1, len(kutije)):
                self.assertLessEqual(_preklop(kutije[i], kutije[j]), 0.01)

    def test_odbija_tijesan_gabarit(self):
        with self.assertRaises(ValueError):
            delovi("gornji", "uvucena", 30, 320, 720, 18, 3)
        with self.assertRaises(ValueError):
            delovi("donji", "preklopna", 800, 3, 720, 18, 3)
