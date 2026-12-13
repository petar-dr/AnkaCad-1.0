"""Desni klik na Part Design telo: Kreiraj element."""

import FreeCAD
import FreeCADGui

from ankacad.objects.outline import lokalni_oblik, pretvori, procitaj_oblik
from ankacad.objects.panel import je_element
from ankacad.qt import QtWidgets

COMMAND = "AnkaCad1_KreirajElement"
NATPIS = "Kreiraj element"


def telo_za_element():
    """Jedno Part Design telo koje još nije element i ima trougao, krug ili pravougaonik."""
    try:
        izbor = FreeCADGui.Selection.getSelection()
    except Exception:
        return None
    if len(izbor) != 1:
        return None
    obj = izbor[0]
    telo = obj if getattr(obj, "TypeId", "") == "PartDesign::Body" else None
    if telo is None:
        for roditelj in getattr(obj, "InList", []) or []:
            if getattr(roditelj, "TypeId", "") == "PartDesign::Body":
                telo = roditelj
                break
    if telo is None or je_element(telo):
        return None
    try:
        if procitaj_oblik(lokalni_oblik(telo)) is None:
            return None
    except Exception:
        return None
    return telo


def pokreni(telo=None):
    telo = telo or telo_za_element()
    if telo is None:
        QtWidgets.QMessageBox.warning(
            FreeCADGui.getMainWindow(),
            NATPIS,
            "Izaberi telo čiji je oblik trougao, krug ili pravougaonik.",
        )
        return
    try:
        kontura = procitaj_oblik(lokalni_oblik(telo))
    except Exception:
        kontura = None
    if not kontura:
        QtWidgets.QMessageBox.warning(
            FreeCADGui.getMainWindow(),
            NATPIS,
            "Telo nema konturu trougla, kruga ili pravougaonika.",
        )
        return
    from ankacad.gui.body_dialog import ElementIzTelaDijalog

    dijalog = ElementIzTelaDijalog(kontura, FreeCADGui.getMainWindow())
    if dijalog.exec() != QtWidgets.QDialog.Accepted:
        return
    doc = telo.Document
    doc.openTransaction("Element")
    try:
        pretvori(telo, kontura, dijalog.vrednosti())
        doc.recompute()
    except Exception as greska:
        doc.abortTransaction()
        QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), NATPIS, str(greska))
        return
    doc.commitTransaction()


def stavka_menija():
    telo = telo_za_element()
    if telo is None:
        return None
    return (NATPIS, lambda telo=telo: pokreni(telo))


class KreirajElementKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Part Design telo postaje element: materijal, kant i smer teksture",
        }

    def IsActive(self):
        return telo_za_element() is not None

    def Activated(self):
        pokreni()


FreeCADGui.addCommand(COMMAND, KreirajElementKomanda())
