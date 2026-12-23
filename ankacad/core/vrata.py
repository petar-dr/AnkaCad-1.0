"""Vrata u gabaritu korpusa. Bez FreeCAD-a."""

import json
import os
import re

from ankacad.core.project import natpis_materijala, rastavi_dodatni

PODRAZUMEVANI_RAZMAK = 2
PODRAZUMEVANI_ZAZOR_UPADAJUCA = 3
TIP_PREKLOP = "preklop"
TIP_UPADAJUCA = "upadajuca"
SMER_LEVA = "leva"
SMER_DESNA = "desna"
PODRAZUMEVANI_BROJ_SARKI = 2
PODRAZUMEVANI_PRECNIK_SARKE = 35
PODRAZUMEVANA_DUBINA_SARKE = 13
PODRAZUMEVANA_IVICA_SARKE = 4
PODRAZUMEVANO_OD_IVICE_SARKE = 100
TOLERANCIJA = 0.5
_OZNAKA = re.compile(r"^Vrata(\d+)$")


def sledeca_oznaka(imena):
    """Sledeća slobodna oznaka vrata: Vrata1, pa prvi broj veći od postojećih."""
    najveci = 0
    for ime in imena or []:
        poklapanje = _OZNAKA.match(str(ime or "").strip())
        if poklapanje:
            najveci = max(najveci, int(poklapanje.group(1)))
    return f"Vrata{najveci + 1}"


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


def linije_otvaranja(sirina, visina, smer, y=0.0):
    """Dve linije na prednjoj strani. Leva vrata idu ka sredini desne ivice, desna ka levoj."""
    sirina = float(sirina)
    visina = float(visina)
    y = float(y)
    sredina = visina / 2.0
    if str(smer or SMER_LEVA) == SMER_DESNA:
        return (
            ((sirina, y, visina), (0.0, y, sredina)),
            ((0.0, y, sredina), (sirina, y, 0.0)),
        )
    return (
        ((0.0, y, visina), (sirina, y, sredina)),
        ((sirina, y, sredina), (0.0, y, 0.0)),
    )


def podrazumevani_razmaci_sarki(visina, broj, gore=PODRAZUMEVANO_OD_IVICE_SARKE, dole=PODRAZUMEVANO_OD_IVICE_SARKE):
    """Od gore, između osa nadole, pa do dole. Gore i dole su 100 mm, ostalo se deli na cele milimetre."""
    from ankacad.core.korpus import jednaki_razmaci

    broj = int(broj)
    if broj < 2:
        raise ValueError("Vrata imaju najmanje dve šarke.")
    visina = int(round(float(visina)))
    gore = int(round(float(gore)))
    dole = int(round(float(dole)))
    ostatak = visina - gore - dole
    if ostatak < 0:
        raise ValueError("Šarke ne staju u visinu vrata. Smanji rastojanje od gornje i donje ivice.")
    return [gore] + jednaki_razmaci(ostatak, broj - 1) + [dole]


def polozaji_iz_razmaka(razmaci):
    """Ose šarki od donje ivice. Razmaci kreću od gornje ivice, šarka 1 je gore."""
    razmaci = [int(round(float(vrednost))) for vrednost in (razmaci or [])]
    if len(razmaci) < 3:
        raise ValueError("Vrata imaju najmanje dve šarke.")
    visina = sum(razmaci)
    polozaji = []
    z = visina
    for razmak in razmaci[:-1]:
        z -= razmak
        polozaji.append(z)
    polozaji.reverse()
    return polozaji


def polozaji_sarki(visina, broj, od_gore, od_dole):
    """Ose šarki od donje ivice. Šarka 1 je gornja."""
    return polozaji_iz_razmaka(podrazumevani_razmaci_sarki(visina, broj, od_gore, od_dole))


def razmaci_sarki(polozaji):
    return [polozaji[indeks + 1] - polozaji[indeks] for indeks in range(len(polozaji) - 1)]


def centar_sarke_x(sirina, precnik, ivica, smer):
    """Sredina rupe. Razdaljina od ivice meri se do rupe, ne do sredine."""
    if str(smer or SMER_LEVA) == SMER_DESNA:
        return float(sirina) - float(ivica) - float(precnik) / 2.0
    return float(ivica) + float(precnik) / 2.0


def proveri_sarke(sirina, visina, debljina, broj, precnik, dubina, ivica, razmaci):
    precnik = float(precnik)
    dubina = float(dubina)
    ivica = float(ivica)
    broj = int(broj)
    if precnik <= 0 or dubina <= 0:
        raise ValueError("Prečnik i dubina rupe šarke moraju biti veći od nule.")
    if ivica < 0:
        raise ValueError("Razdaljina rupe od ivice ne može biti negativna.")
    if dubina >= float(debljina) - 0.01:
        raise ValueError("Dubina rupe šarke mora biti manja od debljine vrata.")
    if ivica + precnik > float(sirina) + 0.01:
        raise ValueError("Rupa šarke ne staje u širinu vrata.")
    razmaci = [int(round(float(vrednost))) for vrednost in (razmaci or [])]
    if len(razmaci) != broj + 1:
        raise ValueError("Broj rastojanja ne odgovara broju šarki.")
    if any(vrednost < 0 for vrednost in razmaci):
        raise ValueError("Rastojanje šarke ne može biti negativno.")
    if any(abs(float(vrednost) - int(round(float(vrednost)))) > 0.01 for vrednost in razmaci):
        raise ValueError("Rastojanja šarki moraju biti ceo broj.")
    if sum(razmaci) != int(round(float(visina))):
        raise ValueError("Zbir rastojanja šarki mora biti jednak visini vrata.")
    polozaji = polozaji_iz_razmaka(razmaci)
    poluprecnik = precnik / 2.0
    if polozaji[0] - poluprecnik < -0.01 or polozaji[-1] + poluprecnik > float(visina) + 0.01:
        raise ValueError("Rupa šarke ne staje u visinu vrata.")
    if razmaci_sarki(polozaji) and min(razmaci_sarki(polozaji)) < precnik - 0.01:
        raise ValueError("Šarke se preklapaju. Smanji broj šarki ili povećaj razmak.")
    return polozaji


def ucitaj_prikaz_otvaranja(putanja):
    """Linije smera otvaranja su vidljive dok se ne sakriju u podešavanjima."""
    if not putanja or not os.path.isfile(putanja):
        return True
    try:
        with open(putanja, encoding="utf-8") as fajl:
            podaci = json.load(fajl)
    except Exception:
        return True
    if not isinstance(podaci, dict):
        return True
    return bool(podaci.get("prikaz", True))


def sacuvaj_prikaz_otvaranja(putanja, prikaz):
    folder = os.path.dirname(putanja)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(putanja, "w", encoding="utf-8") as fajl:
        json.dump({"prikaz": bool(prikaz)}, fajl, ensure_ascii=False, indent=2)
        fajl.write("\n")
    return bool(prikaz)
