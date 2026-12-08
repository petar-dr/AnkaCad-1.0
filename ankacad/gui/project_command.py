import FreeCAD
import FreeCADGui

from ankacad import DATA_DIR
from ankacad.core.project import ime_dokumenta, ucitaj_sifarnik
from ankacad.gui.project_dialog import CreateProjectDialog
from ankacad.objects.project import get_project_data, upisi
from ankacad.qt import QtCore, QtWidgets

COMMAND = "CmdCreateProject"
NATPIS = "Kreiraj projekat"


def _je_start(pod):
    naslov = str(pod.windowTitle() or "").strip()
    if naslov in ("Start", "Start page"):
        return True
    widget = pod.widget()
    if widget is None:
        return False
    try:
        klasa = str(widget.metaObject().className() or "")
    except Exception:
        klasa = ""
    if "StartView" in klasa:
        return True
    return str(widget.objectName() or "") in ("StartView", "Start")


def _zatvori_start():
    try:
        prozor = FreeCADGui.getMainWindow()
    except Exception:
        return
    if prozor is None:
        return
    for oblast in prozor.findChildren(QtWidgets.QMdiArea):
        for pod in list(oblast.subWindowList()):
            if not _je_start(pod):
                continue
            try:
                pod.close()
            except Exception:
                pass


def _novi_dokument(naziv, pozicija=""):
    natpis = ime_dokumenta(naziv, pozicija)
    ime = "".join(c if c.isalnum() or c in "_-" else "_" for c in natpis).strip("_") or "Projekat"
    try:
        doc = FreeCAD.newDocument(ime[:80])
    except Exception:
        doc = FreeCAD.newDocument("Projekat")
    doc.Label = natpis
    return doc


class CmdCreateProject:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Naziv, pozicija i materijali projekta",
        }

    def IsActive(self):
        return True

    def Activated(self):
        doc = FreeCAD.ActiveDocument
        dijalog = CreateProjectDialog(
            FreeCADGui.getMainWindow(),
            ucitaj_sifarnik(DATA_DIR),
            get_project_data(doc),
        )
        if dijalog.exec() != QtWidgets.QDialog.Accepted:
            return
        podaci = dijalog.podaci()
        doc = _novi_dokument(podaci["name"], podaci.get("position") or "")
        doc.openTransaction("Projekat")
        try:
            upisi(doc, podaci)
            doc.recompute()
        except Exception as greska:
            doc.abortTransaction()
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), "Kreiraj projekat", str(greska))
            return
        doc.commitTransaction()
        from ankacad.gui.project_dock import prikazi
        from ankacad.gui.toolbar import zakazi_natpis

        zakazi_natpis()
        prikazi()
        _zatvori_start()
        QtCore.QTimer.singleShot(0, _zatvori_start)


FreeCADGui.addCommand(COMMAND, CmdCreateProject())
