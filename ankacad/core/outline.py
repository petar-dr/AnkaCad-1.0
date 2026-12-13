"""Kontura ploče koja nije pravougaonik iz Part Design tela. Bez FreeCAD-a."""


def oblik_konture(ivice):
    """Krug, trougao ili pravougaonik. Prazno ako kontura nije nijedno od toga.

    ivice: lista dict sa ključevima krug, prava i, za pravougaonik, ugao prema sledećoj ivici.
    """
    if not ivice:
        return ""
    if all(bool(ivica.get("krug")) for ivica in ivice):
        return "krug"
    if any(ivica.get("krug") for ivica in ivice):
        return ""
    if len(ivice) == 3 and all(ivica.get("prava") for ivica in ivice):
        return "trougao"
    if len(ivice) == 4 and all(ivica.get("prava") for ivica in ivice):
        uglovi = [ivica.get("ugao") for ivica in ivice]
        if all(isinstance(ugao, (int, float)) and abs(abs(ugao) - 90) <= 2 for ugao in uglovi):
            return "pravougaonik"
    return ""


def broj_smerova(oblik):
    """Trougao ima žicu duž svake od tri ivice. Krug ima jedan smer. Pravougaonik dva."""
    if oblik == "trougao":
        return 3
    if oblik == "krug":
        return 1
    if oblik == "pravougaonik":
        return 2
    return 0


def sledeci_smer(oblik, trenutni):
    broj = broj_smerova(oblik)
    if broj <= 1:
        return 0
    return (int(trenutni or 0) + 1) % broj
