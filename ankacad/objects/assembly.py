import FreeCAD

from ankacad.core.assembly import TOLERANCIJA, izvestaj, odnos, primeni_os
from ankacad.objects.panel import je_element

_GABARIT = {"Width": 0, "Depth": 1, "Height": 2}
_VEKTORI = None
_miruje = False
_POSMATRAC = None


def _mm(vrednost):
    try:
        return float(FreeCAD.Units.Quantity(vrednost).getValueAs("mm"))
    except Exception:
        return float(vrednost or 0)


def _vektori():
    global _VEKTORI
    if _VEKTORI is None:
        _VEKTORI = (
            FreeCAD.Vector(1, 0, 0),
            FreeCAD.Vector(0, 1, 0),
            FreeCAD.Vector(0, 0, 1),
        )
    return _VEKTORI


def je_sklop(obj):
    return bool(getattr(obj, "AnkaCadSklop", False))


def natpis(obj):
    ime = str(getattr(obj, "NameSr", "") or "").strip()
    if ime:
        return ime
    return str(getattr(obj, "Label", "") or getattr(obj, "Name", "") or "")


def vec_u_sklopu(obj):
    for roditelj in getattr(obj, "InList", []) or []:
        if je_sklop(roditelj):
            return str(roditelj.Label or roditelj.Name)
    return str(getattr(obj, "AssemblyCode", "") or "").strip()


def izabrani_elementi(objekti):
    nadjeni = []
    vidjeni = set()
    for obj in objekti or []:
        telo = obj if je_element(obj) else None
        if telo is None:
            for roditelj in getattr(obj, "InList", []) or []:
                if je_element(roditelj):
                    telo = roditelj
                    break
        if telo is None or telo.Name in vidjeni:
            continue
        vidjeni.add(telo.Name)
        nadjeni.append(telo)
    return nadjeni


def postojeca_imena(doc):
    imena = []
    if doc is None:
        return imena
    for obj in doc.Objects:
        if je_sklop(obj):
            imena.append(str(obj.Label or ""))
        kod = str(getattr(obj, "AssemblyCode", "") or "").strip()
        if kod:
            imena.append(kod)
    return imena


def _oblik(obj):
    oblik = getattr(obj, "Shape", None)
    if oblik is None:
        return None
    try:
        if oblik.isNull():
            return None
    except Exception:
        return None
    return oblik


def _preklop(prvi, drugi):
    a, b = prvi.BoundBox, drugi.BoundBox
    duzine = (
        min(a.XMax, b.XMax) - max(a.XMin, b.XMin),
        min(a.YMax, b.YMax) - max(a.YMin, b.YMin),
        min(a.ZMax, b.ZMax) - max(a.ZMin, b.ZMin),
    )
    return min(duzine)


def proveri_dodir(elementi, dozvoljen_prolaz=None):
    imena = [natpis(element) for element in elementi]
    oblici = []
    for element, ime in zip(elementi, imena):
        oblik = _oblik(element)
        if oblik is None:
            return False, f"Element {ime} nema oblik."
        oblici.append(oblik)
    dozvoljen = {frozenset(par) for par in (dozvoljen_prolaz or [])}
    odnosi = []
    for i in range(len(oblici)):
        for j in range(i + 1, len(oblici)):
            try:
                rastojanje = float(oblici[i].distToShape(oblici[j])[0])
            except Exception:
                return False, f"Ne mogu da proverim dodir elemenata {imena[i]} i {imena[j]}."
            vrsta = odnos(rastojanje, _preklop(oblici[i], oblici[j]))
            if vrsta == "prolaz" and _falc_je_dozvoljen(elementi[i], elementi[j], dozvoljen):
                vrsta = "dodir"
            odnosi.append((i, j, vrsta))
    return izvestaj(imena, odnosi)


def _falc_je_dozvoljen(prvi, drugi, dozvoljen):
    if not dozvoljen:
        return False
    par = frozenset(
        (
            str(getattr(prvi, "KorpusRole", "") or ""),
            str(getattr(drugi, "KorpusRole", "") or ""),
        )
    )
    return "" not in par and par in dozvoljen


def _poravnanje(obj):
    duzina = str(getattr(obj, "AxisLength", "") or "")
    sirina = str(getattr(obj, "AxisWidth", "") or "")
    if duzina not in ("x", "y", "z") or sirina not in ("x", "y", "z") or duzina == sirina:
        return None
    debljina = ({"x", "y", "z"} - {duzina, sirina}).pop()
    mere = {
        duzina: _mm(obj.Length),
        sirina: _mm(obj.Width),
        debljina: _mm(obj.Thickness),
    }
    rotacija = obj.Placement.Rotation
    osi = {}
    for lokalna, mera, flex in ((duzina, "length", True), (sirina, "width", True), (debljina, "thickness", False)):
        indeks = "xyz".index(lokalna)
        svetski = rotacija.multVec(_vektori()[indeks])
        komponente = (abs(svetski.x), abs(svetski.y), abs(svetski.z))
        osa = komponente.index(max(komponente))
        if komponente[osa] < 0.9 or osa in osi:
            return None
        osi[osa] = {"flex": flex, "mera": mera}
    if len(osi) != 3:
        return None
    return mere["x"], mere["y"], mere["z"], osi


def _uglovi(placement, sx, sy, sz):
    tacke = []
    for x in (0.0, sx):
        for y in (0.0, sy):
            for z in (0.0, sz):
                tacke.append(placement.multVec(FreeCAD.Vector(x, y, z)))
    return tacke


def _interval(placement, sx, sy, sz, osa):
    koord = ["x", "y", "z"][osa]
    vrednosti = [getattr(tacka, koord) for tacka in _uglovi(placement, sx, sy, sz)]
    return min(vrednosti), max(vrednosti)


def _plan(deca, osa):
    elementi = []
    for element in deca:
        poravnato = _poravnanje(element)
        if poravnato is None:
            return None
        sx, sy, sz, osi = poravnato
        pocetak, kraj = _interval(element.Placement, sx, sy, sz, osa)
        opis = osi[osa]
        elementi.append(
            {
                "id": element.Name,
                "min": pocetak,
                "size": kraj - pocetak,
                "flex": opis["flex"],
                "mera": opis["mera"],
            }
        )
    return elementi


def _pomeri_min(obj, osa, cilj, sx, sy, sz):
    placement = obj.Placement
    trenutni, _kraj = _interval(placement, sx, sy, sz, osa)
    delta = cilj - trenutni
    if abs(delta) <= 1e-4:
        return
    baza = placement.Base
    koordinate = [baza.x, baza.y, baza.z]
    koordinate[osa] += delta
    placement.Base = FreeCAD.Vector(*koordinate)
    obj.Placement = placement


def _primeni_gabarit(part, osa, novi):
    deca = [obj for obj in (getattr(part, "Group", []) or []) if je_element(obj)]
    if len(deca) < 2:
        return False
    elementi = _plan(deca, osa)
    if not elementi:
        FreeCAD.Console.PrintWarning("Gabarit sklopa nije promenjen jer element nije poravnat sa osama.\n")
        return False
    rezultat = primeni_os(elementi, novi)
    if rezultat is None:
        return False
    po_imenu = {element.Name: element for element in deca}
    for ident, stanje in rezultat.items():
        element = po_imenu[ident]
        if stanje["flex"] and stanje["mera"] == "length":
            element.Length = stanje["size"]
        elif stanje["flex"] and stanje["mera"] == "width":
            element.Width = stanje["size"]
        poravnato = _poravnanje(element)
        if poravnato is None:
            continue
        sx, sy, sz, _osi = poravnato
        _pomeri_min(element, osa, stanje["min"], sx, sy, sz)
    return True


class _Gabarit:
    def slotChangedObject(self, obj, prop):
        global _miruje
        if _miruje or prop not in _GABARIT or not je_sklop(obj):
            return
        if getattr(obj, "Document", None) is None:
            return
        novi = _mm(getattr(obj, prop))
        elementi = _plan([deo for deo in (getattr(obj, "Group", []) or []) if je_element(deo)], _GABARIT[prop])
        if not elementi:
            return
        raspon = max(element["min"] + element["size"] for element in elementi) - min(
            element["min"] for element in elementi
        )
        if abs(novi - raspon) <= TOLERANCIJA:
            return
        _miruje = True
        try:
            if not _primeni_gabarit(obj, _GABARIT[prop], novi):
                setattr(obj, prop, raspon)
                return
            try:
                obj.Document.recompute()
            except Exception:
                pass
            try:
                from ankacad.gui.konfigurator_dock import zakazi_osvezi

                zakazi_osvezi()
            except Exception:
                pass
        finally:
            _miruje = False


def registruj():
    global _POSMATRAC
    if _POSMATRAC is not None:
        return
    _POSMATRAC = _Gabarit()
    FreeCAD.addDocumentObserver(_POSMATRAC)


def _interno_ime(natpis_sklopa):
    ime = "".join(znak if znak.isalnum() or znak in "_-" else "_" for znak in natpis_sklopa).strip("_")
    return (ime or "Sklop")[:80]


def _osiguraj(part):
    if "AnkaCadSklop" not in part.PropertiesList:
        part.addProperty("App::PropertyBool", "AnkaCadSklop", "Sklop", "Ručni sklop")
    part.AnkaCadSklop = True
    try:
        part.setEditorMode("AnkaCadSklop", 2)
    except Exception:
        pass
    for ime, opis in (("Width", "Širina"), ("Depth", "Dubina"), ("Height", "Visina")):
        if ime not in part.PropertiesList:
            part.addProperty("App::PropertyLength", ime, "Sklop", opis)


def _roditelj(obj):
    for kandidat in getattr(obj, "InList", []) or []:
        try:
            grupa = list(getattr(kandidat, "Group", []) or [])
        except Exception:
            grupa = []
        if obj in grupa:
            return kandidat
    return None


def _globalni_polozaj(obj):
    lanac = []
    trenutni = obj
    vidjeni = set()
    while getattr(trenutni, "Name", None) not in vidjeni:
        vidjeni.add(trenutni.Name)
        roditelj = _roditelj(trenutni)
        if roditelj is None:
            break
        lanac.append(trenutni.Name)
        trenutni = roditelj
    if hasattr(obj, "getGlobalPlacementOf"):
        return obj.getGlobalPlacementOf(obj, trenutni, ".".join(reversed(lanac)))
    return obj.getGlobalPlacement()


def _ubaci(part, obj):
    sacuvano = _globalni_polozaj(obj)
    part.addObject(obj)
    try:
        sada = _globalni_polozaj(obj)
        isti = sacuvano.Base.distanceToPoint(sada.Base) <= 0.01 and sacuvano.Rotation.isSame(sada.Rotation, 1e-6)
    except Exception:
        isti = False
    if isti:
        return
    obj.Placement = _globalni_polozaj(part).inverse() * sacuvano


def _raspon(elementi):
    rasponi = []
    for osa in range(3):
        plan = _plan(elementi, osa)
        if not plan:
            return None
        rasponi.append(
            max(element["min"] + element["size"] for element in plan) - min(element["min"] for element in plan)
        )
    return rasponi


def napravi(doc, elementi, natpis_sklopa):
    try:
        part = doc.addObject("App::Part", _interno_ime(natpis_sklopa))
    except Exception:
        part = doc.addObject("App::Part", "Sklop")
    part.Label = natpis_sklopa
    _osiguraj(part)
    for element in elementi:
        _ubaci(part, element)
        element.AssemblyCode = natpis_sklopa
    mere = _raspon(elementi)
    if mere is None:
        raise ValueError("Elementi nisu poravnati sa osama, gabarit se ne može izračunati.")
    part.Width, part.Depth, part.Height = mere
    return part


registruj()
