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
    _svojstvo(obj, "App::PropertyString", "BackMaterial", "Materijal leđa", "")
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
        "back_material": str(getattr(obj, "BackMaterial", "") or ""),
        "extra_materials": [str(stavka) for stavka in (obj.ExtraMaterials or [])],
    }


def _katalog():
    from ankacad import DATA_DIR
    from ankacad.core.project import natpis_materijala, ucitaj_sifarnik

    return {natpis_materijala(materijal): materijal for materijal in ucitaj_sifarnik(DATA_DIR)}


def _materijal_natpisa(katalog, natpis):
    from ankacad.core.project import rastavi_natpis

    if natpis in katalog:
        return katalog[natpis]
    sifra, naziv, debljina = rastavi_natpis(natpis)
    for materijal in katalog.values():
        if str(materijal.get("decor_code") or "") != sifra:
            continue
        if naziv and str(materijal.get("name") or "") != naziv:
            continue
        return materijal
    if not sifra and not naziv:
        return None
    return {"decor_code": sifra, "name": naziv, "thickness": debljina, "id": "", "manufacturer": ""}


def vezi_slotove(body, projekat=None):
    """Element i kant trake pamte stavku projekta iz koje je materijal izabran."""
    from ankacad.core.kant import rastavi
    from ankacad.core.project import natpis_materijala, osvezi_slot, slot_za, slotovi
    from ankacad.objects.panel import _mm, je_element, osiguraj_svojstva

    if not je_element(body):
        return
    osiguraj_svojstva(body)
    if projekat is None:
        projekat = get_project_data(getattr(body, "Document", None))
    if not projekat:
        return

    natpis = natpis_materijala(
        {
            "decor_code": str(body.MaterialCode or ""),
            "name": str(body.MaterialName or ""),
            "thickness": _mm(body.Thickness),
        }
    )
    slot = slot_za(projekat, natpis)
    body.MaterialSlot = slot
    for kljuc in ("K1", "K2", "K3", "K4"):
        sifra, traka = rastavi(getattr(body, f"Edge{kljuc}", ""))
        if not traka:
            setattr(body, f"EdgeSlot{kljuc}", "")
            continue
        if sifra and sifra == str(body.MaterialCode or "") and slot:
            setattr(body, f"EdgeSlot{kljuc}", slot)
            continue
        nadjen = ""
        for ime_slota, tekst in slotovi(projekat):
            if str(tekst).split()[:1] == [sifra]:
                nadjen = ime_slota
                break
        if not nadjen:
            nadjen = osvezi_slot(getattr(body, f"EdgeSlot{kljuc}", ""), projekat)
            if nadjen.startswith("dodatni:") and nadjen[8:].isdigit():
                nadjen = ""
        setattr(body, f"EdgeSlot{kljuc}", nadjen)


def _primeni_materijal(obj, materijal):
    from ankacad import THUMB_DIR
    from ankacad.core.materials import lokalna_tekstura

    obj.MaterialId = str(materijal.get("id") or "")
    obj.MaterialCode = str(materijal.get("decor_code") or "")
    obj.MaterialName = str(materijal.get("name") or "")
    obj.MaterialMaker = str(materijal.get("manufacturer") or "")
    try:
        debljina = float(materijal.get("thickness") or 0)
    except (TypeError, ValueError):
        debljina = 0
    if debljina > 0:
        obj.Thickness = debljina
    tekstura = lokalna_tekstura(materijal, THUMB_DIR)
    if tekstura or materijal.get("id") or materijal.get("texture_local"):
        obj.MaterialTexture = tekstura
    return debljina


def uskladi_instance(doc, stari, novi):
    """Zamenjeni materijal projekta prelazi na elemente i kant trake te stavke."""
    from ankacad.core.kant import rastavi, zapis
    from ankacad.core.project import slot_za, zamene
    from ankacad.objects.korpus import je_korpus, primeni as primeni_korpus, procitaj
    from ankacad.objects.panel import _mm, je_element, osiguraj_svojstva, primeni_izgled, uskladi_kutiju

    parovi = zamene(stari, novi)
    if not parovi or doc is None:
        return
    katalog = _katalog()
    korpusi = []
    for obj in getattr(doc, "Objects", []) or []:
        if not je_element(obj):
            continue
        osiguraj_svojstva(obj)
        vezi_slotove(obj, stari)
        dirnut = False
        for slot, _stari_natpis, novi_natpis in parovi:
            materijal = _materijal_natpisa(katalog, novi_natpis)
            if not isinstance(materijal, dict):
                continue
            nova_sifra = str(materijal.get("decor_code") or "")
            if str(obj.MaterialSlot or "") == slot:
                stara_sifra = str(obj.MaterialCode or "")
                debljina = _primeni_materijal(obj, materijal)
                uskladi_kutiju(obj)
                novi_slot = slot_za(novi, novi_natpis) or slot
                obj.MaterialSlot = novi_slot
                for kljuc in ("K1", "K2", "K3", "K4"):
                    sifra, traka = rastavi(getattr(obj, f"Edge{kljuc}", ""))
                    if not traka:
                        continue
                    slot_ivice = str(getattr(obj, f"EdgeSlot{kljuc}", "") or "")
                    if not slot_ivice or slot_ivice == slot or not sifra or sifra == stara_sifra:
                        sifra = nova_sifra
                        setattr(obj, f"EdgeSlot{kljuc}", novi_slot)
                    setattr(obj, f"Edge{kljuc}", zapis(sifra, debljina or _mm(obj.Thickness), traka))
                dirnut = True
            for kljuc in ("K1", "K2", "K3", "K4"):
                if str(getattr(obj, f"EdgeSlot{kljuc}", "") or "") != slot:
                    continue
                sifra, traka = rastavi(getattr(obj, f"Edge{kljuc}", ""))
                if not traka or sifra == nova_sifra:
                    continue
                setattr(obj, f"Edge{kljuc}", zapis(nova_sifra, _mm(obj.Thickness), traka))
                setattr(obj, f"EdgeSlot{kljuc}", slot_za(novi, novi_natpis) or slot)
                dirnut = True
        if not dirnut:
            continue
        primeni_izgled(obj)
        for roditelj in getattr(obj, "InList", []) or []:
            if je_korpus(roditelj) and roditelj not in korpusi:
                korpusi.append(roditelj)
    for part in korpusi:
        try:
            stanje = procitaj(part)
            primeni_korpus(part, stanje["vrsta"], stanje["ledja"], stanje["sirina"], stanje["dubina"], stanje["visina"])
        except Exception:
            pass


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
    obj.BackMaterial = str((podaci or {}).get("back_material") or "")
    obj.ExtraMaterials = [str(stavka) for stavka in ((podaci or {}).get("extra_materials") or []) if str(stavka).strip()]
    return obj
