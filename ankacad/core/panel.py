import re
from dataclasses import dataclass, field

from ankacad.core.project import natpis_materijala, rastavi_dodatni

_OZNAKA = re.compile(r"^E(\d+)$")


@dataclass
class PanelSpec:
    name: str
    length: float
    width: float
    thickness: float
    material: dict | None = None
    edges: dict = field(default_factory=dict)
    edge_materials: dict = field(default_factory=dict)
    key: str = "loose"
    assembly: str = ""
    axis_length: str = "x"
    axis_width: str = "y"
    grain: int = 0
    texture_turn: int = 0


def materijali_elementa(katalog, projekat):
    """Novi element bira samo korpus i dodatne materijale projekta, tim redom."""
    projekat = projekat or {}
    zeljeni = []

    def dodaj(tekst):
        tekst = str(tekst or "").strip()
        if tekst and tekst not in zeljeni:
            zeljeni.append(tekst)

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


def dozvoljeni_kant_materijali(element_natpis, projekat):
    """Materijal elementa, pa materijali upisani u projekat, bez ponavljanja."""
    dozvoljeni = []

    def dodaj(tekst):
        tekst = str(tekst or "").strip()
        if tekst and tekst not in dozvoljeni:
            dozvoljeni.append(tekst)

    dodaj(element_natpis)
    projekat = projekat or {}
    dodaj(projekat.get("carcass_material"))
    dodaj(projekat.get("front_material"))
    dodaj(projekat.get("back_material"))
    for zapis in projekat.get("extra_materials") or []:
        if isinstance(zapis, str) and ": " in zapis:
            _, zapis = rastavi_dodatni(zapis)
        dodaj(zapis)
    return dozvoljeni


def sledeca_oznaka(postojece):
    """Sledeća slobodna oznaka: E, pa prvi broj veći od svih koje već postoje."""
    najveci = 0
    for ime in postojece or []:
        poklapanje = _OZNAKA.match(str(ime or "").strip())
        if poklapanje:
            najveci = max(najveci, int(poklapanje.group(1)))
    return f"E{najveci + 1}"


def proveri(spec):
    if spec.length <= 0 or spec.width <= 0 or spec.thickness <= 0:
        raise ValueError("Dužina, širina i debljina moraju biti veće od nule.")
    if spec.axis_length == spec.axis_width:
        raise ValueError("Dužina i širina ne mogu ići istom osom.")
    ose = {spec.axis_length, spec.axis_width}
    if not ose <= {"x", "y", "z"}:
        raise ValueError("Osa ploče mora biti x, y ili z.")
    return spec


def ose_teksture(axis_length, axis_width, ima_smer, okret=0):
    """S i T ose slike. Žica na fotografiji je uspravna; smer materijala je vodi duž dužine.

    okret 1 okreće tu orijentaciju za 90 stepeni i ne menja dužinu ni širinu ploče.
    """
    if ima_smer:
        osa_s, osa_t = axis_width, axis_length
    else:
        osa_s, osa_t = axis_length, axis_width
    if int(okret or 0) % 2:
        return osa_t, osa_s
    return osa_s, osa_t


def velicine(spec):
    """Vraća (sx, sy, sz) kutije u milimetrima."""
    proveri(spec)
    ostalo = ({"x", "y", "z"} - {spec.axis_length, spec.axis_width}).pop()
    mere = {
        spec.axis_length: float(spec.length),
        spec.axis_width: float(spec.width),
        ostalo: float(spec.thickness),
    }
    return mere["x"], mere["y"], mere["z"]
