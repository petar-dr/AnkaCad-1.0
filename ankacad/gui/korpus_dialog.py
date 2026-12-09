import os

from ankacad import CACHE_PATH, DATA_DIR
from ankacad.core.kant import sacuvaj_standard, ucitaj as ucitaj_kant
from ankacad.core.korpus import STRANE, argumenti_falca, delovi
from ankacad.core.materials import ucitaj as ucitaj_materijale
from ankacad.core.panel import dozvoljeni_kant_materijali, materijali_elementa
from ankacad.gui.panel_dialog import (
    CrtezKanta,
    _ikona_okretanja,
    _natpis_materijala,
    _okret_prikaza,
    _projekat_dokumenta,
)
from ankacad.gui.project_dialog import _Kocka, _slika_materijala
from ankacad.qt import QtCore, QtWidgets, samo_zatvori

_ELEMENTI = ("Donja ploča", "Gornja ploča", "Leva stranica", "Desna stranica")
_IVICE = ("K1", "K2", "K3", "K4")
_KANT_PATH = os.path.join(DATA_DIR, "kant.json")
_DELOVI = (*_ELEMENTI, "Leđa")
_TANKA_LEDJA = 6


class KorpusDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None, predlog="K1", zauzeta=None):
        super().__init__(parent)
        self.setWindowTitle("Korpus")
        samo_zatvori(self)
        self.setMinimumWidth(680)
        self._predlog = predlog or "K1"
        self._zauzeta = {str(ime) for ime in (zauzeta or []) if str(ime).strip()}
        self._projekat = _projekat_dokumenta()
        self._katalog = ucitaj_materijale(CACHE_PATH).get("materijali") or []
        self._materijali = materijali_elementa(self._katalog, self._projekat)
        self._redovi = {}
        self._kant_dugmad = {}
        self._kant_potvrdjen = set()
        self._kantovi = {}

        spolja = QtWidgets.QVBoxLayout(self)
        forma = QtWidgets.QFormLayout()
        self.ime = QtWidgets.QLineEdit(self._predlog)
        self.ime.setMinimumWidth(160)
        self.donji = QtWidgets.QRadioButton("Donji")
        self.gornji = QtWidgets.QRadioButton("Gornji")
        self._tip_grupe = QtWidgets.QButtonGroup(self)
        self._tip_grupe.addButton(self.donji, 0)
        self._tip_grupe.addButton(self.gornji, 1)
        self.donji.setChecked(True)
        tip = QtWidgets.QWidget()
        tip_red = QtWidgets.QHBoxLayout(tip)
        tip_red.setContentsMargins(0, 0, 0, 0)
        tip_red.addWidget(self.donji)
        tip_red.addWidget(self.gornji)
        tip_red.addStretch(1)
        self.visina = self._spin(700)
        self.sirina = self._spin(600)
        self.dubina = self._spin(600)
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
        self.ufalcovana = QtWidgets.QRadioButton("Ufalcovana")
        self._ledja_grupe = QtWidgets.QButtonGroup(self)
        self._ledja_grupe.addButton(self.preklopna, 0)
        self._ledja_grupe.addButton(self.uvucena, 1)
        self._ledja_grupe.addButton(self.ufalcovana, 2)
        self.preklopna.setChecked(True)
        tip_ledja = QtWidgets.QWidget()
        tip_ledja_red = QtWidgets.QHBoxLayout(tip_ledja)
        tip_ledja_red.setContentsMargins(0, 0, 0, 0)
        tip_ledja_red.addWidget(self.preklopna)
        tip_ledja_red.addWidget(self.uvucena)
        tip_ledja_red.addWidget(self.ufalcovana)
        tip_ledja_red.addStretch(1)
        ledja_forma.addRow("Tip leđa:", tip_ledja)
        ledja_forma.addRow("Materijal:", self._red("Leđa"))
        self._falc_okvir = self._falc_forma()
        ledja_forma.addRow(self._falc_okvir)
        self.ufalcovana.toggled.connect(lambda ukljucen: self._falc_okvir.setVisible(bool(ukljucen)))
        spolja.addWidget(ledja)

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self._prihvati)
        dugmad.rejected.connect(self.reject)
        spolja.addWidget(dugmad)

    def _falc_forma(self):
        okvir = QtWidgets.QWidget()
        forma = QtWidgets.QFormLayout(okvir)
        forma.setContentsMargins(0, 0, 0, 0)
        self.sirina_falca = self._spin(4)
        self.dubina_falca = self._spin(8)
        self.pozicija_falca = self._spin(15)
        self._falc_strane = {}
        mreza = QtWidgets.QWidget()
        raspored = QtWidgets.QGridLayout(mreza)
        raspored.setContentsMargins(0, 0, 0, 0)
        for indeks, naziv in enumerate(STRANE):
            kutija = QtWidgets.QCheckBox(naziv)
            kutija.setChecked(True)
            self._falc_strane[naziv] = kutija
            raspored.addWidget(kutija, indeks // 2, indeks % 2)
        forma.addRow("Širina falca:", self.sirina_falca)
        forma.addRow("Dubina falca:", self.dubina_falca)
        forma.addRow("Pozicija falca:", self.pozicija_falca)
        forma.addRow("Falcuju se:", mreza)
        okvir.setVisible(False)
        return okvir

    def _ledja(self):
        if self._ledja_grupe.checkedId() == 1:
            return "uvucena"
        if self._ledja_grupe.checkedId() == 2:
            return "ufalcovana"
        return "preklopna"

    def _falc(self):
        return {
            "sirina": self.sirina_falca.value(),
            "dubina": self.dubina_falca.value(),
            "pozicija": self.pozicija_falca.value(),
            "strane": {ime: kutija.isChecked() for ime, kutija in self._falc_strane.items()},
        }

    def _spin(self, vrednost):
        spin = QtWidgets.QSpinBox()
        spin.setRange(1, 10000)
        spin.setSuffix(" mm")
        spin.setValue(int(vrednost))
        return spin

    def _podrazumevani(self, naziv):
        projekat = self._projekat or {}
        if naziv == "Leđa":
            ledja = str(projekat.get("back_material") or "").strip()
            if ledja:
                return ledja
        return str(projekat.get("carcass_material") or "").strip()

    def _combo(self, naziv):
        combo = QtWidgets.QComboBox()
        combo.setMinimumWidth(240)
        materijali = list(self._materijali)
        natpis = self._podrazumevani(naziv)
        if natpis and all(_natpis_materijala(materijal) != natpis for materijal in materijali):
            for materijal in self._katalog:
                if isinstance(materijal, dict) and _natpis_materijala(materijal) == natpis:
                    materijali.append(materijal)
                    break
        for materijal in materijali:
            combo.addItem(_natpis_materijala(materijal), materijal)
        indeks = combo.findText(natpis) if natpis else -1
        if indeks >= 0:
            combo.setCurrentIndex(indeks)
        return combo

    def _okret(self):
        dugme = QtWidgets.QPushButton()
        dugme.setIcon(_ikona_okretanja())
        dugme.setIconSize(QtCore.QSize(16, 16))
        dugme.setToolTip("Okreni teksturu")
        dugme.setCursor(QtCore.Qt.PointingHandCursor)
        dugme.setCheckable(True)
        dugme.setFixedSize(28, 28)
        dugme.setStyleSheet("QPushButton { padding: 0px; margin: 0px; }")
        return dugme

    def _red(self, naziv):
        combo = self._combo(naziv)
        kocka = _Kocka()
        dugme = self._okret()
        kant = self._dugme_kant(naziv)
        self._redovi[naziv] = (combo, dugme, kocka)
        combo.currentIndexChanged.connect(lambda _indeks, ime=naziv: self._osvezi_okret(ime))
        dugme.toggled.connect(lambda _ukljucen, ime=naziv: self._osvezi_okret(ime))
        self._osvezi_okret(naziv)
        red = QtWidgets.QWidget()
        raspored = QtWidgets.QHBoxLayout(red)
        raspored.setContentsMargins(0, 0, 0, 0)
        raspored.addWidget(combo, 1)
        raspored.addWidget(kocka, 0, QtCore.Qt.AlignVCenter)
        raspored.addWidget(dugme, 0, QtCore.Qt.AlignVCenter)
        raspored.addWidget(kant, 0, QtCore.Qt.AlignVCenter)
        return red

    def _dugme_kant(self, naziv):
        dugme = QtWidgets.QPushButton("Kant")
        dugme.setToolTip("Kantovanje")
        dugme.setCursor(QtCore.Qt.PointingHandCursor)
        dugme.setFixedHeight(28)
        dugme.setStyleSheet("QPushButton { padding: 0px 8px; margin: 0px; }")
        dugme.clicked.connect(lambda _klik=False, ime=naziv: self._otvori_kant(ime))
        self._kant_dugmad[naziv] = dugme
        return dugme

    def _osvezi_dugme_kanta(self, naziv):
        dugme = self._kant_dugmad.get(naziv)
        if dugme is None:
            return
        if naziv != "Leđa":
            dugme.setVisible(True)
            return
        materijal = self._redovi[naziv][0].currentData()
        dugme.setVisible(_debljina_materijala(materijal) >= _TANKA_LEDJA)

    def _otvori_kant(self, naziv):
        if naziv == "Leđa" and not self._kant_dugmad["Leđa"].isVisible():
            return
        try:
            ploce = self._izracunaj()
            materijal, _debljina, okret = self._materijal_dela(naziv)
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(self, "Korpus", str(greska))
            return
        kljuc = self._kljuc_kanta(naziv)
        if kljuc not in self._kant_potvrdjen:
            self._kantovi[kljuc] = self._stanje_kanta(naziv)
        deo = next(stavka for stavka in ploce if stavka.naziv == naziv)
        dijalog = _KantDijalog(
            self,
            naziv,
            self._vrsta(),
            deo.duzina,
            deo.sirina,
            materijal,
            okret,
            self._kantovi[kljuc],
            self._projekat,
        )
        if dijalog.exec() != QtWidgets.QDialog.Accepted:
            return
        self._kantovi[kljuc] = dijalog.stanje()
        self._kant_potvrdjen.add(kljuc)
        _combo, dugme, _kocka = self._redovi[naziv]
        if bool(dijalog.okret) == dugme.isChecked():
            return
        dugme.blockSignals(True)
        dugme.setChecked(bool(dijalog.okret))
        dugme.blockSignals(False)
        self._osvezi_okret(naziv)

    def _izracunaj(self):
        debljine = {naziv: self._materijal_dela(naziv)[1] for naziv in _DELOVI}
        ledja = self._ledja()
        dodatno = argumenti_falca(self._falc()) if ledja == "ufalcovana" else {}
        return delovi(
            self._vrsta(),
            ledja,
            self.sirina.value(),
            self.dubina.value(),
            self.visina.value(),
            debljine["Donja ploča"],
            debljine["Leđa"],
            donja=debljine["Donja ploča"],
            gornja=debljine["Gornja ploča"],
            leva=debljine["Leva stranica"],
            desna=debljine["Desna stranica"],
            **dodatno,
        )

    def _osvezi_okret(self, naziv):
        combo, dugme, kocka = self._redovi[naziv]
        materijal = combo.currentData()
        ima = bool(materijal.get("texture")) if isinstance(materijal, dict) else False
        dugme.setVisible(ima)
        if not ima and dugme.isChecked():
            dugme.blockSignals(True)
            dugme.setChecked(False)
            dugme.blockSignals(False)
        kocka.postavi(_slika_materijala(materijal), _okret_prikaza(materijal, 1 if dugme.isChecked() else 0))
        self._osvezi_dugme_kanta(naziv)

    def _materijal_dela(self, naziv):
        combo, dugme, _kocka = self._redovi[naziv]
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

    def _vrsta(self):
        return "gornji" if self._tip_grupe.checkedId() == 1 else "donji"

    def _kljuc_kanta(self, naziv):
        return (self._vrsta(), naziv)

    def _stanje_kanta(self, naziv):
        kljuc = self._kljuc_kanta(naziv)
        if kljuc in self._kant_potvrdjen:
            return self._kantovi[kljuc]
        standard = ucitaj_kant(_KANT_PATH).get("standard") or {}
        po_tipu = standard.get(self._vrsta()) if isinstance(standard, dict) else {}
        ivice = po_tipu.get(naziv) if isinstance(po_tipu, dict) else {}
        return _kant_iz_standarda(ivice)

    def _kant_vrednosti(self, naziv, materijal, debljina):
        if naziv == "Leđa" and debljina < _TANKA_LEDJA:
            return {kljuc: "" for kljuc in _IVICE}, {kljuc: "" for kljuc in _IVICE}
        natpis = _natpis_materijala(materijal)
        ivice = {}
        materijali = {}
        for kljuc, stanje in self._stanje_kanta(naziv).items():
            traka = str(stanje.get("traka") or "")
            ivice[kljuc] = traka
            if not traka:
                materijali[kljuc] = ""
            elif stanje.get("prati", True):
                materijali[kljuc] = natpis
            else:
                materijali[kljuc] = str(stanje.get("materijal") or natpis)
        return ivice, materijali

    def _deo(self, naziv):
        materijal, debljina, okret = self._materijal_dela(naziv)
        ivice, materijali = self._kant_vrednosti(naziv, materijal, debljina)
        return materijal, debljina, okret, ivice, materijali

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
        delovi = {naziv: self._deo(naziv) for naziv in _DELOVI}
        return {
            "ime": ime,
            "vrsta": self._vrsta(),
            "ledja": self._ledja(),
            "falc": self._falc(),
            "visina": self.visina.value(),
            "sirina": self.sirina.value(),
            "dubina": self.dubina.value(),
            "delovi": delovi,
        }


def _debljina_materijala(materijal):
    if not isinstance(materijal, dict):
        return 0.0
    try:
        return float(materijal.get("thickness") or 0)
    except (TypeError, ValueError):
        return 0.0


def _kant_iz_standarda(standard):
    """Standard nosi samo debljinu trake. Materijal ivice je materijal ploče."""
    standard = standard or {}
    return {
        kljuc: {"traka": str(standard.get(kljuc) or ""), "materijal": "", "prati": True}
        for kljuc in _IVICE
    }


class _KantDijalog(QtWidgets.QDialog):
    """Crtež jedne ploče korpusa i izbor kant traka, isto kao kod elementa."""

    def __init__(self, parent, naziv, vrsta, duzina, sirina, materijal, okret, stanje, projekat):
        super().__init__(parent)
        self.setWindowTitle(f"{naziv} — {'Gornji' if vrsta == 'gornji' else 'Donji'} korpus")
        samo_zatvori(self)
        self.setMinimumWidth(640)
        self.resize(640, 560)
        self._naziv = naziv
        self._vrsta = vrsta
        self._duzina = float(duzina)
        self._sirina = float(sirina)
        self._materijal = materijal if isinstance(materijal, dict) else None
        self._projekat = projekat or {}
        self._natpis = _natpis_materijala(self._materijal) if self._materijal else ""
        self._tekstura = bool(self._materijal.get("texture")) if self._materijal else False
        self.okret = int(okret or 0) % 2 if self._tekstura else 0
        self._prati = {}
        katalog = ucitaj_kant(_KANT_PATH)
        self._pix = _slika_materijala(self._materijal)

        raspored = QtWidgets.QVBoxLayout(self)
        self.crtez = CrtezKanta()
        self.crtez.okreni.clicked.connect(self._okreni)
        raspored.addWidget(self.crtez, 1)

        grupa = QtWidgets.QGroupBox("Kant trake")
        forma = QtWidgets.QFormLayout(grupa)
        forma.setContentsMargins(10, 14, 10, 10)
        forma.setSpacing(12)
        self._traka = {}
        self._materijal_ivice = {}
        for kljuc in _IVICE:
            sacuvano = dict((stanje or {}).get(kljuc) or {})
            self._prati[kljuc] = bool(sacuvano.get("prati", True))
            combo = QtWidgets.QComboBox()
            combo.addItem("bez", "")
            for traka in katalog["trake"]:
                combo.addItem(f"{traka} mm", traka)
            indeks = combo.findData(str(sacuvano.get("traka") or ""))
            combo.setCurrentIndex(indeks if indeks >= 0 else 0)
            self._traka[kljuc] = combo
            izbor = QtWidgets.QComboBox()
            izbor.setMinimumWidth(220)
            izbor.setToolTip("Materijal kant trake")
            self._materijal_ivice[kljuc] = izbor
            self._popuni_materijal(kljuc, str(sacuvano.get("materijal") or ""))
            red = QtWidgets.QWidget()
            red_raspored = QtWidgets.QHBoxLayout(red)
            red_raspored.setContentsMargins(0, 0, 0, 0)
            red_raspored.addWidget(combo)
            red_raspored.addWidget(izbor, 1)
            forma.addRow(kljuc + ":", red)
        for kljuc in _IVICE:
            self._traka[kljuc].currentIndexChanged.connect(self._osvezi)
            self._materijal_ivice[kljuc].currentIndexChanged.connect(lambda _i, k=kljuc: self._rucno(k))
        raspored.addWidget(grupa)
        self._osvezi()

        donji = QtWidgets.QHBoxLayout()
        standard = QtWidgets.QPushButton("Sačuvaj kantovanje")
        standard.setToolTip(
            "Pamti kantovanje ove ploče za izabrani tip korpusa. Materijal trake ostaje materijal ploče."
        )
        standard.clicked.connect(self._sacuvaj_standard)
        donji.addWidget(standard)
        donji.addStretch(1)
        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self.accept)
        dugmad.rejected.connect(self.reject)
        donji.addWidget(dugmad)
        raspored.addLayout(donji)

    def _popuni_materijal(self, kljuc, sacuvani):
        dozvoljeni = dozvoljeni_kant_materijali(self._natpis, self._projekat)
        if self._prati.get(kljuc, True):
            cilj = self._natpis
        else:
            cilj = sacuvani
            if cilj not in dozvoljeni:
                cilj = self._natpis
                self._prati[kljuc] = True
        combo = self._materijal_ivice[kljuc]
        combo.blockSignals(True)
        combo.clear()
        for natpis in dozvoljeni:
            combo.addItem(natpis, natpis)
        indeks = combo.findText(cilj) if cilj else -1
        combo.setCurrentIndex(indeks if indeks >= 0 else (0 if combo.count() else -1))
        combo.blockSignals(False)

    def _rucno(self, kljuc):
        self._prati[kljuc] = self._materijal_ivice[kljuc].currentText() == self._natpis

    def _okreni(self):
        if not self._tekstura:
            return
        self.okret = (self.okret + 1) % 2
        self._osvezi()

    def _osvezi(self, *_args):
        for kljuc in _IVICE:
            self._materijal_ivice[kljuc].setVisible(bool(self._traka[kljuc].currentData() or ""))
        if not self._tekstura:
            self.okret = 0
        self.crtez.okreni.setVisible(self._tekstura)
        self.crtez.postavi(
            self._duzina,
            self._sirina,
            {kljuc: self._traka[kljuc].currentData() or "" for kljuc in _IVICE},
            self._tekstura,
            self._pix,
            _okret_prikaza(self._materijal, self.okret),
        )

    def _sacuvaj_standard(self):
        try:
            sacuvaj_standard(
                _KANT_PATH,
                self._vrsta,
                self._naziv,
                {kljuc: self._traka[kljuc].currentData() or "" for kljuc in _IVICE},
            )
        except Exception as greska:
            QtWidgets.QMessageBox.warning(self, "Kant", str(greska))
            return
        tip = "gornji" if self._vrsta == "gornji" else "donji"
        QtWidgets.QMessageBox.information(
            self,
            self.windowTitle(),
            f"Kantovanje za {tip} korpus, {self._naziv}, je sačuvano.",
        )

    def stanje(self):
        rezultat = {}
        for kljuc in _IVICE:
            traka = str(self._traka[kljuc].currentData() or "")
            rezultat[kljuc] = {
                "traka": traka,
                "materijal": "" if not traka else self._materijal_ivice[kljuc].currentText().strip(),
                "prati": True if not traka else bool(self._prati.get(kljuc, True)),
            }
        return rezultat
