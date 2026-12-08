"""Pet ploča korpusa unutar gabarita. Bez FreeCAD-a."""

import re
from dataclasses import dataclass

_OZNAKA = re.compile(r"^K(\d+)$")
_ULOG = re.compile(r"^(Donja ploča|Gornja ploča|Leva stranica|Desna stranica|Leđa)(?: \d+)?$")
ULOGE = ("Donja ploča", "Gornja ploča", "Leva stranica", "Desna stranica", "Leđa")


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
):
    """Gornji: stranice preko obe ploče. Donji: dno preko stranica, stranice preko vrha.

    Uvučena leđa stoje između ostalih ploča. Preklopna leđa zatvaraju zadnju stranu.
    Sve ploče ostaju unutar širine, dubine i visine.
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
    if ledja not in ("uvucena", "preklopna"):
        raise ValueError("Leđa moraju biti uvučena ili preklopna.")
    if min(sirina, dubina, visina, donja, gornja, leva, desna, debljina_ledja) <= 0:
        raise ValueError("Mere i debljine moraju biti veće od nule.")
    if sirina <= leva + desna or visina <= donja + gornja:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj širinu ili visinu.")
    if ledja == "preklopna" and dubina <= debljina_ledja:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj dubinu.")
    dubina_ploca = dubina if ledja == "uvucena" else dubina - debljina_ledja
    if dubina_ploca <= 0:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj dubinu.")

    unutrasnja = sirina - leva - desna
    if vrsta == "gornji":
        ploce = [
            _ploce("Donja ploča", unutrasnja, dubina_ploca, donja, "x", "y", leva, 0, 0),
            _ploce("Gornja ploča", unutrasnja, dubina_ploca, gornja, "x", "y", leva, 0, visina - gornja),
            _ploce("Leva stranica", visina, dubina_ploca, leva, "z", "y", 0, 0, 0),
            _ploce("Desna stranica", visina, dubina_ploca, desna, "z", "y", sirina - desna, 0, 0),
        ]
    else:
        ploce = [
            _ploce("Donja ploča", sirina, dubina_ploca, donja, "x", "y", 0, 0, 0),
            _ploce("Gornja ploča", unutrasnja, dubina_ploca, gornja, "x", "y", leva, 0, visina - gornja),
            _ploce("Leva stranica", visina - donja, dubina_ploca, leva, "z", "y", 0, 0, donja),
            _ploce("Desna stranica", visina - donja, dubina_ploca, desna, "z", "y", sirina - desna, 0, donja),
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
    else:
        ploce.append(
            _ploce("Leđa", visina, sirina, debljina_ledja, "z", "x", 0, dubina - debljina_ledja, 0)
        )
    return ploce


def _ploce(naziv, duzina, sirina, debljina, osa_duzine, osa_sirine, x, y, z):
    if duzina <= 0 or sirina <= 0:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj širinu, visinu ili dubinu.")
    return Deo(naziv, duzina, sirina, debljina, osa_duzine, osa_sirine, x, y, z)
