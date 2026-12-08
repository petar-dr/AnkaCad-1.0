"""Korpus u dokumentu: oznaka, uloge ploča i primena mera. """

import FreeCAD

from ankacad.core.korpus import ULOGE, delovi, tip_iz_polozaja, uloga_iz_natpisa
from ankacad.objects.assembly import je_sklop
from ankacad.objects.panel import je_element, uskladi_kutiju


def _mm(vrednost):
    try:
        return float(FreeCAD.Units.Quantity(vrednost).getValueAs("mm"))
    except Exception:
        return float(vrednost or 0)


def _svojstvo(obj, ime, opis, sakrij=True):
    if ime not in obj.PropertiesList:
        obj.addProperty("App::PropertyString", ime, "Sklop", opis)
    if sakrij:
        try:
            obj.setEditorMode(ime, 2)
        except Exception:
            pass


def oznaci(part, vrsta, ledja):
    if "AnkaCadKorpus" not in part.PropertiesList:
        part.addProperty("App::PropertyBool", "AnkaCadKorpus", "Sklop", "Korpus")
    part.AnkaCadKorpus = True
    try:
        part.setEditorMode("AnkaCadKorpus", 2)
    except Exception:
        pass
    _svojstvo(part, "KorpusType", "Tip korpusa, donji ili gornji")
    _svojstvo(part, "BackType", "Tip leđa, preklopna ili uvučena")
    part.KorpusType = vrsta
    part.BackType = ledja


def postavi_ulogu(body, uloga):
    if "KorpusRole" not in body.PropertiesList:
        body.addProperty("App::PropertyString", "KorpusRole", "AnkaCad", "Uloga u korpusu")
    body.KorpusRole = uloga
    try:
        body.setEditorMode("KorpusRole", 2)
    except Exception:
        pass


def _uloga_objekta(obj):
    if "KorpusRole" in getattr(obj, "PropertiesList", []):
        ime = str(obj.KorpusRole or "").strip()
        if ime in ULOGE:
            return ime
    return uloga_iz_natpisa(getattr(obj, "Label", "")) or uloga_iz_natpisa(getattr(obj, "NameSr", ""))


def uloge(part):
    nadjene = {}
    for obj in getattr(part, "Group", []) or []:
        if not je_element(obj):
            continue
        ime = _uloga_objekta(obj)
        if ime in ULOGE and ime not in nadjene:
            nadjene[ime] = obj
    return nadjene


def je_korpus(obj):
    if not je_sklop(obj):
        return False
    return len(uloge(obj)) == len(ULOGE)


def procitaj(part):
    clanovi = uloge(part)
    sirina = _mm(part.Width)
    dubina = _mm(part.Depth)
    visina = _mm(part.Height)
    vrsta = str(getattr(part, "KorpusType", "") or "")
    ledja = str(getattr(part, "BackType", "") or "")
    if vrsta not in ("donji", "gornji") or ledja not in ("preklopna", "uvucena"):
        donja = clanovi["Donja ploča"]
        ledja_obj = clanovi["Leđa"]
        zakljucena, zakljucena_ledja = tip_iz_polozaja(
            sirina,
            visina,
            _mm(donja.Length),
            donja.Placement.Base.x,
            _mm(ledja_obj.Length),
            _mm(ledja_obj.Width),
        )
        if vrsta not in ("donji", "gornji"):
            vrsta = zakljucena
        if ledja not in ("preklopna", "uvucena"):
            ledja = zakljucena_ledja
    return {
        "ime": str(part.Label or part.Name),
        "vrsta": vrsta,
        "ledja": ledja,
        "sirina": sirina,
        "dubina": dubina,
        "visina": visina,
        "uloge": clanovi,
    }


def primeni(part, vrsta, ledja, sirina, dubina, visina):
    """Ploče i gabarit prate tip i mere. Debljine čita sa ploča."""
    clanovi = uloge(part)
    if len(clanovi) != len(ULOGE):
        raise ValueError("Korpusu nedostaje neka od ploča.")

    def debljina(ime):
        return _mm(clanovi[ime].Thickness)

    ploce = delovi(
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        debljina("Donja ploča"),
        debljina("Leđa"),
        donja=debljina("Donja ploča"),
        gornja=debljina("Gornja ploča"),
        leva=debljina("Leva stranica"),
        desna=debljina("Desna stranica"),
    )
    import ankacad.objects.assembly as sklopovi

    sklopovi._miruje = True
    try:
        for deo in ploce:
            element = clanovi[deo.naziv]
            element.Length = deo.duzina
            element.Width = deo.sirina
            element.Thickness = deo.debljina
            element.AxisLength = deo.osa_duzine
            element.AxisWidth = deo.osa_sirine
            polozaj = element.Placement
            polozaj.Base = FreeCAD.Vector(deo.x, deo.y, deo.z)
            polozaj.Rotation = FreeCAD.Rotation()
            element.Placement = polozaj
            uskladi_kutiju(element)
        oznaci(part, vrsta, ledja)
        part.Width = float(sirina)
        part.Depth = float(dubina)
        part.Height = float(visina)
    finally:
        sklopovi._miruje = False
    return [clanovi[deo.naziv] for deo in ploce]
