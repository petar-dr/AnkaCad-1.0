import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from ankacad.core.materials import azuriraj, normalizuj, normalizuj_api_host, sacuvaj, tekstura_url, ucitaj


class MaterialsTest(unittest.TestCase):
    def test_host(self):
        self.assertEqual(normalizuj_api_host("192.168.1.58:8742"), "http://192.168.1.58:8742")
        self.assertEqual(normalizuj_api_host("http://host/"), "http://host")
        self.assertTrue(normalizuj_api_host("").startswith("http://"))

    def test_normalizuj_odbacuje_prazno(self):
        self.assertIsNone(normalizuj("nije dict"))
        cist = normalizuj({"decor_code": "U702", "name": "Kašmir", "thickness": 18, "panel_type": " Iverica "})
        self.assertEqual(cist["decor_code"], "U702")
        self.assertEqual(cist["panel_type"], "Iverica")
        self.assertEqual(normalizuj({"decor_code": "A"})["panel_type"], "")
        self.assertFalse(cist["texture"])

    def test_tekstura_url(self):
        self.assertEqual(
            tekstura_url({"image_url": "/media/panel_catalog/121FS02_18.png"}),
            "/media/panel_catalog/121FS02_18.jpg",
        )
        self.assertEqual(
            tekstura_url({"image_url": "http://host/media/panel_catalog/U702-ST9_18.png?v=1"}),
            "http://host/media/panel_catalog/U702-ST9_18.jpg?v=1",
        )
        self.assertEqual(tekstura_url({"image_url": ""}), "")
        self.assertEqual(normalizuj({"decor_code": "A", "texture_local": "a.jpg"})["texture_local"], "a.jpg")

    def test_kes(self):
        with tempfile.TemporaryDirectory() as tmp:
            put = os.path.join(tmp, "materijali.json")
            sacuvaj(put, [{"decor_code": "A", "name": "Jedan"}], azurirano="2026-01-01T10:00:00")
            zapis = ucitaj(put)
            self.assertEqual(zapis["azurirano"], "2026-01-01T10:00:00")
            self.assertEqual(zapis["materijali"][0]["decor_code"], "A")

    def test_azuriraj_lažni_transport(self):
        pozivi = []

        def transport(method, url, body, headers):
            pozivi.append((method, url))
            if url.endswith("/users/login"):
                return 200, json.dumps({"access_token": "t"})
            return 200, json.dumps({"data": [
                {"id": "1", "decor_code": "B", "name": "Dva", "thickness": 18, "manufacturer": "Egger", "panel_type": "MDF"},
                {"decor_code": ""},
            ]})

        with tempfile.TemporaryDirectory() as tmp:
            put = os.path.join(tmp, "materijali.json")
            zapis = azuriraj("http://host", "ana", "tajna", put, os.path.join(tmp, "thumbs"), transport)
        self.assertEqual(len(zapis["materijali"]), 1)
        self.assertEqual(zapis["materijali"][0]["decor_code"], "B")
        self.assertEqual(zapis["materijali"][0]["panel_type"], "MDF")
        self.assertEqual(pozivi[0][0], "POST")
        self.assertIn("/warehouse/panel-catalog/getAll", pozivi[1][1])


if __name__ == "__main__":
    unittest.main()
