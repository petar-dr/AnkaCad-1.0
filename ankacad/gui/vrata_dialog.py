from ankacad import CACHE_PATH, DATA_DIR
from ankacad.core.kant import ucitaj as ucitaj_kant
from ankacad.core.materials import ucitaj as ucitaj_materijale
from ankacad.core.panel import dozvoljeni_kant_materijali
from ankacad.core.vrata import (
    PODRAZUMEVANA_DUBINA_SARKE,
    PODRAZUMEVANA_IVICA_SARKE,
    PODRAZUMEVANI_BROJ_SARKI,
    PODRAZUMEVANI_PRECNIK_SARKE,
    PODRAZUMEVANI_RAZMAK,
    PODRAZUMEVANI_ZAZOR_UPADAJUCA,
    PODRAZUMEVANO_OD_IVICE_SARKE,
    SMER_DESNA,
    SMER_LEVA,
    TIP_PREKLOP,
    TIP_UPADAJUCA,
    materijali_vrata,
    mere_vrata,
    podrazumevani_razmaci_sarki,
    proveri_korpuse,
    proveri_sarke,
    razmaci_sarki,
    spojeni_gabarit,
    spojeni_otvor,
    staje_u_dubinu,
)
from ankacad.gui.panel_dialog import _natpis_materijala, _projekat_dokumenta, oznaci_materijal
from ankacad.objects.vrata import gabarit_za_vrata, korpusi, otvor_korpusa
from ankacad.qt import QtCore, QtGui, QtWidgets, samo_zatvori

import os

KANT_PATH = os.path.join(DATA_DIR, "kant.json")
_IVICE = ("K1", "K2", "K3", "K4")


def _qt(ime, grupa):
    try:
        return getattr(QtCore.Qt, ime)
    except Exception:
        return getattr(getattr(QtCore.Qt, grupa), ime)


class PrikazSarki(QtWidgets.QWidget):
    """Crtež vrata sa rupama šarki i razmacima od osa."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(260, 340)
        self._podaci = None
        self._greska = ""

    def postavi(self, podaci, greska=""):
        self._podaci = podaci
        self._greska = greska or ""
        self.update()

    def paintEvent(self, _event):
        slikar = QtGui.QPainter(self)
        slikar.setRenderHint(QtGui.QPainter.Antialiasing)
        slikar.fillRect(self.rect(), QtGui.QColor(250, 250, 248))
        if self._greska or not self._podaci:
            slikar.setPen(QtGui.QColor(120, 40, 40))
            slikar.drawText(self.rect().adjusted(12, 12, -12, -12), _qt("AlignLeft", "AlignmentFlag") | _qt("TextWordWrap", "TextFlag"), self._greska)
            return
        podaci = self._podaci
        visina = float(podaci["visina"])
        sirina = float(podaci["sirina"])
        if visina <= 0 or sirina <= 0:
            return
        margina_gore = 28
        margina_dole = 28
        margina_levo = 78
        margina_desno = 78
        dostupna_v = max(40, self.height() - margina_gore - margina_dole)
        dostupna_s = max(40, self.width() - margina_levo - margina_desno)
        razmera = min(dostupna_s / sirina, dostupna_v / visina)
        vrata_s = sirina * razmera
        vrata_v = visina * razmera
        x0 = margina_levo + (dostupna_s - vrata_s) / 2.0
        y0 = margina_gore + (dostupna_v - vrata_v) / 2.0
        slikar.setPen(QtGui.QPen(QtGui.QColor(40, 40, 40), 1.5))
        slikar.setBrush(QtGui.QColor(232, 226, 214))
        slikar.drawRect(QtCore.QRectF(x0, y0, vrata_s, vrata_v))

        def y_ose(z):
            return y0 + (visina - float(z)) * razmera

        desna = str(podaci.get("smer") or "") == "desna"
        precnik = float(podaci["precnik"])
        ivica = float(podaci["ivica"])
        centar_x = (sirina - ivica - precnik / 2.0) if desna else (ivica + precnik / 2.0)
        cx = x0 + centar_x * razmera
        poluprecnik = max(3.0, precnik / 2.0 * razmera)
        slikar.setBrush(QtGui.QColor(255, 255, 255))
        slikar.setPen(QtGui.QPen(QtGui.QColor(30, 30, 30), 1.2))
        ose_y = [y_ose(z) for z in podaci["polozaji"]]
        for indeks, cy in enumerate(ose_y):
            slikar.drawEllipse(QtCore.QPointF(cx, cy), poluprecnik, poluprecnik)
            slikar.drawLine(QtCore.QPointF(cx - 4, cy), QtCore.QPointF(cx + 4, cy))
            slikar.drawLine(QtCore.QPointF(cx, cy - 4), QtCore.QPointF(cx, cy + 4))
            broj = len(ose_y) - indeks
            slikar.drawText(
                QtCore.QRectF(cx + poluprecnik + 3, cy - 8, 18, 16),
                _qt("AlignLeft", "AlignmentFlag") | _qt("AlignVCenter", "AlignmentFlag"),
                str(broj),
            )

        kota_x = x0 + vrata_s + 18 if not desna else x0 - 18
        smer_teksta = 1 if not desna else -1
        self._kota(slikar, kota_x, y0, ose_y[-1], "%s mm" % int(round(podaci["gore"])), smer_teksta)
        for indeks, razmak in enumerate(podaci["razmaci"]):
            self._kota(
                slikar,
                kota_x,
                ose_y[indeks + 1],
                ose_y[indeks],
                "%s mm" % int(round(razmak)),
                smer_teksta,
            )
        self._kota(slikar, kota_x, ose_y[0], y0 + vrata_v, "%s mm" % int(round(podaci["dole"])), smer_teksta)

    def _kota(self, slikar, x, y1, y2, tekst, smer_teksta):
        gore = min(y1, y2)
        dole = max(y1, y2)
        slikar.setPen(QtGui.QPen(QtGui.QColor(20, 70, 120), 1))
        slikar.drawLine(QtCore.QPointF(x, gore), QtCore.QPointF(x, dole))
        slikar.drawLine(QtCore.QPointF(x - 4, gore), QtCore.QPointF(x + 4, gore))
        slikar.drawLine(QtCore.QPointF(x - 4, dole), QtCore.QPointF(x + 4, dole))
        slikar.drawText(
            QtCore.QRectF(x + (6 if smer_teksta > 0 else -62), (gore + dole) / 2.0 - 8, 56, 16),
            _qt("AlignCenter", "AlignmentFlag"),
            tekst,
        )


class VrataDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None, doc=None, izabrani=None, pocetno=None):
        super().__init__(parent)
        self.setWindowTitle("Vrata")
        samo_zatvori(self)
        self.setMinimumWidth(760)
        self.resize(820, 640)
        self._doc = doc
        self._projekat = _projekat_dokumenta()
        self._katalog = ucitaj_materijale(CACHE_PATH).get("materijali") or []
        self._materijali = materijali_vrata(self._katalog, self._projekat)
        self._korpusi = []
        self._razmaci_sarki = []
        self._razmak_sarki_auto = []
        self._razmak_sarki_natpisi = []
        self._razmaci_sarki_miruju = False
        self._razmaci_sarki_reset = True
        self._sacuvani_razmaci = None
        self._sacuvana_automatika = None
        for part in korpusi(doc):
            try:
                gabarit = gabarit_za_vrata(part)
                otvor = otvor_korpusa(part)
            except ValueError:
                continue
            self._korpusi.append((part, gabarit, otvor))

        spolja = QtWidgets.QVBoxLayout(self)
        glavni = QtWidgets.QHBoxLayout()
        self.meni = QtWidgets.QListWidget()
        self.meni.setFixedWidth(120)
        self.meni.addItem("Osnovno")
        self.meni.addItem("Šarke")
        self.meni.setCurrentRow(0)
        self.strane = QtWidgets.QStackedWidget()
        osnovno = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(osnovno)
        ime_red = QtWidgets.QFormLayout()
        self.naziv = QtWidgets.QLineEdit()
        ime_red.addRow("Naziv:", self.naziv)
        layout.addLayout(ime_red)
        tip_red = QtWidgets.QWidget()
        tip_raspored = QtWidgets.QHBoxLayout(tip_red)
        tip_raspored.setContentsMargins(0, 0, 0, 0)
        tip_raspored.addWidget(QtWidgets.QLabel("Tip naleganja:"))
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
        smer_red = QtWidgets.QWidget()
        smer_raspored = QtWidgets.QHBoxLayout(smer_red)
        smer_raspored.setContentsMargins(0, 0, 0, 0)
        smer_raspored.addWidget(QtWidgets.QLabel("Smer otvaranja:"))
        self.leva = QtWidgets.QRadioButton("Leva")
        self.desna = QtWidgets.QRadioButton("Desna")
        self.leva.setChecked(True)
        self._smer_grupe = QtWidgets.QButtonGroup(self)
        self._smer_grupe.addButton(self.leva)
        self._smer_grupe.addButton(self.desna)
        smer_raspored.addWidget(self.leva)
        smer_raspored.addWidget(self.desna)
        smer_raspored.addStretch(1)
        layout.addWidget(smer_red)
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
        layout.addStretch(1)
        self.strane.addWidget(osnovno)
        self.strane.addWidget(self._strana_sarki())
        self.meni.currentRowChanged.connect(self.strane.setCurrentIndex)
        glavni.addWidget(self.meni)
        glavni.addWidget(self.strane, 1)
        spolja.addLayout(glavni, 1)
        self._osvezi_kant_materijale()
        if pocetno:
            self._primeni_pocetno(pocetno)
        else:
            from ankacad.core.vrata import sledeca_oznaka

            imena = []
            for obj in getattr(doc, "Objects", []) or []:
                imena.append(str(getattr(obj, "Label", "") or ""))
                imena.append(str(getattr(obj, "NameSr", "") or ""))
            self.naziv.setText(sledeca_oznaka(imena))
            self._osvezi_mere()
        self.upadajuca.toggled.connect(self._tip_promenjen)
        self.preklop.toggled.connect(self._tip_promenjen)
        self.leva.toggled.connect(self._osvezi_mere)
        self.desna.toggled.connect(self._osvezi_mere)

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self._prihvati)
        dugmad.rejected.connect(self.reject)
        spolja.addWidget(dugmad)

    def _strana_sarki(self):
        strana = QtWidgets.QWidget()
        red = QtWidgets.QHBoxLayout(strana)
        levo = QtWidgets.QWidget()
        raspored = QtWidgets.QVBoxLayout(levo)
        raspored.setContentsMargins(0, 0, 0, 0)
        forma = QtWidgets.QFormLayout()
        self.broj_sarki = QtWidgets.QSpinBox()
        self.broj_sarki.setRange(2, 10)
        self.broj_sarki.setValue(PODRAZUMEVANI_BROJ_SARKI)
        self.precnik_sarke = self._spin_sarke(PODRAZUMEVANI_PRECNIK_SARKE, 1, 80)
        self.dubina_sarke = self._spin_sarke(PODRAZUMEVANA_DUBINA_SARKE, 1, 40)
        self.ivica_sarke = self._spin_sarke(PODRAZUMEVANA_IVICA_SARKE, 0, 80)
        forma.addRow("Broj šarki:", self.broj_sarki)
        raspored.addLayout(forma)
        dimenzije = QtWidgets.QGroupBox("Dimenzije rupe šarke")
        dim_forma = QtWidgets.QFormLayout(dimenzije)
        dim_forma.addRow("Diametar:", self.precnik_sarke)
        dim_forma.addRow("Dubina rupe šarke:", self.dubina_sarke)
        dim_forma.addRow("Razdaljina od ivice:", self.ivica_sarke)
        raspored.addWidget(dimenzije)
        raspored.addWidget(self._rastojanja_sarki())
        raspored.addStretch(1)
        self.prikaz_sarki = PrikazSarki()
        red.addWidget(levo)
        red.addWidget(self.prikaz_sarki, 1)
        self.broj_sarki.valueChanged.connect(self._broj_sarki_promenjen)
        for polje in (self.precnik_sarke, self.dubina_sarke, self.ivica_sarke):
            polje.valueChanged.connect(self._osvezi_mere)
        return strana

    def _rastojanja_sarki(self):
        grupa = QtWidgets.QGroupBox("Rastojanja")
        raspored = QtWidgets.QVBoxLayout(grupa)
        napomena = QtWidgets.QLabel("Uključeno se računa, isključeno se upisuje. Bar jedno ostaje uključeno.")
        napomena.setWordWrap(True)
        raspored.addWidget(napomena)
        self._razmak_sarki_forma = QtWidgets.QFormLayout()
        self._razmak_sarki_forma.setContentsMargins(0, 0, 0, 0)
        raspored.addLayout(self._razmak_sarki_forma)
        reset = QtWidgets.QPushButton("Reset rastojanja")
        reset.setToolTip("Vraća 100 mm gore i dole, a ostala rastojanja deli jednako")
        reset.clicked.connect(self._resetuj_razmake_sarki)
        raspored.addWidget(reset)
        return grupa

    def _broj_sarki_promenjen(self, _broj=None):
        self._razmaci_sarki_reset = True
        self._sacuvani_razmaci = None
        self._osvezi_mere()

    def _resetuj_razmake_sarki(self):
        self._razmaci_sarki_reset = True
        self._sacuvani_razmaci = None
        self._osvezi_mere()

    def _namesti_razmake_sarki(self, broj):
        cilj = int(broj) + 1
        if len(self._razmaci_sarki) == cilj:
            return
        while self._razmak_sarki_forma.rowCount():
            self._razmak_sarki_forma.removeRow(0)
        self._razmaci_sarki = []
        self._razmak_sarki_auto = []
        self._razmak_sarki_natpisi = []
        for indeks in range(cilj):
            natpis = QtWidgets.QLabel()
            kvacica = QtWidgets.QCheckBox()
            kvacica.setToolTip("Uključeno se računa, isključeno se upisuje")
            kvacica.toggled.connect(lambda ukljucen, i=indeks: self._auto_razmak_sarki(i, ukljucen))
            oznaka = QtWidgets.QWidget()
            red = QtWidgets.QHBoxLayout(oznaka)
            red.setContentsMargins(0, 0, 0, 0)
            red.addWidget(kvacica)
            red.addWidget(natpis)
            polje = self._spin_sarke(0, 0, 4000)
            polje.valueChanged.connect(lambda _vrednost, i=indeks: self._razmak_sarki_upisan(i))
            self._razmaci_sarki.append(polje)
            self._razmak_sarki_auto.append(kvacica)
            self._razmak_sarki_natpisi.append(natpis)
            self._razmak_sarki_forma.addRow(oznaka, polje)
        self._osvezi_natpise_razmaka_sarki()

    def _osvezi_natpise_razmaka_sarki(self):
        poslednji = len(self._razmak_sarki_natpisi) - 1
        for indeks, natpis in enumerate(self._razmak_sarki_natpisi):
            if indeks == 0:
                natpis.setText("Od gornje ivice:")
            elif indeks == poslednji:
                natpis.setText("Od donje ivice:")
            else:
                natpis.setText("Između %s. i %s. šarke:" % (indeks, indeks + 1))

    def _podrazumevana_automatika_sarki(self, broj_razmaka):
        if broj_razmaka < 3:
            return [True] * broj_razmaka
        return [False] + [True] * (broj_razmaka - 2) + [False]

    def _upisi_razmake_sarki(self, vrednosti, automatski):
        self._razmaci_sarki_miruju = True
        try:
            for polje, kvacica, vrednost, ukljucen in zip(
                self._razmaci_sarki, self._razmak_sarki_auto, vrednosti, automatski
            ):
                kvacica.setChecked(bool(ukljucen))
                polje.setEnabled(not bool(ukljucen))
                polje.setValue(int(vrednost))
        finally:
            self._razmaci_sarki_miruju = False

    def _uklopi_razmake_sarki(self, visina):
        from ankacad.core.korpus import raspodeli_razmake

        broj = self.broj_sarki.value()
        self._namesti_razmake_sarki(broj)
        visina = int(round(float(visina)))
        if self._razmaci_sarki_reset or self._sacuvani_razmaci is not None:
            if self._sacuvani_razmaci and len(self._sacuvani_razmaci) == broj + 1:
                vrednosti = [int(round(float(v))) for v in self._sacuvani_razmaci]
                automatski = list(self._sacuvana_automatika or [])
                if len(automatski) != len(vrednosti):
                    automatski = self._podrazumevana_automatika_sarki(len(vrednosti))
            else:
                vrednosti = podrazumevani_razmaci_sarki(visina, broj)
                automatski = self._podrazumevana_automatika_sarki(len(vrednosti))
            self._sacuvani_razmaci = None
            self._sacuvana_automatika = None
            self._razmaci_sarki_reset = False
        else:
            vrednosti = [polje.value() for polje in self._razmaci_sarki]
            automatski = [kvacica.isChecked() for kvacica in self._razmak_sarki_auto]
        vrednosti = raspodeli_razmake(vrednosti, automatski, visina)
        self._upisi_razmake_sarki(vrednosti, automatski)
        return vrednosti

    def _auto_razmak_sarki(self, indeks, ukljucen):
        if self._razmaci_sarki_miruju:
            return
        if not ukljucen and not any(
            kvacica.isChecked() for i, kvacica in enumerate(self._razmak_sarki_auto) if i != indeks
        ):
            self._razmaci_sarki_miruju = True
            self._razmak_sarki_auto[indeks].setChecked(True)
            self._razmaci_sarki_miruju = False
            return
        self._osvezi_mere()

    def _razmak_sarki_upisan(self, indeks):
        if self._razmaci_sarki_miruju or not self._razmaci_sarki:
            return
        if indeks < len(self._razmak_sarki_auto) and self._razmak_sarki_auto[indeks].isChecked():
            return
        self._osvezi_mere()

    def _spin_sarke(self, vrednost, najmanje, najvise):
        spin = QtWidgets.QSpinBox()
        spin.setRange(najmanje, najvise)
        spin.setSuffix(" mm")
        spin.setValue(vrednost)
        return spin

    def _sarke(self):
        razmaci = [polje.value() for polje in self._razmaci_sarki]
        return {
            "broj": self.broj_sarki.value(),
            "precnik": self.precnik_sarke.value(),
            "dubina": self.dubina_sarke.value(),
            "ivica": self.ivica_sarke.value(),
            "gore": razmaci[0] if razmaci else PODRAZUMEVANO_OD_IVICE_SARKE,
            "dole": razmaci[-1] if razmaci else PODRAZUMEVANO_OD_IVICE_SARKE,
            "razmaci": razmaci,
            "automatski": [kvacica.isChecked() for kvacica in self._razmak_sarki_auto],
        }

    def _osvezi_sarke(self, mere):
        try:
            self._uklopi_razmake_sarki(mere["duzina"])
            sarke = self._sarke()
            polozaji = proveri_sarke(
                mere["sirina"],
                mere["duzina"],
                mere["debljina"],
                sarke["broj"],
                sarke["precnik"],
                sarke["dubina"],
                sarke["ivica"],
                sarke["razmaci"],
            )
        except ValueError as greska:
            self.prikaz_sarki.postavi(None, str(greska))
            return
        self.prikaz_sarki.postavi(
            {
                "sirina": mere["sirina"],
                "visina": mere["duzina"],
                "precnik": sarke["precnik"],
                "ivica": sarke["ivica"],
                "smer": self._smer(),
                "polozaji": polozaji,
                "gore": sarke["gore"],
                "dole": sarke["dole"],
                "razmaci": razmaci_sarki(polozaji),
            }
        )

    def _tip(self):
        return TIP_UPADAJUCA if self.upadajuca.isChecked() else TIP_PREKLOP

    def _smer(self):
        return SMER_DESNA if self.desna.isChecked() else SMER_LEVA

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
        self.naziv.setText(str(pocetno.get("ime") or ""))
        upadajuca = str(pocetno.get("tip") or TIP_PREKLOP) == TIP_UPADAJUCA
        self.upadajuca.setChecked(upadajuca)
        self.preklop.setChecked(not upadajuca)
        self._prikazi_razmak(not upadajuca)
        desna = str(pocetno.get("smer") or SMER_LEVA) == SMER_DESNA
        self.desna.setChecked(desna)
        self.leva.setChecked(not desna)
        oznaci_materijal(self.materijal, pocetno.get("materijal"))
        self._broj(self.razmak, pocetno.get("razmak", PODRAZUMEVANI_RAZMAK))
        sarke = pocetno.get("sarke") or {}
        self.broj_sarki.setValue(int(sarke.get("broj", PODRAZUMEVANI_BROJ_SARKI)))
        self._broj(self.precnik_sarke, sarke.get("precnik", PODRAZUMEVANI_PRECNIK_SARKE))
        self._broj(self.dubina_sarke, sarke.get("dubina", PODRAZUMEVANA_DUBINA_SARKE))
        self._broj(self.ivica_sarke, sarke.get("ivica", PODRAZUMEVANA_IVICA_SARKE))
        self._sacuvani_razmaci = list(sarke.get("razmaci") or [])
        self._sacuvana_automatika = list(sarke.get("automatski") or [])
        self._razmaci_sarki_reset = not self._sacuvani_razmaci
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
            self._osvezi_sarke(mere)
        except ValueError as greska:
            self.mere.setText(str(greska))
            self.prikaz_sarki.postavi(None, str(greska))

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
        self._uklopi_razmake_sarki(mere["duzina"])
        sarke = self._sarke()
        proveri_sarke(
            mere["sirina"],
            mere["duzina"],
            mere["debljina"],
            sarke["broj"],
            sarke["precnik"],
            sarke["dubina"],
            sarke["ivica"],
            sarke["razmaci"],
        )
        ime = self.naziv.text().strip()
        if not ime:
            raise ValueError("Upiši naziv vrata.")
        materijal = self.materijal.currentData()
        ivice = {kljuc: self._kant[kljuc].currentData() or "" for kljuc in _IVICE}
        materijali = {}
        for kljuc in _IVICE:
            materijali[kljuc] = self._kant_materijal[kljuc].currentText().strip() if ivice[kljuc] else ""
        return {
            "korpusi": [part for part, _gabarit, _otvor in izabrani],
            "ime": ime,
            "tip": tip,
            "smer": self._smer(),
            "sarke": sarke,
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
