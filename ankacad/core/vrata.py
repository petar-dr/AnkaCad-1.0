"""Vrata u gabaritu korpusa. Bez FreeCAD-a."""

import re

from ankacad.core.project import natpis_materijala, rastavi_dodatni

PODRAZUMEVANI_RAZMAK = 2
PODRAZUMEVANI_ZAZOR_UPADAJUCA = 3
TIP_PREKLOP = "preklop"
TIP_UPADAJUCA = "upadajuca"
TOLERANCIJA = 0.5
_OZNAKA = re.compile(r"^V(\d+)$")


def sledeca_oznaka(imena):
    """Sledeća slobodna oznaka vrata: V1, pa prvi broj veći od postojećih."""
    najveci = 0
    for ime in imena or []:
        poklapanje = _OZNAKA.match(str(ime or "").strip())
        if poklapanje:
            najveci = max(najveci, int(poklapanje.group(1)))
    return f"V{najveci + 1}"


def materijali_vrata(katalog, projekat):
    """Podrazumevan je materijal frontova. U izboru su i korpus i dodatni materijali."""
    projekat = projekat or {}
    zeljeni = []

    def dodaj(tekst):
        tekst = str(tekst or "").strip()
        if tekst and tekst not in zeljeni:
            zeljeni.append(tekst)

    dodaj(projekat.get("front_material"))
    dodaj(projekat.get("carcass_material"))
    for zapis in projekat.get("extra_materials") or []:
        if isinstance(zapis, str) and ": " in zapis:
            _, zapis = rastavi_dodatni(zapis)
        dodaj(zapis)
    po_natpisu = {}
    for materijal in katalog or []:
        if isinstance(materijal, dict):
            po_natpisu.setdefault(natpis_materijala(materijal), materijal)
    return [po_natpisu[natpis] for natpis in zeljeni if natpis in po_natpisu]


def _kutija(gabarit):
    x0, y0, z0, x1, y1, z1 = [float(v) for v in gabarit]
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    if z1 < z0:
        z0, z1 = z1, z0
    return x0, y0, z0, x1, y1, z1


def spojeni_otvor(otvori):
    """Unutrašnji otvor jednog korpusa ili grupe koja se dodiruje."""
    if not otvori:
        raise ValueError("Izaberi korpus.")
    kutije = [_kutija(otvor) for otvor in otvori]
    x0 = min(k[0] for k in kutije)
    x1 = max(k[3] for k in kutije)
    y0 = min(k[1] for k in kutije)
    y1 = max(k[4] for k in kutije)
    z0 = min(k[2] for k in kutije)
    z1 = max(k[5] for k in kutije)
    if x1 - x0 <= 0.01 or z1 - z0 <= 0.01:
        raise ValueError("Upadajuća vrata ne staju u unutrašnji otvor korpusa.")
    return x0, y0, z0, x1, y1, z1


def spojeni_gabarit(gabariti):
    if not gabariti:
        raise ValueError("Izaberi korpus.")
    kutije = [_kutija(g) for g in gabariti]
    return (
        min(k[0] for k in kutije),
        min(k[1] for k in kutije),
        min(k[2] for k in kutije),
        max(k[3] for k in kutije),
        max(k[4] for k in kutije),
        max(k[5] for k in kutije),
    )


def _preklop(a0, a1, b0, b1):
    return min(a1, b1) - max(a0, b0)


_PORUKA_DODIR = "Više korpusa možeš izabrati samo ako se dodiruju, jedan pored drugog ili jedan na drugom."


def _dodir(prvi, drugi):
    """Dodir bočnom stranom ili po visini. Prednje strane su u istoj ravni."""
    a = _kutija(prvi)
    b = _kutija(drugi)
    if abs(a[1] - b[1]) > TOLERANCIJA:
        return False
    if _preklop(a[1], a[4], b[1], b[4]) <= TOLERANCIJA:
        return False
    po_x = _preklop(a[0], a[3], b[0], b[3])
    po_z = _preklop(a[2], a[5], b[2], b[5])
    if po_x > 1.0 and po_z > 1.0:
        return False
    pored = -TOLERANCIJA <= po_x <= 1.0 and po_z > TOLERANCIJA
    jedan_na_drugom = -TOLERANCIJA <= po_z <= 1.0 and po_x > TOLERANCIJA
    return pored or jedan_na_drugom


def proveri_korpuse(stavke):
    """Jedan korpus, ili više njih ako čine grupu koja se dodiruje po širini ili visini."""
    stavke = list(stavke or [])
    if not stavke:
        raise ValueError("Izaberi korpus.")
    if len(stavke) == 1:
        return
    veze = [[] for _ in stavke]
    for i in range(len(stavke)):
        for j in range(i + 1, len(stavke)):
            if _dodir(stavke[i][1], stavke[j][1]):
                veze[i].append(j)
                veze[j].append(i)
    vidjeni = {0}
    red = [0]
    while red:
        trenutni = red.pop()
        for sused in veze[trenutni]:
            if sused not in vidjeni:
                vidjeni.add(sused)
                red.append(sused)
    if len(vidjeni) != len(stavke):
        raise ValueError(_PORUKA_DODIR)


def _zazor(vrednost):
    try:
        return float(vrednost or 0)
    except (TypeError, ValueError):
        raise ValueError("Zazor mora biti broj.")


def staje_u_dubinu(gabariti, razmak, debljina, tip=TIP_PREKLOP):
    """Pun preklop skraćuje korpus. Upadajuća vrata ostaju u ravni i ne skraćuju ga."""
    razmak = float(razmak)
    debljina = float(debljina)
    if razmak < 0:
        raise ValueError("Rastojanje između vrata i korpusa ne može biti negativno.")
    if debljina <= 0:
        raise ValueError("Izabrani materijal nema debljinu.")
    upadajuca = str(tip or TIP_PREKLOP) == TIP_UPADAJUCA
    if upadajuca:
        razmak = 0
        uvucenje = 0
        granica = debljina
        poruka = "Vrata su deblja od dubine korpusa."
    else:
        uvucenje = debljina + razmak
        granica = uvucenje
        poruka = "Vrata ne staju u dubinu korpusa. Smanji rastojanje."
    for gabarit in gabariti or []:
        _x0, y0, _z0, _x1, y1, _z1 = _kutija(gabarit)
        if granica >= (y1 - y0) - 0.01:
            raise ValueError(poruka)
    return uvucenje


def mere_vrata(gabarit, razmak, debljina, levo=0, desno=0, dole=0, gore=0, tip=TIP_PREKLOP):
    """Vrata stoje na prednjoj strani gabarita. Plus zazor smanjuje vrata, minus ih povećava."""
    x0, y0, z0, x1, _y1, z1 = _kutija(gabarit)
    levo = _zazor(levo)
    desno = _zazor(desno)
    dole = _zazor(dole)
    gore = _zazor(gore)
    uvucenje = staje_u_dubinu([gabarit], razmak, debljina, tip)
    sirina = (x1 - x0) - levo - desno
    visina = (z1 - z0) - dole - gore
    if sirina <= 0 or visina <= 0:
        raise ValueError("Vrata ne staju u gabarit korpusa. Smanji zazore.")
    if str(tip or TIP_PREKLOP) == TIP_UPADAJUCA:
        if x0 + levo < x0 - 0.01 or z0 + dole < z0 - 0.01 or x0 + levo + sirina > x1 + 0.01 or z0 + dole + visina > z1 + 0.01:
            raise ValueError("Upadajuća vrata ne mogu biti veća od unutrašnjeg otvora korpusa.")
    return {
        "x": x0 + levo,
        "y": y0,
        "z": z0 + dole,
        "duzina": visina,
        "sirina": sirina,
        "debljina": float(debljina),
        "osa_duzine": "z",
        "osa_sirine": "x",
        "uvlacenje": uvucenje,
        "levo": levo,
        "desno": desno,
        "dole": dole,
        "gore": gore,
    }
