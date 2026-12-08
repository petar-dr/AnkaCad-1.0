from ankacad.qt import QtWidgets, samo_zatvori


class SklopDijalog(QtWidgets.QDialog):
    def __init__(self, parent, predlog):
        super().__init__(parent)
        self.setWindowTitle("Kreiraj sklop")
        samo_zatvori(self)
        self._predlog = predlog
        raspored = QtWidgets.QFormLayout(self)
        self.naziv = QtWidgets.QLineEdit(predlog)
        self.naziv.setMinimumWidth(220)
        self.naziv.selectAll()
        raspored.addRow("Naziv", self.naziv)
        dugmad = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        dugmad.accepted.connect(self.accept)
        dugmad.rejected.connect(self.reject)
        raspored.addRow(dugmad)

    def ime(self):
        tekst = self.naziv.text().strip()
        return tekst or self._predlog
