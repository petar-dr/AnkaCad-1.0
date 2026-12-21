import json
import os
import sqlite3
import tempfile
import unittest

from ankacad.core.project import (
    ime_dokumenta,
    je_hdf,
    obavezno_popunjeno,
    osvezi_slot,
    rastavi_dodatni,
    rastavi_natpis,
    slot_dodatnog,
    slot_za,
    slotovi,
    spoji_dodatni,
    ucitaj_sifarnik,
    zamene,
)


class ProjectTest(unittest.TestCase):
    def test_ime_dokumenta(self):
        self.assertEqual(ime_dokumenta("Kuhinja", "P-01"), "Kuhinja_P-01")
        self.assertEqual(ime_dokumenta("Kuhinja", "  "), "Kuhinja")
        self.assertEqual(ime_dokumenta("  ", "Hodnik"), "Projekat_Hodnik")

    def test_hdf_nije_za_korpus_i_front(self):
        self.assertTrue(je_hdf({"panel_type": " HDF "}))
        self.assertFalse(je_hdf({"panel_type": "Univer"}))
        self.assertFalse(je_hdf({}))
        self.assertFalse(je_hdf(None))

    def test_obavezno_popunjeno(self):
        self.assertFalse(obavezno_popunjeno(None))
        self.assertFalse(obavezno_popunjeno({"name": "Hodnik", "carcass_material": "", "front_material": "Front"}))
        self.assertFalse(obavezno_popunjeno({"name": "  ", "carcass_material": "Korpus", "front_material": "Front"}))
        self.assertTrue(
            obavezno_popunjeno({"name": "Hodnik", "carcass_material": "Korpus", "front_material": "Front"})
        )

    def test_zamena_instance(self):
        self.assertEqual(rastavi_natpis("U702  Kašmir  (18 mm)"), ("U702", "Kašmir", 18.0))
        stari = {
            "carcass_material": "U702  Kašmir  (18 mm)",
            "front_material": "F206  Front  (18 mm)",
            "extra_materials": ["Leđa: HDF  Beli  (3 mm)"],
        }
        novi = {
            "carcass_material": "W980  Bela  (18 mm)",
            "front_material": "F206  Front  (18 mm)",
            "extra_materials": ["Leđa: HDF  Sivi  (3 mm)", "Sokla"],
        }
        self.assertEqual(
            zamene(stari, novi),
            [
                ("korpus", "U702  Kašmir  (18 mm)", "W980  Bela  (18 mm)"),
                (slot_dodatnog("HDF  Beli  (3 mm)"), "HDF  Beli  (3 mm)", "HDF  Sivi  (3 mm)"),
            ],
        )
        self.assertEqual(slot_za(novi, "W980  Bela  (18 mm)"), "korpus")
        self.assertEqual(slot_za(novi, "Nema"), "")

    def test_brisanje_dodatnog_ne_pomera_slot(self):
        stari = {
            "carcass_material": "A",
            "front_material": "B",
            "extra_materials": ["A  (18 mm)", "B  (18 mm)"],
        }
        novi = {
            "carcass_material": "A",
            "front_material": "B",
            "extra_materials": ["B  (18 mm)"],
        }
        self.assertEqual(zamene(stari, novi), [])
        self.assertEqual(slot_za(stari, "A  (18 mm)"), slot_dodatnog("A  (18 mm)"))
        self.assertEqual(slot_za(novi, "B  (18 mm)"), slot_dodatnog("B  (18 mm)"))
        self.assertEqual(osvezi_slot("dodatni:1", stari), slot_dodatnog("B  (18 mm)"))

    def test_zamena_dodatnog_na_istom_mestu(self):
        stari = {
            "carcass_material": "Korpus",
            "front_material": "Front",
            "extra_materials": ["A  (18 mm)", "B  (18 mm)"],
        }
        novi = {
            "carcass_material": "Korpus",
            "front_material": "Front",
            "extra_materials": ["C  (18 mm)", "B  (18 mm)"],
        }
        self.assertEqual(
            zamene(stari, novi),
            [(slot_dodatnog("A  (18 mm)"), "A  (18 mm)", "C  (18 mm)")],
        )

    def test_pomeranje_dodatnog_nije_zamena(self):
        stari = {
            "carcass_material": "Korpus",
            "front_material": "Front",
            "extra_materials": ["A  (18 mm)", "B  (18 mm)"],
        }
        novi = {
            "carcass_material": "Korpus",
            "front_material": "Front",
            "extra_materials": ["B  (18 mm)", "A  (18 mm)"],
        }
        self.assertEqual(zamene(stari, novi), [])
        self.assertEqual(slot_za(novi, "A  (18 mm)"), slot_dodatnog("A  (18 mm)"))

    def test_materijal_ledja_nije_obavezan(self):
        podaci = {"name": "Hodnik", "carcass_material": "Korpus", "front_material": "Front"}
        self.assertTrue(obavezno_popunjeno(podaci))
        self.assertEqual([slot for slot, _natpis in slotovi(podaci)], ["korpus", "front"])
        podaci["back_material"] = "HDF  Beli  (3 mm)"
        self.assertEqual(slot_za(podaci, "HDF  Beli  (3 mm)"), "ledja")
        self.assertTrue(obavezno_popunjeno(podaci))

    def test_dodatni_materijal(self):
        self.assertEqual(spoji_dodatni("Leđa", "HDF beli"), "Leđa: HDF beli")
        self.assertEqual(spoji_dodatni("", "HDF beli"), "HDF beli")
        self.assertEqual(spoji_dodatni("Sokla", ""), "")
        self.assertEqual(rastavi_dodatni("Leđa: HDF beli"), ("Leđa", "HDF beli"))
        self.assertEqual(rastavi_dodatni("HDF beli"), ("", "HDF beli"))

    def test_sifarnik_json(self):
        with tempfile.TemporaryDirectory() as folder:
            putanja = os.path.join(folder, "materijali.json")
            with open(putanja, "w", encoding="utf-8") as f:
                json.dump(
                    {"materijali": [{"decor_code": "121FS02", "name": "Hladno Bela Kora", "thickness": 18}]},
                    f,
                )
            stavke = ucitaj_sifarnik(folder)
            self.assertEqual(stavke[0]["decor_code"], "121FS02")

    def test_sifarnik_sqlite(self):
        with tempfile.TemporaryDirectory() as folder:
            putanja = os.path.join(folder, "materials.db")
            veza = sqlite3.connect(putanja)
            veza.execute("CREATE TABLE materials (decor_code TEXT, name TEXT, thickness REAL)")
            veza.execute("INSERT INTO materials VALUES ('U702', 'Kašmir', 18)")
            veza.commit()
            veza.close()
            stavke = ucitaj_sifarnik(folder)
            self.assertEqual(stavke[0]["name"], "Kašmir")

    def test_rezerva(self):
        with tempfile.TemporaryDirectory() as folder:
            stavke = ucitaj_sifarnik(folder)
            self.assertTrue(stavke)
            self.assertTrue(any(m.get("decor_code") == "U702" for m in stavke))


if __name__ == "__main__":
    unittest.main()
