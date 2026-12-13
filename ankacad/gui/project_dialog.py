from ankacad import THUMB_DIR
from ankacad.core.materials import lokalni_thumb
from ankacad.core.project import (
    PODRAZUMEVANI_NAZIV,
    je_hdf,
    natpis_materijala,
    obavezno_popunjeno,
    rastavi_dodatni,
)
from ankacad.gui.materials_dialog import pix_iz_fajla
from ankacad.qt import QtCore, QtGui, QtWidgets, samo_zatvori
from ankacad.settings import api_host


def _combo_materijala(natpisi, izbor="", uska=False):
    combo = QtWidgets.QComboBox()
    combo.setEditable(True)
    combo.setInsertPolicy(QtWidgets.QComboBox.NoInsert)
    if uska:
        combo.setMinimumContentsLength(10)
        combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
    else:
        combo.setMinimumWidth(280)
    combo.addItem("(nije izabrano)", "")
    for natpis in natpisi:
        combo.addItem(natpis, natpis)
    if izbor and combo.findText(izbor) < 0:
        combo.addItem(izbor, izbor)
    indeks = combo.findText(izbor) if izbor else 0
    combo.setCurrentIndex(indeks if indeks >= 0 else 0)
    completer = QtWidgets.QCompleter(combo.model(), combo)
    completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
    try:
        completer.setFilterMode(QtCore.Qt.MatchContains)
    except Exception:
        pass
    combo.setCompleter(completer)
    return combo


class _Kocka(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pix = QtGui.QPixmap()
        self._okret = 0
        self.setFixedSize(44, 44)

    def postavi(self, pix, okret=0):
        self._pix = pix if pix is not None and not pix.isNull() else QtGui.QPixmap()
        self._okret = int(okret or 0) % 4
        self.update()

    def paintEvent(self, _event):
        slikar = QtGui.QPainter(self)
        slikar.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
        slikar.setClipRect(self.rect())
        slikar.fillRect(self.rect(), QtGui.QColor("#f4f4f2"))
        if not self._pix.isNull():
            slikar.save()
            slikar.translate(self.rect().center())
            slikar.rotate(90 * self._okret)
            skaliran = self._pix.scaled(
                self.size(), QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation
            )
            slikar.drawPixmap(-skaliran.width() // 2, -skaliran.height() // 2, skaliran)
            slikar.restore()
        else:
            slikar.setRenderHint(QtGui.QPainter.Antialiasing, True)
            unutra = self.rect().adjusted(11, 11, -12, -12)
            slikar.setPen(QtGui.QPen(QtGui.QColor("#8a8a8a"), 2, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
            slikar.drawLine(unutra.topLeft(), unutra.bottomRight())
            slikar.drawLine(unutra.topRight(), unutra.bottomLeft())
        slikar.setPen(QtGui.QPen(QtGui.QColor("#bbb"), 1))
        slikar.drawRect(self.rect().adjusted(0, 0, -1, -1))
        slikar.end()


def _slika_materijala(materijal):
    if not isinstance(materijal, dict):
        return QtGui.QPixmap()
    try:
        host = api_host()
    except Exception:
        host = ""
    return pix_iz_fajla(lokalni_thumb(materijal, THUMB_DIR, host))


class _RedMaterijala(QtWidgets.QWidget):
    def __init__(self, natpisi, slika, izbor="", uska=False, zabranjen=None, parent=None):
        super().__init__(parent)
        self._slika = slika
        self._zabranjen = zabranjen or (lambda _tekst: False)
        red = QtWidgets.QHBoxLayout(self)
        red.setContentsMargins(0, 0, 0, 0)
        self.materijal = _combo_materijala(natpisi, izbor, uska)
        self.kocka = _Kocka()
        self.ukloni = QtWidgets.QPushButton("×")
        self.ukloni.setToolTip("Ukloni")
        self.ukloni.setFixedSize(28, 28)
        self.ukloni.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        self.ukloni.setStyleSheet("QPushButton { padding: 0px; margin: 0px; }")
        red.addWidget(self.materijal, 1)
        red.addWidget(self.kocka)
        red.addWidget(self.ukloni, 0, QtCore.Qt.AlignVCenter)
        self.materijal.currentTextChanged.connect(self._osvezi_kocku)
        self._osvezi_kocku()

    def _osvezi_kocku(self, _tekst=""):
        tekst = (self.materijal.currentText() or "").strip()
        if tekst and tekst != "(nije izabrano)" and self._zabranjen(tekst):
            self.materijal.blockSignals(True)
            self.materijal.setCurrentIndex(0)
            self.materijal.blockSignals(False)
            tekst = ""
        self.kocka.postavi(self._slika(tekst))

    def postavi_natpise(self, natpisi, zabranjeni=()):
        zabrana = {str(stavka or "").strip() for stavka in zabranjeni if str(stavka or "").strip()}
        trenutno = self.zapis()
        if trenutno in zabrana:
            trenutno = ""
        self.materijal.blockSignals(True)
        self.materijal.clear()
        self.materijal.addItem("(nije izabrano)", "")
        for natpis in natpisi:
            if natpis not in zabrana:
                self.materijal.addItem(natpis, natpis)
        indeks = self.materijal.findText(trenutno) if trenutno else 0
        self.materijal.setCurrentIndex(indeks if indeks >= 0 else 0)
        self.materijal.blockSignals(False)
        self._osvezi_kocku()

    def zapis(self):
        tekst = (self.materijal.currentText() or "").strip()
        if tekst == "(nije izabrano)":
            return ""
        return tekst


class CreateProjectDialog(QtWidgets.QDialog):
    def __init__(self, parent=None, materijali=None, podaci=None, ugradjen=False):
        super().__init__(parent)
        self.setWindowTitle("Podešavanja projekta" if ugradjen else "Kreiraj projekat")
        self._uska = ugradjen
        if ugradjen:
            self.setWindowFlags(QtCore.Qt.Widget)
            self.setMinimumWidth(0)
            self.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        else:
            samo_zatvori(self)
            self.setMinimumWidth(560)
        self._po_natpisu = {}
        self._slike = {}
        self._hdf = set()
        for materijal in materijali or []:
            natpis = natpis_materijala(materijal)
            self._po_natpisu[natpis] = materijal
            if je_hdf(materijal):
                self._hdf.add(natpis)
        self._natpisi = list(self._po_natpisu)
        self._natpisi_bez_hdf = [natpis for natpis in self._natpisi if natpis not in self._hdf]
        podaci = podaci or {}

        layout = QtWidgets.QVBoxLayout(self)
        forma = QtWidgets.QFormLayout()
        if ugradjen:
            forma.setRowWrapPolicy(QtWidgets.QFormLayout.WrapAllRows)
            forma.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        self.naziv = QtWidgets.QLineEdit(podaci.get("name") or PODRAZUMEVANI_NAZIV)
        forma.addRow("Naziv projekta:", self.naziv)

        self.pozicija = QtWidgets.QLineEdit(podaci.get("position") or "")
        self.pozicija.setPlaceholderText("npr. P-01, Poz. 1, Hodnik")
        forma.addRow("Pozicija:", self.pozicija)

        self.korpus = _combo_materijala(self._natpisi_bez_hdf, self._bez_hdf(podaci.get("carcass_material")), ugradjen)
        self.front = _combo_materijala(self._natpisi_bez_hdf, self._bez_hdf(podaci.get("front_material")), ugradjen)
        self.ledja = _combo_materijala(self._natpisi, podaci.get("back_material") or "", ugradjen)
        self.korpus.currentTextChanged.connect(lambda _tekst: self._promena_korpusa_ili_fronta(self.korpus))
        self.front.currentTextChanged.connect(lambda _tekst: self._promena_korpusa_ili_fronta(self.front))
        self.ledja.currentTextChanged.connect(lambda _tekst: self._osvezi_izbore_dodatnih())
        forma.addRow("Materijal korpusa:", self._sa_kockom(self.korpus))
        forma.addRow("Materijal frontova:", self._sa_kockom(self.front))
        forma.addRow("Materijal leđa:", self._sa_kockom(self.ledja))
        layout.addLayout(forma)

        self.dodaj = QtWidgets.QPushButton("+ Dodaj materijal")
        self.dodaj.clicked.connect(lambda: self._dodaj_red())
        layout.addWidget(self.dodaj, 0, QtCore.Qt.AlignLeft)

        self._dodatni = QtWidgets.QGroupBox("Dodatni materijali")
        dodatni_layout = QtWidgets.QVBoxLayout(self._dodatni)
        self._redovi = QtWidgets.QVBoxLayout()
        dodatni_layout.addLayout(self._redovi)
        self._dodatni.setVisible(False)
        layout.addWidget(self._dodatni)
        for zapis in podaci.get("extra_materials") or []:
            _, izbor = rastavi_dodatni(zapis)
            if (izbor or "").strip() in self._zabranjeni():
                continue
            self._dodaj_red(izbor)

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self._prihvati)
        dugmad.rejected.connect(self.reject)
        dugmad.setVisible(not ugradjen)
        layout.addWidget(dugmad)

    def _slika(self, natpis):
        natpis = (natpis or "").strip()
        if not natpis or natpis == "(nije izabrano)":
            return QtGui.QPixmap()
        if natpis in self._slike:
            return self._slike[natpis]
        pix = _slika_materijala(self._po_natpisu.get(natpis))
        self._slike[natpis] = pix
        return pix

    def _sa_kockom(self, combo):
        omot = QtWidgets.QWidget()
        red = QtWidgets.QHBoxLayout(omot)
        red.setContentsMargins(0, 0, 0, 0)
        kocka = _Kocka()
        red.addWidget(combo, 1)
        red.addWidget(kocka)

        def osvezi(_tekst=""):
            kocka.postavi(self._slika(combo.currentText()))

        combo.currentTextChanged.connect(osvezi)
        osvezi()
        return omot

    def _bez_hdf(self, natpis):
        natpis = str(natpis or "").strip()
        if natpis in self._hdf:
            return ""
        return natpis

    def _promena_korpusa_ili_fronta(self, combo):
        tekst = (combo.currentText() or "").strip()
        if tekst in self._hdf:
            combo.blockSignals(True)
            combo.setCurrentIndex(0)
            combo.blockSignals(False)
        self._osvezi_izbore_dodatnih()

    def _zabranjeni(self):
        return {self._izbor(self.korpus), self._izbor(self.front), self._izbor(self.ledja)} - {""}

    def _dodaj_red(self, izbor=""):
        if (izbor or "").strip() in self._zabranjeni():
            return
        red = _RedMaterijala(self._natpisi, self._slika, izbor, self._uska, self._zabranjen_natpis)
        red.ukloni.clicked.connect(lambda _=False, r=red: self._ukloni(r))
        self._redovi.addWidget(red)
        self._osvezi_dodatne()
        self._osvezi_izbore_dodatnih()

    def _zabranjen_natpis(self, natpis):
        return (natpis or "").strip() in self._zabranjeni()

    def _osvezi_izbore_dodatnih(self):
        zabrana = self._zabranjeni()
        for i in range(self._redovi.count()):
            red = self._redovi.itemAt(i).widget()
            if red is not None:
                red.postavi_natpise(self._natpisi, zabrana)

    def _ukloni(self, red):
        self._redovi.removeWidget(red)
        red.setParent(None)
        red.deleteLater()
        self._osvezi_dodatne()

    def _osvezi_dodatne(self):
        self._dodatni.setVisible(self._redovi.count() > 0)

    def spremno(self):
        if self._izbor(self.korpus) in self._hdf or self._izbor(self.front) in self._hdf:
            QtWidgets.QMessageBox.warning(
                self,
                self.windowTitle() or "Projekat",
                "HDF ne može biti materijal korpusa ni materijal frontova.",
            )
            return False
        if obavezno_popunjeno(
            {
                "name": self.naziv.text(),
                "carcass_material": self._izbor(self.korpus),
                "front_material": self._izbor(self.front),
            }
        ):
            return True
        QtWidgets.QMessageBox.warning(
            self,
            self.windowTitle() or "Projekat",
            "Popuni naziv projekta, materijal korpusa i materijal frontova.",
        )
        return False

    def _prihvati(self):
        if self.spremno():
            self.accept()

    def podaci(self):
        naziv = self.naziv.text().strip() or PODRAZUMEVANI_NAZIV
        dodatni = []
        for i in range(self._redovi.count()):
            red = self._redovi.itemAt(i).widget()
            if red is None:
                continue
            zapis = red.zapis()
            if zapis and zapis not in self._zabranjeni():
                dodatni.append(zapis)
        return {
            "name": naziv,
            "position": self.pozicija.text().strip(),
            "carcass_material": self._bez_hdf(self._izbor(self.korpus)),
            "front_material": self._bez_hdf(self._izbor(self.front)),
            "back_material": self._izbor(self.ledja),
            "extra_materials": dodatni,
        }

    def _izbor(self, combo):
        tekst = (combo.currentText() or "").strip()
        if tekst == "(nije izabrano)":
            return ""
        return tekst
