import FreeCADGui

COMMAND = "AnkaCad1_KrojnaLista"
NATPIS = "Lista elemenata"


class KrojnaListaKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Lista elemenata u projektu",
        }

    def IsActive(self):
        return True

    def Activated(self):
        from ankacad.gui.cutlist_dialog import otvori

        otvori(FreeCADGui.getMainWindow())


FreeCADGui.addCommand(COMMAND, KrojnaListaKomanda())
