import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__)))))

from ankacad.core.outline import broj_smerova, oblik_konture, sledeci_smer


def _prava(ugao=None):
    return {"krug": False, "prava": True, "ugao": ugao}


class OutlineTest(unittest.TestCase):
    def test_oblik(self):
        self.assertEqual(oblik_konture([{"krug": True, "prava": False}]), "krug")
        self.assertEqual(oblik_konture([{"krug": True}, {"krug": True}]), "krug")
        self.assertEqual(oblik_konture([_prava(60), _prava(70), _prava(50)]), "trougao")
        self.assertEqual(oblik_konture([_prava(90), _prava(90), _prava(90), _prava(90)]), "pravougaonik")
        self.assertEqual(oblik_konture([_prava(80), _prava(100), _prava(80), _prava(100)]), "")
        self.assertEqual(oblik_konture([]), "")

    def test_smer_teksture(self):
        self.assertEqual(broj_smerova("trougao"), 3)
        self.assertEqual(broj_smerova("krug"), 1)
        self.assertEqual(broj_smerova("pravougaonik"), 2)
        self.assertEqual(sledeci_smer("trougao", 0), 1)
        self.assertEqual(sledeci_smer("trougao", 2), 0)
        self.assertEqual(sledeci_smer("krug", 0), 0)
        self.assertEqual(sledeci_smer("pravougaonik", 1), 0)


if __name__ == "__main__":
    unittest.main()
