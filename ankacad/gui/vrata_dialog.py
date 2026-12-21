from ankacad import CACHE_PATH, DATA_DIR
from ankacad.core.kant import ucitaj as ucitaj_kant
from ankacad.core.materials import ucitaj as ucitaj_materijale
from ankacad.core.panel import dozvoljeni_kant_materijali
from ankacad.core.vrata import (
    PODRAZUMEVANI_RAZMAK,
    PODRAZUMEVANI_ZAZOR_UPADAJUCA,
    TIP_PREKLOP,
    TIP_UPADAJUCA,
    materijali_vrata,
    mere_vrata,
    proveri_korpuse,
    spojeni_gabarit,
    spojeni_otvor,
    staje_u_dubinu,
)
from ankacad.gui.panel_dialog import _natpis_materijala, _projekat_dokumenta, oznaci_materijal
from ankacad.objects.vrata import gabarit_za_vrata, korpusi, otvor_korpusa
from ankacad.qt import QtCore, QtWidgets, samo_zatvori

import os

KANT_PATH = os.path.join(DATA_DIR, "kant.json")
_IVICE = ("K1", "K2", "K3", "K4")


def _qt(ime, grupa):
    try:
        return getattr(QtCore.Qt, ime)
    except Exception:
        return getattr(getattr(QtCore.Qt, grupa), ime)


class VrataDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None, doc=None, izabrani=None, pocetno=None):
        super().__init__(parent)
        self.setWindowTitle("Vrata")
        samo_zatvori(self)
        self.setMinimumWidth(520)
        self._doc = doc
        self._projekat = _projekat_dokumenta()
        self._katalog = ucitaj_materijale(CACHE_PATH).get("materijali") or []
        self._materijali = materijali_vrata(self._katalog, self._projekat)
        self._korpusi = []
        for part in korpusi(doc):
            try:
                gabarit = gabarit_za_vrata(part)
                otvor = otvor_korpusa(part)
            except ValueError:
                continue
            self._korpusi.append((part, gabarit, otvor))

        layout = QtWidgets.QVBoxLayout(self)
        tip_red = QtWidgets.QWidget()
        tip_raspored = QtWidgets.QHBoxLayout(tip_red)
        tip_raspored.setContentsMargins(0, 0, 0, 0)
        tip_raspored.addWidget(QtWidgets.QLabel("Tip:"))
        self.upadajuca = QtWidgets.QRadioButton("Upadajuća")
        self.preklop = QtWidgets.QRadioButton("Pun preklop")
        self.preklop.setChecked(True)
        self._tip_grupe = QtWidgets.QButtonGroup(self)
        self._tip_grupe.addButton(self.upadajuca)
        self._tip_grupe.addButton(self.preklop)
        tip_raspored.addWidget(self.upadajuca)
        tip_raspored.addWidget(self.preklop)
        tip_raspored.addStretch(1)
        layout.addWidget(tip_red)
        layout.addWidget(QtWidgets.QLabel("Korpus:"))
        self.lista = QtWidgets.QListWidget()
        self.lista.setMinimumHeight(120)
        if pocetno is not None:
            izabrana = {str(ime) for ime in (pocetno.get("korpusi") or [])}
        else:
            izabrana = {getattr(obj, "Name", "") for obj in (izabrani or [])}
        for part, _gabarit, _otvor in self._korpusi:
            stavka = QtWidgets.QListWidgetItem(str(part.Label or part.Name))
            stavka.setFlags(stavka.flags() | _qt("ItemIsUserCheckable", "ItemFlag"))
            oznaka = _qt("Checked", "CheckState") if part.Name in izabrana else _qt("Unchecked", "CheckState")
            stavka.setCheckState(oznaka)
            stavka.setData(_qt("UserRole", "ItemDataRole"), part.Name)
            self.lista.addItem(stavka)
        if self.lista.count() and not izabrana and pocetno is None:
            self.lista.item(0).setCheckState(_qt("Checked", "CheckState"))
        self.lista.itemChanged.connect(self._osvezi_mere)
        layout.addWidget(self.lista)

        forma = QtWidgets.QFormLayout()
        self.materijal = QtWidgets.QComboBox()
        self.materijal.setMinimumWidth(280)
        for materijal in self._materijali:
            self.materijal.addItem(_natpis_materijala(materijal), materijal)
        front = str((self._projekat or {}).get("front_material") or "").strip()
        if front:
            indeks = self.materijal.findText(front)
            if indeks >= 0:
                self.materijal.setCurrentIndex(indeks)
        elif self._materijali:
            oznaci_materijal(self.materijal, self._materijali[0])
        self.materijal.currentIndexChanged.connect(self._osvezi_mere)
        forma.addRow("Materijal:", self.materijal)

        self.razmak = QtWidgets.QSpinBox()
        self.razmak.setRange(0, 100)
        self.razmak.setSuffix(" mm")
        self.razmak.setValue(PODRAZUMEVANI_RAZMAK)
        self.razmak.valueChanged.connect(self._osvezi_mere)
        self._razmak_natpis = QtWidgets.QLabel("Rastojanje između vrata i korpusa:")
        forma.addRow(self._razmak_natpis, self.razmak)

        zazori = QtWidgets.QGroupBox("Zazori od ivica")
        zazori_forma = QtWidgets.QFormLayout(zazori)
        self.zazori = {}
        for kljuc, natpis in (("levo", "Levo:"), ("desno", "Desno:"), ("dole", "Dole:"), ("gore", "Gore:")):
            spin = QtWidgets.QSpinBox()
            spin.setRange(-200, 200)
            spin.setSuffix(" mm")
            spin.setValue(0)
            spin.valueChanged.connect(self._osvezi_mere)
            self.zazori[kljuc] = spin
            zazori_forma.addRow(natpis, spin)
        forma.addRow(zazori)

        self.mere = QtWidgets.QLabel("")
        forma.addRow("Mere vrata:", self.mere)
        layout.addLayout(forma)

        kant_grupa = QtWidgets.QGroupBox("Kant trake")
        kant_forma = QtWidgets.QFormLayout(kant_grupa)
        katalog = ucitaj_kant(KANT_PATH)
        podrazumevana = str(katalog.get("podrazumevana") or "1")
        self._kant = {}
        self._kant_materijal = {}
        for kljuc in _IVICE:
            combo = QtWidgets.QComboBox()
            combo.addItem("bez", "")
            for traka in katalog.get("trake") or []:
                combo.addItem(f"{traka} mm", traka)
            indeks = combo.findData(podrazumevana)
            combo.setCurrentIndex(indeks if indeks >= 0 else 0)
            combo.currentIndexChanged.connect(self._osvezi_kant_materijale)
            self._kant[kljuc] = combo
            materijal = QtWidgets.QComboBox()
            materijal.setMinimumWidth(220)
            self._kant_materijal[kljuc] = materijal
            red = QtWidgets.QWidget()
            raspored = QtWidgets.QHBoxLayout(red)
            raspored.setContentsMargins(0, 0, 0, 0)
            raspored.addWidget(combo)
            raspored.addWidget(materijal, 1)
            kant_forma.addRow(kljuc + ":", red)
        layout.addWidget(kant_grupa)
        self._osvezi_kant_materijale()
        if pocetno:
            self._primeni_pocetno(pocetno)
        else:
            self._osvezi_mere()
        self.upadajuca.toggled.connect(self._tip_promenjen)
        self.preklop.toggled.connect(self._tip_promenjen)

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self._prihvati)
        dugmad.rejected.connect(self.reject)
        layout.addWidget(dugmad)

    def _tip(self):
        return TIP_UPADAJUCA if self.upadajuca.isChecked() else TIP_PREKLOP

    def _prikazi_razmak(self, vidljivo):
        self._razmak_natpis.setVisible(vidljivo)
        self.razmak.setVisible(vidljivo)

    def _tip_promenjen(self, ukljucen):
        if not ukljucen:
            return
        if self._tip() == TIP_UPADAJUCA:
            self._prikazi_razmak(False)
            self.razmak.setValue(0)
            for spin in self.zazori.values():
                spin.setValue(PODRAZUMEVANI_ZAZOR_UPADAJUCA)
            return
        self._prikazi_razmak(True)
        self.razmak.setValue(PODRAZUMEVANI_RAZMAK)
        for spin in self.zazori.values():
            spin.setValue(0)

    def _primeni_pocetno(self, pocetno):
        upadajuca = str(pocetno.get("tip") or TIP_PREKLOP) == TIP_UPADAJUCA
        self.upadajuca.setChecked(upadajuca)
        self.preklop.setChecked(not upadajuca)
        self._prikazi_razmak(not upadajuca)
        oznaci_materijal(self.materijal, pocetno.get("materijal"))
        self._broj(self.razmak, pocetno.get("razmak", PODRAZUMEVANI_RAZMAK))
        for kljuc, spin in self.zazori.items():
            self._broj(spin, (pocetno.get("zazori") or {}).get(kljuc, 0))
        kant = pocetno.get("kant") or {}
        for kljuc in _IVICE:
            stanje = kant.get(kljuc) or {}
            combo = self._kant[kljuc]
            combo.blockSignals(True)
            indeks = combo.findData(str(stanje.get("traka") or ""))
            combo.setCurrentIndex(indeks if indeks >= 0 else 0)
            combo.blockSignals(False)
        self._osvezi_kant_materijale()
        for kljuc in _IVICE:
            stanje = kant.get(kljuc) or {}
            if stanje.get("prati", True) or not stanje.get("materijal"):
                continue
            combo = self._kant_materijal[kljuc]
            indeks = combo.findText(str(stanje.get("materijal") or ""))
            if indeks >= 0:
                combo.setCurrentIndex(indeks)
        self._osvezi_mere()

    def _broj(self, spin, vrednost):
        try:
            broj = int(round(float(vrednost)))
        except (TypeError, ValueError):
            broj = spin.value()
        spin.setValue(max(spin.minimum(), min(spin.maximum(), broj)))

    def _izabrani(self):
        imena = []
        for i in range(self.lista.count()):
            stavka = self.lista.item(i)
            if stavka.checkState() == _qt("Checked", "CheckState"):
                imena.append(str(stavka.data(_qt("UserRole", "ItemDataRole")) or ""))
        izabrani = []
        for part, gabarit, otvor in self._korpusi:
            if part.Name in imena:
                izabrani.append((part, gabarit, otvor))
        return izabrani

    def _debljina(self):
        materijal = self.materijal.currentData()
        if not isinstance(materijal, dict):
            raise ValueError("Izaberi materijal. Debljina se uzima iz materijala.")
        try:
            debljina = float(materijal.get("thickness") or 0)
        except (TypeError, ValueError):
            debljina = 0
        if debljina <= 0:
            raise ValueError("Izabrani materijal nema debljinu.")
        return debljina

    def _osvezi_kant_materijale(self, *_args):
        materijal = self.materijal.currentData()
        natpis = _natpis_materijala(materijal) if isinstance(materijal, dict) else ""
        dozvoljeni = dozvoljeni_kant_materijali(natpis, self._projekat)
        for kljuc in _IVICE:
            combo = self._kant_materijal[kljuc]
            combo.blockSignals(True)
            combo.clear()
            for stavka in dozvoljeni:
                combo.addItem(stavka, stavka)
            indeks = combo.findText(natpis) if natpis else -1
            combo.setCurrentIndex(indeks if indeks >= 0 else (0 if combo.count() else -1))
            combo.blockSignals(False)
            combo.setVisible(bool(self._kant[kljuc].currentData() or ""))

    def _osvezi_mere(self, *_args):
        try:
            unos = self.vrednosti()
            mere = unos["mere"]
            self.mere.setText(f"{int(round(mere['duzina']))} × {int(round(mere['sirina']))} × {int(round(mere['debljina']))} mm")
        except ValueError as greska:
            self.mere.setText(str(greska))

    def vrednosti(self):
        izabrani = self._izabrani()
        gabariti = [gabarit for _part, gabarit, _otvor in izabrani]
        proveri_korpuse([(part.Label or part.Name, gabarit) for part, gabarit, _otvor in izabrani])
        debljina = self._debljina()
        tip = self._tip()
        razmak = 0 if tip == TIP_UPADAJUCA else self.razmak.value()
        staje_u_dubinu(gabariti, razmak, debljina, tip)
        if tip == TIP_UPADAJUCA:
            okvir = spojeni_otvor([otvor for _part, _gabarit, otvor in izabrani])
        else:
            okvir = spojeni_gabarit(gabariti)
        mere = mere_vrata(
            okvir,
            razmak,
            debljina,
            self.zazori["levo"].value(),
            self.zazori["desno"].value(),
            self.zazori["dole"].value(),
            self.zazori["gore"].value(),
            tip,
        )
        materijal = self.materijal.currentData()
        ivice = {kljuc: self._kant[kljuc].currentData() or "" for kljuc in _IVICE}
        materijali = {}
        for kljuc in _IVICE:
            materijali[kljuc] = self._kant_materijal[kljuc].currentText().strip() if ivice[kljuc] else ""
        return {
            "korpusi": [part for part, _gabarit, _otvor in izabrani],
            "tip": tip,
            "razmak": razmak,
            "zazori": {kljuc: spin.value() for kljuc, spin in self.zazori.items()},
            "materijal": materijal,
            "ivice": ivice,
            "materijali_ivica": materijali,
            "mere": mere,
        }

    def _prihvati(self):
        try:
            self.vrednosti()
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(self, "Vrata", str(greska))
            return
        self.accept()
