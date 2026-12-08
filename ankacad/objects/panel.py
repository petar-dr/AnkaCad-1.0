import FreeCAD
import Part

from ankacad.core.kant import fmt, prikaz, rastavi, zapis
from ankacad.core.panel import proveri, sledeca_oznaka, velicine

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


class _Uskladjivac:
    def slotChangedObject(self, obj, prop):
        if getattr(obj, "TypeId", "") != "PartDesign::Body":
            return
        if prop in ("Length", "Width", "Thickness", "AxisLength", "AxisWidth"):
            uskladi_kutiju(obj)
            return
        if prop != "Color":
            return
        try:
            obj.ViewObject.ShapeColor = obj.Color
        except Exception:
            pass


_POSMATRAC = None


def registruj_uskladjivanje():
    global _POSMATRAC
    if _POSMATRAC is not None:
        return
    _POSMATRAC = _Uskladjivac()
    FreeCAD.addDocumentObserver(_POSMATRAC)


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
    if getattr(body, "ViewObject", None) is not None:
        try:
            body.ViewObject.ShapeColor = body.Color
        except Exception:
            pass
    return body


registruj_uskladjivanje()
