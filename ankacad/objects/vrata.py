import FreeCAD

from ankacad.objects.korpus import je_korpus, svi_elementi


def je_vrata(obj):
    from ankacad.objects.panel import je_element

    return je_element(obj) and str(getattr(obj, "Key", "") or "") == "vrata"


def sva_vrata(doc):
    return [obj for obj in getattr(doc, "Objects", []) or [] if je_vrata(obj)]


def korpusi(doc):
    nadjeni = []
    for obj in getattr(doc, "Objects", []) or []:
        if je_korpus(obj):
            nadjeni.append(obj)
    nadjeni.sort(key=lambda obj: str(obj.Label or obj.Name))
    return nadjeni


def _polozaj_roditelja(element):
    """Shape već sadrži sopstveni Placement. Ovde ostaje samo pomeraj sklopa."""
    try:
        globalni = element.getGlobalPlacement()
        return globalni.multiply(element.Placement.inverse())
    except Exception:
        try:
            return element.getGlobalPlacement() * element.Placement.inverse()
        except Exception:
            return None


def _svetska_kutija(element):
    oblik = getattr(element, "Shape", None)
    if oblik is None:
        return None
    try:
        if oblik.isNull():
            return None
        kutija = oblik.BoundBox
    except Exception:
        return None
    polozaj = _polozaj_roditelja(element)
    if polozaj is None:
        return kutija
    tacke = []
    for x in (kutija.XMin, kutija.XMax):
        for y in (kutija.YMin, kutija.YMax):
            for z in (kutija.ZMin, kutija.ZMax):
                tacke.append(polozaj.multVec(FreeCAD.Vector(x, y, z)))
    return FreeCAD.BoundBox(
        min(t.x for t in tacke),
        min(t.y for t in tacke),
        min(t.z for t in tacke),
        max(t.x for t in tacke),
        max(t.y for t in tacke),
        max(t.z for t in tacke),
    )


def gabarit_korpusa(part):
    kutije = []
    for element in svi_elementi(part):
        kutija = _svetska_kutija(element)
        if kutija is not None:
            kutije.append(kutija)
    if not kutije:
        raise ValueError(f"Korpus {part.Label or part.Name} nema gabarit.")
    return (
        min(k.XMin for k in kutije),
        min(k.YMin for k in kutije),
        min(k.ZMin for k in kutije),
        max(k.XMax for k in kutije),
        max(k.YMax for k in kutije),
        max(k.ZMax for k in kutije),
    )


def uvlacenje(part):
    try:
        return float(getattr(part, "DoorDepthCut", 0) or 0)
    except (TypeError, ValueError):
        return 0.0


def otvor_korpusa(part):
    """Unutrašnje ivice leva–desna i dno–vrh. Dubina ostaje spoljni gabarit."""
    from ankacad.objects.korpus import uloge

    clanovi = uloge(part)
    kutije = {}
    for ime in ("Leva stranica", "Desna stranica", "Donja ploča", "Gornja ploča"):
        element = clanovi.get(ime)
        if element is None:
            raise ValueError(f"Korpus {part.Label or part.Name} nema ploču {ime}.")
        kutija = _svetska_kutija(element)
        if kutija is None:
            raise ValueError(f"Korpus {part.Label or part.Name} nema gabarit.")
        kutije[ime] = kutija
    _x0, y0, _z0, _x1, y1, _z1 = gabarit_za_vrata(part)
    otvor = (
        kutije["Leva stranica"].XMax,
        y0,
        kutije["Donja ploča"].ZMax,
        kutije["Desna stranica"].XMin,
        y1,
        kutije["Gornja ploča"].ZMin,
    )
    if otvor[3] - otvor[0] <= 0.01 or otvor[5] - otvor[2] <= 0.01:
        raise ValueError("Upadajuća vrata ne staju u unutrašnji otvor korpusa.")
    return otvor


def gabarit_za_vrata(part):
    """Spoljni gabarit pre skraćenja dubine. Prednja strana je tamo gde vrata počinju."""
    x0, y0, z0, x1, y1, z1 = gabarit_korpusa(part)
    rez = uvlacenje(part)
    return (x0, y0 - rez, z0, x1, y1, z1)


def _upisi_uvlacenje(part, vrednost):
    if "DoorDepthCut" not in part.PropertiesList:
        part.addProperty("App::PropertyFloat", "DoorDepthCut", "AnkaCad", "Koliko je korpus skraćen zbog vrata")
    part.DoorDepthCut = float(vrednost)
    try:
        part.setEditorMode("DoorDepthCut", 2)
    except Exception:
        pass


def potrebno_uvlacenje(doc, part):
    """Najveće skraćenje koje traže vrata montirana na ovaj korpus."""
    from ankacad.objects.panel import _mm

    najvece = 0.0
    for vrata in sva_vrata(doc):
        imena = {str(ime) for ime in (getattr(vrata, "DoorCorps", []) or [])}
        if str(part.Name) not in imena:
            continue
        if str(getattr(vrata, "DoorType", "") or "") == "upadajuca":
            continue
        try:
            razmak = float(vrata.DoorGap)
        except (TypeError, ValueError):
            razmak = 0.0
        try:
            debljina = _mm(vrata.Thickness)
        except (TypeError, ValueError):
            debljina = 0.0
        najvece = max(najvece, razmak + debljina)
    return najvece


def uskladi_korpuse(doc, imena):
    ciljevi = {str(ime) for ime in imena if str(ime or "")}
    for part in korpusi(doc):
        if part.Name in ciljevi:
            skrati_korpus(part, potrebno_uvlacenje(doc, part))


def skrati_korpus(part, novo_uvlacenje):
    """Skraćuje korpus sa prednje strane. Zadnja strana ostaje na mestu."""
    from ankacad.objects.korpus import primeni, procitaj

    novo = float(novo_uvlacenje)
    postojeci = uvlacenje(part)
    delta = novo - postojeci
    if abs(delta) >= 0.01:
        stanje = procitaj(part)
        primeni(
            part,
            stanje["vrsta"],
            stanje["ledja"],
            stanje["sirina"],
            stanje["dubina"] - delta,
            stanje["visina"],
            stanje["falc"],
        )
        baza = part.Placement.Base
        part.Placement.Base = FreeCAD.Vector(baza.x, baza.y + delta, baza.z)
    _upisi_uvlacenje(part, novo)
    return part


def oznaci(body, korpusi_imena, razmak, zazori=None, tip="preklop"):
    zazori = zazori or {}
    if "DoorType" not in body.PropertiesList:
        body.addProperty("App::PropertyString", "DoorType", "AnkaCad", "Tip vrata, preklop ili upadajuca")
    body.DoorType = "upadajuca" if str(tip) == "upadajuca" else "preklop"
    polja = (
        ("DoorGap", "Rastojanje između vrata i korpusa", razmak),
        ("DoorLeft", "Zazor vrata levo", zazori.get("levo", 0)),
        ("DoorRight", "Zazor vrata desno", zazori.get("desno", 0)),
        ("DoorBottom", "Zazor vrata dole", zazori.get("dole", 0)),
        ("DoorTop", "Zazor vrata gore", zazori.get("gore", 0)),
    )
    for ime, opis, vrednost in polja:
        if ime not in body.PropertiesList:
            body.addProperty("App::PropertyFloat", ime, "AnkaCad", opis)
        setattr(body, ime, float(vrednost))
    if "DoorCorps" not in body.PropertiesList:
        body.addProperty("App::PropertyStringList", "DoorCorps", "AnkaCad", "Korpusi na koje su vrata montirana")
    body.Key = "vrata"
    body.DoorCorps = [str(ime) for ime in korpusi_imena]
    try:
        body.setEditorMode("DoorType", 1)
        for ime, _opis, _vrednost in polja:
            body.setEditorMode(ime, 1)
        body.setEditorMode("DoorCorps", 1)
    except Exception:
        pass
    return body
