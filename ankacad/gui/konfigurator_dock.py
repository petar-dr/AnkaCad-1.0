import os

import FreeCAD

from ankacad import CACHE_PATH, DATA_DIR
from ankacad.core.kant import rastavi, ucitaj as ucitaj_kant, zapis
from ankacad.core.materials import ucitaj as ucitaj_materijale
from ankacad.core.panel import dozvoljeni_kant_materijali
from ankacad.gui.panel_dialog import _ikona_okretanja, _natpis_materijala, _projekat_dokumenta
from ankacad.gui.project_dialog import _Kocka, _slika_materijala
from ankacad.objects.assembly import je_sklop
from ankacad.qt import QtCore, QtGui, QtWidgets

NASLOV = "Konfigurator"
_IVICE = ("K1", "K2", "K3", "K4")
_kutija = None
_posmatrac = None
_miruje = False
_zakazano = False


def _mm(vrednost):
    try:
        return float(FreeCAD.Units.Quantity(vrednost).getValueAs("mm"))
    except Exception:
        return float(vrednost or 0)


def _je_element(obj):
    if getattr(obj, "TypeId", "") != "PartDesign::Body":
        return False
    svojstva = getattr(obj, "PropertiesList", [])
    return "NameSr" in svojstva and "Length" in svojstva and "Width" in svojstva


def _elementi(doc):
    if doc is None:
        return []
    return [obj for obj in (getattr(doc, "Objects", []) or []) if _je_element(obj)]


def _sklop_od(obj):
    for roditelj in getattr(obj, "InList", []) or []:
        if je_sklop(roditelj):
            return roditelj
    kod = str(getattr(obj, "AssemblyCode", "") or "").strip()
    if not kod or getattr(obj, "Document", None) is None:
        return None
    for kandidat in obj.Document.Objects:
        if je_sklop(kandidat) and str(kandidat.Label or "").strip() == kod:
            return kandidat
    return None


def _clanovi(sklop, elementi):
    u_grupi = {obj.Name for obj in (getattr(sklop, "Group", []) or []) if _je_element(obj)}
    kod = str(getattr(sklop, "Label", "") or "").strip()
    return [
        obj
        for obj in elementi
        if obj.Name in u_grupi or (kod and str(getattr(obj, "AssemblyCode", "") or "").strip() == kod)
    ]


def _redosled(doc):
    """Sklop je glavna stavka, njegovi elementi idu u nju. Samostalni ostaju na vrhu."""
    elementi = _elementi(doc)
    vidjeni = set()
    red = []
    for obj in elementi:
        if obj.Name in vidjeni:
            continue
        sklop = _sklop_od(obj)
        if sklop is None:
            vidjeni.add(obj.Name)
            red.append(("element", obj, None))
            continue
        clanovi = []
        for clan in _clanovi(sklop, elementi):
            if clan.Name in vidjeni:
                continue
            vidjeni.add(clan.Name)
            clanovi.append(clan)
        if not clanovi:
            vidjeni.add(obj.Name)
            red.append(("element", obj, None))
            continue
        red.append(("sklop", sklop, clanovi))
    return red


def _kljuc(widget):
    if widget is None:
        return ""
    return str(widget.property("ankacadKljuc") or "")


def _otvori(kutija, kljuc):
    if not kljuc:
        return False
    for i in range(kutija.count()):
        if _kljuc(kutija.widget(i)) == kljuc:
            kutija.setCurrentIndex(i)
            return True
    return False


def _boja_temena():
    paleta = QtWidgets.QApplication.palette()
    try:
        return paleta.color(QtGui.QPalette.ButtonText)
    except Exception:
        return paleta.color(QtGui.QPalette.ColorRole.ButtonText)


def _uski_combo():
    combo = QtWidgets.QComboBox()
    combo.setMinimumContentsLength(8)
    try:
        combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
    except Exception:
        pass
    combo.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
    return combo


def _upisi(obj, polja):
    global _miruje
    doc = obj.Document
    _miruje = True
    doc.openTransaction("Element")
    try:
        for ime, vrednost in polja.items():
            setattr(obj, ime, vrednost)
        doc.recompute()
    except Exception:
        doc.abortTransaction()
        _miruje = False
        return
    doc.commitTransaction()
    _miruje = False
    try:
        from ankacad.objects.panel import je_element, primeni_izgled

        if je_element(obj):
            primeni_izgled(obj)
    except Exception:
        pass


class _ElementStrana(QtWidgets.QWidget):
    def __init__(self, obj, materijali, trake, parent=None):
        super().__init__(parent)
        self._doc = obj.Document.Name
        self._ime = obj.Name
        self._materijali = materijali
        self._po_natpisu = {}
        self._po_sifri = {}
        for materijal in materijali:
            self._po_natpisu[_natpis_materijala(materijal)] = materijal
            sifra = str(materijal.get("decor_code") or "").strip()
            if sifra and sifra not in self._po_sifri:
                self._po_sifri[sifra] = materijal
        self._trake = trake
        spolja = QtWidgets.QVBoxLayout(self)
        spolja.setContentsMargins(0, 0, 0, 0)
        spolja.setSpacing(4)
        forma = QtWidgets.QFormLayout()
        forma.setContentsMargins(8, 0, 8, 0)
        forma.setVerticalSpacing(6)
        forma.setRowWrapPolicy(QtWidgets.QFormLayout.WrapAllRows)
        forma.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        self.naziv = QtWidgets.QLineEdit(str(obj.Label or obj.NameSr or obj.Name))
        forma.addRow("Naziv:", self.naziv)
        self.duzina = self._spin(_mm(obj.Length))
        self.sirina = self._spin(_mm(obj.Width))
        forma.addRow("Dužina:", self.duzina)
        forma.addRow("Širina:", self.sirina)
        self.materijal = _uski_combo()
        self.materijal.addItem("(bez materijala)", None)
        for materijal in materijali:
            self.materijal.addItem(_natpis_materijala(materijal), materijal)
        self._oznaci_materijal(obj)
        self.kocka = _Kocka()
        self._osvezi_kocku()
        forma.addRow("Materijal:", self._red(self.materijal, self.kocka))
        self.okreni = QtWidgets.QPushButton("Okreni teksturu")
        self.okreni.setIcon(_ikona_okretanja(_boja_temena()))
        self.okreni.setIconSize(QtCore.QSize(18, 18))
        self.okreni.setLayoutDirection(QtCore.Qt.RightToLeft)
        self.okreni.setCursor(QtCore.Qt.PointingHandCursor)
        self.okreni.setSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed)
        red_okreta = QtWidgets.QWidget()
        raspored_okreta = QtWidgets.QHBoxLayout(red_okreta)
        raspored_okreta.setContentsMargins(0, 0, 0, 0)
        raspored_okreta.addWidget(self.okreni)
        raspored_okreta.addStretch(1)
        forma.addRow(red_okreta)
        spolja.addLayout(forma)
        kant_grupa = QtWidgets.QGroupBox("Kant trake")
        kant_forma = QtWidgets.QFormLayout(kant_grupa)
        kant_forma.setRowWrapPolicy(QtWidgets.QFormLayout.WrapAllRows)
        kant_forma.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        kant_forma.setContentsMargins(8, 8, 8, 8)
        kant_forma.setSpacing(6)
        spolja.addWidget(kant_grupa)
        spolja.addStretch(1)
        self._kant = {}
        self._kant_materijal = {}
        self._kant_kocka = {}
        for kljuc in _IVICE:
            traka = _uski_combo()
            traka.addItem("bez", "")
            for debljina in trake:
                traka.addItem(f"{debljina} mm", debljina)
            _sifra, debljina = rastavi(getattr(obj, f"Edge{kljuc}", ""))
            indeks = traka.findData(debljina)
            traka.setCurrentIndex(indeks if indeks >= 0 else 0)
            materijal = _uski_combo()
            kocka = _Kocka()
            self._kant[kljuc] = traka
            self._kant_materijal[kljuc] = materijal
            self._kant_kocka[kljuc] = kocka
            red = QtWidgets.QWidget()
            raspored = QtWidgets.QVBoxLayout(red)
            raspored.setContentsMargins(0, 0, 0, 0)
            raspored.addWidget(traka)
            raspored.addWidget(self._red(materijal, kocka))
            kant_forma.addRow(kljuc + ":", red)
            traka.currentIndexChanged.connect(lambda _i, k=kljuc: self._traka_promenjena(k))
            materijal.currentIndexChanged.connect(lambda _i, k=kljuc: self._kant_materijal_promenjen(k))
        self._osvezi_kant_materijale(obj)
        self.naziv.editingFinished.connect(self._naziv)
        self.duzina.editingFinished.connect(self._duzina)
        self.sirina.editingFinished.connect(self._sirina)
        self.okreni.clicked.connect(self._okreni_teksturu)
        self.materijal.currentIndexChanged.connect(self._osvezi_kocku)
        self.materijal.currentIndexChanged.connect(self._materijal_promenjen)

    def _red(self, combo, kocka):
        red = QtWidgets.QWidget()
        raspored = QtWidgets.QHBoxLayout(red)
        raspored.setContentsMargins(0, 0, 0, 0)
        raspored.addWidget(combo, 1)
        raspored.addWidget(kocka, 0, QtCore.Qt.AlignVCenter)
        return red

    def _osvezi_kocku(self, _indeks=None):
        self.kocka.postavi(_slika_materijala(self.materijal.currentData()))

    def _materijal_iz_natpisa(self, natpis):
        natpis = str(natpis or "").strip()
        if natpis in self._po_natpisu:
            return self._po_natpisu[natpis]
        sifra = natpis.split()[0] if natpis else ""
        return self._po_sifri.get(sifra)

    def _osvezi_kocku_kanta(self, kljuc):
        natpis = self._kant_materijal[kljuc].currentText()
        self._kant_kocka[kljuc].postavi(_slika_materijala(self._materijal_iz_natpisa(natpis)))

    def _spin(self, vrednost):
        spin = QtWidgets.QDoubleSpinBox()
        spin.setRange(1, 10000)
        spin.setDecimals(1)
        spin.setSuffix(" mm")
        spin.setValue(vrednost)
        return spin

    def _objekat(self):
        try:
            doc = FreeCAD.getDocument(self._doc)
        except Exception:
            return None
        if doc is None:
            return None
        return doc.getObject(self._ime)

    def _oznaci_materijal(self, obj):
        for i in range(self.materijal.count()):
            materijal = self.materijal.itemData(i)
            if not isinstance(materijal, dict):
                continue
            if materijal.get("id") and materijal.get("id") == str(obj.MaterialId or ""):
                self.materijal.setCurrentIndex(i)
                return
            if materijal.get("decor_code") == str(obj.MaterialCode or "") and materijal.get("name") == str(obj.MaterialName or ""):
                self.materijal.setCurrentIndex(i)
                return

    def _natpis(self):
        materijal = self.materijal.currentData()
        if isinstance(materijal, dict):
            return _natpis_materijala(materijal)
        return ""

    def _osvezi_kant_materijale(self, obj):
        dozvoljeni = dozvoljeni_kant_materijali(self._natpis(), _projekat_dokumenta())
        for kljuc in _IVICE:
            combo = self._kant_materijal[kljuc]
            cilj = self._natpis()
            sifra, _traka = rastavi(getattr(obj, f"Edge{kljuc}", ""))
            if sifra:
                for natpis in dozvoljeni:
                    tekst = str(natpis or "").strip()
                    if tekst == sifra or tekst.startswith(sifra + " "):
                        cilj = natpis
                        break
            combo.blockSignals(True)
            combo.clear()
            for natpis in dozvoljeni:
                combo.addItem(natpis, natpis)
            indeks = combo.findText(cilj) if cilj else -1
            combo.setCurrentIndex(indeks if indeks >= 0 else (0 if combo.count() else -1))
            combo.blockSignals(False)
            vidljiv = bool(self._kant[kljuc].currentData() or "")
            combo.setVisible(vidljiv)
            self._kant_kocka[kljuc].setVisible(vidljiv)
            self._osvezi_kocku_kanta(kljuc)

    def _zapis_ivice(self, obj, traka, sifra):
        if not traka:
            return ""
        if not str(sifra or "").strip():
            sifra = self._natpis()
        return zapis(sifra, _mm(obj.Thickness), traka)

    def _kutija_alata(self):
        roditelj = self.parent()
        while roditelj is not None:
            if isinstance(roditelj, QtWidgets.QToolBox):
                return roditelj
            roditelj = roditelj.parent()
        return None

    def _naziv(self):
        obj = self._objekat()
        if obj is None:
            return
        naziv = self.naziv.text().strip()
        if not naziv:
            self.naziv.setText(str(obj.Label or obj.NameSr or obj.Name))
            return
        _upisi(obj, {"NameSr": naziv, "Label": naziv})
        kutija = self._kutija_alata()
        if kutija is None:
            return
        indeks = kutija.indexOf(self)
        if indeks >= 0:
            kutija.setItemText(indeks, naziv)

    def _duzina(self):
        obj = self._objekat()
        if obj is not None:
            _upisi(obj, {"Length": self.duzina.value()})

    def _sirina(self):
        obj = self._objekat()
        if obj is not None:
            _upisi(obj, {"Width": self.sirina.value()})

    def _okreni_teksturu(self):
        obj = self._objekat()
        if obj is None:
            return
        from ankacad.objects.panel import osiguraj_svojstva

        osiguraj_svojstva(obj)
        okret = int(getattr(obj, "TextureTurn", 0) or 0)
        _upisi(obj, {"TextureTurn": (okret + 1) % 2})

    def _materijal_promenjen(self, _indeks=None):
        obj = self._objekat()
        if obj is None:
            return
        materijal = self.materijal.currentData()
        if not isinstance(materijal, dict):
            return
        stara = str(obj.MaterialCode or "")
        try:
            debljina = float(materijal.get("thickness") or 0)
        except (TypeError, ValueError):
            debljina = 0
        nova = str(materijal.get("decor_code") or "")
        polja = {
            "MaterialId": str(materijal.get("id") or ""),
            "MaterialCode": nova,
            "MaterialName": str(materijal.get("name") or ""),
            "MaterialMaker": str(materijal.get("manufacturer") or ""),
        }
        if debljina > 0:
            polja["Thickness"] = debljina
        debljina_ploce = debljina if debljina > 0 else _mm(obj.Thickness)
        for kljuc in _IVICE:
            sifra, traka = rastavi(getattr(obj, f"Edge{kljuc}", ""))
            if not traka:
                continue
            if not sifra or sifra == stara:
                sifra = nova
            polja[f"Edge{kljuc}"] = zapis(sifra, debljina_ploce, traka)
        _upisi(obj, polja)
        self._osvezi_kant_materijale(obj)

    def _traka_promenjena(self, kljuc):
        obj = self._objekat()
        if obj is None:
            return
        traka = self._kant[kljuc].currentData() or ""
        sifra = self._kant_materijal[kljuc].currentText() if traka else ""
        _upisi(obj, {f"Edge{kljuc}": self._zapis_ivice(obj, traka, sifra)})
        self._osvezi_kant_materijale(self._objekat() or obj)

    def _kant_materijal_promenjen(self, kljuc):
        obj = self._objekat()
        if obj is None or not (self._kant[kljuc].currentData() or ""):
            return
        _upisi(obj, {f"Edge{kljuc}": self._zapis_ivice(obj, self._kant[kljuc].currentData() or "", self._kant_materijal[kljuc].currentText())})
        self._osvezi_kocku_kanta(kljuc)


class _SklopStrana(QtWidgets.QWidget):
    def __init__(self, clanovi, materijali, trake, parent=None):
        super().__init__(parent)
        raspored = QtWidgets.QVBoxLayout(self)
        raspored.setContentsMargins(8, 4, 0, 0)
        raspored.setSpacing(0)
        self.kutija = QtWidgets.QToolBox()
        raspored.addWidget(self.kutija)
        for obj in clanovi:
            strana = _ElementStrana(obj, materijali, trake)
            strana.setProperty("ankacadKljuc", obj.Name)
            self.kutija.addItem(strana, str(obj.Label or obj.NameSr or obj.Name))


def _zapamti(kutija):
    otvoren = ""
    indeks = kutija.currentIndex()
    if indeks >= 0:
        otvoren = _kljuc(kutija.widget(indeks))
    unutra = {}
    for i in range(kutija.count()):
        strana = kutija.widget(i)
        ugnjezdjena = getattr(strana, "kutija", None)
        if ugnjezdjena is None or ugnjezdjena.currentIndex() < 0:
            continue
        kljuc = _kljuc(strana)
        if kljuc:
            unutra[kljuc] = _kljuc(ugnjezdjena.widget(ugnjezdjena.currentIndex()))
    return otvoren, unutra


def _isprazni(kutija):
    while kutija.count():
        stranica = kutija.widget(0)
        kutija.removeItem(0)
        if stranica is not None:
            stranica.setParent(None)
            stranica.deleteLater()


def osvezi():
    if _miruje or _kutija is None:
        return
    kutija = _kutija
    otvoren, unutra = _zapamti(kutija)
    _isprazni(kutija)
    doc = FreeCAD.ActiveDocument
    red = _redosled(doc)
    if not red:
        kutija.addItem(QtWidgets.QWidget(), "Nema elemenata")
        return
    materijali = ucitaj_materijale(CACHE_PATH).get("materijali") or []
    trake = ucitaj_kant(os.path.join(DATA_DIR, "kant.json")).get("trake") or []
    for vrsta, glavni, clanovi in red:
        if vrsta == "sklop":
            strana = _SklopStrana(clanovi, materijali, trake)
            strana.setProperty("ankacadKljuc", glavni.Name)
            kutija.addItem(strana, str(glavni.Label or glavni.Name))
            _otvori(strana.kutija, unutra.get(glavni.Name, ""))
            continue
        strana = _ElementStrana(glavni, materijali, trake)
        strana.setProperty("ankacadKljuc", glavni.Name)
        kutija.addItem(strana, str(glavni.Label or glavni.NameSr or glavni.Name))
    if _otvori(kutija, otvoren):
        return
    for i in range(kutija.count()):
        strana = kutija.widget(i)
        ugnjezdjena = getattr(strana, "kutija", None)
        if ugnjezdjena is not None and _otvori(ugnjezdjena, otvoren):
            kutija.setCurrentIndex(i)
            return
    kutija.setCurrentIndex(0)


def zakazi_osvezi():
    global _zakazano
    if _zakazano or _kutija is None:
        return
    _zakazano = True
    QtCore.QTimer.singleShot(0, _osvezi_kasnije)


def _osvezi_kasnije():
    global _zakazano
    _zakazano = False
    osvezi()


class _Posmatrac:
    def slotActivateDocument(self, _doc):
        zakazi_osvezi()

    def slotCreatedObject(self, obj):
        if _je_element(obj) or je_sklop(obj):
            zakazi_osvezi()

    def slotDeletedObject(self, _obj):
        zakazi_osvezi()


def napravi(parent=None):
    global _kutija, _posmatrac
    kutija = QtWidgets.QToolBox()
    _kutija = kutija
    omot = QtWidgets.QWidget()
    raspored = QtWidgets.QVBoxLayout(omot)
    raspored.setContentsMargins(8, 4, 8, 4)
    raspored.addWidget(kutija)
    skrol = QtWidgets.QScrollArea(parent)
    skrol.setWidgetResizable(True)
    skrol.setFrameShape(QtWidgets.QFrame.NoFrame)
    skrol.setWidget(omot)
    if _posmatrac is None:
        _posmatrac = _Posmatrac()
        FreeCAD.addDocumentObserver(_posmatrac)
    return skrol


def prikazi():
    osvezi()
