"""Redovi krojné liste iz specifikacija ploče. Bez FreeCAD-a."""

from ankacad.core.kant import prikaz

KOLONE = (
    ("rb", "RB"),
    ("oznaka", "Oznaka"),
    ("duzina", "Dužina"),
    ("k1", "K1"),
    ("k2", "K2"),
    ("sirina", "Širina"),
    ("k3", "K3"),
    ("k4", "K4"),
    ("materijal", "Materijal"),
    ("debljina", "Debljina"),
    ("kolicina", "Količina"),
    ("sklop", "Sklop"),
)


def _mera(vrednost):
    broj = float(vrednost or 0)
    if abs(broj - round(broj)) < 1e-6:
        return str(int(round(broj)))
    return f"{broj:.1f}"


def _materijal(spec):
    materijal = spec.material or {}
    sifra = str(materijal.get("decor_code") or "").strip()
    naziv = str(materijal.get("name") or "").strip()
    return f"{sifra} {naziv}".strip()


def _ivice(spec):
    ivice = {kljuc: str((spec.edges or {}).get(kljuc) or "") for kljuc in ("K1", "K2", "K3", "K4")}
    duzina = float(spec.length)
    sirina = float(spec.width)
    if int(spec.grain or 0) % 2:
        duzina, sirina = sirina, duzina
        ivice = {"K1": ivice["K3"], "K2": ivice["K4"], "K3": ivice["K1"], "K4": ivice["K2"]}
    return duzina, sirina, ivice


def _kljuc(red):
    return tuple(red[kljuc] for kljuc, _naslov in KOLONE if kljuc not in ("rb", "kolicina"))


def redovi(specovi):
    """Iste ploče idu u jedan red, a količina je broj komada.

    Žica 1 menja dužinu sa širinom i par K1/K2 sa K3/K4.
    """
    rezultat = []
    po_kljucu = {}
    for spec in specovi or []:
        duzina, sirina, ivice = _ivice(spec)
        sifra = str((spec.material or {}).get("decor_code") or "")
        red = {
            "oznaka": str(spec.name or ""),
            "duzina": _mera(duzina),
            "k1": prikaz(ivice["K1"], spec.thickness, sifra, True),
            "k2": prikaz(ivice["K2"], spec.thickness, sifra, True),
            "sirina": _mera(sirina),
            "k3": prikaz(ivice["K3"], spec.thickness, sifra, True),
            "k4": prikaz(ivice["K4"], spec.thickness, sifra, True),
            "materijal": _materijal(spec),
            "debljina": _mera(spec.thickness),
            "sklop": str(spec.assembly or ""),
        }
        kljuc = _kljuc(red)
        postojeci = po_kljucu.get(kljuc)
        if postojeci is not None:
            postojeci["kolicina"] = str(int(postojeci["kolicina"]) + 1)
            continue
        red["kolicina"] = "1"
        po_kljucu[kljuc] = red
        rezultat.append(red)
    for indeks, red in enumerate(rezultat, start=1):
        red["rb"] = str(indeks)
    return rezultat
