"""Korpus u dokumentu: oznaka, uloge ploča i primena mera. """

import FreeCAD

from ankacad.core.korpus import (
    TIPOVI_LEDJA,
    ULOGE,
    argumenti_falca,
    delovi,
    dzep_falca,
    normalizuj_falc,
    tip_iz_polozaja,
    uloga_iz_natpisa,
)

_FALC_STRANE = (
    ("FalcBottom", "Donja ploča"),
    ("FalcTop", "Gornja ploča"),
    ("FalcLeft", "Leva stranica"),
    ("FalcRight", "Desna stranica"),
)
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


def _broj(obj, ime, opis):
    if ime not in obj.PropertiesList:
        obj.addProperty("App::PropertyFloat", ime, "Sklop", opis)
    try:
        obj.setEditorMode(ime, 2)
    except Exception:
        pass


def _zastavica(obj, ime, opis):
    if ime not in obj.PropertiesList:
        obj.addProperty("App::PropertyBool", ime, "Sklop", opis)
    try:
        obj.setEditorMode(ime, 2)
    except Exception:
        pass


def _falc_iz_objekta(part):
    svojstva = getattr(part, "PropertiesList", [])
    strane = {}
    for ime, uloga in _FALC_STRANE:
        strane[uloga] = bool(getattr(part, ime)) if ime in svojstva else True
    return normalizuj_falc(
        {
            "sirina": getattr(part, "FalcWidth", 4) if "FalcWidth" in svojstva else 4,
            "dubina": getattr(part, "FalcDepth", 8) if "FalcDepth" in svojstva else 8,
            "pozicija": getattr(part, "FalcPosition", 15) if "FalcPosition" in svojstva else 15,
            "strane": strane,
        }
    )


def _upisi_falc(part, falc):
    falc = normalizuj_falc(falc if falc is not None else _falc_iz_objekta(part))
    _broj(part, "FalcWidth", "Širina falca")
    _broj(part, "FalcDepth", "Dubina falca")
    _broj(part, "FalcPosition", "Pozicija falca od zadnje strane")
    part.FalcWidth = float(falc["sirina"])
    part.FalcDepth = float(falc["dubina"])
    part.FalcPosition = float(falc["pozicija"])
    for ime, uloga in _FALC_STRANE:
        _zastavica(part, ime, f"Falc na ploči {uloga}")
        setattr(part, ime, bool(falc["strane"][uloga]))
    return falc


def oznaci(part, vrsta, ledja, falc=None):
    if "AnkaCadKorpus" not in part.PropertiesList:
        part.addProperty("App::PropertyBool", "AnkaCadKorpus", "Sklop", "Korpus")
    part.AnkaCadKorpus = True
    try:
        part.setEditorMode("AnkaCadKorpus", 2)
    except Exception:
        pass
    _svojstvo(part, "KorpusType", "Tip korpusa, donji ili gornji")
    _svojstvo(part, "BackType", "Tip leđa, preklopna, uvučena ili ufalcovana")
    part.KorpusType = vrsta
    part.BackType = ledja
    _upisi_falc(part, falc)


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
    if vrsta not in ("donji", "gornji") or ledja not in TIPOVI_LEDJA:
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
        if ledja not in TIPOVI_LEDJA:
            ledja = zakljucena_ledja
    return {
        "ime": str(part.Label or part.Name),
        "vrsta": vrsta,
        "ledja": ledja,
        "sirina": sirina,
        "dubina": dubina,
        "visina": visina,
        "falc": _falc_iz_objekta(part),
        "uloge": clanovi,
    }


def primeni(part, vrsta, ledja, sirina, dubina, visina, falc=None):
    """Ploče i gabarit prate tip i mere. Debljine čita sa ploča."""
    clanovi = uloge(part)
    if len(clanovi) != len(ULOGE):
        raise ValueError("Korpusu nedostaje neka od ploča.")
    if falc is None:
        falc = _falc_iz_objekta(part)
    falc = normalizuj_falc(falc)

    def debljina(ime):
        return _mm(clanovi[ime].Thickness)

    dodatno = argumenti_falca(falc) if str(ledja) == "ufalcovana" else {}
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
        **dodatno,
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
            postavi_falc(element, deo, falc if str(ledja) == "ufalcovana" else None)
        oznaci(part, vrsta, ledja, falc)
        part.Width = float(sirina)
        part.Depth = float(dubina)
        part.Height = float(visina)
    finally:
        sklopovi._miruje = False
    return [clanovi[deo.naziv] for deo in ploce]


def _oblik(body):
    for dete in getattr(body, "Group", []) or []:
        if "AnkaCadOblik" in getattr(dete, "PropertiesList", []) and dete.AnkaCadOblik:
            return dete
    return None


def _oznaka_falca(obj):
    if "AnkaCadFalc" not in obj.PropertiesList:
        obj.addProperty("App::PropertyBool", "AnkaCadFalc", "AnkaCad", "Falc leđa")
    obj.AnkaCadFalc = True
    try:
        obj.setEditorMode("AnkaCadFalc", 2)
    except Exception:
        pass


def _falc_deo(body):
    return [
        dete
        for dete in list(getattr(body, "Group", []) or [])
        if "AnkaCadFalc" in getattr(dete, "PropertiesList", []) and dete.AnkaCadFalc
    ]


def _ukloni_falc(body):
    imena = []
    for dete in _falc_deo(body):
        try:
            imena.append((0 if dete.TypeId == "PartDesign::Pocket" else 1, dete.Name))
        except Exception:
            continue
    if not imena:
        return
    oblik = _oblik(body)
    if oblik is not None:
        try:
            body.Tip = oblik
        except Exception:
            pass
    dokument = body.Document
    for _red, ime in sorted(imena):
        if dokument.getObject(ime) is not None:
            dokument.removeObject(ime)


def _okret_skice(oznaka):
    if oznaka == "y90":
        return FreeCAD.Rotation(FreeCAD.Vector(0, 1, 0), 90)
    if oznaka == "y-90":
        return FreeCAD.Rotation(FreeCAD.Vector(0, 1, 0), -90)
    if oznaka == "x180":
        return FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), 180)
    return FreeCAD.Rotation()


def _pravougaonik(skica, duzina, sirina):
    import Part

    skica.addGeometry(Part.LineSegment(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(duzina, 0, 0)), False)
    skica.addGeometry(Part.LineSegment(FreeCAD.Vector(duzina, 0, 0), FreeCAD.Vector(duzina, sirina, 0)), False)
    skica.addGeometry(Part.LineSegment(FreeCAD.Vector(duzina, sirina, 0), FreeCAD.Vector(0, sirina, 0)), False)
    skica.addGeometry(Part.LineSegment(FreeCAD.Vector(0, sirina, 0), FreeCAD.Vector(0, 0, 0)), False)


def postavi_falc(body, deo, falc):
    """Pocket na čekiranoj strani. Bez falca skida postojeći isecak."""
    _ukloni_falc(body)
    podaci = normalizuj_falc(falc) if falc else None
    if podaci is None or not podaci["strane"].get(deo.naziv):
        return
    dzep = dzep_falca(deo, podaci["pozicija"], podaci["sirina"], podaci["dubina"])
    if dzep is None:
        return
    skica = body.newObject("Sketcher::SketchObject", "FalcSkica")
    skica.Label = "Falc skica"
    _oznaka_falca(skica)
    skica.Placement = FreeCAD.Placement(FreeCAD.Vector(*dzep.polozaj), _okret_skice(dzep.okret))
    _pravougaonik(skica, dzep.duzina, dzep.sirina)
    try:
        skica.ViewObject.Visibility = False
        skica.ViewObject.ShowInTree = False
    except Exception:
        pass
    pocket = body.newObject("PartDesign::Pocket", "Falc")
    pocket.Label = "Falc"
    _oznaka_falca(pocket)
    pocket.Profile = skica
    pocket.Length = float(dzep.dubina)
    pocket.Reversed = False
    pocket.Type = "Length"
