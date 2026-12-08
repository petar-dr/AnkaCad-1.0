import FreeCADGui

from ankacad.qt import QtCore, QtWidgets

COMMAND = "AnkaCad1_Reset"
NATPIS = "Reset"


class ResetKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Ponovo pokreni FreeCAD",
        }

    def IsActive(self):
        return True

    def Activated(self):
        prozor = FreeCADGui.getMainWindow()
        odgovor = QtWidgets.QMessageBox.question(
            prozor,
            "Reset",
            "Ponovo pokrenuti FreeCAD?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )
        if odgovor != QtWidgets.QMessageBox.Yes:
            return
        args = QtWidgets.QApplication.arguments()[1:]
        if prozor.close():
            QtCore.QProcess.startDetached(QtWidgets.QApplication.applicationFilePath(), args)


FreeCADGui.addCommand(COMMAND, ResetKomanda())
