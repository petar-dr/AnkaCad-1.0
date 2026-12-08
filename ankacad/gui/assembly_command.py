import FreeCAD
import FreeCADGui

from ankacad.core.assembly import sledeca_oznaka
from ankacad.gui.assembly_dialog import SklopDijalog
from ankacad.objects.assembly import (
    izabrani_elementi,
    napravi,
    natpis,
    postojeca_imena,
    proveri_dodir,
    vec_u_sklopu,
)
from ankacad.qt import QtWidgets

COMMAND = "AnkaCad1_Sklop"
NATPIS = "Kreiraj sklop"


def ima_izbor():
    try:
        izbor = FreeCADGui.Selection.getSelection()
    except Exception:
        return False
    return len(izabrani_elementi(izbor)) >= 2


class SklopKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Sklop od dva ili više elemenata koji se dodiruju",
        }

    def IsActive(self):
        return ima_izbor()

    def Activated(self):
        prozor = FreeCADGui.getMainWindow()
        doc = FreeCAD.ActiveDocument
        if doc is None:
            return
        elementi = izabrani_elementi(FreeCADGui.Selection.getSelection())
        if len(elementi) < 2:
            QtWidgets.QMessageBox.warning(prozor, NATPIS, "Izaberi bar dva elementa.")
            return
        for element in elementi:
            sklop = vec_u_sklopu(element)
            if sklop:
                QtWidgets.QMessageBox.warning(
                    prozor,
                    NATPIS,
                    f"Element {natpis(element)} je već u sklopu {sklop}.",
                )
                return
        u_redu, poruka = proveri_dodir(elementi)
        if not u_redu:
            QtWidgets.QMessageBox.warning(prozor, NATPIS, poruka)
            return
        dijalog = SklopDijalog(prozor, sledeca_oznaka(postojeca_imena(doc)))
        if dijalog.exec() != QtWidgets.QDialog.Accepted:
            return
        doc.openTransaction("Sklop")
        try:
            napravi(doc, elementi, dijalog.ime())
            doc.recompute()
        except Exception as greska:
            doc.abortTransaction()
            QtWidgets.QMessageBox.warning(prozor, NATPIS, str(greska))
            return
        doc.commitTransaction()
        try:
            from ankacad.gui.konfigurator_dock import zakazi_osvezi

            zakazi_osvezi()
        except Exception:
            pass


FreeCADGui.addCommand(COMMAND, SklopKomanda())
