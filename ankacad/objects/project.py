import FreeCAD

from ankacad.core.project import PODRAZUMEVANI_NAZIV

IME = "Projekat_Podaci"
NATPIS = "Podešavanja projekta"


def _svojstvo(obj, tip, ime, opis, podrazumevano=None):
    if ime not in obj.PropertiesList:
        obj.addProperty(tip, ime, "AnkaCad Projekat", opis)
        if podrazumevano is not None:
            setattr(obj, ime, podrazumevano)


def _sakrij_iz_modela(obj):
    prikaz = getattr(obj, "ViewObject", None)
    if prikaz is None:
        return
    try:
        prikaz.ShowInTree = False
    except Exception:
        pass


def osiguraj(obj):
    _svojstvo(obj, "App::PropertyString", "ProjectName", "Naziv projekta", "")
    _svojstvo(obj, "App::PropertyString", "Position", "Oznaka pozicije u projektu", "")
    _svojstvo(obj, "App::PropertyString", "CarcassMaterial", "Materijal korpusa", "")
    _svojstvo(obj, "App::PropertyString", "FrontMaterial", "Materijal frontova", "")
    _svojstvo(obj, "App::PropertyStringList", "ExtraMaterials", "Dodatni materijali", [])
    _sakrij_iz_modela(obj)


class ProjectProxy:
    def __init__(self, obj):
        obj.Proxy = self
        osiguraj(obj)

    def execute(self, obj):
        return

    def onDocumentRestored(self, obj):
        osiguraj(obj)

    def dumps(self):
        return None

    def loads(self, _state):
        return None


class ProjectViewProvider:
    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object
        try:
            vobj.ShowInTree = False
        except Exception:
            pass

    def doubleClicked(self, _vobj):
        from ankacad.gui.project_dock import prikazi

        prikazi()
        return True

    def dumps(self):
        return None

    def loads(self, _state):
        return None


def objekat(doc):
    if doc is None:
        return None
    nadjen = doc.getObject(IME)
    if nadjen is not None:
        return nadjen
    for stavka in getattr(doc, "Objects", []) or []:
        if str(getattr(stavka, "Label", "")) == NATPIS:
            return stavka
    return None


def get_project_data(doc):
    """Podešavanja projekta za ostale komande. None ako projekat još nije sačuvan."""
    obj = objekat(doc)
    if obj is None:
        return None
    osiguraj(obj)
    return {
        "name": str(obj.ProjectName or ""),
        "position": str(obj.Position or ""),
        "carcass_material": str(obj.CarcassMaterial or ""),
        "front_material": str(obj.FrontMaterial or ""),
        "extra_materials": [str(stavka) for stavka in (obj.ExtraMaterials or [])],
    }


def upisi(doc, podaci):
    obj = objekat(doc)
    if obj is None:
        obj = doc.addObject("App::FeaturePython", IME)
        ProjectProxy(obj)
        if getattr(obj, "ViewObject", None) is not None:
            ProjectViewProvider(obj.ViewObject)
    else:
        osiguraj(obj)
    obj.Label = NATPIS
    obj.ProjectName = str((podaci or {}).get("name") or PODRAZUMEVANI_NAZIV)
    obj.Position = str((podaci or {}).get("position") or "")
    obj.CarcassMaterial = str((podaci or {}).get("carcass_material") or "")
    obj.FrontMaterial = str((podaci or {}).get("front_material") or "")
    obj.ExtraMaterials = [str(stavka) for stavka in ((podaci or {}).get("extra_materials") or []) if str(stavka).strip()]
    return obj
