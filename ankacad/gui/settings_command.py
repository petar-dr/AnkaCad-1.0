import FreeCAD
import FreeCADGui

from ankacad.core.project import obavezno_popunjeno
from ankacad.objects.project import get_project_data

COMMAND = "AnkaCad1_Podesavanja"
NATPIS = "Podešavanja"


class PodesavanjaKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Materijali i kantovanje",
        }

    def IsActive(self):
        try:
            return obavezno_popunjeno(get_project_data(FreeCAD.ActiveDocument))
        except Exception:
            return False

    def Activated(self):
        from ankacad.gui.settings_dialog import PodesavanjaDijalog, skloni_dok

        skloni_dok()
        PodesavanjaDijalog(FreeCADGui.getMainWindow()).exec()


FreeCADGui.addCommand(COMMAND, PodesavanjaKomanda())
