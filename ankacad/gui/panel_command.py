import FreeCAD
import FreeCADGui

from ankacad.gui.panel_dialog import PanelDijalog
from ankacad.objects.panel import napravi, primeni_izgled
from ankacad.qt import QtCore, QtWidgets

COMMAND = "AnkaCad1_Element"
NATPIS = "Element"


class PanelKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Novi element: dužina, širina, materijal i kantovanje",
        }

    def IsActive(self):
        return True

    def Activated(self):
        dijalog = PanelDijalog(FreeCADGui.getMainWindow())
        if dijalog.exec() != QtWidgets.QDialog.Accepted:
            return
        spec = dijalog.specifikacija()
        doc = FreeCAD.ActiveDocument or FreeCAD.newDocument("AnkaCad")
        doc.openTransaction("Element")
        try:
            telo = napravi(doc, spec)
            from ankacad.objects.project import vezi_slotove

            vezi_slotove(telo)
            doc.recompute()
        except Exception as greska:
            doc.abortTransaction()
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), "Element", str(greska))
            return
        doc.commitTransaction()
        primeni_izgled(telo)
        QtCore.QTimer.singleShot(0, lambda objekat=telo: primeni_izgled(objekat))
        from ankacad.gui.konfigurator_dock import zakazi_osvezi

        zakazi_osvezi()


FreeCADGui.addCommand(COMMAND, PanelKomanda())
