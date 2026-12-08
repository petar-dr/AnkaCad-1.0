import FreeCAD
import FreeCADGui

from ankacad.gui.panel_dialog import PanelDijalog
from ankacad.objects.panel import napravi
from ankacad.qt import QtWidgets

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
            napravi(doc, spec)
            doc.recompute()
        except Exception as greska:
            doc.abortTransaction()
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), "Element", str(greska))
            return
        doc.commitTransaction()
        from ankacad.gui.konfigurator_dock import zakazi_osvezi

        zakazi_osvezi()


FreeCADGui.addCommand(COMMAND, PanelKomanda())
