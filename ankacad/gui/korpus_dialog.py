import os

from ankacad import CACHE_PATH, DATA_DIR
from ankacad.core.kant import sacuvaj_standard, ucitaj as ucitaj_kant
from ankacad.core.korpus import (
    STRANE,
    argumenti_falca,
    delovi,
    dozvoljen_materijal_ledja,
    horizontale,
    jednaki_razmaci,
    komadi_po_poljima,
    otvor_izmedju_stranica,
    podrazumevana_automatika,
    polja_izmedju,
    proveri_polja,
    razmaci_po_plocama,
    raspodeli_razmake,
    uloga_iz_natpisa,
    unutrasnjost,
    vertikale,
    vlasnici_polja,
    vlasnici_razmaka,
)
from ankacad.core.materials import ucitaj as ucitaj_materijale
from ankacad.core.panel import dozvoljeni_kant_materijali, materijali_elementa
from ankacad.gui.panel_dialog import (
    CrtezKanta,
    _ikona_okretanja,
    _natpis_materijala,
    _okret_prikaza,
    _projekat_dokumenta,
    oznaci_materijal,
)
from ankacad.gui.project_dialog import _Kocka, _slika_materijala
from ankacad.qt import QtCore, QtWidgets, samo_zatvori

_ELEMENTI = ("Donja ploča", "Gornja ploča", "Leva stranica", "Desna stranica")
_IVICE = ("K1", "K2", "K3", "K4")
_KANT_PATH = os.path.join(DATA_DIR, "kant.json")
_DELOVI = (*_ELEMENTI, "Leđa")
_TANKA_LEDJA = 6


class _Skrol(QtWidgets.QScrollArea):
    """Visina dijaloga ostaje u prozoru, a forma taba se skroluje ispod dugmadi."""

    def __init__(self, sadrzaj):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setWidget(sadrzaj)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

    def sizeHint(self):
        return QtCore.QSize(480, 320)

    def minimumSizeHint(self):
        return QtCore.QSize(240, 140)


class KorpusDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None, predlog="K1", zauzeta=None, stanje=None):
        super().__init__(parent)
        self.setWindowTitle("Korpus")
        samo_zatvori(self)
        self.setMinimumWidth(860)
        self._predlog = predlog or "K1"
        self._zauzeta = {str(ime) for ime in (zauzeta or []) if str(ime).strip()}
        self._projekat = _projekat_dokumenta()
        self._katalog = ucitaj_materijale(CACHE_PATH).get("materijali") or []
        self._materijali = materijali_elementa(self._katalog, self._projekat)
        self._redovi = {}
        self._kant_dugmad = {}
        self._kant_potvrdjen = set()
        self._kantovi = {}
        self._razmaci = []
        self._razmak_natpisi = []
        self._razmak_auto = []
        self._razmaci_miruju = False
        self._tab_v = []
        self._h_nazivi = []
        self._tab_h = []
        self._polja_miruju = False
        self._h_razmaci = []
        self._h_razmak_natpisi = []
        self._h_razmak_auto = []
        self._h_razmaci_miruju = False
        self._prvo = None

        spolja = QtWidgets.QVBoxLayout(self)
        telo = QtWidgets.QHBoxLayout()
        telo.setSpacing(0)
        self._meni = QtWidgets.QListWidget()
        self._meni.setFixedWidth(168)
        self._meni.setFrameShape(QtWidgets.QFrame.NoFrame)
        self._meni.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self._meni.setFocusPolicy(QtCore.Qt.NoFocus)
        self._meni.setStyleSheet(
            "QListWidget { border: none; border-right: 1px solid palette(mid); outline: none; background: transparent; }"
            "QListWidget::item { padding: 10px 16px; }"
        )
        for naslov in ("Osnova", "Vertikala", "Horizontala"):
            self._meni.addItem(naslov)
        self._strane = QtWidgets.QStackedWidget()
        osnova = QtWidgets.QWidget()
        osnova_raspored = QtWidgets.QVBoxLayout(osnova)
        osnova_raspored.setContentsMargins(12, 0, 0, 0)
        self._strane.addWidget(osnova)
        self._strane.addWidget(self._strana_vertikale())
        self._strane.addWidget(self._strana_horizontale())
        self._strane.layout().setAlignment(QtCore.Qt.AlignTop)
        for indeks in range(self._strane.count()):
            self._strane.layout().setAlignment(self._strane.widget(indeks), QtCore.Qt.AlignTop)
        self._meni.currentRowChanged.connect(self._strane.setCurrentIndex)
        self._meni.setCurrentRow(0)
        telo.addWidget(self._meni)
        telo.addWidget(self._strane, 1)
        spolja.addLayout(telo, 1)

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
        osnova_raspored.addLayout(forma)

        elementi = QtWidgets.QGroupBox("Elementi")
        elementi_forma = QtWidgets.QFormLayout(elementi)
        for naziv in _ELEMENTI:
            elementi_forma.addRow(naziv + ":", self._red(naziv))
        osnova_raspored.addWidget(elementi)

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
        self.preklopna.toggled.connect(self._ledja_tip_promenjen)
        self.uvucena.toggled.connect(self._ledja_tip_promenjen)
        self.ufalcovana.toggled.connect(self._ledja_tip_promenjen)
        osnova_raspored.addWidget(ledja)

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self._prihvati)
        dugmad.rejected.connect(self.reject)
        spolja.addWidget(dugmad)
        if stanje:
            self._ucitaj_stanje(stanje)
        self._primeni_pocetne_razmake(stanje)
        self._primeni_pocetne_razmake_h(stanje)
        self._povezi_razmake()
        self._osvezi_rezim_polja()
        self.resize(980, 700)

    def _ucitaj_stanje(self, stanje):
        self.ime.setText(str(stanje.get("ime") or self._predlog))
        self.visina.setValue(max(1, int(round(float(stanje.get("visina") or 1)))))
        self.sirina.setValue(max(1, int(round(float(stanje.get("sirina") or 1)))))
        self.dubina.setValue(max(1, int(round(float(stanje.get("dubina") or 1)))))
        if stanje.get("vrsta") == "gornji":
            self.gornji.setChecked(True)
        else:
            self.donji.setChecked(True)
        {"uvucena": self.uvucena, "ufalcovana": self.ufalcovana}.get(
            stanje.get("ledja"), self.preklopna
        ).setChecked(True)
        falc = stanje.get("falc") or {}
        self.sirina_falca.setValue(max(1, int(round(float(falc.get("sirina") or 4)))))
        self.dubina_falca.setValue(max(1, int(round(float(falc.get("dubina") or 8)))))
        self.pozicija_falca.setValue(max(1, int(round(float(falc.get("pozicija") or 15)))))
        strane = falc.get("strane") or {}
        for ime, kutija in self._falc_strane.items():
            kutija.setChecked(bool(strane.get(ime, True)))
        for naziv in _DELOVI:
            deo = (stanje.get("delovi") or {}).get(naziv) or {}
            self._oznaci_red(naziv, deo.get("materijal"), deo.get("okret"))
            kljuc = self._kljuc_kanta(naziv)
            self._kantovi[kljuc] = deo.get("kant") or _kant_iz_standarda({})
            self._kant_potvrdjen.add(kljuc)
        vert = stanje.get("vertikala")
        hor = stanje.get("horizontala")
        if vert and hor and stanje.get("redosled") == "horizontale":
            self._prvo = "horizontale"
        elif vert:
            self._prvo = "vertikale"
        elif hor:
            self._prvo = "horizontale"
        else:
            self._prvo = None
        if not vert:
            self.broj_vertikala.setValue(0)
        else:
            self.broj_vertikala.setValue(max(1, int(vert.get("broj") or 1)))
            for polje, naziv in zip(self._nazivi, vert.get("nazivi") or []):
                polje.setText(str(naziv))
            self.prednje.setValue(max(0, int(round(float(vert.get("prednje") or 0)))))
            self.zadnje.setValue(max(0, int(round(float(vert.get("zadnje") or 0)))))
            self._oznaci_red("Vertikala", vert.get("materijal"), vert.get("okret"))
            kljuc = self._kljuc_kanta("Vertikala")
            self._kantovi[kljuc] = vert.get("kant") or _kant_iz_standarda({})
            self._kant_potvrdjen.add(kljuc)
            self._postavi_kolicine(self._tab_v, vert.get("kolicine"))
        if not hor:
            self.broj_horizontala.setValue(0)
        else:
            self.broj_horizontala.setValue(max(1, int(hor.get("broj") or 1)))
            for polje, naziv in zip(self._h_nazivi, hor.get("nazivi") or []):
                polje.setText(str(naziv))
            self.prednje_h.setValue(max(0, int(round(float(hor.get("prednje") or 0)))))
            self.zadnje_h.setValue(max(0, int(round(float(hor.get("zadnje") or 0)))))
            self._oznaci_red("Horizontala", hor.get("materijal"), hor.get("okret"))
            kljuc = self._kljuc_kanta("Horizontala")
            self._kantovi[kljuc] = hor.get("kant") or _kant_iz_standarda({})
            self._kant_potvrdjen.add(kljuc)
            self._postavi_kolicine(self._tab_h, hor.get("kolicine"))
        self._polja_iz_stanja = {
            "vertikala": list((vert or {}).get("polja") or []),
            "horizontala": list((hor or {}).get("polja") or []),
        }

    def _oznaci_red(self, naziv, materijal, okret):
        combo, dugme, _kocka = self._redovi[naziv]
        oznaci_materijal(combo, materijal)
        self._osvezi_okret(naziv)
        if int(okret or 0) % 2 and dugme.isVisible():
            dugme.setChecked(True)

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

    def _ledja_tip_promenjen(self, ukljucen):
        self._falc_okvir.setVisible(self._ledja() == "ufalcovana")
        if ukljucen:
            self._osvezi_materijal_ledja()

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

    def _strana_vertikale(self):
        strana = QtWidgets.QWidget()
        strana.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        raspored = QtWidgets.QVBoxLayout(strana)
        raspored.setContentsMargins(12, 0, 0, 0)
        raspored.setAlignment(QtCore.Qt.AlignTop)
        self.broj_vertikala = QtWidgets.QSpinBox(strana)
        self.broj_vertikala.setRange(0, 30)
        self.broj_vertikala.setValue(0)
        self.broj_vertikala.hide()
        self._nazivi = []
        self._tab_v = []
        self._dodaj_v = QtWidgets.QPushButton("Dodaj vertikalu")
        self._dodaj_v.setCursor(QtCore.Qt.PointingHandCursor)
        self._dodaj_v.clicked.connect(self._dodaj_vertikalu)
        self._ukloni_v = QtWidgets.QPushButton("Ukloni vertikalu")
        self._ukloni_v.setCursor(QtCore.Qt.PointingHandCursor)
        self._ukloni_v.clicked.connect(self._ukloni_vertikalu)
        self._ukloni_v.setEnabled(False)
        vrh = QtWidgets.QHBoxLayout()
        vrh.setContentsMargins(0, 0, 0, 8)
        vrh.addWidget(self._dodaj_v)
        vrh.addWidget(self._ukloni_v)
        vrh.addStretch(1)
        raspored.addLayout(vrh)
        self._tabovi_v = QtWidgets.QTabWidget()
        self._tabovi_v.setDocumentMode(True)
        self._tabovi_v.currentChanged.connect(lambda _indeks: self._smesti_zajednicko_v())
        raspored.addWidget(self._tabovi_v, 1)
        self._praznina_v = QtWidgets.QWidget(strana)
        self._praznina_v.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Expanding)
        raspored.addWidget(self._praznina_v, 1)
        self._v_zajednicko = QtWidgets.QWidget(self)
        forma = QtWidgets.QFormLayout(self._v_zajednicko)
        forma.setContentsMargins(0, 8, 0, 0)
        self.prednje = self._spin(0, 0)
        self.zadnje = self._spin(0, 0)
        forma.addRow("Materijal:", self._red("Vertikala"))
        forma.addRow("Uvlačenje sa prednje:", self.prednje)
        forma.addRow("Uvlačenje sa zadnje:", self.zadnje)
        forma.addRow(self._rastojanja_forma())
        self._v_zajednicko.hide()
        self.broj_vertikala.valueChanged.connect(self._podesi_nazive)
        return strana

    def _dodaj_vertikalu(self):
        if self.broj_vertikala.value() >= self.broj_vertikala.maximum():
            return
        self._oznaci_prvo_dodato("vertikale")
        self.broj_vertikala.setValue(self.broj_vertikala.value() + 1)
        self._tabovi_v.setCurrentIndex(self._tabovi_v.count() - 1)

    def _ukloni_vertikalu(self):
        indeks = self._tabovi_v.currentIndex()
        if indeks < 0 or indeks >= len(self._tab_v):
            return
        tab = self._tab_v.pop(indeks)
        self._nazivi.pop(indeks)
        self._odvoji_ako_drzi(self._v_zajednicko, tab)
        self._skini_tab(self._tabovi_v, tab)
        self.broj_vertikala.blockSignals(True)
        self.broj_vertikala.setValue(len(self._nazivi))
        self.broj_vertikala.blockSignals(False)
        self._uskladi_prvo()
        self._podesi_razmake(jednako=True)
        self._smesti_zajednicko_v()
        self._osvezi_dugmad_v()
        self._osvezi_rezim_polja()

    def _oznaci_prvo_dodato(self, vrsta):
        sopstveni = self.broj_vertikala if vrsta == "vertikale" else self.broj_horizontala
        druga = self.broj_horizontala if vrsta == "vertikale" else self.broj_vertikala
        if sopstveni.value() > 0:
            return
        if druga.value() == 0:
            self._prvo = vrsta
        elif self._prvo is None:
            self._prvo = "horizontale" if vrsta == "vertikale" else "vertikale"

    def _uskladi_prvo(self):
        vertikale = self.broj_vertikala.value() > 0
        horizontale = self.broj_horizontala.value() > 0
        if vertikale and horizontale:
            if self._prvo not in ("vertikale", "horizontale"):
                self._prvo = "vertikale"
            return
        if vertikale:
            self._prvo = "vertikale"
        elif horizontale:
            self._prvo = "horizontale"
        else:
            self._prvo = None

    def _strana_horizontale(self):
        strana = QtWidgets.QWidget()
        strana.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        raspored = QtWidgets.QVBoxLayout(strana)
        raspored.setContentsMargins(12, 0, 0, 0)
        raspored.setAlignment(QtCore.Qt.AlignTop)
        self.broj_horizontala = QtWidgets.QSpinBox(strana)
        self.broj_horizontala.setRange(0, 30)
        self.broj_horizontala.setValue(0)
        self.broj_horizontala.hide()
        self._h_nazivi = []
        self._tab_h = []
        self._dodaj_h = QtWidgets.QPushButton("Dodaj horizontalu")
        self._dodaj_h.setCursor(QtCore.Qt.PointingHandCursor)
        self._dodaj_h.clicked.connect(self._dodaj_horizontalu)
        self._ukloni_h = QtWidgets.QPushButton("Ukloni horizontalu")
        self._ukloni_h.setCursor(QtCore.Qt.PointingHandCursor)
        self._ukloni_h.clicked.connect(self._ukloni_horizontalu)
        self._ukloni_h.setEnabled(False)
        vrh = QtWidgets.QHBoxLayout()
        vrh.setContentsMargins(0, 0, 0, 8)
        vrh.addWidget(self._dodaj_h)
        vrh.addWidget(self._ukloni_h)
        vrh.addStretch(1)
        raspored.addLayout(vrh)
        self._tabovi_h = QtWidgets.QTabWidget()
        self._tabovi_h.setDocumentMode(True)
        self._tabovi_h.currentChanged.connect(lambda _indeks: self._smesti_zajednicko_h())
        raspored.addWidget(self._tabovi_h, 1)
        self._praznina_h = QtWidgets.QWidget(strana)
        self._praznina_h.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Expanding)
        raspored.addWidget(self._praznina_h, 1)
        self._h_zajednicko = QtWidgets.QWidget(self)
        forma = QtWidgets.QFormLayout(self._h_zajednicko)
        forma.setContentsMargins(0, 8, 0, 0)
        self.prednje_h = self._spin(0, 0)
        self.zadnje_h = self._spin(0, 0)
        forma.addRow("Materijal:", self._red("Horizontala"))
        forma.addRow("Uvlačenje sa prednje:", self.prednje_h)
        forma.addRow("Uvlačenje sa zadnje:", self.zadnje_h)
        forma.addRow(self._rastojanja_h())
        self._h_zajednicko.hide()
        self.broj_horizontala.valueChanged.connect(self._podesi_nazive_h)
        return strana

    def _dodaj_horizontalu(self):
        if self.broj_horizontala.value() >= self.broj_horizontala.maximum():
            return
        self._oznaci_prvo_dodato("horizontale")
        self.broj_horizontala.setValue(self.broj_horizontala.value() + 1)
        self._tabovi_h.setCurrentIndex(self._tabovi_h.count() - 1)

    def _ukloni_horizontalu(self):
        indeks = self._tabovi_h.currentIndex()
        if indeks < 0 or indeks >= len(self._tab_h):
            return
        tab = self._tab_h.pop(indeks)
        self._h_nazivi.pop(indeks)
        self._odvoji_ako_drzi(self._h_zajednicko, tab)
        self._skini_tab(self._tabovi_h, tab)
        self.broj_horizontala.blockSignals(True)
        self.broj_horizontala.setValue(len(self._h_nazivi))
        self.broj_horizontala.blockSignals(False)
        self._uskladi_prvo()
        self._podesi_razmake_h(jednako=True)
        self._smesti_zajednicko_h()
        self._osvezi_dugmad_h()
        self._osvezi_rezim_polja()

    def _podesi_nazive_h(self, broj):
        broj = int(broj)
        while len(self._h_nazivi) > broj:
            self._h_nazivi.pop()
            tab = self._tab_h.pop()
            self._odvoji_ako_drzi(self._h_zajednicko, tab)
            self._skini_tab(self._tabovi_h, tab)
        zauzeti = {polje.text().strip() for polje in self._h_nazivi if polje.text().strip()}
        zauzeti.update(self._zauzeta)
        zauzeti.update(polje.text().strip() for polje in self._nazivi if polje.text().strip())
        while len(self._h_nazivi) < broj:
            tab = self._novi_tab(
                self._slobodan_naziv_h(zauzeti),
                self._osvezi_natpise_h,
                "Horizontala",
                self._kolicina_horizontale_promenjena,
            )
            self._h_nazivi.append(tab.naziv)
            self._tab_h.append(tab)
            self._tabovi_h.addTab(tab, tab.naziv.text())
            zauzeti.add(tab.naziv.text().strip())
        self._smesti_zajednicko_h()
        self._osvezi_dugmad_h()
        self._osvezi_rezim_polja()

    def _slobodan_naziv_h(self, zauzeti):
        broj = 1
        while f"Horizontala {broj}" in zauzeti:
            broj += 1
        return f"Horizontala {broj}"

    def _rastojanja_h(self):
        grupa = QtWidgets.QGroupBox("Rastojanja")
        raspored = QtWidgets.QVBoxLayout(grupa)
        napomena = QtWidgets.QLabel(
            "Uključeno se računa, isključeno se upisuje. Bar jedno ostaje uključeno."
        )
        napomena.setWordWrap(True)
        raspored.addWidget(napomena)
        self._h_razmak_forma = QtWidgets.QFormLayout()
        self._h_razmak_forma.setContentsMargins(0, 0, 0, 0)
        raspored.addLayout(self._h_razmak_forma)
        self._reset_h = QtWidgets.QPushButton("Reset rastojanja")
        self._reset_h.setCursor(QtCore.Qt.PointingHandCursor)
        self._reset_h.setToolTip("Uključuje sva rastojanja i vraća jednaka")
        self._reset_h.clicked.connect(self._resetuj_razmake_h)
        raspored.addWidget(self._reset_h, 0, QtCore.Qt.AlignLeft)
        return grupa

    def _obe_pregrade(self):
        return (
            hasattr(self, "_tab_h")
            and self.broj_vertikala.value() > 0
            and self.broj_horizontala.value() > 0
        )

    def _novi_tab(self, naziv, na_promenu, podrazumevano, na_kolicinu):
        tab = QtWidgets.QWidget()
        spolja = QtWidgets.QVBoxLayout(tab)
        spolja.setContentsMargins(0, 8, 0, 0)
        telo = QtWidgets.QWidget()
        forma = QtWidgets.QFormLayout(telo)
        forma.setContentsMargins(0, 0, 0, 0)
        polje = QtWidgets.QLineEdit(naziv)
        polje.setMinimumWidth(160)
        polje.textChanged.connect(na_promenu)
        polje.textChanged.connect(lambda tekst, t=tab, rezerva=podrazumevano: self._naslov_taba(t, tekst, rezerva))
        forma.addRow("Naziv:", polje)
        kolicina = QtWidgets.QSpinBox()
        kolicina.setRange(1, 30)
        kolicina.setValue(1)
        kolicina.valueChanged.connect(na_kolicinu)
        forma.addRow("Količina:", kolicina)
        kutija = QtWidgets.QWidget()
        raspored = QtWidgets.QVBoxLayout(kutija)
        raspored.setContentsMargins(0, 0, 0, 0)
        naslov = QtWidgets.QLabel("Polje")
        raspored.addWidget(naslov)
        kutija.setVisible(False)
        forma.addRow(kutija)
        spolja.addWidget(_Skrol(telo))
        tab.naziv = polje
        tab.kolicina = kolicina
        tab.forma = forma
        tab.polja_kutija = kutija
        tab.polja_raspored = raspored
        tab.kvacice = []
        return tab

    def _naslov_taba(self, tab, tekst, podrazumevano):
        traka = self._tabovi_v if tab in self._tab_v else self._tabovi_h
        indeks = traka.indexOf(tab)
        if indeks >= 0:
            traka.setTabText(indeks, str(tekst).strip() or podrazumevano)

    def _skini_tab(self, traka, tab):
        indeks = traka.indexOf(tab)
        if indeks >= 0:
            traka.removeTab(indeks)
        tab.hide()
        tab.setParent(None)
        tab.deleteLater()

    def _odvoji_ako_drzi(self, zajednicko, tab):
        if zajednicko.parentWidget() is not tab:
            return
        tab.forma.removeWidget(zajednicko)
        zajednicko.setParent(self)
        zajednicko.hide()

    def _smesti_zajednicko(self, traka, zajednicko):
        trenutni = traka.currentWidget()
        if trenutni is None:
            zajednicko.hide()
            return
        zajednicko.show()
        if zajednicko.parentWidget() is trenutni:
            return
        roditelj = zajednicko.parentWidget()
        if roditelj is not None and roditelj is not self and hasattr(roditelj, "forma"):
            roditelj.forma.removeWidget(zajednicko)
        zajednicko.setParent(trenutni)
        trenutni.forma.addRow(zajednicko)

    def _smesti_zajednicko_v(self):
        if not hasattr(self, "_v_zajednicko"):
            return
        self._smesti_zajednicko(self._tabovi_v, self._v_zajednicko)
        self._osvezi_natpise_razmaka()

    def _smesti_zajednicko_h(self):
        if not hasattr(self, "_h_zajednicko"):
            return
        self._smesti_zajednicko(self._tabovi_h, self._h_zajednicko)
        self._osvezi_natpise_h()

    def _osvezi_dugmad_v(self):
        if not hasattr(self, "_dodaj_v"):
            return
        self._ogranici_kolicine(self._tab_v)
        moze = self.broj_vertikala.value() < self.broj_vertikala.maximum() and self._fizicki_v() < 30
        if self._vertikale_u_poljima():
            moze = moze and self._slobodnih_polja(self._tab_v, self._fizicki_h() + 1) > 0
        self._dodaj_v.setEnabled(moze)
        self._ukloni_v.setEnabled(self.broj_vertikala.value() > 0)
        ima = self.broj_vertikala.value() > 0
        self._tabovi_v.setVisible(ima)
        self._praznina_v.setVisible(not ima)

    def _osvezi_dugmad_h(self):
        if not hasattr(self, "_dodaj_h"):
            return
        self._ogranici_kolicine(self._tab_h)
        moze = self.broj_horizontala.value() < self.broj_horizontala.maximum() and self._fizicki_h() < 30
        if self._horizontale_u_poljima():
            moze = moze and self._slobodnih_polja(self._tab_h, self._fizicki_v() + 1) > 0
        self._dodaj_h.setEnabled(moze)
        self._ukloni_h.setEnabled(self.broj_horizontala.value() > 0)
        ima = self.broj_horizontala.value() > 0
        self._tabovi_h.setVisible(ima)
        self._praznina_h.setVisible(not ima)

    def _vertikale_u_poljima(self):
        return self._obe_pregrade() and self._prvo == "horizontale"

    def _horizontale_u_poljima(self):
        return self._obe_pregrade() and self._prvo != "horizontale"

    def _osvezi_rezim_polja(self):
        if not hasattr(self, "_tab_h"):
            return
        self._namesti_maksimum(self.broj_vertikala, self._fizicki_h() + 1 if self._vertikale_u_poljima() else 30)
        self._namesti_maksimum(
            self.broj_horizontala, self._fizicki_v() + 1 if self._horizontale_u_poljima() else 30
        )
        self._prikazi_polja(self._tab_v, self._vertikale_u_poljima(), self._natpisi_redova())
        self._prikazi_polja(self._tab_h, self._horizontale_u_poljima(), self._natpisi_kolona())
        self._vrati_sacuvana_polja()
        self._osvezi_dugmad_v()
        self._osvezi_dugmad_h()
        self._uskladi_broj_razmaka()

    def _namesti_maksimum(self, spin, najvise):
        najvise = max(1, int(najvise))
        if spin.maximum() == najvise and spin.value() <= najvise:
            return
        smanjen = spin.value() > najvise
        spin.blockSignals(True)
        spin.setMaximum(najvise)
        if spin.value() > najvise:
            spin.setValue(najvise)
        spin.blockSignals(False)
        if spin is self.broj_vertikala and len(self._nazivi) != spin.value():
            self._podesi_nazive(spin.value())
        if spin is self.broj_horizontala and len(self._h_nazivi) != spin.value():
            self._podesi_nazive_h(spin.value())
        if smanjen and spin is self.broj_vertikala:
            self._podesi_razmake(jednako=True)
        if smanjen and spin is self.broj_horizontala:
            self._podesi_razmake_h(jednako=True)

    def _natpisi_kolona(self):
        broj = self._fizicki_v() + 1
        return [self._natpis_polja(indeks, broj, "levo", "desno") for indeks in range(broj)]

    def _natpisi_redova(self):
        broj = self._fizicki_h() + 1
        return [self._natpis_polja(indeks, broj, "dole", "gore") for indeks in range(broj)]

    def _natpis_polja(self, indeks, broj, prvo, poslednje):
        if indeks == 0:
            return f"Polje 1, {prvo}"
        if indeks == broj - 1:
            return f"Polje {broj}, {poslednje}"
        return f"Polje {indeks + 1}"

    def _prikazi_polja(self, tabovi, vidljivo, natpisi):
        broj = len(natpisi)
        zauzeto = set()
        for indeks, tab in enumerate(tabovi):
            trenutna = [i for i in self._cekirana_polja(tab) if i < broj and i not in zauzeto]
            if not trenutna and broj:
                slobodno = [i for i in range(broj) if i not in zauzeto]
                if slobodno:
                    trenutna = [slobodno[min(indeks, len(slobodno) - 1)]]
            zauzeto.update(trenutna)
            self._napuni_kvacice(tab, natpisi, set(trenutna))
            tab.polja_kutija.setVisible(bool(vidljivo) and broj > 0)
        self._osvezi_zauzeta_polja(tabovi)

    def _cekirana_polja(self, tab):
        return [indeks for indeks, kvacica in enumerate(getattr(tab, "kvacice", []) or []) if kvacica.isChecked()]

    def _slobodnih_polja(self, tabovi, broj):
        if broj <= 0:
            return 0
        zauzeto = set()
        for tab in tabovi:
            for indeks in self._cekirana_polja(tab):
                if indeks < broj:
                    zauzeto.add(indeks)
        return broj - len(zauzeto)

    def _napuni_kvacice(self, tab, natpisi, izbor):
        for kvacica in tab.kvacice:
            kvacica.blockSignals(True)
        while tab.polja_raspored.count() > 1:
            stavka = tab.polja_raspored.takeAt(1)
            widget = stavka.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        tab.kvacice = []
        self._polja_miruju = True
        try:
            for redni, natpis in enumerate(natpisi):
                kvacica = QtWidgets.QCheckBox(natpis)
                kvacica.setCursor(QtCore.Qt.PointingHandCursor)
                kvacica.setChecked(redni in izbor)
                kvacica.toggled.connect(lambda ukljucen, t=tab, i=redni: self._polje_promenjeno(t, i, ukljucen))
                tab.polja_raspored.addWidget(kvacica)
                tab.kvacice.append(kvacica)
        finally:
            self._polja_miruju = False

    def _polje_promenjeno(self, tab, indeks, ukljucen):
        if self._polja_miruju or indeks >= len(tab.kvacice):
            return
        tabovi = self._tab_v if tab in self._tab_v else self._tab_h
        if not ukljucen and not any(kvacica.isChecked() for kvacica in tab.kvacice):
            self._polja_miruju = True
            tab.kvacice[indeks].setChecked(True)
            self._polja_miruju = False
        self._osvezi_zauzeta_polja(tabovi)
        self._osvezi_dugmad_v()
        self._osvezi_dugmad_h()

    def _osvezi_zauzeta_polja(self, tabovi):
        zauzeto = {}
        for tab in tabovi:
            for indeks, kvacica in enumerate(tab.kvacice):
                if kvacica.isChecked():
                    zauzeto[indeks] = tab
        for tab in tabovi:
            for indeks, kvacica in enumerate(tab.kvacice):
                kvacica.setEnabled(zauzeto.get(indeks) in (None, tab))

    def _vrati_sacuvana_polja(self):
        sacuvano = getattr(self, "_polja_iz_stanja", None)
        if not sacuvano:
            return
        self._polja_iz_stanja = None
        self._postavi_sacuvana(self._tab_v, sacuvano.get("vertikala") or [])
        self._postavi_sacuvana(self._tab_h, sacuvano.get("horizontala") or [])

    def _postavi_sacuvana(self, tabovi, indeksi):
        self._polja_miruju = True
        try:
            for tab, grupa in zip(tabovi, indeksi):
                if isinstance(grupa, int):
                    grupa = [grupa]
                ciljevi = {int(indeks) for indeks in grupa}
                if not tab.kvacice or not ciljevi:
                    continue
                for redni, kvacica in enumerate(tab.kvacice):
                    kvacica.setChecked(redni in ciljevi)
        finally:
            self._polja_miruju = False
        self._osvezi_zauzeta_polja(tabovi)

    def _izabrana_polja(self, tabovi):
        rezultat = []
        for tab in tabovi:
            izbor = self._cekirana_polja(tab)
            if not izbor:
                raise ValueError("Izaberi polje.")
            rezultat.append(izbor)
        return rezultat

    def _postavi_kolicine(self, tabovi, kolicine):
        for tab, kolicina in zip(tabovi, kolicine or []):
            tab.kolicina.blockSignals(True)
            tab.kolicina.setValue(max(1, int(kolicina or 1)))
            tab.kolicina.blockSignals(False)

    def _kolicina_vertikale_promenjena(self, _vrednost):
        self._podesi_razmake(jednako=True)
        self._osvezi_rezim_polja()

    def _kolicina_horizontale_promenjena(self, _vrednost):
        self._podesi_razmake_h(jednako=True)
        self._osvezi_rezim_polja()

    def _ogranici_kolicine(self, tabovi):
        if not tabovi:
            return
        zbir = sum(max(1, tab.kolicina.value()) for tab in tabovi)
        for tab in tabovi:
            ostali = zbir - max(1, tab.kolicina.value())
            najvise = max(1, 30 - ostali)
            tab.kolicina.blockSignals(True)
            tab.kolicina.setMaximum(najvise)
            if tab.kolicina.value() > najvise:
                tab.kolicina.setValue(najvise)
            tab.kolicina.blockSignals(False)

    def _fizicki_v(self):
        return sum(max(1, tab.kolicina.value()) for tab in self._tab_v)

    def _fizicki_h(self):
        return sum(max(1, tab.kolicina.value()) for tab in self._tab_h)

    def _imena_v(self):
        imena = []
        for polje, tab in zip(self._nazivi, self._tab_v):
            ime = polje.text().strip() or "Vertikala"
            imena.extend([ime] * max(1, tab.kolicina.value()))
        return imena

    def _imena_h(self):
        imena = []
        for polje, tab in zip(self._h_nazivi, self._tab_h):
            ime = polje.text().strip() or "Horizontala"
            imena.extend([ime] * max(1, tab.kolicina.value()))
        return imena

    def _kolicine(self, tabovi):
        return [max(1, tab.kolicina.value()) for tab in tabovi]

    def _slobodan_naziv(self, zauzeti):
        broj = 1
        while f"Vertikala {broj}" in zauzeti:
            broj += 1
        return f"Vertikala {broj}"

    def _podesi_nazive(self, broj):
        broj = int(broj)
        while len(self._nazivi) > broj:
            self._nazivi.pop()
            tab = self._tab_v.pop()
            self._odvoji_ako_drzi(self._v_zajednicko, tab)
            self._skini_tab(self._tabovi_v, tab)
        zauzeti = {polje.text().strip() for polje in self._nazivi if polje.text().strip()}
        zauzeti.update(self._zauzeta)
        zauzeti.update(polje.text().strip() for polje in self._h_nazivi if polje.text().strip())
        while len(self._nazivi) < broj:
            tab = self._novi_tab(
                self._slobodan_naziv(zauzeti),
                self._osvezi_natpise_razmaka,
                "Vertikala",
                self._kolicina_vertikale_promenjena,
            )
            self._nazivi.append(tab.naziv)
            self._tab_v.append(tab)
            self._tabovi_v.addTab(tab, tab.naziv.text())
            zauzeti.add(tab.naziv.text().strip())
        self._smesti_zajednicko_v()
        self._osvezi_dugmad_v()
        self._osvezi_rezim_polja()

    def _rastojanja_forma(self):
        grupa = QtWidgets.QGroupBox("Rastojanja")
        raspored = QtWidgets.QVBoxLayout(grupa)
        napomena = QtWidgets.QLabel(
            "Uključeno se računa, isključeno se upisuje. Bar jedno ostaje uključeno."
        )
        napomena.setWordWrap(True)
        raspored.addWidget(napomena)
        self._razmak_forma = QtWidgets.QFormLayout()
        self._razmak_forma.setContentsMargins(0, 0, 0, 0)
        raspored.addLayout(self._razmak_forma)
        dugme_red = QtWidgets.QWidget()
        dugme_raspored = QtWidgets.QHBoxLayout(dugme_red)
        dugme_raspored.setContentsMargins(0, 0, 0, 0)
        self._reset_razmaka = QtWidgets.QPushButton("Reset rastojanja")
        self._reset_razmaka.setCursor(QtCore.Qt.PointingHandCursor)
        self._reset_razmaka.setToolTip("Uključuje sva rastojanja i vraća jednaka")
        self._reset_razmaka.clicked.connect(self._resetuj_razmake)
        dugme_raspored.addWidget(self._reset_razmaka)
        dugme_raspored.addStretch(1)
        raspored.addWidget(dugme_red)
        return grupa

    def _povezi_razmake(self):
        self.sirina.valueChanged.connect(lambda _vrednost: self._uklopi_rastojanja())
        self.visina.valueChanged.connect(lambda _vrednost: self._uklopi_h())
        self.broj_vertikala.valueChanged.connect(lambda _broj: self._podesi_razmake(jednako=True))
        self.broj_vertikala.valueChanged.connect(lambda _broj: self._osvezi_rezim_polja())
        self.broj_horizontala.valueChanged.connect(lambda _broj: self._podesi_razmake_h(jednako=True))
        self.broj_horizontala.valueChanged.connect(lambda _broj: self._osvezi_rezim_polja())
        for naziv in ("Leva stranica", "Desna stranica", "Vertikala"):
            self._redovi[naziv][0].currentIndexChanged.connect(lambda _indeks: self._uklopi_rastojanja())
        for naziv in ("Donja ploča", "Gornja ploča", "Horizontala"):
            self._redovi[naziv][0].currentIndexChanged.connect(lambda _indeks: self._uklopi_h())

    def _primeni_pocetne_razmake(self, stanje):
        zadato = None
        automatski = None
        if stanje and stanje.get("vertikala"):
            zadato = stanje["vertikala"].get("razmaci")
            automatski = stanje["vertikala"].get("automatski")
        self._podesi_razmake(jednako=not zadato, zadato=zadato, automatski=automatski)

    def _primeni_pocetne_razmake_h(self, stanje):
        zadato = None
        automatski = None
        if stanje and stanje.get("horizontala"):
            zadato = stanje["horizontala"].get("razmaci")
            automatski = stanje["horizontala"].get("automatski")
        self._podesi_razmake_h(jednako=not zadato, zadato=zadato, automatski=automatski)

    def _u_poljima(self, tabovi):
        if tabovi is self._tab_h:
            return self._horizontale_u_poljima()
        if tabovi is self._tab_v:
            return self._vertikale_u_poljima()
        return False

    def _vlasnici_tabova(self, tabovi):
        kolicine = self._kolicine(tabovi)
        if self._u_poljima(tabovi):
            return vlasnici_polja(kolicine)
        return vlasnici_razmaka(kolicine)

    def _cilj_h(self):
        if self._fizicki_h() < 1:
            return 0
        if self._horizontale_u_poljima():
            return sum(kolicina + 1 for kolicina in self._kolicine(self._tab_h))
        return self._fizicki_h() + 1

    def _cilj_v(self):
        if self._fizicki_v() < 1:
            return 0
        if self._vertikale_u_poljima():
            return sum(kolicina + 1 for kolicina in self._kolicine(self._tab_v))
        return self._fizicki_v() + 1

    def _uskladi_broj_razmaka(self):
        if self._tab_h and hasattr(self, "_h_razmaci") and len(self._h_razmaci) != self._cilj_h():
            self._podesi_razmake_h(jednako=True)
        if self._tab_v and hasattr(self, "_razmaci") and len(self._razmaci) != self._cilj_v():
            self._podesi_razmake(jednako=True)

    def _slozi_razmake_ploca(self, kolicine, zadato, automatski, otvor, debljina, jednako):
        cilj = sum(kolicina + 1 for kolicina in kolicine)
        if cilj <= 0:
            return [], []
        if jednako or not zadato or len(zadato) != cilj:
            vrednosti = []
            automatski = []
            for kolicina in kolicine:
                slobodno = max(0, int(round(otvor - debljina * kolicina)))
                vrednosti.extend(jednaki_razmaci(slobodno, kolicina + 1))
                automatski.extend([True] * (kolicina + 1))
            return vrednosti, automatski
        if not automatski or len(automatski) != cilj:
            automatski = []
            kursor = 0
            for kolicina in kolicine:
                deo = zadato[kursor : kursor + kolicina + 1]
                automatski.extend(podrazumevana_automatika(deo))
                kursor += kolicina + 1
        vrednosti = []
        kursor = 0
        for kolicina in kolicine:
            broj = kolicina + 1
            slobodno = max(0, int(round(otvor - debljina * kolicina)))
            vrednosti.extend(
                raspodeli_razmake(list(zadato[kursor : kursor + broj]), automatski[kursor : kursor + broj], slobodno)
            )
            kursor += broj
        return vrednosti, automatski

    def _preracunaj_plocu(self, polja, kvacice, tabovi, indeks, placa, otvor, debljina):
        kolicine = self._kolicine(tabovi)
        vlasnici = vlasnici_polja(kolicine)
        if len(polja) != len(vlasnici):
            return None
        vrednosti = [polje.value() for polje in polja]
        auto = [kvacica.isChecked() for kvacica in kvacice]
        ciljevi = range(len(kolicine)) if placa is None else [placa]
        for koji in ciljevi:
            if not (0 <= koji < len(kolicine)):
                continue
            indeksi = [i for i, vlasnik in enumerate(vlasnici) if vlasnik == koji]
            if not indeksi:
                continue
            slobodno = max(0, int(round(otvor - debljina * kolicine[koji])))
            lokal = indeksi.index(indeks) if indeks is not None and indeks in indeksi else None
            novi = raspodeli_razmake(
                [vrednosti[i] for i in indeksi],
                [auto[i] for i in indeksi],
                slobodno,
                lokal,
            )
            for i, nova in zip(indeksi, novi):
                vrednosti[i] = nova
        return vrednosti

    def _vrh_za(self, tabovi, indeks, otvor, debljina):
        vlasnici = vlasnici_polja(self._kolicine(tabovi))
        kolicine = self._kolicine(tabovi)
        vlasnik = vlasnici[indeks] if indeks < len(vlasnici) else 0
        kolicina = kolicine[vlasnik] if vlasnik < len(kolicine) else 1
        return max(0, int(round(otvor - debljina * kolicina)))

    def _natpis_u_polju(self, indeks, tabovi, nazivi, prvi, poslednji, rezerva):
        vlasnici = vlasnici_polja(self._kolicine(tabovi))
        if not (0 <= indeks < len(vlasnici)):
            return ""
        placa = vlasnici[indeks]
        svoji = [i for i, vlasnik in enumerate(vlasnici) if vlasnik == placa]
        lokal = svoji.index(indeks)
        if lokal == 0:
            return prvi
        if lokal == len(svoji) - 1:
            return poslednji
        ime = nazivi[placa].text().strip() if placa < len(nazivi) else ""
        if ime:
            return f"Između {ime}:"
        return f"Između {rezerva}:"

    def _otvor_h(self):
        donja = self._materijal_dela("Donja ploča")[1]
        gornja = self._materijal_dela("Gornja ploča")[1]
        leva = self._materijal_dela("Leva stranica")[1]
        desna = self._materijal_dela("Desna stranica")[1]
        ledja_deb = self._materijal_dela("Leđa")[1]
        ledja = self._ledja()
        dodatno = argumenti_falca(self._falc()) if ledja == "ufalcovana" else {}
        _x0, _x1, z0, z1 = unutrasnjost(
            self._vrsta(),
            ledja,
            self.sirina.value(),
            self.dubina.value(),
            self.visina.value(),
            donja,
            gornja,
            leva,
            desna,
            ledja_deb,
            **dodatno,
        )
        return z1 - z0

    def _slobodno_h(self):
        return self._otvor_h() - self._materijal_dela("Horizontala")[1] * self._fizicki_h()

    def _podesi_razmake_h(self, jednako=False, zadato=None, automatski=None):
        broj = self._fizicki_h()
        if broj < 1:
            self._ocisti_razmake_h()
            return
        if self._horizontale_u_poljima():
            kolicine = self._kolicine(self._tab_h)
            self._namesti_polja_h(0, redovi=sum(kolicina + 1 for kolicina in kolicine))
            try:
                otvor = self._otvor_h()
            except ValueError:
                return
            vrednosti, automatski = self._slozi_razmake_ploca(
                kolicine,
                zadato,
                automatski,
                otvor,
                self._materijal_dela("Horizontala")[1],
                jednako,
            )
            self._postavi_kvacice_h(automatski)
            self._upisi_h(vrednosti, 0)
            return
        self._namesti_polja_h(broj)
        try:
            slobodno = self._slobodno_h()
        except ValueError:
            return
        if slobodno < 0:
            slobodno = 0
        if jednako or not zadato or len(zadato) != broj + 1:
            automatski = [True] * (broj + 1)
            vrednosti = jednaki_razmaci(slobodno, broj + 1)
        else:
            if not automatski or len(automatski) != broj + 1:
                automatski = podrazumevana_automatika(zadato)
            vrednosti = raspodeli_razmake(zadato, automatski, slobodno)
        self._postavi_kvacice_h(automatski)
        self._upisi_h(vrednosti, slobodno)

    def _ocisti_razmake_h(self):
        while self._h_razmak_forma.rowCount():
            self._h_razmak_forma.removeRow(0)
        self._h_razmaci = []
        self._h_razmak_natpisi = []
        self._h_razmak_auto = []

    def _uklopi_h(self):
        if self._h_razmaci_miruju:
            return
        self._preracunaj_h()

    def _namesti_polja_h(self, broj, redovi=None):
        cilj = int(redovi) if redovi is not None else int(broj) + 1
        if len(self._h_razmaci) == cilj:
            self._osvezi_natpise_h()
            return
        while self._h_razmak_forma.rowCount():
            self._h_razmak_forma.removeRow(0)
        self._h_razmaci = []
        self._h_razmak_natpisi = []
        self._h_razmak_auto = []
        for indeks in range(cilj):
            natpis = QtWidgets.QLabel()
            kvacica = QtWidgets.QCheckBox()
            kvacica.setChecked(True)
            kvacica.setCursor(QtCore.Qt.PointingHandCursor)
            kvacica.setToolTip("Uključeno se računa, isključeno se upisuje")
            kvacica.toggled.connect(lambda ukljucen, i=indeks: self._auto_h(i, ukljucen))
            oznaka = QtWidgets.QWidget()
            red = QtWidgets.QHBoxLayout(oznaka)
            red.setContentsMargins(0, 0, 0, 0)
            red.addWidget(kvacica)
            red.addWidget(natpis)
            polje = self._spin(0, 0)
            polje.setEnabled(False)
            polje.valueChanged.connect(lambda _vrednost, i=indeks: self._razmak_h(i))
            self._h_razmaci.append(polje)
            self._h_razmak_natpisi.append(natpis)
            self._h_razmak_auto.append(kvacica)
            self._h_razmak_forma.addRow(oznaka, polje)
        self._osvezi_natpise_h()

    def _osvezi_natpise_h(self, *_args):
        broj = len(self._h_razmak_natpisi) - 1
        if broj < 1:
            return
        for indeks, natpis in enumerate(self._h_razmak_natpisi):
            if self._horizontale_u_poljima():
                tekst = self._natpis_u_polju(
                    indeks, self._tab_h, self._h_nazivi, "Od donje ploče:", "Od gornje ploče:", "Horizontala"
                )
            elif indeks == 0:
                tekst = "Od donje ploče:"
            elif indeks == broj:
                tekst = "Od gornje ploče:"
            else:
                tekst = self._natpis_izmedju(self._imena_h(), indeks, "Horizontala")
            natpis.setText(tekst)
            self._vidljivost_razmaka(natpis, self._h_razmaci, indeks, self._tab_h, self._tabovi_h)

    def _auto_h(self, indeks, ukljucen):
        if self._h_razmaci_miruju:
            return
        if not ukljucen and not self._ima_ukljuceno(self._h_razmak_auto, self._tab_h, indeks):
            self._h_razmaci_miruju = True
            self._h_razmak_auto[indeks].setChecked(True)
            self._h_razmaci_miruju = False
            return
        self._osvezi_unos_h()
        self._preracunaj_h(None if ukljucen else indeks, self._placa_razmaka(self._tab_h, indeks))

    def _razmak_h(self, indeks):
        if self._h_razmaci_miruju or not self._h_razmaci:
            return
        if indeks < len(self._h_razmak_auto) and self._h_razmak_auto[indeks].isChecked():
            return
        self._preracunaj_h(indeks, self._placa_razmaka(self._tab_h, indeks))

    def _preracunaj_h(self, indeks=None, placa=None):
        if self._horizontale_u_poljima():
            try:
                otvor = self._otvor_h()
            except ValueError:
                return
            novi = self._preracunaj_plocu(
                self._h_razmaci,
                self._h_razmak_auto,
                self._tab_h,
                indeks,
                placa,
                otvor,
                self._materijal_dela("Horizontala")[1],
            )
            if novi is not None:
                self._upisi_h(novi, 0)
            return
        try:
            slobodno = self._slobodno_h()
        except ValueError:
            return
        if slobodno < 0:
            slobodno = 0
        novi = raspodeli_razmake(
            [polje.value() for polje in self._h_razmaci],
            self._automatika_za(self._h_razmak_auto, self._tab_h, indeks, placa),
            slobodno,
            indeks,
        )
        self._upisi_h(novi, slobodno)

    def _postavi_kvacice_h(self, automatski):
        self._h_razmaci_miruju = True
        try:
            for kvacica, ukljucen in zip(self._h_razmak_auto, automatski or []):
                kvacica.setChecked(bool(ukljucen))
            if self._h_razmak_auto and not any(kvacica.isChecked() for kvacica in self._h_razmak_auto):
                self._h_razmak_auto[-1].setChecked(True)
        finally:
            self._h_razmaci_miruju = False
        self._osvezi_unos_h()

    def _osvezi_unos_h(self):
        for polje, kvacica in zip(self._h_razmaci, self._h_razmak_auto):
            polje.setEnabled(not kvacica.isChecked())

    def _upisi_h(self, vrednosti, slobodno):
        self._h_razmaci_miruju = True
        try:
            if self._horizontale_u_poljima():
                try:
                    otvor = self._otvor_h()
                except ValueError:
                    otvor = slobodno
                debljina = self._materijal_dela("Horizontala")[1]
                for indeks, (polje, vrednost) in enumerate(zip(self._h_razmaci, vrednosti)):
                    vrh = self._vrh_za(self._tab_h, indeks, otvor, debljina)
                    polje.setRange(0, vrh)
                    polje.setValue(max(0, min(vrh, int(round(vrednost)))))
                return
            vrh = max(0, int(round(float(slobodno))))
            for polje, vrednost in zip(self._h_razmaci, vrednosti):
                polje.setRange(0, vrh)
                polje.setValue(max(0, min(vrh, int(round(vrednost)))))
        finally:
            self._h_razmaci_miruju = False

    def _automatika_h(self):
        stanje = [kvacica.isChecked() for kvacica in self._h_razmak_auto]
        if stanje and not any(stanje):
            stanje[-1] = True
        return stanje

    def _otvor_v(self):
        donja = self._materijal_dela("Donja ploča")[1]
        gornja = self._materijal_dela("Gornja ploča")[1]
        leva = self._materijal_dela("Leva stranica")[1]
        desna = self._materijal_dela("Desna stranica")[1]
        ledja_deb = self._materijal_dela("Leđa")[1]
        ledja = self._ledja()
        dodatno = argumenti_falca(self._falc()) if ledja == "ufalcovana" else {}
        x0, x1 = otvor_izmedju_stranica(
            self._vrsta(),
            ledja,
            self.sirina.value(),
            self.dubina.value(),
            self.visina.value(),
            donja,
            gornja,
            leva,
            desna,
            ledja_deb,
            **dodatno,
        )
        return x1 - x0

    def _slobodno_vertikala(self):
        return self._otvor_v() - self._materijal_dela("Vertikala")[1] * self._fizicki_v()

    def _podesi_razmake(self, jednako=False, zadato=None, automatski=None):
        broj = self._fizicki_v()
        if broj < 1:
            self._ocisti_razmake()
            return
        if self._vertikale_u_poljima():
            kolicine = self._kolicine(self._tab_v)
            self._namesti_polja_razmaka(0, redovi=sum(kolicina + 1 for kolicina in kolicine))
            try:
                otvor = self._otvor_v()
            except ValueError:
                return
            vrednosti, automatski = self._slozi_razmake_ploca(
                kolicine,
                zadato,
                automatski,
                otvor,
                self._materijal_dela("Vertikala")[1],
                jednako,
            )
            self._postavi_kvacice(automatski)
            self._upisi_razmake_u_polja(vrednosti, 0)
            return
        self._namesti_polja_razmaka(broj)
        try:
            slobodno = self._slobodno_vertikala()
        except ValueError:
            return
        if slobodno < 0:
            slobodno = 0
        if jednako or not zadato or len(zadato) != broj + 1:
            automatski = [True] * (broj + 1)
            vrednosti = jednaki_razmaci(slobodno, broj + 1)
        else:
            if not automatski or len(automatski) != broj + 1:
                automatski = podrazumevana_automatika(zadato)
            vrednosti = raspodeli_razmake(zadato, automatski, slobodno)
        self._postavi_kvacice(automatski)
        self._upisi_razmake_u_polja(vrednosti, slobodno)

    def _ocisti_razmake(self):
        while self._razmak_forma.rowCount():
            self._razmak_forma.removeRow(0)
        self._razmaci = []
        self._razmak_natpisi = []
        self._razmak_auto = []

    def _uklopi_rastojanja(self):
        if self._razmaci_miruju:
            return
        self._preracunaj_trenutne()

    def _resetuj_razmake(self):
        self._izjednaci_plocu(self._tab_v, self._tabovi_v, self._razmaci, self._razmak_auto, self._slobodno_vertikala, self._postavi_kvacice, self._upisi_razmake_u_polja, self._podesi_razmake)

    def _resetuj_razmake_h(self):
        self._izjednaci_plocu(self._tab_h, self._tabovi_h, self._h_razmaci, self._h_razmak_auto, self._slobodno_h, self._postavi_kvacice_h, self._upisi_h, self._podesi_razmake_h)

    def _namesti_polja_razmaka(self, broj, redovi=None):
        cilj = int(redovi) if redovi is not None else int(broj) + 1
        if len(self._razmaci) == cilj:
            self._osvezi_natpise_razmaka()
            return
        while self._razmak_forma.rowCount():
            self._razmak_forma.removeRow(0)
        self._razmaci = []
        self._razmak_natpisi = []
        self._razmak_auto = []
        for indeks in range(cilj):
            natpis = QtWidgets.QLabel()
            kvacica = QtWidgets.QCheckBox()
            kvacica.setChecked(True)
            kvacica.setCursor(QtCore.Qt.PointingHandCursor)
            kvacica.setToolTip("Uključeno se računa, isključeno se upisuje")
            kvacica.toggled.connect(lambda ukljucen, i=indeks: self._auto_promenjen(i, ukljucen))
            oznaka = QtWidgets.QWidget()
            red = QtWidgets.QHBoxLayout(oznaka)
            red.setContentsMargins(0, 0, 0, 0)
            red.addWidget(kvacica)
            red.addWidget(natpis)
            polje = self._spin(0, 0)
            polje.setEnabled(False)
            polje.valueChanged.connect(lambda _vrednost, i=indeks: self._razmak_promenjen(i))
            self._razmaci.append(polje)
            self._razmak_natpisi.append(natpis)
            self._razmak_auto.append(kvacica)
            self._razmak_forma.addRow(oznaka, polje)
        self._osvezi_natpise_razmaka()

    def _osvezi_natpise_razmaka(self, *_args):
        broj = len(self._razmak_natpisi) - 1
        if broj < 1:
            return
        for indeks, natpis in enumerate(self._razmak_natpisi):
            if self._vertikale_u_poljima():
                natpis.setText(
                    self._natpis_u_polju(
                        indeks,
                        self._tab_v,
                        self._nazivi,
                        "Od leve stranice:",
                        "Od desne stranice:",
                        "Vertikala",
                    )
                )
            else:
                natpis.setText(self._natpis_razmaka(indeks, broj))
            self._vidljivost_razmaka(natpis, self._razmaci, indeks, self._tab_v, self._tabovi_v)

    def _natpis_razmaka(self, indeks, broj):
        if indeks == 0:
            return "Od leve stranice:"
        if indeks == broj:
            return "Od desne stranice:"
        return self._natpis_izmedju(self._imena_v(), indeks, "Vertikala")

    def _natpis_izmedju(self, imena, indeks, rezerva):
        levi = imena[indeks - 1] if indeks - 1 < len(imena) else ""
        desni = imena[indeks] if indeks < len(imena) else ""
        if levi and levi == desni:
            return f"Između {levi}:"
        if levi:
            return f"Od {levi}:"
        return f"Između {rezerva} {indeks}:"

    def _vidljivost_razmaka(self, natpis, polja, indeks, tabovi, traka):
        vlasnici = self._vlasnici_tabova(tabovi)
        placa = traka.currentIndex() if traka.currentWidget() in tabovi else -1
        vidljivo = 0 <= indeks < len(vlasnici) and vlasnici[indeks] == placa
        natpis.parentWidget().setVisible(vidljivo)
        if indeks < len(polja):
            polja[indeks].setVisible(vidljivo)

    def _ima_ukljuceno(self, kvacice, tabovi, indeks):
        vlasnici = self._vlasnici_tabova(tabovi)
        if not (0 <= int(indeks) < len(vlasnici)) or len(vlasnici) != len(kvacice):
            return any(kvacica.isChecked() for kvacica in kvacice)
        placa = vlasnici[int(indeks)]
        return any(kvacica.isChecked() for i, kvacica in enumerate(kvacice) if vlasnici[i] == placa)

    def _placa_razmaka(self, tabovi, indeks):
        vlasnici = self._vlasnici_tabova(tabovi)
        if indeks is None or not (0 <= int(indeks) < len(vlasnici)):
            return None
        return vlasnici[int(indeks)]

    def _automatika_za(self, kvacice, tabovi, indeks, placa):
        stanje = [kvacica.isChecked() for kvacica in kvacice]
        vlasnici = self._vlasnici_tabova(tabovi)
        if placa is None or len(vlasnici) != len(stanje):
            if stanje and not any(stanje):
                stanje[-1] = True
            return stanje
        maska = [bool(ukljucen) and vlasnik == placa for ukljucen, vlasnik in zip(stanje, vlasnici)]
        if any(maska):
            return maska
        cilj = int(indeks) if indeks is not None and 0 <= int(indeks) < len(maska) else vlasnici.index(placa)
        return [redni == cilj for redni in range(len(maska))]

    def _izjednaci_plocu(self, tabovi, traka, polja, kvacice, slobodno_fn, postavi_kvacice, upisi, jednako):
        if self._u_poljima(tabovi):
            vlasnici = vlasnici_polja(self._kolicine(tabovi))
            placa = traka.currentIndex() if traka.currentWidget() in tabovi else -1
            indeksi = [i for i, vlasnik in enumerate(vlasnici) if vlasnik == placa]
            if not indeksi or len(polja) != len(vlasnici):
                jednako(jednako=True)
                return
            kolicine = self._kolicine(tabovi)
            try:
                otvor = self._otvor_h() if tabovi is self._tab_h else self._otvor_v()
            except ValueError:
                return
            debljina = self._materijal_dela("Horizontala" if tabovi is self._tab_h else "Vertikala")[1]
            slobodno = max(0, otvor - debljina * kolicine[placa])
            vrednosti = [polje.value() for polje in polja]
            for i, nova in zip(indeksi, jednaki_razmaci(slobodno, len(indeksi))):
                vrednosti[i] = nova
            automatski = [kvacica.isChecked() for kvacica in kvacice]
            for i in indeksi:
                automatski[i] = True
            postavi_kvacice(automatski)
            upisi(vrednosti, slobodno)
            return
        vlasnici = vlasnici_razmaka(self._kolicine(tabovi))
        placa = traka.currentIndex() if traka.currentWidget() in tabovi else -1
        indeksi = [i for i, vlasnik in enumerate(vlasnici) if vlasnik == placa]
        if not indeksi or len(polja) != len(vlasnici):
            jednako(jednako=True)
            return
        try:
            slobodno = slobodno_fn()
        except ValueError:
            return
        if slobodno < 0:
            slobodno = 0
        vrednosti = [polje.value() for polje in polja]
        tudji = sum(vrednosti[i] for i in range(len(vrednosti)) if i not in indeksi)
        for i, nova in zip(indeksi, jednaki_razmaci(max(0, slobodno - tudji), len(indeksi))):
            vrednosti[i] = nova
        automatski = [kvacica.isChecked() for kvacica in kvacice]
        for i in indeksi:
            automatski[i] = True
        postavi_kvacice(automatski)
        upisi(vrednosti, slobodno)

    def _auto_promenjen(self, indeks, ukljucen):
        if self._razmaci_miruju:
            return
        if not ukljucen and not self._ima_ukljuceno(self._razmak_auto, self._tab_v, indeks):
            self._razmaci_miruju = True
            self._razmak_auto[indeks].setChecked(True)
            self._razmaci_miruju = False
            return
        self._osvezi_unos_razmaka()
        self._preracunaj_trenutne(None if ukljucen else indeks, self._placa_razmaka(self._tab_v, indeks))

    def _razmak_promenjen(self, indeks):
        if self._razmaci_miruju or not self._razmaci:
            return
        if indeks < len(self._razmak_auto) and self._razmak_auto[indeks].isChecked():
            return
        self._preracunaj_trenutne(indeks, self._placa_razmaka(self._tab_v, indeks))

    def _preracunaj_trenutne(self, indeks=None, placa=None):
        if self._vertikale_u_poljima():
            try:
                otvor = self._otvor_v()
            except ValueError:
                return
            novi = self._preracunaj_plocu(
                self._razmaci,
                self._razmak_auto,
                self._tab_v,
                indeks,
                placa,
                otvor,
                self._materijal_dela("Vertikala")[1],
            )
            if novi is not None:
                self._upisi_razmake_u_polja(novi, 0)
            return
        try:
            slobodno = self._slobodno_vertikala()
        except ValueError:
            return
        if slobodno < 0:
            slobodno = 0
        novi = raspodeli_razmake(
            [polje.value() for polje in self._razmaci],
            self._automatika_za(self._razmak_auto, self._tab_v, indeks, placa),
            slobodno,
            indeks,
        )
        self._upisi_razmake_u_polja(novi, slobodno)

    def _postavi_kvacice(self, automatski):
        self._razmaci_miruju = True
        try:
            for kvacica, ukljucen in zip(self._razmak_auto, automatski or []):
                kvacica.setChecked(bool(ukljucen))
            if self._razmak_auto and not any(kvacica.isChecked() for kvacica in self._razmak_auto):
                self._razmak_auto[-1].setChecked(True)
        finally:
            self._razmaci_miruju = False
        self._osvezi_unos_razmaka()

    def _osvezi_unos_razmaka(self):
        for polje, kvacica in zip(self._razmaci, self._razmak_auto):
            polje.setEnabled(not kvacica.isChecked())

    def _upisi_razmake_u_polja(self, vrednosti, slobodno):
        self._razmaci_miruju = True
        try:
            if self._vertikale_u_poljima():
                try:
                    otvor = self._otvor_v()
                except ValueError:
                    otvor = slobodno
                debljina = self._materijal_dela("Vertikala")[1]
                for indeks, (polje, vrednost) in enumerate(zip(self._razmaci, vrednosti)):
                    vrh = self._vrh_za(self._tab_v, indeks, otvor, debljina)
                    polje.setRange(0, vrh)
                    polje.setValue(max(0, min(vrh, int(round(vrednost)))))
                return
            vrh = max(0, int(round(float(slobodno))))
            for polje, vrednost in zip(self._razmaci, vrednosti):
                polje.setRange(0, vrh)
                polje.setValue(max(0, min(vrh, int(round(vrednost)))))
        finally:
            self._razmaci_miruju = False

    def _vrednosti_razmaka(self):
        return [polje.value() for polje in self._razmaci]

    def _vrednosti_automatike(self):
        stanje = [kvacica.isChecked() for kvacica in self._razmak_auto]
        if stanje and not any(stanje):
            stanje[-1] = True
        return stanje

    def _spin(self, vrednost, minimum=1):
        spin = QtWidgets.QSpinBox()
        spin.setRange(int(minimum), 10000)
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

    def _spisak(self, naziv):
        materijali = list(self._materijali)
        natpis = self._podrazumevani(naziv)
        if natpis and all(_natpis_materijala(materijal) != natpis for materijal in materijali):
            for materijal in self._katalog:
                if isinstance(materijal, dict) and _natpis_materijala(materijal) == natpis:
                    materijali.append(materijal)
                    break
        if naziv == "Leđa":
            tip = self._ledja()
            materijali = [materijal for materijal in materijali if dozvoljen_materijal_ledja(tip, materijal)]
        return materijali

    def _napuni(self, combo, naziv, zeljeni=""):
        zeljeni = (zeljeni or self._podrazumevani(naziv) or "").strip()
        combo.blockSignals(True)
        combo.clear()
        for materijal in self._spisak(naziv):
            combo.addItem(_natpis_materijala(materijal), materijal)
        indeks = combo.findText(zeljeni) if zeljeni else -1
        if indeks < 0:
            podrazumevani = self._podrazumevani(naziv)
            indeks = combo.findText(podrazumevani) if podrazumevani else -1
        combo.setCurrentIndex(indeks if indeks >= 0 else (0 if combo.count() else -1))
        combo.blockSignals(False)

    def _osvezi_materijal_ledja(self):
        combo = self._redovi["Leđa"][0]
        self._napuni(combo, "Leđa", combo.currentText())
        self._osvezi_okret("Leđa")

    def _combo(self, naziv):
        combo = QtWidgets.QComboBox()
        combo.setMinimumWidth(240)
        self._napuni(combo, naziv)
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
            if naziv == "Vertikala":
                deo = self._vertikale_delovi()[0]
            elif naziv == "Horizontala":
                deo = self._horizontale_delovi()[0]
            else:
                ploce = self._izracunaj()
                deo = next(stavka for stavka in ploce if stavka.naziv == naziv)
            materijal, _debljina, okret = self._materijal_dela(naziv)
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(self, "Korpus", str(greska))
            return
        kljuc = self._kljuc_kanta(naziv)
        if kljuc not in self._kant_potvrdjen:
            self._kantovi[kljuc] = self._stanje_kanta(naziv)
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
            cilj = "vertikalu" if naziv == "Vertikala" else naziv.lower()
            raise ValueError(f"Izaberi materijal za {cilj}.")
        try:
            debljina = float(materijal.get("thickness") or 0)
        except (TypeError, ValueError):
            debljina = 0
        if debljina <= 0:
            raise ValueError(f"{naziv} nema debljinu materijala.")
        if naziv == "Leđa" and not dozvoljen_materijal_ledja(self._ledja(), materijal):
            if self._ledja() == "uvucena":
                raise ValueError("Uvučena leđa ne mogu biti HDF.")
            raise ValueError("Ufalcovana leđa ne mogu biti univer.")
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
            "vertikala": self._vertikala_unos(ime),
            "horizontala": self._horizontala_unos(ime),
            "redosled": "horizontale" if self._prvo == "horizontale" else "vertikale",
        }

    def _mere(self):
        debljine = {naziv: self._materijal_dela(naziv)[1] for naziv in _DELOVI}
        ledja = self._ledja()
        dodatno = argumenti_falca(self._falc()) if ledja == "ufalcovana" else {}
        return debljine, ledja, dodatno

    def _vertikale_delovi(self, puna=False):
        debljine, ledja, dodatno = self._mere()
        _materijal, debljina, _okret = self._materijal_dela("Vertikala")
        if not puna and self._vertikale_u_poljima():
            uzorak = vertikale(
                self._vrsta(),
                ledja,
                self.sirina.value(),
                self.dubina.value(),
                self.visina.value(),
                debljine["Donja ploča"],
                debljine["Gornja ploča"],
                debljine["Leva stranica"],
                debljine["Desna stranica"],
                debljine["Leđa"],
                debljina,
                1,
                self.prednje.value(),
                self.zadnje.value(),
                ["uzorak"],
                **dodatno,
            )
            police = self._horizontale_delovi(puna=True)
            x0, x1, z0, z1 = unutrasnjost(
                self._vrsta(),
                ledja,
                self.sirina.value(),
                self.dubina.value(),
                self.visina.value(),
                debljine["Donja ploča"],
                debljine["Gornja ploča"],
                debljine["Leva stranica"],
                debljine["Desna stranica"],
                debljine["Leđa"],
                **dodatno,
            )
            praznine = polja_izmedju(z0, [(deo.z, deo.debljina) for deo in police], z1)
            izbor = proveri_polja(self._izabrana_polja(self._tab_v), len(praznine))
            kolicine = self._kolicine(self._tab_v)
            razmaci = razmaci_po_plocama(self._vrednosti_razmaka(), kolicine)
            if any(deo is None for deo in razmaci):
                razmaci = None
            nazivi = [polje.text().strip() or "Vertikala" for polje in self._nazivi]
            return komadi_po_poljima(uzorak[0], nazivi, kolicine, izbor, praznine, x0, x1, "x", razmaci)
        imena = self._imena_v()
        return vertikale(
            self._vrsta(),
            ledja,
            self.sirina.value(),
            self.dubina.value(),
            self.visina.value(),
            debljine["Donja ploča"],
            debljine["Gornja ploča"],
            debljine["Leva stranica"],
            debljine["Desna stranica"],
            debljine["Leđa"],
            debljina,
            len(imena),
            self.prednje.value(),
            self.zadnje.value(),
            imena or None,
            razmaci=self._vrednosti_razmaka(),
            **dodatno,
        )

    def _horizontale_delovi(self, puna=False):
        debljine, ledja, dodatno = self._mere()
        _materijal, debljina, _okret = self._materijal_dela("Horizontala")
        if not puna and self._horizontale_u_poljima():
            uzorak = horizontale(
                self._vrsta(),
                ledja,
                self.sirina.value(),
                self.dubina.value(),
                self.visina.value(),
                debljine["Donja ploča"],
                debljine["Gornja ploča"],
                debljine["Leva stranica"],
                debljine["Desna stranica"],
                debljine["Leđa"],
                debljina,
                1,
                self.prednje_h.value(),
                self.zadnje_h.value(),
                ["uzorak"],
                **dodatno,
            )
            uspravne = self._vertikale_delovi(puna=True)
            x0, x1, z0, z1 = unutrasnjost(
                self._vrsta(),
                ledja,
                self.sirina.value(),
                self.dubina.value(),
                self.visina.value(),
                debljine["Donja ploča"],
                debljine["Gornja ploča"],
                debljine["Leva stranica"],
                debljine["Desna stranica"],
                debljine["Leđa"],
                **dodatno,
            )
            praznine = polja_izmedju(x0, [(deo.x, deo.debljina) for deo in uspravne], x1)
            izbor = proveri_polja(self._izabrana_polja(self._tab_h), len(praznine))
            kolicine = self._kolicine(self._tab_h)
            razmaci = razmaci_po_plocama(self._vrednosti_h(), kolicine)
            if any(deo is None for deo in razmaci):
                razmaci = None
            nazivi = [polje.text().strip() or "Horizontala" for polje in self._h_nazivi]
            return komadi_po_poljima(uzorak[0], nazivi, kolicine, izbor, praznine, z0, z1, "z", razmaci)
        imena = self._imena_h()
        return horizontale(
            self._vrsta(),
            ledja,
            self.sirina.value(),
            self.dubina.value(),
            self.visina.value(),
            debljine["Donja ploča"],
            debljine["Gornja ploča"],
            debljine["Leva stranica"],
            debljine["Desna stranica"],
            debljine["Leđa"],
            debljina,
            len(imena),
            self.prednje_h.value(),
            self.zadnje_h.value(),
            imena or None,
            razmaci=self._vrednosti_h(),
            **dodatno,
        )

    def _vrednosti_h(self):
        return [polje.value() for polje in self._h_razmaci]

    def _vertikala_unos(self, ime):
        if self.broj_vertikala.value() < 1:
            return None
        nazivi = [polje.text().strip() for polje in self._nazivi]
        if any(not naziv for naziv in nazivi) or len(nazivi) != self.broj_vertikala.value():
            raise ValueError("Upiši naziv vertikale.")
        if len(set(nazivi)) != len(nazivi):
            raise ValueError("Nazivi vertikala moraju biti različiti.")
        tudji = {polje.text().strip() for polje in self._h_nazivi} if self.broj_horizontala.value() else set()
        for naziv in nazivi:
            if naziv == ime or naziv in self._zauzeta or naziv in tudji or uloga_iz_natpisa(naziv):
                raise ValueError(f"Ime {naziv} je zauzeto.")
        polja = []
        if self._vertikale_u_poljima():
            polja = proveri_polja(self._izabrana_polja(self._tab_v), self._fizicki_h() + 1)
        materijal, debljina, okret, ivice, materijali = self._deo("Vertikala")
        self._vertikale_delovi()
        return {
            "nazivi": nazivi,
            "kolicine": self._kolicine(self._tab_v),
            "broj": len(nazivi),
            "prednje": self.prednje.value(),
            "zadnje": self.zadnje.value(),
            "razmaci": self._vrednosti_razmaka(),
            "automatski": self._vrednosti_automatike(),
            "polja": polja,
            "materijal": materijal,
            "debljina": debljina,
            "okret": okret,
            "ivice": ivice,
            "materijali": materijali,
        }

    def _horizontala_unos(self, ime):
        if self.broj_horizontala.value() < 1:
            return None
        nazivi = [polje.text().strip() for polje in self._h_nazivi]
        if any(not naziv for naziv in nazivi) or len(nazivi) != self.broj_horizontala.value():
            raise ValueError("Upiši naziv horizontale.")
        if len(set(nazivi)) != len(nazivi):
            raise ValueError("Nazivi horizontala moraju biti različiti.")
        tudji = {polje.text().strip() for polje in self._nazivi} if self.broj_vertikala.value() else set()
        for naziv in nazivi:
            if naziv == ime or naziv in self._zauzeta or naziv in tudji or uloga_iz_natpisa(naziv):
                raise ValueError(f"Ime {naziv} je zauzeto.")
        polja = []
        if self._horizontale_u_poljima():
            polja = proveri_polja(self._izabrana_polja(self._tab_h), self._fizicki_v() + 1)
        materijal, debljina, okret, ivice, materijali = self._deo("Horizontala")
        self._horizontale_delovi()
        return {
            "nazivi": nazivi,
            "kolicine": self._kolicine(self._tab_h),
            "broj": len(nazivi),
            "prednje": self.prednje_h.value(),
            "zadnje": self.zadnje_h.value(),
            "razmaci": self._vrednosti_h(),
            "automatski": self._automatika_h(),
            "polja": polja,
            "materijal": materijal,
            "debljina": debljina,
            "okret": okret,
            "ivice": ivice,
            "materijali": materijali,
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
