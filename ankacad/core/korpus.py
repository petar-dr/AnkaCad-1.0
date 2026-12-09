"""Pet ploča korpusa unutar gabarita. Bez FreeCAD-a."""

import re
from dataclasses import dataclass

_OZNAKA = re.compile(r"^K(\d+)$")
_ULOG = re.compile(r"^(Donja ploča|Gornja ploča|Leva stranica|Desna stranica|Leđa)(?: \d+)?$")
ULOGE = ("Donja ploča", "Gornja ploča", "Leva stranica", "Desna stranica", "Leđa")
STRANE = ("Donja ploča", "Gornja ploča", "Leva stranica", "Desna stranica")
TIPOVI_LEDJA = ("preklopna", "uvucena", "ufalcovana")


def uloga_iz_natpisa(natpis):
    """Donja ploča 2 i dalje znači donju ploču. Prazan string ako natpis nije uloga."""
    poklapanje = _ULOG.match(str(natpis or "").strip())
    if not poklapanje:
        return ""
    return poklapanje.group(1)


def tip_iz_polozaja(sirina, visina, donja_duzina, donja_x, ledja_duzina, ledja_sirina):
    """Donji ima dno pune širine. Preklopna leđa pokrivaju celu zadnju stranu."""
    donji = abs(float(donja_duzina) - float(sirina)) <= 0.5 and abs(float(donja_x)) <= 0.5
    preklop = abs(float(ledja_sirina) - float(sirina)) <= 0.5 and abs(float(ledja_duzina) - float(visina)) <= 0.5
    return ("donji" if donji else "gornji"), ("preklopna" if preklop else "uvucena")


def sledeca_oznaka(imena):
    """Sledeća slobodna oznaka korpusa: K1, pa prvi broj veći od postojećih."""
    najveci = 0
    for ime in imena or []:
        poklapanje = _OZNAKA.match(str(ime or "").strip())
        if poklapanje:
            najveci = max(najveci, int(poklapanje.group(1)))
    return f"K{najveci + 1}"


@dataclass
class Dzep:
    """Skica falca u lokalnim koordinatama ploče. Džep ide u materijal."""

    polozaj: tuple
    okret: str
    duzina: float
    sirina: float
    dubina: float


def _mere_ploce(deo):
    mere = {deo.osa_duzine: float(deo.duzina), deo.osa_sirine: float(deo.sirina)}
    mera_debljine = ({"x", "y", "z"} - set(mere)).pop()
    mere[mera_debljine] = float(deo.debljina)
    return mere


def dzep_falca(deo, pozicija, sirina_falca, dubina_falca):
    """Pocket na unutrašnjoj strani. None za leđa."""
    if deo.naziv not in STRANE:
        return None
    mere = _mere_ploce(deo)
    y0 = mere["y"] - float(pozicija) - float(sirina_falca)
    zleb = float(sirina_falca)
    dubina = float(dubina_falca)
    if deo.naziv == "Donja ploča":
        return Dzep((0.0, y0, mere["z"]), "", mere["x"], zleb, dubina)
    if deo.naziv == "Gornja ploča":
        return Dzep((0.0, y0 + zleb, 0.0), "x180", mere["x"], zleb, dubina)
    if deo.naziv == "Leva stranica":
        return Dzep((mere["x"], y0, mere["z"]), "y90", mere["z"], zleb, dubina)
    return Dzep((0.0, y0, 0.0), "y-90", mere["z"], zleb, dubina)


@dataclass
class Deo:
    naziv: str
    duzina: float
    sirina: float
    debljina: float
    osa_duzine: str
    osa_sirine: str
    x: float
    y: float
    z: float


def normalizuj_falc(falc=None):
    """Širina 4 mm, dubina 8 mm, odmak od zadnje strane 15 mm, sve četiri strane."""
    falc = falc if isinstance(falc, dict) else {}
    strane_ulaz = falc.get("strane") if isinstance(falc.get("strane"), dict) else {}

    def broj(kljuc, podrazumevano):
        try:
            return float(falc.get(kljuc, podrazumevano))
        except (TypeError, ValueError):
            return float(podrazumevano)

    return {
        "sirina": broj("sirina", 4),
        "dubina": broj("dubina", 8),
        "pozicija": broj("pozicija", 15),
        "strane": {ime: bool(strane_ulaz.get(ime, True)) for ime in STRANE},
    }


def argumenti_falca(falc):
    falc = normalizuj_falc(falc)
    return {
        "sirina_falca": falc["sirina"],
        "dubina_falca": falc["dubina"],
        "pozicija_falca": falc["pozicija"],
        "falc": falc["strane"],
    }


def parovi_falca(falc):
    """Leđa smeju da uđu u čekirane strane. To je falc, ne slučajan prolaz."""
    falc = normalizuj_falc(falc)
    return [frozenset(("Leđa", ime)) for ime, ukljucena in falc["strane"].items() if ukljucena]


def delovi(
    vrsta,
    ledja,
    sirina,
    dubina,
    visina,
    debljina,
    debljina_ledja,
    donja=None,
    gornja=None,
    leva=None,
    desna=None,
    sirina_falca=4,
    dubina_falca=8,
    pozicija_falca=15,
    falc=None,
):
    """Gornji: stranice preko obe ploče. Donji: dno preko stranica, stranice preko vrha.

    Uvučena leđa stoje između ostalih ploča. Preklopna leđa zatvaraju zadnju stranu.
    Ufalcovana leđa stoje u falcu: čekirana strana ostaje pune dubine i leđa ulaze u nju,
    a nečekirana se skraćuje otpozadi za poziciju falca. Sve ploče ostaju unutar gabarita.
    """
    vrsta = str(vrsta or "").strip()
    ledja = str(ledja or "").strip()
    sirina = float(sirina)
    dubina = float(dubina)
    visina = float(visina)
    debljina_ledja = float(debljina_ledja)
    donja = float(debljina if donja is None else donja)
    gornja = float(debljina if gornja is None else gornja)
    leva = float(debljina if leva is None else leva)
    desna = float(debljina if desna is None else desna)
    if vrsta not in ("gornji", "donji"):
        raise ValueError("Tip korpusa mora biti gornji ili donji.")
    if ledja not in TIPOVI_LEDJA:
        raise ValueError("Leđa moraju biti uvučena, preklopna ili ufalcovana.")
    if min(sirina, dubina, visina, donja, gornja, leva, desna, debljina_ledja) <= 0:
        raise ValueError("Mere i debljine moraju biti veće od nule.")
    if sirina <= leva + desna or visina <= donja + gornja:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj širinu ili visinu.")

    strane = {ime: True for ime in STRANE}
    if ledja == "ufalcovana":
        podaci = normalizuj_falc(
            {
                "sirina": sirina_falca,
                "dubina": dubina_falca,
                "pozicija": pozicija_falca,
                "strane": falc,
            }
        )
        sirina_falca = podaci["sirina"]
        dubina_falca = podaci["dubina"]
        pozicija_falca = podaci["pozicija"]
        strane = podaci["strane"]
        if min(sirina_falca, dubina_falca, pozicija_falca) <= 0:
            raise ValueError("Širina, dubina i pozicija falca moraju biti veće od nule.")
        if pozicija_falca + debljina_ledja >= dubina:
            raise ValueError("Korpus ne staje u zadate mere. Povećaj dubinu.")
        debljine_strana = {
            "Donja ploča": donja,
            "Gornja ploča": gornja,
            "Leva stranica": leva,
            "Desna stranica": desna,
        }
        for ime, ukljucena in strane.items():
            if not ukljucena:
                continue
            if dubina_falca >= debljine_strana[ime]:
                raise ValueError("Korpus ne staje u zadate mere. Smanji dubinu falca.")
            if pozicija_falca + sirina_falca > dubina:
                raise ValueError("Korpus ne staje u zadate mere. Povećaj dubinu.")
    elif ledja == "preklopna" and dubina <= debljina_ledja:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj dubinu.")

    def dubina_strane(ime):
        if ledja == "uvucena":
            return dubina
        if ledja == "preklopna":
            return dubina - debljina_ledja
        if strane[ime]:
            return dubina
        return dubina - pozicija_falca

    unutrasnja = sirina - leva - desna
    if vrsta == "gornji":
        ploce = [
            _ploce("Donja ploča", unutrasnja, dubina_strane("Donja ploča"), donja, "x", "y", leva, 0, 0),
            _ploce("Gornja ploča", unutrasnja, dubina_strane("Gornja ploča"), gornja, "x", "y", leva, 0, visina - gornja),
            _ploce("Leva stranica", visina, dubina_strane("Leva stranica"), leva, "z", "y", 0, 0, 0),
            _ploce("Desna stranica", visina, dubina_strane("Desna stranica"), desna, "z", "y", sirina - desna, 0, 0),
        ]
    else:
        ploce = [
            _ploce("Donja ploča", sirina, dubina_strane("Donja ploča"), donja, "x", "y", 0, 0, 0),
            _ploce("Gornja ploča", unutrasnja, dubina_strane("Gornja ploča"), gornja, "x", "y", leva, 0, visina - gornja),
            _ploce("Leva stranica", visina - donja, dubina_strane("Leva stranica"), leva, "z", "y", 0, 0, donja),
            _ploce("Desna stranica", visina - donja, dubina_strane("Desna stranica"), desna, "z", "y", sirina - desna, 0, donja),
        ]
    if ledja == "uvucena":
        ploce.append(
            _ploce(
                "Leđa",
                visina - donja - gornja,
                unutrasnja,
                debljina_ledja,
                "z",
                "x",
                leva,
                dubina - debljina_ledja,
                donja,
            )
        )
    elif ledja == "preklopna":
        ploce.append(
            _ploce("Leđa", visina, sirina, debljina_ledja, "z", "x", 0, dubina - debljina_ledja, 0)
        )
    else:
        x0 = (leva - dubina_falca) if strane["Leva stranica"] else leva
        x1 = (sirina - desna + dubina_falca) if strane["Desna stranica"] else (sirina - desna)
        z0 = (donja - dubina_falca) if strane["Donja ploča"] else donja
        z1 = (visina - gornja + dubina_falca) if strane["Gornja ploča"] else (visina - gornja)
        ploce.append(
            _ploce(
                "Leđa",
                z1 - z0,
                x1 - x0,
                debljina_ledja,
                "z",
                "x",
                x0,
                dubina - pozicija_falca - debljina_ledja,
                z0,
            )
        )
    return ploce


def _ploce(naziv, duzina, sirina, debljina, osa_duzine, osa_sirine, x, y, z):
    if duzina <= 0 or sirina <= 0:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj širinu, visinu ili dubinu.")
    return Deo(naziv, duzina, sirina, debljina, osa_duzine, osa_sirine, x, y, z)
