import os

from ankacad import DATA_DIR
from ankacad.core.kant import fmt, sacuvaj, ucitaj
from ankacad.qt import QtCore, QtGui, QtWidgets, samo_zatvori

KANT_PATH = os.path.join(DATA_DIR, "kant.json")


def _uloga():
    try:
        from ankacad.qt import QtCore

        return QtCore.Qt.UserRole
    except Exception:
        from ankacad.qt import QtCore

        return QtCore.Qt.ItemDataRole.UserRole


def _qboja(rgb):
    try:
        r, g, b = rgb
        return QtGui.QColor(int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))
    except Exception:
        return QtGui.QColor(196, 123, 43)


class KantDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None, ugradjen=False):
        super().__init__(parent)
        self.setWindowTitle("Kantovanje")
        if ugradjen:
            self.setWindowFlags(QtCore.Qt.Widget)
            self.setMinimumWidth(0)
        else:
            samo_zatvori(self)
            self.setMinimumWidth(420)
        katalog = ucitaj(KANT_PATH)
        self._podrazumevana = katalog.get("podrazumevana") or ""
        self._rgb = list(katalog.get("boja_rgb") or [0.77, 0.48, 0.17])

        raspored = QtWidgets.QVBoxLayout(self)
        raspored.setSpacing(14)
        forma = QtWidgets.QFormLayout()
        self.prikazi = QtWidgets.QRadioButton("Prikaži")
        self.sakrij = QtWidgets.QRadioButton("Sakrij")
        self.prikazi.setChecked(bool(katalog.get("prikaz", True)))
        self.sakrij.setChecked(not self.prikazi.isChecked())
        forma.addRow("Prikaz kant:", self._radio(self.prikazi, self.sakrij))

        self.boja_materijala = QtWidgets.QRadioButton("Boja materijala")
        self.boja_custom = QtWidgets.QRadioButton("Boja po izboru")
        self.boja_materijala.setChecked(katalog.get("boja") != "custom")
        self.boja_custom.setChecked(katalog.get("boja") == "custom")
        self.izbor_boje = QtWidgets.QPushButton("Izaberi")
        self.izbor_boje.setFixedWidth(88)
        self.izbor_boje.clicked.connect(self._izaberi_boju)
        self._oboj_dugme()
        boja = self._radio(self.boja_materijala, self.boja_custom)
        boja.layout().insertWidget(2, self.izbor_boje)
        forma.addRow("Boja kant trake:", boja)
        raspored.addLayout(forma)

        debljine = QtWidgets.QGroupBox("Debljine kant traka")
        debljine.setFixedWidth(360)
        debljine_raspored = QtWidgets.QVBoxLayout(debljine)
        debljine_raspored.setContentsMargins(8, 12, 8, 8)
        self.lista = QtWidgets.QListWidget()
        self.lista.setFixedHeight(72)
        for traka in katalog.get("trake") or []:
            self._dodaj_red(traka)
        debljine_raspored.addWidget(self.lista)
        unos = QtWidgets.QHBoxLayout()
        self.nova = QtWidgets.QLineEdit()
        self.nova.setPlaceholderText("npr. 1 ili 0.5")
        self.nova.setMinimumWidth(110)
        unos.addWidget(self.nova, 1)
        dodaj = QtWidgets.QPushButton("Dodaj")
        dodaj.clicked.connect(self._dodaj)
        ukloni = QtWidgets.QPushButton("Ukloni")
        ukloni.clicked.connect(self._ukloni)
        unos.addWidget(dodaj)
        unos.addWidget(ukloni)
        debljine_raspored.addLayout(unos)
        red_debljina = QtWidgets.QHBoxLayout()
        red_debljina.addWidget(debljine)
        red_debljina.addStretch(1)
        raspored.addLayout(red_debljina)
        raspored.addStretch(1)
        self.nova.returnPressed.connect(self._dodaj)

        self.prikazi.toggled.connect(lambda ukljucen: ukljucen and self._primeni())
        self.sakrij.toggled.connect(lambda ukljucen: ukljucen and self._primeni())
        self.boja_materijala.toggled.connect(lambda ukljucen: ukljucen and self._primeni())
        self.boja_custom.toggled.connect(lambda ukljucen: ukljucen and self._primeni())
        self.boja_custom.toggled.connect(self._osvezi_izbor)
        self._osvezi_izbor()

    def _radio(self, prvo, drugo):
        omot = QtWidgets.QWidget()
        red = QtWidgets.QHBoxLayout(omot)
        red.setContentsMargins(0, 0, 0, 0)
        red.addWidget(prvo)
        red.addWidget(drugo)
        red.addStretch(1)
        return omot

    def _oboj_dugme(self):
        boja = _qboja(self._rgb)
        self.izbor_boje.setStyleSheet(f"background: {boja.name()};")

    def _osvezi_izbor(self, _ukljucen=None):
        self.izbor_boje.setVisible(self.boja_custom.isChecked())

    def _dodaj_red(self, traka):
        from ankacad.qt import QtCore

        red = QtWidgets.QListWidgetItem(f"{traka} mm")
        try:
            uloga = QtCore.Qt.UserRole
        except Exception:
            uloga = QtCore.Qt.ItemDataRole.UserRole
        red.setData(uloga, traka)
        self.lista.addItem(red)

    def _vrednosti(self):
        uloga = _uloga()
        return [str(self.lista.item(i).data(uloga) or "") for i in range(self.lista.count())]

    def _upisi(self):
        if not self._vrednosti():
            return False
        try:
            sacuvano = sacuvaj(
                KANT_PATH,
                self._vrednosti(),
                self._podrazumevana,
                prikaz=self.prikazi.isChecked(),
                boja="custom" if self.boja_custom.isChecked() else "materijal",
                boja_rgb=self._rgb,
            )
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(self, "Kantovanje", str(greska))
            return False
        self._podrazumevana = sacuvano["podrazumevana"]
        return True

    def _primeni(self):
        if not self._upisi():
            return
        from ankacad.objects.panel import osvezi_kant

        osvezi_kant()

    def _dodaj(self):
        traka = fmt(self.nova.text())
        if not traka:
            QtWidgets.QMessageBox.warning(self, "Kantovanje", "Unesi debljinu veću od nule.")
            return
        if traka in self._vrednosti():
            QtWidgets.QMessageBox.warning(self, "Kantovanje", "Ta debljina već postoji.")
            return
        self._dodaj_red(traka)
        self.nova.clear()
        self._primeni()

    def _ukloni(self):
        red = self.lista.currentRow()
        if red < 0:
            return
        if self.lista.count() <= 1:
            QtWidgets.QMessageBox.warning(self, "Kantovanje", "Lista debljina ne može biti prazna.")
            return
        self.lista.takeItem(red)
        self._primeni()

    def _izaberi_boju(self):
        bila_custom = self.boja_custom.isChecked()
        self.boja_custom.blockSignals(True)
        self.boja_materijala.blockSignals(True)
        self.boja_custom.setChecked(True)
        self.boja_materijala.setChecked(False)
        self.boja_custom.blockSignals(False)
        self.boja_materijala.blockSignals(False)
        self._osvezi_izbor()
        izbor = QtWidgets.QColorDialog.getColor(_qboja(self._rgb), self, "Boja kant trake")
        if not izbor.isValid():
            self.boja_custom.blockSignals(True)
            self.boja_materijala.blockSignals(True)
            self.boja_custom.setChecked(bila_custom)
            self.boja_materijala.setChecked(not bila_custom)
            self.boja_custom.blockSignals(False)
            self.boja_materijala.blockSignals(False)
            self._osvezi_izbor()
            return
        self._rgb = [izbor.red() / 255.0, izbor.green() / 255.0, izbor.blue() / 255.0]
        self._oboj_dugme()
        self._primeni()
