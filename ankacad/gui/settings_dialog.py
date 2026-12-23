import FreeCADGui

import os

from ankacad import DATA_DIR
from ankacad.core.vrata import sacuvaj_prikaz_otvaranja, ucitaj_prikaz_otvaranja
from ankacad.gui.kant_dialog import KantDijalog
from ankacad.gui.materials_dialog import MaterijaliDijalog
from ankacad.qt import QtCore, QtWidgets, samo_zatvori

NASLOV = "Podešavanja"
_STAVKE = ("Materijali", "Kantovanje", "Vrata")
VRATA_PATH = os.path.join(DATA_DIR, "vrata.json")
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


class VrataPodesavanja(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        raspored = QtWidgets.QVBoxLayout(self)
        raspored.setSpacing(14)
        forma = QtWidgets.QFormLayout()
        self.prikazi = QtWidgets.QRadioButton("Prikaži")
        self.sakrij = QtWidgets.QRadioButton("Sakrij")
        vidljivo = ucitaj_prikaz_otvaranja(VRATA_PATH)
        self.prikazi.setChecked(vidljivo)
        self.sakrij.setChecked(not vidljivo)
        omot = QtWidgets.QWidget()
        red = QtWidgets.QHBoxLayout(omot)
        red.setContentsMargins(0, 0, 0, 0)
        red.addWidget(self.prikazi)
        red.addWidget(self.sakrij)
        red.addStretch(1)
        forma.addRow("Prikaz smera otvaranja:", omot)
        raspored.addLayout(forma)
        raspored.addStretch(1)
        self.prikazi.toggled.connect(lambda ukljucen: ukljucen and self._primeni())
        self.sakrij.toggled.connect(lambda ukljucen: ukljucen and self._primeni())

    def _primeni(self):
        sacuvaj_prikaz_otvaranja(VRATA_PATH, self.prikazi.isChecked())
        from ankacad.objects.panel import osvezi_otvaranje

        osvezi_otvaranje()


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
        self.vrata = VrataPodesavanja(self.strane)
        self.strane.addWidget(self.materijali)
        self.strane.addWidget(self.kant)
        self.strane.addWidget(self.vrata)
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
