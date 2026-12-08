from ankacad import CACHE_PATH
from ankacad.core.materials import ucitaj as ucitaj_materijale
from ankacad.core.panel import materijali_elementa
from ankacad.gui.panel_dialog import _ikona_okretanja, _natpis_materijala, _projekat_dokumenta
from ankacad.qt import QtCore, QtGui, QtWidgets, samo_zatvori

_DUBINA = {"gornji": 320, "donji": 560}
_ELEMENTI = ("Donja ploča", "Gornja ploča", "Leva stranica", "Desna stranica")


def _boja_temena():
    paleta = QtWidgets.QApplication.palette()
    try:
        return paleta.color(QtGui.QPalette.ButtonText)
    except Exception:
        return paleta.color(QtGui.QPalette.ColorRole.ButtonText)


class KorpusDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None, predlog="K1", zauzeta=None):
        super().__init__(parent)
        self.setWindowTitle("Korpus")
        samo_zatvori(self)
        self.setMinimumWidth(560)
        self._predlog = predlog or "K1"
        self._zauzeta = {str(ime) for ime in (zauzeta or []) if str(ime).strip()}
        self._projekat = _projekat_dokumenta()
        self._materijali = materijali_elementa(
            ucitaj_materijale(CACHE_PATH).get("materijali") or [],
            self._projekat,
        )
        self._dubina_rucno = False
        self._redovi = {}

        spolja = QtWidgets.QVBoxLayout(self)
        forma = QtWidgets.QFormLayout()
        self.ime = QtWidgets.QLineEdit(self._predlog)
        self.ime.setMinimumWidth(160)
        self.donji = QtWidgets.QRadioButton("Donji")
        self.gornji = QtWidgets.QRadioButton("Gornji")
        self.donji.setChecked(True)
        tip = QtWidgets.QWidget()
        tip_red = QtWidgets.QHBoxLayout(tip)
        tip_red.setContentsMargins(0, 0, 0, 0)
        tip_red.addWidget(self.donji)
        tip_red.addWidget(self.gornji)
        tip_red.addStretch(1)
        self.visina = self._spin(720)
        self.sirina = self._spin(600)
        self.dubina = self._spin(_DUBINA["donji"])
        forma.addRow("Ime:", self.ime)
        forma.addRow("Tip korpusa:", tip)
        forma.addRow("Visina:", self.visina)
        forma.addRow("Širina:", self.sirina)
        forma.addRow("Dubina:", self.dubina)
        spolja.addLayout(forma)

        elementi = QtWidgets.QGroupBox("Elementi")
        elementi_forma = QtWidgets.QFormLayout(elementi)
        for naziv in _ELEMENTI:
            elementi_forma.addRow(naziv + ":", self._red(naziv))
        spolja.addWidget(elementi)

        ledja = QtWidgets.QGroupBox("Leđa")
        ledja_forma = QtWidgets.QFormLayout(ledja)
        self.preklopna = QtWidgets.QRadioButton("Preklopna")
        self.uvucena = QtWidgets.QRadioButton("Uvučena")
        self.preklopna.setChecked(True)
        tip_ledja = QtWidgets.QWidget()
        tip_ledja_red = QtWidgets.QHBoxLayout(tip_ledja)
        tip_ledja_red.setContentsMargins(0, 0, 0, 0)
        tip_ledja_red.addWidget(self.preklopna)
        tip_ledja_red.addWidget(self.uvucena)
        tip_ledja_red.addStretch(1)
        ledja_forma.addRow("Tip leđa:", tip_ledja)
        ledja_forma.addRow("Materijal:", self._red("Leđa"))
        spolja.addWidget(ledja)

        self.donji.toggled.connect(self._tip)
        self.dubina.valueChanged.connect(self._dubina_promenjena)

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self._prihvati)
        dugmad.rejected.connect(self.reject)
        spolja.addWidget(dugmad)

    def _spin(self, vrednost):
        spin = QtWidgets.QSpinBox()
        spin.setRange(1, 10000)
        spin.setSuffix(" mm")
        spin.setValue(int(vrednost))
        return spin

    def _combo(self):
        combo = QtWidgets.QComboBox()
        combo.setMinimumWidth(240)
        for materijal in self._materijali:
            combo.addItem(_natpis_materijala(materijal), materijal)
        natpis = str((self._projekat or {}).get("carcass_material") or "").strip()
        indeks = combo.findText(natpis) if natpis else -1
        if indeks >= 0:
            combo.setCurrentIndex(indeks)
        return combo

    def _okret(self):
        dugme = QtWidgets.QPushButton("Okreni teksturu")
        dugme.setIcon(_ikona_okretanja(_boja_temena()))
        dugme.setIconSize(QtCore.QSize(18, 18))
        dugme.setLayoutDirection(QtCore.Qt.RightToLeft)
        dugme.setCursor(QtCore.Qt.PointingHandCursor)
        dugme.setCheckable(True)
        dugme.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        return dugme

    def _red(self, naziv):
        combo = self._combo()
        dugme = self._okret()
        self._redovi[naziv] = (combo, dugme)
        combo.currentIndexChanged.connect(lambda _indeks, ime=naziv: self._osvezi_okret(ime))
        self._osvezi_okret(naziv)
        red = QtWidgets.QWidget()
        raspored = QtWidgets.QHBoxLayout(red)
        raspored.setContentsMargins(0, 0, 0, 0)
        raspored.addWidget(combo, 1)
        raspored.addWidget(dugme)
        return red

    def _osvezi_okret(self, naziv):
        combo, dugme = self._redovi[naziv]
        materijal = combo.currentData()
        ima = bool(materijal.get("texture")) if isinstance(materijal, dict) else False
        dugme.setVisible(ima)
        if not ima:
            dugme.setChecked(False)

    def _dubina_promenjena(self, _vrednost):
        if not self.dubina.signalsBlocked():
            self._dubina_rucno = True

    def _tip(self):
        if self._dubina_rucno:
            return
        self.dubina.blockSignals(True)
        self.dubina.setValue(_DUBINA["donji" if self.donji.isChecked() else "gornji"])
        self.dubina.blockSignals(False)

    def _deo(self, naziv):
        combo, dugme = self._redovi[naziv]
        materijal = combo.currentData()
        if not isinstance(materijal, dict):
            raise ValueError(f"Izaberi materijal za {naziv.lower()}.")
        try:
            debljina = float(materijal.get("thickness") or 0)
        except (TypeError, ValueError):
            debljina = 0
        if debljina <= 0:
            raise ValueError(f"{naziv} nema debljinu materijala.")
        okret = 1 if dugme.isVisible() and dugme.isChecked() else 0
        return materijal, debljina, okret

    def _prihvati(self):
        try:
            self.vrednosti()
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(self, "Korpus", str(greska))
            return
        self.accept()

    def vrednosti(self):
        ime = self.ime.text().strip() or self._predlog
        if ime in self._zauzeta:
            raise ValueError("Ime je zauzeto.")
        delovi = {naziv: self._deo(naziv) for naziv in (*_ELEMENTI, "Leđa")}
        return {
            "ime": ime,
            "vrsta": "donji" if self.donji.isChecked() else "gornji",
            "ledja": "preklopna" if self.preklopna.isChecked() else "uvucena",
            "visina": self.visina.value(),
            "sirina": self.sirina.value(),
            "dubina": self.dubina.value(),
            "delovi": delovi,
        }
