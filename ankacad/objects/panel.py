import os

import FreeCAD
import Part

from ankacad import CACHE_PATH, DATA_DIR, THUMB_DIR
from ankacad.core.kant import fmt, kutije, prikaz, rastavi, ucitaj as ucitaj_kant, zapis
from ankacad.core.materials import lokalna_tekstura, ucitaj
from ankacad.core.panel import ose_teksture, proveri, sledeca_oznaka, velicine

_IVICE = ("EdgeK1", "EdgeK2", "EdgeK3", "EdgeK4")


def _mm(vrednost):
    try:
        return float(FreeCAD.Units.Quantity(vrednost).getValueAs("mm"))
    except Exception:
        return float(vrednost or 0)


def _svojstvo(obj, tip, ime, grupa, opis, podrazumevano=None):
    if ime not in obj.PropertiesList:
        obj.addProperty(tip, ime, grupa, opis)
        if podrazumevano is not None:
            setattr(obj, ime, podrazumevano)


def osiguraj_svojstva(obj):
    _svojstvo(obj, "App::PropertyString", "Key", "AnkaCad", "Ključ ploče", "loose")
    _svojstvo(obj, "App::PropertyString", "Outline", "AnkaCad", "Kontura ploče: pravougaonik, trougao ili krug", "")
    _svojstvo(obj, "App::PropertyString", "NameSr", "AnkaCad", "Oznaka elementa", "")
    _svojstvo(obj, "App::PropertyString", "AssemblyCode", "AnkaCad", "Oznaka sklopa", "")
    _svojstvo(obj, "App::PropertyLength", "Length", "AnkaCad", "Dužina duž žice", 720)
    _svojstvo(obj, "App::PropertyLength", "Width", "AnkaCad", "Širina popreko na žicu", 400)
    _svojstvo(obj, "App::PropertyLength", "Thickness", "AnkaCad", "Debljina", 18)
    _svojstvo(obj, "App::PropertyEnumeration", "AxisLength", "AnkaCad", "Osa dužine")
    _svojstvo(obj, "App::PropertyEnumeration", "AxisWidth", "AnkaCad", "Osa širine")
    for ime, podrazumevano in (("AxisLength", "x"), ("AxisWidth", "y")):
        try:
            enumeracije = list(obj.getEnumerationsOfProperty(ime))
        except Exception:
            enumeracije = []
        if enumeracije != ["x", "y", "z"]:
            setattr(obj, ime, ["x", "y", "z"])
        if str(getattr(obj, ime) or "") not in ("x", "y", "z"):
            setattr(obj, ime, podrazumevano)
    _svojstvo(obj, "App::PropertyInteger", "Grain", "AnkaCad", "Smer žice, 0 ili 1", 0)
    for ime in _IVICE:
        _svojstvo(obj, "App::PropertyString", ime, "AnkaCad Kant", "Širina/debljina trake i šifra materijala", "")
    _spoji_stari_kant(obj)
    for ime, opis in (
        ("MaterialId", "Id materijala"),
        ("MaterialCode", "Šifra dekora"),
        ("MaterialName", "Naziv materijala"),
        ("MaterialMaker", "Proizvođač"),
    ):
        _svojstvo(obj, "App::PropertyString", ime, "AnkaCad Materijal", opis, "")
    _svojstvo(obj, "App::PropertyString", "MaterialSlot", "AnkaCad Materijal", "Stavka materijala u projektu", "")
    _svojstvo(obj, "App::PropertyString", "MaterialTexture", "AnkaCad Materijal", "JPEG tekstura za 3D", "")
    for kljuc in ("K1", "K2", "K3", "K4"):
        _svojstvo(obj, "App::PropertyString", f"EdgeSlot{kljuc}", "AnkaCad Kant", "Stavka materijala ivice u projektu", "")
    for ime in ("MaterialSlot", "EdgeSlotK1", "EdgeSlotK2", "EdgeSlotK3", "EdgeSlotK4"):
        try:
            obj.setEditorMode(ime, 2)
        except Exception:
            pass
    _svojstvo(obj, "App::PropertyInteger", "TextureTurn", "AnkaCad Materijal", "Okret teksture u 3D, 0 ili 1", 0)
    _svojstvo(obj, "App::PropertyColor", "Color", "AnkaCad", "Boja u 3D", (0.86, 0.82, 0.74))


class PanelProxy:
    def __init__(self, obj):
        obj.Proxy = self
        osiguraj_svojstva(obj)

    def execute(self, obj):
        sx, sy, sz = velicine(_spec_iz_objekta(obj))
        if min(sx, sy, sz) <= 0:
            return
        obj.Shape = Part.makeBox(sx, sy, sz)

    def onDocumentRestored(self, obj):
        osiguraj_svojstva(obj)

    def dumps(self):
        return None

    def loads(self, _state):
        return None


class PanelViewProvider:
    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object
        try:
            vobj.ShapeColor = vobj.Object.Color
        except Exception:
            pass

    def updateData(self, obj, prop):
        if prop != "Color":
            return
        try:
            obj.ViewObject.ShapeColor = obj.Color
        except Exception:
            pass

    def dumps(self):
        return None

    def loads(self, _state):
        return None


def _sifra_zapisa(tekst):
    tekst = str(tekst or "").strip()
    if not tekst:
        return ""
    return tekst.split()[0]


def _spoji_stari_kant(obj):
    """Staro EdgeK='1' i EdgeMaterial, i obrnuti redosled, prebacuje u 22/1 121FS02."""
    svojstva = getattr(obj, "PropertiesList", [])
    debljina_ploce = _mm(obj.Thickness) if "Thickness" in svojstva else 0
    for kljuc in ("K1", "K2", "K3", "K4"):
        ime = f"Edge{kljuc}"
        materijal_ime = f"EdgeMaterial{kljuc}"
        if ime not in svojstva:
            continue
        trenutno = str(getattr(obj, ime) or "")
        if materijal_ime in svojstva and "/" not in trenutno:
            sifra, traka = rastavi(trenutno)
            if not sifra:
                sifra = _sifra_zapisa(getattr(obj, materijal_ime, ""))
            if not traka:
                traka = fmt(trenutno)
            if traka:
                setattr(obj, ime, zapis(sifra, debljina_ploce, traka))
                trenutno = str(getattr(obj, ime) or "")
        if "/" in trenutno:
            novi = prikaz(trenutno)
            if novi and novi != trenutno:
                setattr(obj, ime, novi)
        if materijal_ime in svojstva:
            try:
                obj.removeProperty(materijal_ime)
            except Exception:
                pass


def je_element(obj):
    if getattr(obj, "TypeId", "") != "PartDesign::Body":
        return False
    svojstva = getattr(obj, "PropertiesList", [])
    return "NameSr" in svojstva and "Length" in svojstva and "Width" in svojstva


def specifikacije(doc):
    if doc is None:
        return []
    return [_spec_iz_objekta(obj) for obj in (getattr(doc, "Objects", []) or []) if je_element(obj)]


def _spec_iz_objekta(obj):
    from ankacad.core.panel import PanelSpec

    materijal = None
    if str(obj.MaterialId or "") or str(obj.MaterialCode or ""):
        materijal = {
            "id": str(obj.MaterialId or ""),
            "decor_code": str(obj.MaterialCode or ""),
            "name": str(obj.MaterialName or ""),
            "manufacturer": str(obj.MaterialMaker or ""),
        }
    return PanelSpec(
        name=str(obj.NameSr or obj.Label or ""),
        length=_mm(obj.Length),
        width=_mm(obj.Width),
        thickness=_mm(obj.Thickness),
        material=materijal,
        edges={k: str(getattr(obj, f"Edge{k}", "") or "") for k in ("K1", "K2", "K3", "K4")},
        key=str(obj.Key or "loose"),
        assembly=str(obj.AssemblyCode or ""),
        axis_length=str(obj.AxisLength or "x"),
        axis_width=str(obj.AxisWidth or "y"),
        grain=int(obj.Grain or 0),
    )


def _oznake(doc):
    imena = []
    for obj in getattr(doc, "Objects", []) or []:
        imena.append(getattr(obj, "Name", ""))
        imena.append(getattr(obj, "Label", ""))
        if "NameSr" in getattr(obj, "PropertiesList", []):
            imena.append(obj.NameSr)
    return imena


def _kutija(body):
    for child in getattr(body, "Group", []) or []:
        if "AnkaCadOblik" in getattr(child, "PropertiesList", []) and child.AnkaCadOblik:
            return child
    return None


def _blizu(vrednost, mm):
    return abs(_mm(vrednost) - float(mm)) < 0.05


def uskladi_kutiju(body):
    kutija = _kutija(body)
    if kutija is None:
        return
    try:
        sx, sy, sz = velicine(_spec_iz_objekta(body))
    except Exception:
        return
    if _blizu(kutija.Length, sx) and _blizu(kutija.Width, sy) and _blizu(kutija.Height, sz):
        return
    kutija.Length = sx
    kutija.Width = sy
    kutija.Height = sz


def _nadji_materijal(body):
    ident = str(getattr(body, "MaterialId", "") or "")
    sifra = str(getattr(body, "MaterialCode", "") or "")
    if not ident and not sifra:
        return None
    try:
        debljina = _mm(body.Thickness)
    except Exception:
        debljina = 0
    for materijal in ucitaj(CACHE_PATH).get("materijali") or []:
        if ident and str(materijal.get("id") or "") == ident:
            return materijal
        if not sifra or str(materijal.get("decor_code") or "") != sifra:
            continue
        try:
            njihova = float(materijal.get("thickness") or 0)
        except (TypeError, ValueError):
            njihova = 0
        if debljina and njihova and abs(njihova - debljina) > 0.2:
            continue
        return materijal
    return None


def _putanja_teksture(body):
    """Slika ide iz trenutnog materijala. Stara putanja ostaje samo ako materijal nije u katalogu."""
    materijal = _nadji_materijal(body)
    if materijal:
        return lokalna_tekstura(materijal, THUMB_DIR)
    upisano = str(getattr(body, "MaterialTexture", "") or "").strip()
    if upisano and os.path.isfile(upisano):
        return upisano
    return ""


def _ime_cvora(cvor):
    try:
        return str(cvor.getName().getString())
    except Exception:
        try:
            return str(cvor.getName())
        except Exception:
            return ""


def _skloni_cvor(koren, ime):
    if koren is None:
        return
    try:
        broj = koren.getNumChildren()
    except Exception:
        return
    for indeks in range(broj - 1, -1, -1):
        dete = koren.getChild(indeks)
        if _ime_cvora(dete) == ime:
            koren.removeChild(indeks)
            continue
        _skloni_cvor(dete, ime)


def _vektor_ose(osa, duzina):
    vektor = [0.0, 0.0, 0.0]
    if osa not in ("x", "y", "z") or duzina <= 0:
        return None
    vektor["xyz".index(osa)] = 1.0 / duzina
    return vektor


def _coin_enum(vrednost, podrazumevano):
    try:
        broj = int(vrednost)
    except (TypeError, ValueError):
        return podrazumevano
    if broj < 0 or broj > 20:
        return podrazumevano
    return broj


_coin = None


def _ucitaj_coin():
    """Coin mora biti uvezen pre čitanja RootNode, inače FreeCAD javi da SWIG biblioteka nije učitana."""
    global _coin
    if _coin is not None:
        return _coin
    try:
        from pivy import coin
    except Exception:
        return None
    _coin = coin
    return _coin


def _postavi_cvorove(coin, koren, putanja, osa_s, osa_t, sx, sy, sz, smer_s=None, smer_t=None):
    _skloni_cvor(koren, "AnkaCadTekstura")
    _skloni_cvor(koren, "AnkaCadTeksturaKoord")
    if not putanja:
        return
    tekstura = coin.SoTexture2()
    tekstura.setName("AnkaCadTekstura")
    tekstura.filename.setValue(putanja)
    tekstura.model.setValue(_coin_enum(getattr(coin.SoTexture2, "MODULATE", 0), 0))
    tekstura.wrapS.setValue(_coin_enum(coin.SoTexture2.CLAMP, 1))
    tekstura.wrapT.setValue(_coin_enum(coin.SoTexture2.CLAMP, 1))
    mere = {"x": sx, "y": sy, "z": sz}
    if not (smer_s and smer_t):
        smer_s = _vektor_ose(osa_s, mere.get(osa_s, 0))
        smer_t = _vektor_ose(osa_t, mere.get(osa_t, 0))
    if smer_s and smer_t:
        koordinate = coin.SoTextureCoordinatePlane()
        koordinate.setName("AnkaCadTeksturaKoord")
        koordinate.directionS.setValue(*smer_s)
        koordinate.directionT.setValue(*smer_t)
        koren.insertChild(koordinate, 0)
    koren.insertChild(tekstura, 0)


def _podesavanja_kanta():
    return ucitaj_kant(os.path.join(DATA_DIR, "kant.json"))


def _rgb_objekta(boja, podrazumevano=(0.86, 0.82, 0.74)):
    try:
        if hasattr(boja, "r"):
            return (float(boja.r), float(boja.g), float(boja.b))
        return (float(boja[0]), float(boja[1]), float(boja[2]))
    except Exception:
        return podrazumevano


def _materijal_po_sifri(sifra):
    sifra = str(sifra or "").strip()
    if not sifra:
        return None
    for materijal in ucitaj(CACHE_PATH).get("materijali") or []:
        if str(materijal.get("decor_code") or "") == sifra:
            return materijal
    return None


def _izgled_ivice(body, oznaka):
    """Boja ili tekstura materijala ivice. Bez šifre ostaje materijal ploče."""
    sifra, _debljina = rastavi(getattr(body, f"Edge{oznaka}", ""))
    materijal = _materijal_po_sifri(sifra) or _nadji_materijal(body)
    putanja = lokalna_tekstura(materijal, THUMB_DIR) if materijal else ""
    boja = None
    if materijal and materijal.get("color"):
        try:
            from ankacad.core.kant import _rgb

            boja = tuple(_rgb(materijal.get("color"), _rgb_objekta(getattr(body, "Color", None))))
        except Exception:
            boja = None
    if boja is None:
        boja = _rgb_objekta(getattr(body, "Color", None))
    return boja, putanja or "", bool((materijal or {}).get("texture"))


def _debljine_traka(body):
    trake = {}
    for kljuc in ("K1", "K2", "K3", "K4"):
        _sifra, debljina = rastavi(getattr(body, f"Edge{kljuc}", ""))
        try:
            broj = float(str(debljina).replace(",", ".")) if debljina else 0.0
        except (TypeError, ValueError):
            broj = 0.0
        trake[kljuc] = broj if broj > 0 else 0.0
    return trake


def _u_ose(osa_duzine, osa_sirine, od_d, od_s, od_t, sd, ss, st):
    osa_debljine = ({"x", "y", "z"} - {osa_duzine, osa_sirine}).pop()
    polozaj = {osa_duzine: od_d, osa_sirine: od_s, osa_debljine: od_t}
    velicina = {osa_duzine: sd, osa_sirine: ss, osa_debljine: st}
    return polozaj["x"], polozaj["y"], polozaj["z"], velicina["x"], velicina["y"], velicina["z"]


def _linija_elementa(body):
    boja = (0.0, 0.0, 0.0)
    debljina = 2.0
    prikaz = getattr(body, "ViewObject", None)
    if prikaz is None:
        return boja, debljina
    try:
        linija = prikaz.LineColor
        boja = (float(linija[0]), float(linija[1]), float(linija[2]))
    except Exception:
        pass
    try:
        debljina = float(prikaz.LineWidth or 2)
    except Exception:
        pass
    return boja, debljina if debljina > 0 else 2.0


def _ivice_kocke(coin, body, sx, sy, sz):
    """Crne ivice, deblje od ivica elementa da traka ostane uočljiva."""
    _boja, debljina = _linija_elementa(body)
    boja = (0.0, 0.0, 0.0)
    debljina = max(debljina * 3.0, 8.0)
    omot = coin.SoSeparator()
    try:
        ispred = coin.SoPolygonOffset()
        ispred.factor.setValue(-3.0)
        ispred.units.setValue(-3.0)
        ispred.on.setValue(True)
        omot.addChild(ispred)
    except Exception:
        pass
    stil = coin.SoDrawStyle()
    stil.style.setValue(_coin_enum(getattr(coin.SoDrawStyle, "LINES", 1), 1))
    stil.lineWidth.setValue(debljina)
    omot.addChild(stil)
    try:
        svetlo = coin.SoLightModel()
        svetlo.model.setValue(_coin_enum(getattr(coin.SoLightModel, "BASE_COLOR", 1), 1))
        omot.addChild(svetlo)
    except Exception:
        pass
    try:
        osnovna = coin.SoBaseColor()
        osnovna.rgb.setValue(*boja)
        omot.addChild(osnovna)
    except Exception:
        materijal = coin.SoMaterial()
        materijal.diffuseColor.setValue(*boja)
        materijal.emissiveColor.setValue(*boja)
        omot.addChild(materijal)
    kocka = coin.SoCube()
    kocka.width.setValue(sx)
    kocka.height.setValue(sy)
    kocka.depth.setValue(sz)
    omot.addChild(kocka)
    return omot


def _boja_selekcije():
    try:
        packed = int(FreeCAD.ParamGet("User parameter:BaseApp/Preferences/View").GetUnsigned("SelectionColor", 0))
    except Exception:
        packed = 0
    packed &= 0xFFFFFFFF
    r = (packed >> 24) & 255
    g = (packed >> 16) & 255
    b = (packed >> 8) & 255
    if r == 0 and (g or b or (packed & 255)):
        r = (packed >> 16) & 255
        g = (packed >> 8) & 255
        b = packed & 255
    if r + g + b == 0:
        return (0.11, 0.68, 0.11)
    return (r / 255.0, g / 255.0, b / 255.0)


def _sloj_izbora(coin, sx, sy, sz):
    """Ista boja selekcije kao na elementu. Uključuje se kad je element izabran."""
    prekidac = coin.SoSwitch()
    try:
        prekidac.setName("AnkaCadKantIzbor")
    except Exception:
        pass
    prekidac.whichChild.setValue(-1)
    sloj = coin.SoSeparator()
    try:
        ispred = coin.SoPolygonOffset()
        ispred.factor.setValue(-4.0)
        ispred.units.setValue(-4.0)
        ispred.on.setValue(True)
        sloj.addChild(ispred)
    except Exception:
        pass
    try:
        svetlo = coin.SoLightModel()
        svetlo.model.setValue(_coin_enum(getattr(coin.SoLightModel, "BASE_COLOR", 1), 1))
        sloj.addChild(svetlo)
    except Exception:
        pass
    boja = _boja_selekcije()
    materijal = coin.SoMaterial()
    materijal.diffuseColor.setValue(*boja)
    materijal.emissiveColor.setValue(*boja)
    materijal.transparency.setValue(0.35)
    sloj.addChild(materijal)
    kocka = coin.SoCube()
    kocka.width.setValue(sx)
    kocka.height.setValue(sy)
    kocka.depth.setValue(sz)
    sloj.addChild(kocka)
    prekidac.addChild(sloj)
    return prekidac


def _prekidaci_izbora(koren, izlaz):
    if koren is None:
        return
    if _ime_cvora(koren) == "AnkaCadKantIzbor" and _je_prekidac(koren):
        izlaz.append(koren)
        return
    try:
        broj = koren.getNumChildren()
    except Exception:
        return
    for indeks in range(broj):
        _prekidaci_izbora(koren.getChild(indeks), izlaz)


def _element_selekcije(obj):
    if je_element(obj):
        return obj
    for roditelj in getattr(obj, "InList", []) or []:
        if je_element(roditelj):
            return roditelj
    return None


def _element_izabran(body):
    try:
        import FreeCADGui

        for obj in FreeCADGui.Selection.getSelection():
            if _element_selekcije(obj) is body:
                return True
    except Exception:
        return False
    return False


def _oznaci_kantove(body, ukljucen):
    prikaz = getattr(body, "ViewObject", None)
    if prikaz is None:
        return
    try:
        koren = prikaz.RootNode
    except Exception:
        return
    prekidaci = []
    _prekidaci_izbora(koren, prekidaci)
    for prekidac in prekidaci:
        try:
            prekidac.whichChild.setValue(0 if ukljucen else -1)
        except Exception:
            pass


def _osvezi_izbor_kanta():
    try:
        import FreeCADGui

        izabrani = set()
        for obj in FreeCADGui.Selection.getSelection():
            element = _element_selekcije(obj)
            if element is not None and getattr(element, "Document", None) is not None:
                izabrani.add((element.Document.Name, element.Name))
    except Exception:
        izabrani = set()
    try:
        dokumenti = list(FreeCAD.listDocuments().values())
    except Exception:
        return
    for doc in dokumenti:
        for obj in getattr(doc, "Objects", []) or []:
            if je_element(obj):
                _oznaci_kantove(obj, (doc.Name, obj.Name) in izabrani)


class _PosmatracSelekcije:
    def addSelection(self, *args):
        _osvezi_izbor_kanta()

    def removeSelection(self, *args):
        _osvezi_izbor_kanta()

    def setSelection(self, *args):
        _osvezi_izbor_kanta()

    def clearSelection(self, *args):
        _osvezi_izbor_kanta()


def _materijal_cvora(coin, boja):
    """Plastika trake: dekor ostaje, uzani odsjaj se vidi i na crnom."""
    cvor = coin.SoMaterial()
    cvor.diffuseColor.setValue(*boja)
    cvor.emissiveColor.setValue(0.0, 0.0, 0.0)
    cvor.ambientColor.setValue(*(n * 0.25 for n in boja))
    cvor.specularColor.setValue(1.0, 1.0, 1.0)
    cvor.shininess.setValue(0.82)
    return cvor


def _cvor_sjaja(coin):
    """Odsjaj se dodaje posle teksture, da ga crni dekor ne proguta."""

    def primeni(_podaci, action):
        try:
            if not action.isOfType(coin.SoGLRenderAction.getClassTypeId()):
                return
        except Exception:
            return
        try:
            from OpenGL.GL import (
                GL_LIGHT_MODEL_COLOR_CONTROL,
                GL_SEPARATE_SPECULAR_COLOR,
                glLightModeli,
            )

            glLightModeli(GL_LIGHT_MODEL_COLOR_CONTROL, GL_SEPARATE_SPECULAR_COLOR)
        except Exception:
            pass

    try:
        cvor = coin.SoCallback()
        cvor.setCallback(primeni)
        return cvor
    except Exception:
        return None


def _je_prekidac(cvor):
    try:
        cvor.whichChild.getValue()
        return True
    except Exception:
        return False


def _je_grupa(cvor):
    if _je_prekidac(cvor):
        return False
    try:
        cvor.getNumChildren()
        cvor.insertChild
        return True
    except Exception:
        return False


def _prekidac_prikaza(koren):
    """Prekidač režima prikaza. FreeCAD ga gasi kad je element sakriven."""
    najbolji = None
    najvise = 0

    def hod(cvor):
        nonlocal najbolji, najvise
        try:
            broj = cvor.getNumChildren()
        except Exception:
            return
        for indeks in range(broj):
            dete = cvor.getChild(indeks)
            if _je_prekidac(dete):
                grupe = 0
                for unutra_indeks in range(dete.getNumChildren()):
                    if _je_grupa(dete.getChild(unutra_indeks)):
                        grupe += 1
                if grupe > najvise:
                    najvise = grupe
                    najbolji = dete
            hod(dete)

    hod(koren)
    return najbolji


def _ubaci_kant(koren, omot, ime="AnkaCadKant"):
    """Trake ulaze u režim prikaza, pa Hide gasi i njih."""
    prekidac = _prekidac_prikaza(koren)
    grupe = []
    if prekidac is not None:
        for indeks in range(prekidac.getNumChildren()):
            dete = prekidac.getChild(indeks)
            if _je_grupa(dete):
                grupe.append(dete)
    if not grupe:
        koren.insertChild(omot, 0)
        return
    for indeks, grupa in enumerate(grupe):
        cvor = omot
        if indeks:
            try:
                cvor = omot.copy(False)
            except TypeError:
                cvor = omot.copy()
            except Exception:
                continue
        try:
            cvor.setName(ime)
        except Exception:
            pass
        grupa.insertChild(cvor, 0)


def _postavi_kant_konture(coin, koren, body):
    """Traka prati spoljnu konturu trougla ili kruga. Oblik se ne menja."""
    try:
        from ankacad.objects.outline import lokalni_oblik, procitaj_oblik

        kontura = procitaj_oblik(lokalni_oblik(body))
    except Exception:
        return
    if not kontura or not _podesavanja_kanta().get("prikaz", True):
        return
    try:
        normala = FreeCAD.Vector(*(kontura.get("normala") or (0, 0, 1)))
        if normala.Length <= 1e-9:
            normala = FreeCAD.Vector(0, 0, 1)
        else:
            normala.normalize()
        omot = coin.SoSeparator()
        omot.setName("AnkaCadKant")
        ima = False
        for indeks, ivica in enumerate(kontura.get("ivice") or []):
            kljuc = f"K{indeks + 1}"
            _sifra, debljina = rastavi(getattr(body, f"Edge{kljuc}", ""))
            tacke = ivica.get("tacke") or []
            if not debljina or len(tacke) < 2:
                continue
            boja, _putanja, _smer = _izgled_ivice(body, kljuc)
            deo = coin.SoSeparator()
            deo.addChild(_materijal_cvora(coin, boja))
            try:
                stil = coin.SoDrawStyle()
                stil.lineWidth.setValue(6.0)
                deo.addChild(stil)
            except Exception:
                pass
            koordinate = coin.SoCoordinate3()
            koordinate.point.setNum(len(tacke))
            for i, tacka in enumerate(tacke):
                p = FreeCAD.Vector(*tacka) + normala * 0.4
                koordinate.point.set1Value(i, p.x, p.y, p.z)
            linija = coin.SoLineSet()
            linija.numVertices.setValue(len(tacke))
            deo.addChild(koordinate)
            deo.addChild(linija)
            omot.addChild(deo)
            ima = True
        if ima:
            _ubaci_kant(koren, omot)
    except Exception:
        _skloni_cvor(koren, "AnkaCadKant")


def _postavi_kant(coin, koren, body):
    """Traka je u gabaritu ploče. Oblik ploče se ne menja."""
    _skloni_cvor(koren, "AnkaCadKant")
    if str(getattr(body, "Outline", "") or "") in ("trougao", "krug"):
        _postavi_kant_konture(coin, koren, body)
        return
    spec = _spec_iz_objekta(body)
    ploce = kutije(_mm(spec.length), _mm(spec.width), _mm(spec.thickness), _debljine_traka(body))
    if not ploce:
        return
    podesavanja = _podesavanja_kanta()
    try:
        omot = coin.SoSeparator()
        omot.setName("AnkaCadKant")
        prekidac = coin.SoSwitch()
        sadrzaj = coin.SoSeparator()
        prekidac.whichChild.setValue(0 if podesavanja.get("prikaz", True) else -1)
        prekidac.addChild(sadrzaj)
        try:
            svetlo = coin.SoLightModel()
            svetlo.model.setValue(_coin_enum(getattr(coin.SoLightModel, "PHONG", 2), 2))
            sadrzaj.addChild(svetlo)
        except Exception:
            pass
        sjaj = _cvor_sjaja(coin)
        if sjaj is not None:
            sadrzaj.addChild(sjaj)
        try:
            pomeraj_crtanja = coin.SoPolygonOffset()
            pomeraj_crtanja.factor.setValue(-1.0)
            pomeraj_crtanja.units.setValue(-1.0)
            pomeraj_crtanja.on.setValue(True)
            sadrzaj.addChild(pomeraj_crtanja)
        except Exception:
            pass
        sopstvena = podesavanja.get("boja") == "custom"
        if sopstvena:
            sadrzaj.addChild(_materijal_cvora(coin, tuple(podesavanja.get("boja_rgb") or (0.77, 0.48, 0.17))))
        for oznaka, od_d, od_s, od_t, sd, ss, st in ploce:
            x, y, z, sx, sy, sz = _u_ose(
                str(spec.axis_length or "x"),
                str(spec.axis_width or "y"),
                od_d,
                od_s,
                od_t,
                sd,
                ss,
                st,
            )
            if min(sx, sy, sz) <= 0:
                continue
            deo = coin.SoSeparator()
            if not sopstvena:
                boja, putanja, ima_smer = _izgled_ivice(body, oznaka)
                if putanja:
                    tekstura = coin.SoTexture2()
                    tekstura.filename.setValue(putanja)
                    tekstura.model.setValue(_coin_enum(getattr(coin.SoTexture2, "MODULATE", 0), 0))
                    deo.addChild(tekstura)
                    try:
                        sx_p, sy_p, sz_p = velicine(spec)
                    except Exception:
                        sx_p, sy_p, sz_p = sx, sy, sz
                    osa_s, osa_t = ose_teksture(
                        str(spec.axis_length or "x"),
                        str(spec.axis_width or "y"),
                        ima_smer,
                        int(getattr(body, "TextureTurn", 0) or 0),
                    )
                    smer_s = _vektor_ose(osa_s, {"x": sx_p, "y": sy_p, "z": sz_p}.get(osa_s, 0))
                    smer_t = _vektor_ose(osa_t, {"x": sx_p, "y": sy_p, "z": sz_p}.get(osa_t, 0))
                    if smer_s and smer_t:
                        koordinate = coin.SoTextureCoordinatePlane()
                        koordinate.directionS.setValue(*smer_s)
                        koordinate.directionT.setValue(*smer_t)
                        deo.addChild(koordinate)
                    deo.addChild(_materijal_cvora(coin, (1.0, 1.0, 1.0)))
                else:
                    deo.addChild(_materijal_cvora(coin, boja))
            pomeraj = coin.SoTranslation()
            pomeraj.translation.setValue(x + sx / 2.0, y + sy / 2.0, z + sz / 2.0)
            kocka = coin.SoCube()
            kocka.width.setValue(sx)
            kocka.height.setValue(sy)
            kocka.depth.setValue(sz)
            deo.addChild(pomeraj)
            deo.addChild(kocka)
            deo.addChild(_ivice_kocke(coin, body, sx, sy, sz))
            deo.addChild(_sloj_izbora(coin, sx, sy, sz))
            sadrzaj.addChild(deo)
        omot.addChild(prekidac)
        _ubaci_kant(koren, omot)
        _oznaci_kantove(body, _element_izabran(body))
    except Exception:
        _skloni_cvor(koren, "AnkaCadKant")


def _postavi_otvaranje(coin, koren, body):
    """Dve linije na prednjoj strani vrata pokazuju smer otvaranja."""
    _skloni_cvor(koren, "AnkaCadOtvaranje")
    if str(getattr(body, "Key", "") or "") != "vrata":
        return
    smer = str(getattr(body, "DoorSwing", "") or "")
    if smer not in ("leva", "desna"):
        return
    from ankacad import DATA_DIR
    from ankacad.core.vrata import ucitaj_prikaz_otvaranja

    if not ucitaj_prikaz_otvaranja(os.path.join(DATA_DIR, "vrata.json")):
        return
    try:
        from ankacad.core.vrata import linije_otvaranja

        spec = _spec_iz_objekta(body)
        linije = linije_otvaranja(_mm(spec.width), _mm(spec.length), smer, -0.6)
    except Exception:
        return
    try:
        omot = coin.SoSeparator()
        omot.setName("AnkaCadOtvaranje")
        try:
            svetlo = coin.SoLightModel()
            svetlo.model.setValue(_coin_enum(getattr(coin.SoLightModel, "BASE_COLOR", 1), 1))
            omot.addChild(svetlo)
        except Exception:
            pass
        boja, _debljina = _linija_elementa(body)
        omot.addChild(_materijal_cvora(coin, boja))
        try:
            stil = coin.SoDrawStyle()
            stil.lineWidth.setValue(5.0)
            omot.addChild(stil)
        except Exception:
            pass
        for pocetak, kraj in linije:
            deo = coin.SoSeparator()
            koordinate = coin.SoCoordinate3()
            koordinate.point.setNum(2)
            koordinate.point.set1Value(0, *pocetak)
            koordinate.point.set1Value(1, *kraj)
            linija = coin.SoLineSet()
            linija.numVertices.setValue(2)
            deo.addChild(koordinate)
            deo.addChild(linija)
            omot.addChild(deo)
        _ubaci_kant(koren, omot, "AnkaCadOtvaranje")
    except Exception:
        _skloni_cvor(koren, "AnkaCadOtvaranje")


def osvezi_otvaranje():
    """Ponovo crta linije smera otvaranja po sačuvanom prikazu."""
    try:
        dokumenti = list(FreeCAD.listDocuments().values())
    except Exception:
        return
    for doc in dokumenti:
        for obj in getattr(doc, "Objects", []) or []:
            if je_element(obj) and str(getattr(obj, "Key", "") or "") == "vrata":
                primeni_izgled(obj)


def osvezi_kant():
    """Ponovo crta trake po sačuvanom prikazu i boji. Mere ploče ostaju iste."""
    try:
        dokumenti = list(FreeCAD.listDocuments().values())
    except Exception:
        return
    for doc in dokumenti:
        for obj in getattr(doc, "Objects", []) or []:
            if je_element(obj):
                primeni_izgled(obj)


_izgled = False
_odlozen_izgled = 0


def odlozi_izgled(ukljucen):
    """Dok je uključeno, izmene ne crtaju teksturu i kant. Pozivalac crta jednom na kraju."""
    global _odlozen_izgled
    if ukljucen:
        _odlozen_izgled += 1
    else:
        _odlozen_izgled = max(0, _odlozen_izgled - 1)


def primeni_izgled(body):
    global _izgled
    if _odlozen_izgled or _izgled or not je_element(body):
        return
    _izgled = True
    try:
        _primeni_izgled(body)
    except Exception:
        pass
    finally:
        _izgled = False


def _primeni_izgled(body):
    osiguraj_svojstva(body)
    putanja = _putanja_teksture(body)
    if str(body.MaterialTexture or "") != (putanja or ""):
        body.MaterialTexture = putanja or ""
    try:
        sx, sy, sz = velicine(_spec_iz_objekta(body))
        duzina_osa = str(body.AxisLength or "x")
        sirina_osa = str(body.AxisWidth or "y")
    except Exception:
        sx = sy = sz = 0
        duzina_osa, sirina_osa = "x", "y"
    try:
        okret = int(body.TextureTurn or 0)
    except Exception:
        okret = 0
    osa_s, osa_t = ose_teksture(
        duzina_osa,
        sirina_osa,
        bool((_nadji_materijal(body) or {}).get("texture")),
        okret,
    )
    try:
        from ankacad.objects.outline import smer_teksture

        vektori = smer_teksture(body)
    except Exception:
        vektori = None
    smer_s = smer_t = None
    if vektori:
        smer_s, smer_t = vektori
    coin = _ucitaj_coin()
    for objekat in (body, _kutija(body)):
        if objekat is None:
            continue
        prikaz = getattr(objekat, "ViewObject", None)
        if prikaz is None:
            continue
        try:
            prikaz.ShapeColor = (1.0, 1.0, 1.0) if putanja else body.Color
        except Exception:
            pass
        if coin is None:
            continue
        try:
            koren = prikaz.RootNode
        except Exception:
            continue
        if koren is None:
            continue
        try:
            _postavi_cvorove(coin, koren, putanja, osa_s, osa_t, sx, sy, sz, smer_s, smer_t)
            if objekat is body:
                _postavi_kant(coin, koren, body)
                _postavi_otvaranje(coin, koren, body)
        except Exception:
            pass


def _vidljiv(obj):
    try:
        prikaz = obj.ViewObject
    except Exception:
        return False
    if prikaz is None or not hasattr(prikaz, "Visibility"):
        return False
    return bool(prikaz.Visibility)


def _osvezi_izgled_prikaza(obj):
    """FreeCAD pri sakrivanju odbaci nacrtane trake. Vidljiv objekat ih dobija ponovo."""
    if _odlozen_izgled or obj is None:
        return
    try:
        if je_element(obj):
            if _vidljiv(obj):
                primeni_izgled(obj)
            return
        if not _vidljiv(obj):
            return
        for dete in list(getattr(obj, "Group", []) or []):
            _osvezi_izgled_prikaza(dete)
    except Exception:
        return


def _zakazi_izgled_prikaza(obj):
    if not _vidljiv(obj):
        return
    try:
        from ankacad.qt import QtCore

        QtCore.QTimer.singleShot(0, lambda objekat=obj: _osvezi_izgled_prikaza(objekat))
    except Exception:
        _osvezi_izgled_prikaza(obj)


class _Uskladjivac:
    def slotChangedObject(self, obj, prop):
        if _odlozen_izgled:
            return
        if prop == "Visibility":
            _zakazi_izgled_prikaza(obj)
            return
        if not je_element(obj):
            return
        if prop in ("Length", "Width", "Thickness", "AxisLength", "AxisWidth"):
            uskladi_kutiju(obj)
            primeni_izgled(obj)
            return
        if prop in ("Color", "MaterialTexture", "MaterialId", "MaterialCode", "MaterialName", "TextureTurn", "EdgeK1", "EdgeK2", "EdgeK3", "EdgeK4", "DoorSwing"):
            primeni_izgled(obj)

    def slotFinishRestoreDocument(self, doc):
        for obj in getattr(doc, "Objects", []) or []:
            if je_element(obj):
                primeni_izgled(obj)


_POSMATRAC = None


_IZBOR = None


def registruj_izbor_kanta():
    global _IZBOR
    if _IZBOR is not None:
        return
    try:
        import FreeCADGui
    except Exception:
        return
    _IZBOR = _PosmatracSelekcije()
    FreeCADGui.Selection.addObserver(_IZBOR)


def registruj_uskladjivanje():
    global _POSMATRAC
    if _POSMATRAC is not None:
        return
    _POSMATRAC = _Uskladjivac()
    FreeCAD.addDocumentObserver(_POSMATRAC)
    registruj_izbor_kanta()


def napravi(doc, spec):
    proveri(spec)
    oznaka = (spec.name or "").strip() or sledeca_oznaka(_oznake(doc))
    body = doc.addObject("PartDesign::Body", oznaka)
    osiguraj_svojstva(body)
    body.Key = spec.key
    body.NameSr = oznaka
    body.Label = oznaka
    body.AssemblyCode = spec.assembly or ""
    body.Length = float(spec.length)
    body.Width = float(spec.width)
    body.Thickness = float(spec.thickness)
    body.AxisLength = spec.axis_length
    body.AxisWidth = spec.axis_width
    body.Grain = int(spec.grain or 0) % 2
    body.TextureTurn = int(getattr(spec, "texture_turn", 0) or 0) % 2
    for kljuc in ("K1", "K2", "K3", "K4"):
        sirovo = str((spec.edges or {}).get(kljuc) or "")
        if "/" in sirovo:
            body_zapis = sirovo
        else:
            body_zapis = zapis(_sifra_zapisa((spec.edge_materials or {}).get(kljuc)), spec.thickness, sirovo)
        setattr(body, f"Edge{kljuc}", body_zapis)
    materijal = spec.material or {}
    body.MaterialId = str(materijal.get("id") or "")
    body.MaterialCode = str(materijal.get("decor_code") or "")
    body.MaterialName = str(materijal.get("name") or "")
    body.MaterialMaker = str(materijal.get("manufacturer") or "")
    body.MaterialTexture = lokalna_tekstura(materijal, THUMB_DIR)
    sx, sy, sz = velicine(spec)
    kutija = body.newObject("PartDesign::AdditiveBox", "Kutija")
    kutija.Label = "Oblik"
    if "AnkaCadOblik" not in kutija.PropertiesList:
        kutija.addProperty("App::PropertyBool", "AnkaCadOblik", "AnkaCad", "Osnovni oblik elementa")
    kutija.AnkaCadOblik = True
    kutija.setEditorMode("AnkaCadOblik", 2)
    kutija.Length = sx
    kutija.Width = sy
    kutija.Height = sz
    primeni_izgled(body)
    return body


def je_kontura(obj):
    """Telo iz Part Design-a: oblik ostaje, mere se ne crtaju kao kutija."""
    if not je_element(obj):
        return False
    oblik = str(getattr(obj, "Outline", "") or "")
    if oblik in ("trougao", "krug"):
        return True
    return oblik == "pravougaonik" and _kutija(obj) is None


def azuriraj(body, spec, pun_okret=False):
    """Upisuje mere, materijal i kant na postojeći element. Ime i ose ostaju."""
    proveri(spec)
    odlozi_izgled(True)
    try:
        osiguraj_svojstva(body)
        body.Length = float(spec.length)
        body.Width = float(spec.width)
        body.Thickness = float(spec.thickness)
        okret = int(getattr(spec, "texture_turn", 0) or 0)
        if not (spec.material or {}).get("texture"):
            okret = 0
        elif not pun_okret:
            okret = okret % 2
        body.TextureTurn = okret
        for kljuc in ("K1", "K2", "K3", "K4"):
            sirovo = str((spec.edges or {}).get(kljuc) or "")
            if "/" in sirovo:
                body_zapis = sirovo
            else:
                body_zapis = zapis(_sifra_zapisa((spec.edge_materials or {}).get(kljuc)), spec.thickness, sirovo)
            setattr(body, f"Edge{kljuc}", body_zapis)
        materijal = spec.material or {}
        body.MaterialId = str(materijal.get("id") or "")
        body.MaterialCode = str(materijal.get("decor_code") or "")
        body.MaterialName = str(materijal.get("name") or "")
        body.MaterialMaker = str(materijal.get("manufacturer") or "")
        body.MaterialTexture = lokalna_tekstura(materijal, THUMB_DIR)
        from ankacad.objects.project import vezi_slotove

        vezi_slotove(body)
        uskladi_kutiju(body)
    finally:
        odlozi_izgled(False)
    primeni_izgled(body)
    return body


registruj_uskladjivanje()
