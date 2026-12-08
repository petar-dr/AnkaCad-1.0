import FreeCADGui

COMMAND_KANT = "AnkaCad1_Kantovanje"


class KantKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": "Kantovanje",
            "ToolTip": "Debljine kant traka i prikaz na 3D modelu",
        }

    def IsActive(self):
        return True

    def Activated(self):
        from ankacad.gui.kant_dialog import KantDijalog

        KantDijalog(FreeCADGui.getMainWindow()).exec()


FreeCADGui.addCommand(COMMAND_KANT, KantKomanda())
