import FreeCADGui

COMMAND = "AnkaCad1_Materijali"
NATPIS = "Materijali"


class MaterijaliKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Katalog materijala (lokalni keš + ažuriranje sa API)",
        }

    def IsActive(self):
        return True

    def Activated(self):
        from ankacad.gui.materials_dialog import MaterijaliDijalog

        MaterijaliDijalog(FreeCADGui.getMainWindow()).exec()


FreeCADGui.addCommand(COMMAND, MaterijaliKomanda())
