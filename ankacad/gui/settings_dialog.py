import FreeCADGui

from ankacad.gui.kant_dialog import KantDijalog
from ankacad.gui.materials_dialog import MaterijaliDijalog
from ankacad.qt import QtCore, QtWidgets, samo_zatvori

NASLOV = "Podešavanja"
_STAVKE = ("Materijali", "Kantovanje")
_STARI_DOK = "AnkaCadPodesavanja"


def skloni_dok():
    try:
        prozor = FreeCADGui.getMainWindow()
    except Exception:
        return
    if prozor is None:
        return
    stari = prozor.findChild(QtWidgets.QDockWidget, _STARI_DOK)
    if stari is None:
        return
    prozor.removeDockWidget(stari)
    stari.hide()
    stari.deleteLater()


class PodesavanjaDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(NASLOV)
        try:
            self.setWindowModality(QtCore.Qt.ApplicationModal)
        except Exception:
            self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        samo_zatvori(self)
        self.resize(1360, 580)

        spolja = QtWidgets.QVBoxLayout(self)
        spolja.setContentsMargins(8, 8, 8, 8)
        spolja.setSpacing(8)

        red = QtWidgets.QHBoxLayout()
        red.setSpacing(8)

        self.meni = QtWidgets.QListWidget()
        self.meni.setFixedWidth(150)
        self.meni.setSpacing(2)
        for stavka in _STAVKE:
            self.meni.addItem(stavka)
        self.meni.setCurrentRow(0)

        self.strane = QtWidgets.QStackedWidget()
        self.materijali = MaterijaliDijalog(self.strane, ugradjen=True)
        self.kant = KantDijalog(self.strane, ugradjen=True)
        self.strane.addWidget(self.materijali)
        self.strane.addWidget(self.kant)
        self.meni.currentRowChanged.connect(self.strane.setCurrentIndex)

        red.addWidget(self.meni)
        red.addWidget(self.strane, 1)
        spolja.addLayout(red, 1)

        zatvori = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Close)
        zatvori.rejected.connect(self.reject)
        spolja.addWidget(zatvori)

    def closeEvent(self, event):
        try:
            self.materijali._sacuvaj_kes_ako_treba()
            self.materijali._thumb_nit.requestInterruption()
            self.materijali._thumb_nit.wait(800)
        except Exception:
            pass
        super().closeEvent(event)
