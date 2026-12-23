import FreeCAD
import FreeCADGui

from ankacad.core.panel import PanelSpec
from ankacad.core.vrata import PODRAZUMEVANI_RAZMAK, SMER_LEVA, TIP_PREKLOP, sledeca_oznaka
from ankacad.gui.panel_dialog import materijal_sa_elementa, stanje_kanta, _projekat_dokumenta
from ankacad.gui.vrata_dialog import VrataDijalog
from ankacad.objects.panel import azuriraj, napravi, odlozi_izgled, primeni_izgled
from ankacad.objects.vrata import korpusi, oznaci, postavi_sarke, uskladi_korpuse
from ankacad.qt import QtCore, QtWidgets

COMMAND = "AnkaCad1_Vrata"
NATPIS = "Vrata"


def _imena(doc):
    imena = []
    for obj in getattr(doc, "Objects", []) or []:
        imena.append(str(getattr(obj, "Label", "") or ""))
        imena.append(str(getattr(obj, "Name", "") or ""))
        imena.append(str(getattr(obj, "NameSr", "") or ""))
    return imena


def _izabrani_korpusi():
    nadjeni = []
    try:
        izbor = FreeCADGui.Selection.getSelection()
    except Exception:
        izbor = []
    for obj in izbor or []:
        if obj in nadjeni:
            continue
        from ankacad.objects.korpus import je_korpus

        if je_korpus(obj):
            nadjeni.append(obj)
            continue
        for roditelj in getattr(obj, "InList", []) or []:
            if je_korpus(roditelj) and roditelj not in nadjeni:
                nadjeni.append(roditelj)
    return nadjeni


def _broj(obj, ime, podrazumevano):
    if ime not in getattr(obj, "PropertiesList", []):
        return podrazumevano
    try:
        return float(getattr(obj, ime))
    except (TypeError, ValueError):
        return podrazumevano


def _spec(oznaka, unos):
    mere = unos["mere"]
    return PanelSpec(
        name=oznaka,
        length=mere["duzina"],
        width=mere["sirina"],
        thickness=mere["debljina"],
        material=unos["materijal"],
        edges=unos["ivice"],
        edge_materials=unos["materijali_ivica"],
        key="vrata",
        axis_length=mere["osa_duzine"],
        axis_width=mere["osa_sirine"],
    )


def _osvezi_izgled(telo, imena):
    from ankacad.objects.korpus import svi_elementi

    primeni_izgled(telo)
    for part in korpusi(getattr(telo, "Document", None)):
        if part.Name not in imena:
            continue
        for element in svi_elementi(part):
            primeni_izgled(element)


def _zamrzni_prozor():
    try:
        prozor = FreeCADGui.getMainWindow()
    except Exception:
        return None
    if prozor is None:
        return None
    prozor.setUpdatesEnabled(False)
    return prozor


def _upisi(doc, telo, unos):
    mere = unos["mere"]
    stari = list(getattr(telo, "DoorCorps", []) or []) if telo is not None else []
    novi = [part.Name for part in unos["korpusi"]]
    prozor = _zamrzni_prozor()
    odlozi_izgled(True)
    try:
        ime = str(unos.get("ime") or "").strip() or sledeca_oznaka(_imena(doc))
        for obj in getattr(doc, "Objects", []) or []:
            if obj is telo:
                continue
            if ime in (str(getattr(obj, "Label", "") or ""), str(getattr(obj, "NameSr", "") or "")):
                raise ValueError("Naziv %s već postoji." % ime)
        if telo is None:
            telo = napravi(doc, _spec(ime, unos))
        else:
            telo.AxisLength = mere["osa_duzine"]
            telo.AxisWidth = mere["osa_sirine"]
            azuriraj(telo, _spec(ime, unos))
        telo.NameSr = ime
        telo.Label = ime
        telo.Placement.Base = FreeCAD.Vector(mere["x"], mere["y"], mere["z"])
        oznaci(
            telo,
            novi,
            unos["razmak"],
            unos["zazori"],
            unos.get("tip") or TIP_PREKLOP,
            unos.get("smer") or SMER_LEVA,
            unos.get("sarke"),
        )
        postavi_sarke(telo)
        from ankacad.objects.project import vezi_slotove

        vezi_slotove(telo)
        uskladi_korpuse(doc, stari + novi)
        doc.recompute()
    finally:
        odlozi_izgled(False)
        if prozor is not None:
            prozor.setUpdatesEnabled(True)
    _osvezi_izgled(telo, {str(ime) for ime in stari + novi})
    return telo


def _razmaci_odozgo(telo):
    razmaci = [int(round(float(vrednost))) for vrednost in (getattr(telo, "HingeGaps", []) or [])]
    if razmaci and not bool(getattr(telo, "HingeGapsFromTop", False)):
        razmaci = list(reversed(razmaci))
    return razmaci


def _automatika_odozgo(telo):
    automatski = [deo == "1" for deo in str(getattr(telo, "HingeGapAuto", "") or "").split(",") if deo != ""]
    if automatski and not bool(getattr(telo, "HingeGapsFromTop", False)):
        automatski = list(reversed(automatski))
    return automatski


def _pocetno(telo):
    from ankacad import CACHE_PATH
    from ankacad.core.materials import ucitaj as ucitaj_materijale

    katalog = ucitaj_materijale(CACHE_PATH).get("materijali") or []
    materijal = materijal_sa_elementa(telo, katalog)
    return {
        "ime": str(getattr(telo, "NameSr", "") or telo.Label or ""),
        "korpusi": [str(korpus) for korpus in (getattr(telo, "DoorCorps", []) or [])],
        "materijal": materijal,
        "tip": str(getattr(telo, "DoorType", "") or TIP_PREKLOP) if "DoorType" in getattr(telo, "PropertiesList", []) else TIP_PREKLOP,
        "smer": str(getattr(telo, "DoorSwing", "") or SMER_LEVA) if "DoorSwing" in getattr(telo, "PropertiesList", []) else SMER_LEVA,
        "razmak": _broj(telo, "DoorGap", PODRAZUMEVANI_RAZMAK),
        "zazori": {
            "levo": _broj(telo, "DoorLeft", 0),
            "desno": _broj(telo, "DoorRight", 0),
            "dole": _broj(telo, "DoorBottom", 0),
            "gore": _broj(telo, "DoorTop", 0),
        },
        "kant": stanje_kanta(telo, materijal, _projekat_dokumenta()),
        "sarke": {
            "broj": int(getattr(telo, "HingeCount", 2) or 2) if "HingeCount" in getattr(telo, "PropertiesList", []) else 2,
            "precnik": _broj(telo, "HingeDiameter", 35),
            "dubina": _broj(telo, "HingeDepth", 13),
            "ivica": _broj(telo, "HingeEdge", 4),
            "gore": _broj(telo, "HingeTop", 100),
            "dole": _broj(telo, "HingeBottom", 100),
            "razmaci": _razmaci_odozgo(telo),
            "automatski": _automatika_odozgo(telo),
        },
    }


def izmeni_vrata(telo):
    doc = telo.Document
    dijalog = VrataDijalog(FreeCADGui.getMainWindow(), doc, pocetno=_pocetno(telo))
    if dijalog.exec() != QtWidgets.QDialog.Accepted:
        return
    try:
        unos = dijalog.vrednosti()
    except ValueError as greska:
        QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), NATPIS, str(greska))
        return
    doc.openTransaction("Vrata")
    try:
        _upisi(doc, telo, unos)
    except Exception as greska:
        doc.abortTransaction()
        QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), NATPIS, str(greska))
        return
    doc.commitTransaction()
    primeni_izgled(telo)
    QtCore.QTimer.singleShot(0, lambda objekat=telo: primeni_izgled(objekat))


class VrataKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Vrata u gabaritu izabranog korpusa",
        }

    def IsActive(self):
        return True

    def Activated(self):
        doc = FreeCAD.ActiveDocument
        if doc is None or not korpusi(doc):
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), NATPIS, "Prvo napravi korpus.")
            return
        dijalog = VrataDijalog(FreeCADGui.getMainWindow(), doc, _izabrani_korpusi())
        if dijalog.exec() != QtWidgets.QDialog.Accepted:
            return
        try:
            unos = dijalog.vrednosti()
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), NATPIS, str(greska))
            return
        doc.openTransaction("Vrata")
        try:
            telo = _upisi(doc, None, unos)
        except Exception as greska:
            doc.abortTransaction()
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), NATPIS, str(greska))
            return
        doc.commitTransaction()
        primeni_izgled(telo)
        QtCore.QTimer.singleShot(0, lambda objekat=telo: primeni_izgled(objekat))


FreeCADGui.addCommand(COMMAND, VrataKomanda())
