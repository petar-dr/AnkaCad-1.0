import os

import FreeCAD

from ankacad import CACHE_PATH, DATA_DIR
from ankacad.core.kant import rastavi, ucitaj as ucitaj_kant, zapis
from ankacad.core.korpus import STRANE, ULOGE, parovi_falca
from ankacad.core.materials import ucitaj as ucitaj_materijale
from ankacad.core.panel import dozvoljeni_kant_materijali, materijali_elementa
from ankacad.gui.korpus_dialog import _KantDijalog, _TANKA_LEDJA
from ankacad.gui.panel_dialog import _ikona_okretanja, _natpis_materijala, _okret_prikaza, _projekat_dokumenta
from ankacad.gui.project_dialog import _Kocka, _slika_materijala
from ankacad.objects.assembly import je_sklop, proveri_dodir
from ankacad.objects.korpus import je_korpus, primeni as primeni_korpus, procitaj, uloge
from ankacad.qt import QtCore, QtWidgets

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


def _uski_combo():
    combo = QtWidgets.QComboBox()
    combo.setMinimumContentsLength(8)
    try:
        combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
    except Exception:
        pass
    combo.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
    return combo


def _slot_projekta(natpis):
    from ankacad.core.project import slot_za

    return slot_za(_projekat_dokumenta(), natpis)


def _upisi(obj, polja):
    global _miruje
    doc = obj.Document
    _miruje = True
    doc.openTransaction("Element")
    try:
        from ankacad.objects.panel import je_element, osiguraj_svojstva

        if je_element(obj):
            osiguraj_svojstva(obj)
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
        for materijal in self._izbor_materijala(obj):
            self.materijal.addItem(_natpis_materijala(materijal), materijal)
        self._oznaci_materijal(obj)
        self.kocka = _Kocka()
        self._osvezi_kocku()
        forma.addRow("Materijal:", self._red(self.materijal, self.kocka))
        self.okreni = QtWidgets.QPushButton("Okreni teksturu")
        self.okreni.setIcon(_ikona_okretanja())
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
        materijal = self.materijal.currentData()
        obj = self._objekat()
        okret = int(getattr(obj, "TextureTurn", 0) or 0) if obj is not None else 0
        self.kocka.postavi(_slika_materijala(materijal), _okret_prikaza(materijal, okret))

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

    def _izbor_materijala(self, obj):
        """Materijal elementa bira se samo iz materijala projekta."""
        izbor = list(materijali_elementa(self._materijali, _projekat_dokumenta()))
        ident = str(getattr(obj, "MaterialId", "") or "")
        sifra = str(getattr(obj, "MaterialCode", "") or "")
        naziv = str(getattr(obj, "MaterialName", "") or "")
        trenutni = None
        for materijal in self._materijali:
            if ident and str(materijal.get("id") or "") == ident:
                trenutni = materijal
                break
            if sifra and materijal.get("decor_code") == sifra and materijal.get("name") == naziv:
                trenutni = materijal
                break
        if trenutni is None:
            return izbor
        for materijal in izbor:
            if materijal is trenutni:
                return izbor
            if ident and str(materijal.get("id") or "") == ident:
                return izbor
            if sifra and materijal.get("decor_code") == sifra and materijal.get("name") == naziv:
                return izbor
        return [trenutni, *izbor]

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
        self._osvezi_kocku()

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
        slot = _slot_projekta(_natpis_materijala(materijal))
        polja = {
            "MaterialId": str(materijal.get("id") or ""),
            "MaterialCode": nova,
            "MaterialName": str(materijal.get("name") or ""),
            "MaterialMaker": str(materijal.get("manufacturer") or ""),
            "MaterialSlot": slot,
        }
        if debljina > 0:
            polja["Thickness"] = debljina
        debljina_ploce = debljina if debljina > 0 else _mm(obj.Thickness)
        for kljuc in _IVICE:
            sifra, traka = rastavi(getattr(obj, f"Edge{kljuc}", ""))
            if not traka:
                continue
            if not sifra or sifra == stara or str(getattr(obj, f"EdgeSlot{kljuc}", "") or "") == str(obj.MaterialSlot or ""):
                sifra = nova
                polja[f"EdgeSlot{kljuc}"] = slot
            polja[f"Edge{kljuc}"] = zapis(sifra, debljina_ploce, traka)
        _upisi(obj, polja)
        self._osvezi_kant_materijale(obj)

    def _traka_promenjena(self, kljuc):
        obj = self._objekat()
        if obj is None:
            return
        traka = self._kant[kljuc].currentData() or ""
        sifra = self._kant_materijal[kljuc].currentText() if traka else ""
        _upisi(
            obj,
            {
                f"Edge{kljuc}": self._zapis_ivice(obj, traka, sifra),
                f"EdgeSlot{kljuc}": _slot_projekta(sifra) if traka else "",
            },
        )
        self._osvezi_kant_materijale(self._objekat() or obj)

    def _kant_materijal_promenjen(self, kljuc):
        obj = self._objekat()
        if obj is None or not (self._kant[kljuc].currentData() or ""):
            return
        natpis = self._kant_materijal[kljuc].currentText()
        _upisi(
            obj,
            {
                f"Edge{kljuc}": self._zapis_ivice(obj, self._kant[kljuc].currentData() or "", natpis),
                f"EdgeSlot{kljuc}": _slot_projekta(natpis),
            },
        )
        self._osvezi_kocku_kanta(kljuc)


class _KorpusStrana(QtWidgets.QWidget):
    """Isti raspored kao prozor za kreiranje korpusa. Izmena odmah menja model."""

    def __init__(self, sklop, katalog, parent=None):
        super().__init__(parent)
        self._doc = sklop.Document.Name
        self._ime = sklop.Name
        self._katalog = [m for m in (katalog or []) if isinstance(m, dict)]
        self._miruje = True
        self._redovi = {}
        self._kant_dugmad = {}

        spolja = QtWidgets.QVBoxLayout(self)
        spolja.setContentsMargins(0, 8, 0, 8)
        spolja.setSpacing(4)
        forma = QtWidgets.QFormLayout()
        forma.setContentsMargins(8, 0, 8, 0)
        forma.setVerticalSpacing(6)
        forma.setRowWrapPolicy(QtWidgets.QFormLayout.DontWrapRows)
        forma.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        self.ime = QtWidgets.QLineEdit()
        self.donji = QtWidgets.QRadioButton("Donji")
        self.gornji = QtWidgets.QRadioButton("Gornji")
        self._tip_grupe = QtWidgets.QButtonGroup(self)
        self._tip_grupe.addButton(self.donji, 0)
        self._tip_grupe.addButton(self.gornji, 1)
        self.visina = self._spin()
        self.sirina = self._spin()
        self.dubina = self._spin()
        forma.addRow("Ime:", self.ime)
        forma.addRow("Tip korpusa:", self._radio(self.donji, self.gornji))
        forma.addRow("Visina:", self.visina)
        forma.addRow("Širina:", self.sirina)
        forma.addRow("Dubina:", self.dubina)
        spolja.addLayout(forma)

        elementi = QtWidgets.QGroupBox("Elementi")
        elementi_forma = QtWidgets.QFormLayout(elementi)
        elementi_forma.setRowWrapPolicy(QtWidgets.QFormLayout.WrapAllRows)
        elementi_forma.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        elementi_forma.setContentsMargins(8, 8, 8, 8)
        for naziv in ULOGE:
            if naziv == "Leđa":
                continue
            elementi_forma.addRow(naziv + ":", self._red(naziv))
        spolja.addWidget(elementi)

        ledja = QtWidgets.QGroupBox("Leđa")
        ledja_forma = QtWidgets.QFormLayout(ledja)
        ledja_forma.setRowWrapPolicy(QtWidgets.QFormLayout.WrapAllRows)
        ledja_forma.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        ledja_forma.setContentsMargins(8, 8, 8, 8)
        self.preklopna = QtWidgets.QRadioButton("Preklopna")
        self.uvucena = QtWidgets.QRadioButton("Uvučena")
        self.ufalcovana = QtWidgets.QRadioButton("Ufalcovana")
        self._ledja_grupe = QtWidgets.QButtonGroup(self)
        self._ledja_grupe.addButton(self.preklopna, 0)
        self._ledja_grupe.addButton(self.uvucena, 1)
        self._ledja_grupe.addButton(self.ufalcovana, 2)
        ledja_forma.addRow("Tip leđa:", self._radio(self.preklopna, self.uvucena, self.ufalcovana))
        ledja_forma.addRow("Materijal:", self._red("Leđa"))
        self._falc_okvir = self._falc_forma()
        ledja_forma.addRow(self._falc_okvir)
        spolja.addWidget(ledja)
        spolja.addStretch(1)

        self._ucitaj()
        self._povezi()
        self._miruje = False

    def _spin(self):
        spin = QtWidgets.QSpinBox()
        spin.setRange(1, 10000)
        spin.setSuffix(" mm")
        return spin

    def _radio(self, *dugmad):
        omot = QtWidgets.QWidget()
        red = QtWidgets.QHBoxLayout(omot)
        red.setContentsMargins(0, 0, 0, 0)
        for dugme in dugmad:
            red.addWidget(dugme)
        red.addStretch(1)
        return omot

    def _falc_forma(self):
        okvir = QtWidgets.QWidget()
        forma = QtWidgets.QFormLayout(okvir)
        forma.setContentsMargins(0, 0, 0, 0)
        self.sirina_falca = self._spin()
        self.dubina_falca = self._spin()
        self.pozicija_falca = self._spin()
        self._falc_strane = {}
        mreza = QtWidgets.QWidget()
        raspored = QtWidgets.QGridLayout(mreza)
        raspored.setContentsMargins(0, 0, 0, 0)
        for indeks, naziv in enumerate(STRANE):
            kutija = QtWidgets.QCheckBox(naziv)
            self._falc_strane[naziv] = kutija
            raspored.addWidget(kutija, indeks // 2, indeks % 2)
        forma.addRow("Širina falca:", self.sirina_falca)
        forma.addRow("Dubina falca:", self.dubina_falca)
        forma.addRow("Pozicija falca:", self.pozicija_falca)
        forma.addRow("Falcuju se:", mreza)
        okvir.setVisible(False)
        return okvir

    def _ledja_tip(self):
        if self._ledja_grupe.checkedId() == 1:
            return "uvucena"
        if self._ledja_grupe.checkedId() == 2:
            return "ufalcovana"
        return "preklopna"

    def _falc_iz_forme(self):
        return {
            "sirina": float(self.sirina_falca.value()),
            "dubina": float(self.dubina_falca.value()),
            "pozicija": float(self.pozicija_falca.value()),
            "strane": {ime: kutija.isChecked() for ime, kutija in self._falc_strane.items()},
        }

    def _isti_falc(self, sacuvan):
        forma = self._falc_iz_forme()
        sacuvan = sacuvan or {}
        for kljuc in ("sirina", "dubina", "pozicija"):
            if abs(forma[kljuc] - float(sacuvan.get(kljuc) or 0)) >= 0.5:
                return False
        strane = sacuvan.get("strane") or {}
        return all(bool(forma["strane"][ime]) == bool(strane.get(ime)) for ime in forma["strane"])

    def _prikaz_falca(self):
        self._falc_okvir.setVisible(self._ledja_tip() == "ufalcovana")

    def _materijali(self, element, naziv=""):
        lista = list(materijali_elementa(self._katalog, _projekat_dokumenta()))
        trenutni = self._materijal_objekta(element)
        if trenutni is not None:
            isti = any(str(m.get("id") or "") == str(trenutni.get("id") or "") and trenutni.get("id") for m in lista)
            isti = isti or any(
                m.get("decor_code") == trenutni.get("decor_code") and m.get("name") == trenutni.get("name") for m in lista
            )
            if not isti:
                lista = [trenutni, *lista]
        if naziv != "Leđa":
            return lista
        ledja = str((_projekat_dokumenta() or {}).get("back_material") or "").strip()
        if ledja and all(_natpis_materijala(materijal) != ledja for materijal in lista):
            for materijal in self._katalog:
                if isinstance(materijal, dict) and _natpis_materijala(materijal) == ledja:
                    lista.append(materijal)
                    break
        return lista

    def _materijal_objekta(self, element):
        if element is None:
            return None
        ident = str(getattr(element, "MaterialId", "") or "")
        sifra = str(getattr(element, "MaterialCode", "") or "")
        naziv = str(getattr(element, "MaterialName", "") or "")
        for materijal in self._katalog:
            if ident and str(materijal.get("id") or "") == ident:
                return materijal
            if sifra and materijal.get("decor_code") == sifra and materijal.get("name") == naziv:
                return materijal
        if not ident and not sifra:
            return None
        return {"id": ident, "decor_code": sifra, "name": naziv, "manufacturer": str(getattr(element, "MaterialMaker", "") or ""), "thickness": _mm(element.Thickness), "texture": False}

    def _oznaci(self, combo, element):
        for i in range(combo.count()):
            materijal = combo.itemData(i)
            if not isinstance(materijal, dict):
                continue
            if materijal.get("id") and materijal.get("id") == str(getattr(element, "MaterialId", "") or ""):
                combo.setCurrentIndex(i)
                return
            if materijal.get("decor_code") == str(getattr(element, "MaterialCode", "") or "") and materijal.get("name") == str(getattr(element, "MaterialName", "") or ""):
                combo.setCurrentIndex(i)
                return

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
        combo = _uski_combo()
        kocka = _Kocka()
        dugme = self._okret()
        kant = self._dugme_kant(naziv)
        self._redovi[naziv] = (combo, dugme, kocka)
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
        try:
            debljina = float(materijal.get("thickness") or 0) if isinstance(materijal, dict) else 0
        except (TypeError, ValueError):
            debljina = 0
        dugme.setVisible(debljina >= _TANKA_LEDJA)

    def _sklop(self):
        try:
            doc = FreeCAD.getDocument(self._doc)
        except Exception:
            return None
        if doc is None:
            return None
        return doc.getObject(self._ime)

    def _povezi(self):
        self.ime.editingFinished.connect(self._promeni_ime)
        self.donji.toggled.connect(lambda ukljucen: ukljucen and self._geometrija())
        self.gornji.toggled.connect(lambda ukljucen: ukljucen and self._geometrija())
        self.preklopna.toggled.connect(lambda ukljucen: ukljucen and self._geometrija())
        self.uvucena.toggled.connect(lambda ukljucen: ukljucen and self._geometrija())
        self.ufalcovana.toggled.connect(self._falc_promenjen)
        self.sirina_falca.editingFinished.connect(self._geometrija)
        self.dubina_falca.editingFinished.connect(self._geometrija)
        self.pozicija_falca.editingFinished.connect(self._geometrija)
        for kutija in self._falc_strane.values():
            kutija.toggled.connect(lambda _ukljucen: self._geometrija())
        self.visina.editingFinished.connect(self._geometrija)
        self.sirina.editingFinished.connect(self._geometrija)
        self.dubina.editingFinished.connect(self._geometrija)
        for naziv, (combo, dugme, _kocka) in self._redovi.items():
            combo.currentIndexChanged.connect(lambda _i, ime=naziv: self._materijal(ime))
            dugme.toggled.connect(lambda ukljucen, ime=naziv: self._okreni(ime, ukljucen))

    def _ucitaj(self):
        self._miruje = True
        try:
            sklop = self._sklop()
            if sklop is None or not je_korpus(sklop):
                return
            stanje = procitaj(sklop)
            self.ime.setText(stanje["ime"])
            self.donji.setChecked(stanje["vrsta"] == "donji")
            self.gornji.setChecked(stanje["vrsta"] == "gornji")
            {"preklopna": self.preklopna, "uvucena": self.uvucena, "ufalcovana": self.ufalcovana}.get(
                stanje["ledja"], self.preklopna
            ).setChecked(True)
            falc = stanje.get("falc") or {}
            self.sirina_falca.setValue(int(round(float(falc.get("sirina") or 4))))
            self.dubina_falca.setValue(int(round(float(falc.get("dubina") or 8))))
            self.pozicija_falca.setValue(int(round(float(falc.get("pozicija") or 15))))
            strane = falc.get("strane") or {}
            for ime, kutija in self._falc_strane.items():
                kutija.setChecked(bool(strane.get(ime, True)))
            self._prikaz_falca()
            self.visina.setValue(int(round(stanje["visina"])))
            self.sirina.setValue(int(round(stanje["sirina"])))
            self.dubina.setValue(int(round(stanje["dubina"])))
            for naziv, element in stanje["uloge"].items():
                combo, _dugme, _kocka = self._redovi[naziv]
                combo.blockSignals(True)
                combo.clear()
                for materijal in self._materijali(element, naziv):
                    combo.addItem(_natpis_materijala(materijal), materijal)
                self._oznaci(combo, element)
                combo.blockSignals(False)
                self._prikaz_okreta(naziv, element)
        finally:
            self._miruje = False

    def _prikaz_okreta(self, naziv, element=None):
        combo, dugme, kocka = self._redovi[naziv]
        materijal = combo.currentData()
        ima = bool(materijal.get("texture")) if isinstance(materijal, dict) else False
        prethodno = self._miruje
        self._miruje = True
        try:
            dugme.setVisible(ima)
            if element is None:
                sklop = self._sklop()
                element = uloge(sklop).get(naziv) if sklop is not None else None
            ukljucen = ima and element is not None and int(getattr(element, "TextureTurn", 0) or 0) == 1
            dugme.setChecked(ukljucen)
            kocka.postavi(_slika_materijala(materijal), _okret_prikaza(materijal, 1 if ukljucen else 0))
            self._osvezi_dugme_kanta(naziv)
        finally:
            self._miruje = prethodno

    def _promeni_ime(self):
        if self._miruje:
            return
        sklop = self._sklop()
        if sklop is None:
            return
        ime = self.ime.text().strip()
        if not ime or ime == str(sklop.Label or ""):
            self.ime.setText(str(sklop.Label or sklop.Name))
            return
        if self._zauzeto(sklop, ime):
            QtWidgets.QMessageBox.warning(self, "Korpus", "Ime je zauzeto.")
            self.ime.setText(str(sklop.Label or sklop.Name))
            return
        doc = sklop.Document
        global _miruje
        _miruje = True
        doc.openTransaction("Korpus")
        try:
            sklop.Label = ime
            for element in uloge(sklop).values():
                element.AssemblyCode = ime
            doc.recompute()
        except Exception:
            doc.abortTransaction()
            _miruje = False
            self._ucitaj()
            return
        doc.commitTransaction()
        _miruje = False
        kutija = self._kutija_alata()
        if kutija is None:
            return
        indeks = kutija.indexOf(self)
        if indeks >= 0:
            kutija.setItemText(indeks, ime)

    def _zauzeto(self, sklop, ime):
        for obj in getattr(sklop.Document, "Objects", []) or []:
            if obj is sklop:
                continue
            if ime in (str(getattr(obj, "Label", "") or ""), str(getattr(obj, "Name", "") or ""), str(getattr(obj, "NameSr", "") or "")):
                return True
        return False

    def _kutija_alata(self):
        roditelj = self.parent()
        while roditelj is not None:
            if isinstance(roditelj, QtWidgets.QToolBox):
                return roditelj
            roditelj = roditelj.parent()
        return None

    def _geometrija(self):
        if self._miruje:
            return
        sklop = self._sklop()
        if sklop is None:
            return
        stanje = procitaj(sklop)
        vrsta = "gornji" if self._tip_grupe.checkedId() == 1 else "donji"
        ledja = self._ledja_tip()
        visina, sirina, dubina = self.visina.value(), self.sirina.value(), self.dubina.value()
        if (
            vrsta == stanje["vrsta"]
            and ledja == stanje["ledja"]
            and abs(visina - stanje["visina"]) < 0.5
            and abs(sirina - stanje["sirina"]) < 0.5
            and abs(dubina - stanje["dubina"]) < 0.5
            and self._isti_falc(stanje.get("falc"))
        ):
            return
        self._zapisi(sklop, vrsta, ledja, sirina, dubina, visina, self._falc_iz_forme())

    def _materijal(self, naziv):
        if self._miruje:
            return
        sklop = self._sklop()
        clanovi = uloge(sklop) if sklop is not None else {}
        element = clanovi.get(naziv)
        combo, _dugme, _kocka = self._redovi[naziv]
        materijal = combo.currentData()
        if element is None or not isinstance(materijal, dict):
            return
        try:
            debljina = float(materijal.get("thickness") or 0)
        except (TypeError, ValueError):
            debljina = 0
        if debljina <= 0:
            QtWidgets.QMessageBox.warning(self, "Korpus", f"{naziv} nema debljinu materijala.")
            self._ucitaj()
            return
        ima = bool(materijal.get("texture"))
        doc = element.Document
        global _miruje
        _miruje = True
        doc.openTransaction("Korpus")
        try:
            from ankacad.objects.panel import osiguraj_svojstva

            osiguraj_svojstva(element)
            stara = str(element.MaterialCode or "")
            stari_slot = str(element.MaterialSlot or "")
            element.MaterialId = str(materijal.get("id") or "")
            element.MaterialCode = str(materijal.get("decor_code") or "")
            element.MaterialName = str(materijal.get("name") or "")
            element.MaterialMaker = str(materijal.get("manufacturer") or "")
            element.MaterialSlot = _slot_projekta(_natpis_materijala(materijal))
            element.Thickness = debljina
            if not ima:
                element.TextureTurn = 0
            if naziv == "Leđa" and debljina < _TANKA_LEDJA:
                for kljuc in _IVICE:
                    setattr(element, f"Edge{kljuc}", "")
                    setattr(element, f"EdgeSlot{kljuc}", "")
            else:
                self._osvezi_kant(element, stara, element.MaterialCode, debljina, stari_slot, element.MaterialSlot)
            stanje = procitaj(sklop)
            primeni_korpus(sklop, stanje["vrsta"], stanje["ledja"], stanje["sirina"], stanje["dubina"], stanje["visina"])
            doc.recompute()
            u_redu, poruka = proveri_dodir(list(uloge(sklop).values()), self._dozvola_falca(sklop))
            if not u_redu:
                raise ValueError(poruka)
        except Exception as greska:
            doc.abortTransaction()
            _miruje = False
            QtWidgets.QMessageBox.warning(self, "Korpus", str(greska))
            self._ucitaj()
            return
        doc.commitTransaction()
        _miruje = False
        self._osvezi_izgled(sklop)
        self._prikaz_okreta(naziv, element)

    def _okreni(self, naziv, ukljucen):
        if self._miruje:
            return
        _dugme_combo, dugme, _kocka = self._redovi[naziv]
        if not dugme.isVisible():
            return
        sklop = self._sklop()
        element = uloge(sklop).get(naziv) if sklop is not None else None
        if element is None:
            return
        _upisi(element, {"TextureTurn": 1 if ukljucen else 0})
        self._prikaz_okreta(naziv, element)

    def _otvori_kant(self, naziv):
        if naziv == "Leđa" and not self._kant_dugmad["Leđa"].isVisible():
            return
        sklop = self._sklop()
        element = uloge(sklop).get(naziv) if sklop is not None else None
        combo, dugme, _kocka = self._redovi[naziv]
        materijal = combo.currentData()
        if element is None or not isinstance(materijal, dict):
            return
        dijalog = _KantDijalog(
            self.window(),
            naziv,
            "gornji" if self._tip_grupe.checkedId() == 1 else "donji",
            _mm(element.Length),
            _mm(element.Width),
            materijal,
            1 if dugme.isVisible() and dugme.isChecked() else 0,
            self._stanje_ivica(element, materijal),
            _projekat_dokumenta(),
        )
        if dijalog.exec() != QtWidgets.QDialog.Accepted:
            return
        self._upisi_kant(element, materijal, dijalog.stanje(), dijalog.okret)
        self._prikaz_okreta(naziv, element)

    def _stanje_ivica(self, element, materijal):
        natpis = _natpis_materijala(materijal)
        sifra_ploce = str(materijal.get("decor_code") or "")
        dozvoljeni = dozvoljeni_kant_materijali(natpis, _projekat_dokumenta())
        stanje = {}
        for kljuc in _IVICE:
            sifra, traka = rastavi(getattr(element, f"Edge{kljuc}", ""))
            prati = not sifra or sifra == sifra_ploce
            materijal_ivice = ""
            if traka and not prati:
                for kandidat in dozvoljeni:
                    tekst = str(kandidat or "").strip()
                    if tekst == sifra or tekst.startswith(sifra + " "):
                        materijal_ivice = tekst
                        break
                if not materijal_ivice:
                    prati = True
            stanje[kljuc] = {"traka": traka, "materijal": materijal_ivice, "prati": prati}
        return stanje

    def _upisi_kant(self, element, materijal, stanje, okret):
        natpis_ploce = _natpis_materijala(materijal)
        debljina = _mm(element.Thickness)
        polja = {"TextureTurn": 0 if not materijal.get("texture") else int(okret or 0) % 2}
        for kljuc in _IVICE:
            ivica = stanje.get(kljuc) or {}
            traka = str(ivica.get("traka") or "")
            if not traka:
                polja[f"Edge{kljuc}"] = ""
                polja[f"EdgeSlot{kljuc}"] = ""
                continue
            natpis = natpis_ploce if ivica.get("prati", True) else str(ivica.get("materijal") or natpis_ploce)
            polja[f"Edge{kljuc}"] = zapis(natpis, debljina, traka)
            polja[f"EdgeSlot{kljuc}"] = _slot_projekta(natpis)
        _upisi(element, polja)

    def _osvezi_kant(self, element, stara_sifra, nova_sifra, debljina, stari_slot="", novi_slot=""):
        for kljuc in _IVICE:
            sifra, traka = rastavi(getattr(element, f"Edge{kljuc}", ""))
            if not traka:
                continue
            slot_ivice = str(getattr(element, f"EdgeSlot{kljuc}", "") or "")
            if not sifra or sifra == stara_sifra or (stari_slot and slot_ivice == stari_slot):
                sifra = nova_sifra
                setattr(element, f"EdgeSlot{kljuc}", novi_slot)
            setattr(element, f"Edge{kljuc}", zapis(sifra, debljina, traka))

    def _falc_promenjen(self, ukljucen):
        self._prikaz_falca()
        if ukljucen:
            self._geometrija()

    def _dozvola_falca(self, sklop):
        stanje = procitaj(sklop)
        if stanje["ledja"] != "ufalcovana":
            return None
        return parovi_falca(stanje["falc"])

    def _zapisi(self, sklop, vrsta, ledja, sirina, dubina, visina, falc):
        doc = sklop.Document
        global _miruje
        _miruje = True
        doc.openTransaction("Korpus")
        try:
            primeni_korpus(sklop, vrsta, ledja, sirina, dubina, visina, falc)
            doc.recompute()
            u_redu, poruka = proveri_dodir(list(uloge(sklop).values()), self._dozvola_falca(sklop))
            if not u_redu:
                raise ValueError(poruka)
        except Exception as greska:
            doc.abortTransaction()
            _miruje = False
            QtWidgets.QMessageBox.warning(self, "Korpus", str(greska))
            self._ucitaj()
            return False
        doc.commitTransaction()
        _miruje = False
        self._osvezi_izgled(sklop)
        return True

    def _osvezi_izgled(self, sklop):
        from ankacad.objects.panel import primeni_izgled

        for element in uloge(sklop).values():
            primeni_izgled(element)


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
            if je_korpus(glavni):
                strana = _KorpusStrana(glavni, materijali)
            else:
                strana = _SklopStrana(clanovi, materijali, trake)
            strana.setProperty("ankacadKljuc", glavni.Name)
            kutija.addItem(strana, str(glavni.Label or glavni.Name))
            ugnjezdjena = getattr(strana, "kutija", None)
            if ugnjezdjena is not None:
                _otvori(ugnjezdjena, unutra.get(glavni.Name, ""))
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
