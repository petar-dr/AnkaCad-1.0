from ankacad import CACHE_PATH, DATA_DIR, THUMB_DIR
from ankacad.core.kant import ucitaj as ucitaj_kant
from ankacad.core.materials import lokalni_thumb, ucitaj as ucitaj_materijale
from ankacad.core.panel import PanelSpec, dozvoljeni_kant_materijali, materijali_elementa, proveri
from ankacad.gui.materials_dialog import pix_iz_fajla
from ankacad.qt import QtCore, QtGui, QtWidgets, samo_zatvori
from ankacad.settings import api_host

import math
import os

KANT_PATH = os.path.join(DATA_DIR, "kant.json")
_IVICE = ("K1", "K2", "K3", "K4")


def _fmt_broj(vrednost):
    try:
        broj = float(vrednost)
    except (TypeError, ValueError):
        return ""
    if broj <= 0:
        return ""
    if broj == int(broj):
        return str(int(broj))
    return str(broj)


def _boja_strelice():
    """Bela strelica na tamnoj temi, crna na svetloj."""
    app = QtWidgets.QApplication.instance()
    if app is None:
        return QtGui.QColor("#111111")
    paleta = app.palette()
    try:
        pozadina = paleta.color(QtGui.QPalette.Window)
    except Exception:
        pozadina = paleta.color(QtGui.QPalette.ColorRole.Window)
    if pozadina.lightness() < 128:
        return QtGui.QColor("#ffffff")
    return QtGui.QColor("#111111")


def _okret_prikaza(materijal, okret=0):
    """0 je žica duž dužine. Svaki okret dodaje 90 stepeni slici."""
    ima = bool((materijal or {}).get("texture")) if isinstance(materijal, dict) else False
    return ((1 if ima else 0) + int(okret or 0)) % 4


def _ikona_okretanja(boja=None):
    if boja is None:
        boja = _boja_strelice()
    pix = QtGui.QPixmap(32, 32)
    pix.fill(QtCore.Qt.transparent)
    slikar = QtGui.QPainter(pix)
    slikar.setRenderHint(QtGui.QPainter.Antialiasing, True)
    boja = QtGui.QColor(boja)
    olovka = QtGui.QPen(boja, 2.4)
    olovka.setCapStyle(QtCore.Qt.RoundCap)
    olovka.setJoinStyle(QtCore.Qt.RoundJoin)
    slikar.setPen(olovka)
    slikar.setBrush(QtCore.Qt.NoBrush)
    slikar.drawArc(QtCore.QRectF(7, 7, 18, 18), 40 * 16, 280 * 16)
    ugao = math.radians(40)
    cx, cy, poluprecnik = 16.0, 16.0, 9.0
    x = cx + poluprecnik * math.cos(ugao)
    y = cy - poluprecnik * math.sin(ugao)
    pravac = ugao + math.pi / 2
    dx, dy = math.cos(pravac), -math.sin(pravac)
    vrh = QtCore.QPointF(x + dx * 5.5, y + dy * 5.5)
    bok = QtCore.QPointF(-dy, dx)
    slikar.setBrush(boja)
    slikar.drawPolygon(
        [
            vrh,
            QtCore.QPointF(x - dx * 1.5 + bok.x() * 4.2, y - dy * 1.5 + bok.y() * 4.2),
            QtCore.QPointF(x - dx * 1.5 - bok.x() * 4.2, y - dy * 1.5 - bok.y() * 4.2),
        ]
    )
    slikar.end()
    return QtGui.QIcon(pix)


def _projekat_dokumenta():
    try:
        import FreeCAD
        from ankacad.objects.project import get_project_data

        return get_project_data(FreeCAD.ActiveDocument) or {}
    except Exception:
        return {}


def _isti_materijal(prvi, drugi):
    if not isinstance(prvi, dict) or not isinstance(drugi, dict):
        return False
    if prvi.get("id") and drugi.get("id") and str(prvi.get("id")) == str(drugi.get("id")):
        return True
    if str(prvi.get("decor_code") or "") != str(drugi.get("decor_code") or ""):
        return False
    if str(prvi.get("name") or "") != str(drugi.get("name") or ""):
        return False
    try:
        return abs(float(prvi.get("thickness") or 0) - float(drugi.get("thickness") or 0)) < 0.2
    except (TypeError, ValueError):
        return False


def oznaci_materijal(combo, materijal):
    """Bira zapis u listi. Ako ga nema, dodaje ga da prozor pokaže sačuvanu ploču."""
    if not isinstance(materijal, dict):
        return False
    for indeks in range(combo.count()):
        if _isti_materijal(combo.itemData(indeks), materijal):
            combo.setCurrentIndex(indeks)
            return True
    combo.addItem(_natpis_materijala(materijal), materijal)
    combo.setCurrentIndex(combo.count() - 1)
    return True


def materijal_sa_elementa(element, katalog):
    ident = str(getattr(element, "MaterialId", "") or "")
    sifra = str(getattr(element, "MaterialCode", "") or "")
    naziv = str(getattr(element, "MaterialName", "") or "")
    try:
        from ankacad.objects.panel import _mm

        debljina = _mm(element.Thickness)
    except Exception:
        debljina = 0
    pogodni = []
    for materijal in katalog or []:
        if not isinstance(materijal, dict):
            continue
        if ident and str(materijal.get("id") or "") == ident:
            return materijal
        if sifra and str(materijal.get("decor_code") or "") == sifra and str(materijal.get("name") or "") == naziv:
            pogodni.append(materijal)
    if pogodni:
        pogodni.sort(key=lambda materijal: abs(float(materijal.get("thickness") or 0) - debljina))
        return pogodni[0]
    if not (ident or sifra or naziv):
        return None
    return {
        "id": ident,
        "decor_code": sifra,
        "name": naziv,
        "manufacturer": str(getattr(element, "MaterialMaker", "") or ""),
        "thickness": debljina,
    }


def stanje_kanta(element, materijal, projekat):
    from ankacad.core.kant import rastavi

    natpis = _natpis_materijala(materijal) if isinstance(materijal, dict) else ""
    sifra_ploce = str((materijal or {}).get("decor_code") or "")
    dozvoljeni = dozvoljeni_kant_materijali(natpis, projekat)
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


def _natpis_materijala(materijal):
    sifra = str((materijal or {}).get("decor_code") or "")
    naziv = str((materijal or {}).get("name") or "")
    debljina = _fmt_broj((materijal or {}).get("thickness"))
    tekst = f"{sifra}  {naziv}".strip()
    if debljina:
        tekst = f"{tekst}  ({debljina} mm)"
    return tekst


class CrtezKanta(QtWidgets.QWidget):
    """Žica ide nadesno. K1 je donja ivica, K2 gornja, K3 leva, K4 desna."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._duzina = 1.0
        self._sirina = 1.0
        self._kant = {k: "" for k in _IVICE}
        self._tekstura = False
        self._okret = 0
        self._pix = QtGui.QPixmap()
        self.setMinimumSize(420, 240)
        self.setAutoFillBackground(False)
        self._pozadina = None
        self._tekst = None
        self.okreni = QtWidgets.QToolButton(self)
        self.okreni.setIcon(_ikona_okretanja())
        self.okreni.setIconSize(QtCore.QSize(18, 18))
        self.okreni.setFixedSize(28, 28)
        self.okreni.setAutoRaise(True)
        self.okreni.setToolTip("Okreni teksturu")
        self.okreni.setCursor(QtCore.Qt.PointingHandCursor)

    def postavi(self, duzina, sirina, kant, tekstura=False, slika=None, okret=0):
        self._duzina = max(float(duzina or 1), 1.0)
        self._sirina = max(float(sirina or 1), 1.0)
        self._kant = dict(kant or {})
        self._tekstura = bool(tekstura)
        self._okret = int(okret or 0) % 4
        self._pix = slika if slika is not None and not slika.isNull() else QtGui.QPixmap()
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.okreni.move(self.width() - self.okreni.width() - 6, 6)
        self.okreni.raise_()

    def showEvent(self, event):
        super().showEvent(event)
        self._uzmi_boje_prozora()
        QtCore.QTimer.singleShot(0, self._uzmi_boje_prozora)

    def _uzmi_boje_prozora(self):
        """Boja se čita sa samog prozora, ne iz palete ovog crteža."""
        prozor = self.window()
        if prozor is None or prozor is self or not prozor.isVisible():
            return
        try:
            uzorak = prozor.grab(QtCore.QRect(1, 1, 2, 2))
            boja = uzorak.toImage().pixelColor(0, 0) if not uzorak.isNull() else QtGui.QColor()
        except Exception:
            boja = QtGui.QColor()
        if not boja.isValid():
            return
        self._pozadina = boja
        self._tekst = QtGui.QColor("#1a1a1a") if boja.lightness() >= 140 else QtGui.QColor("#f3f3f3")
        self.update()

    def _boje(self):
        if self._pozadina is not None and self._tekst is not None:
            return self._pozadina, self._tekst
        return QtGui.QColor("#f4f4f2"), QtGui.QColor("#1a1a1a")

    def paintEvent(self, _event):
        slikar = QtGui.QPainter(self)
        slikar.setRenderHint(QtGui.QPainter.Antialiasing, True)
        pozadina, tekst = self._boje()
        slikar.fillRect(self.rect(), pozadina)
        razmak, oznaka_w, oznaka_h, mera_h = 10, 28, 16, 16
        levo = razmak + oznaka_w + razmak + mera_h + 12
        desno = razmak + oznaka_w + 16
        gore = razmak + oznaka_h + 8
        dole = razmak + oznaka_h + razmak + mera_h + 8
        raspolozivo_w = max(self.width() - levo - desno, 40)
        raspolozivo_h = max(self.height() - gore - dole, 40)
        rw, rh = self._oblik(raspolozivo_w, raspolozivo_h)
        x = levo + (raspolozivo_w - rw) / 2
        y = gore + (raspolozivo_h - rh) / 2
        rect = QtCore.QRectF(x, y, rw, rh)
        self._ispuna(slikar, rect)
        slikar.setPen(QtGui.QPen(tekst, 1.4))
        slikar.setBrush(QtCore.Qt.NoBrush)
        slikar.drawRect(rect)
        self._trake(slikar, rect)
        slikar.setPen(tekst)
        self._oznaka(slikar, rect.center().x() - oznaka_w / 2, rect.bottom() + razmak, "K1")
        self._oznaka(slikar, rect.center().x() - oznaka_w / 2, rect.top() - razmak - oznaka_h, "K2")
        self._oznaka(slikar, rect.left() - razmak - oznaka_w, rect.center().y() - oznaka_h / 2, "K3")
        self._oznaka(slikar, rect.right() + razmak, rect.center().y() - oznaka_h / 2, "K4")
        slikar.drawText(
            QtCore.QRectF(rect.left(), rect.bottom() + razmak + oznaka_h + razmak, rect.width(), mera_h),
            QtCore.Qt.AlignHCenter,
            self._mm(self._duzina),
        )
        self._mm_uspravno(
            slikar,
            rect.left() - razmak - oznaka_w - razmak,
            rect.top(),
            rect.height(),
            self._mm(self._sirina),
        )
        slikar.end()

    def _oblik(self, sirina_polja, visina_polja):
        """Kvadrat, ili isti pravougaonik položen vodoravno ili uspravno."""
        duga = min(sirina_polja, visina_polja)
        kratka = duga * 0.7
        if abs(self._duzina - self._sirina) < 0.05:
            return duga, duga
        if self._duzina >= self._sirina:
            return duga, kratka
        return kratka, duga

    def _mm(self, vrednost):
        broj = round(float(vrednost), 1)
        if broj == int(broj):
            return f"{int(broj)} mm"
        return f"{broj:.1f} mm"

    def _mm_uspravno(self, slikar, x, y, visina, tekst):
        slikar.save()
        slikar.translate(x, y + visina)
        slikar.rotate(-90)
        slikar.drawText(QtCore.QRectF(0, -16, visina, 16), QtCore.Qt.AlignCenter, tekst)
        slikar.restore()

    def _trake(self, slikar, rect):
        segmenti = {
            "K1": (rect.bottomLeft(), rect.bottomRight()),
            "K2": (rect.topLeft(), rect.topRight()),
            "K3": (rect.topLeft(), rect.bottomLeft()),
            "K4": (rect.topRight(), rect.bottomRight()),
        }
        for kljuc, (a, b) in segmenti.items():
            if not self._kant.get(kljuc):
                continue
            slikar.setPen(QtGui.QPen(QtGui.QColor("#c47b2b"), 7, QtCore.Qt.SolidLine, QtCore.Qt.FlatCap))
            slikar.drawLine(a, b)

    def _ispuna(self, slikar, rect):
        if self._pix.isNull():
            slikar.setPen(QtCore.Qt.NoPen)
            slikar.setBrush(QtGui.QColor("#fff"))
            slikar.drawRect(rect)
            return
        slikar.save()
        slikar.setClipRect(rect)
        slikar.translate(rect.center())
        slikar.rotate(90 * self._okret)
        if self._okret % 2:
            cilj = QtCore.QSize(max(int(rect.height()), 1), max(int(rect.width()), 1))
        else:
            cilj = QtCore.QSize(max(int(rect.width()), 1), max(int(rect.height()), 1))
        skaliran = self._pix.scaled(cilj, QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation)
        slikar.drawPixmap(-skaliran.width() // 2, -skaliran.height() // 2, skaliran)
        slikar.restore()

    def _oznaka(self, slikar, x, y, tekst):
        slikar.drawText(QtCore.QRectF(x, y, 28, 16), QtCore.Qt.AlignCenter, tekst)


class PanelDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None, pocetno=None):
        super().__init__(parent)
        self.setWindowTitle("Element")
        samo_zatvori(self)
        self.setMinimumWidth(640)
        self._projekat = _projekat_dokumenta()
        self._materijali = materijali_elementa(
            ucitaj_materijale(CACHE_PATH).get("materijali") or [],
            self._projekat,
        )
        self._kant_prati = {kljuc: True for kljuc in _IVICE}
        katalog = ucitaj_kant(KANT_PATH)
        self._pix = QtGui.QPixmap()
        self._okret = 0

        layout = QtWidgets.QVBoxLayout(self)
        forma = QtWidgets.QFormLayout()
        self.duzina = self._spin(1, 10000, 720)
        self.sirina = self._spin(1, 10000, 400)
        forma.addRow("Dužina:", self.duzina)
        forma.addRow("Širina:", self.sirina)

        self.materijal = QtWidgets.QComboBox()
        self.materijal.setEditable(True)
        self.materijal.setInsertPolicy(QtWidgets.QComboBox.NoInsert)
        self.materijal.setMinimumWidth(280)
        self.materijal.addItem("(bez materijala)", None)
        for materijal in self._materijali:
            self.materijal.addItem(_natpis_materijala(materijal), materijal)
        completer = QtWidgets.QCompleter(self.materijal.model(), self.materijal)
        completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        try:
            completer.setFilterMode(QtCore.Qt.MatchContains)
        except Exception:
            pass
        self.materijal.setCompleter(completer)
        self.materijal.currentIndexChanged.connect(self._materijal_izabran)
        forma.addRow("Materijal:", self.materijal)
        layout.addLayout(forma)

        self.crtez = CrtezKanta()
        self.crtez.okreni.clicked.connect(self._okreni_teksturu)
        layout.addWidget(self.crtez, 1)

        kant_grupa = QtWidgets.QGroupBox("Kant trake")
        kant_forma = QtWidgets.QFormLayout(kant_grupa)
        kant_forma.setContentsMargins(10, 14, 10, 10)
        kant_forma.setSpacing(12)
        self._kant = {}
        self._kant_materijal = {}
        for kljuc in _IVICE:
            combo = QtWidgets.QComboBox()
            combo.addItem("bez", "")
            for traka in katalog["trake"]:
                combo.addItem(f"{traka} mm", traka)
            combo.currentIndexChanged.connect(self._osvezi_crtez)
            self._kant[kljuc] = combo
            materijal = QtWidgets.QComboBox()
            materijal.setMinimumWidth(220)
            materijal.setToolTip("Materijal kant trake")
            materijal.setVisible(False)
            materijal.currentIndexChanged.connect(lambda _i, k=kljuc: self._kant_materijal_rucno(k))
            self._kant_materijal[kljuc] = materijal
            red = QtWidgets.QWidget()
            raspored = QtWidgets.QHBoxLayout(red)
            raspored.setContentsMargins(0, 0, 0, 0)
            raspored.addWidget(combo)
            raspored.addWidget(materijal, 1)
            kant_forma.addRow(kljuc + ":", red)
        self._osvezi_kant_materijale()
        layout.addWidget(kant_grupa)

        self.duzina.valueChanged.connect(self._osvezi_crtez)
        self.sirina.valueChanged.connect(self._osvezi_crtez)
        if pocetno:
            self._primeni_pocetno(pocetno)
        else:
            self._postavi_korpus()
            self._osvezi_crtez()

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self._prihvati)
        dugmad.rejected.connect(self.reject)
        layout.addWidget(dugmad)

    def _spin(self, minimum, maximum, vrednost):
        spin = QtWidgets.QSpinBox()
        spin.setRange(int(minimum), int(maximum))
        spin.setSuffix(" mm")
        spin.setValue(int(vrednost))
        return spin

    def _ucitaj_sliku(self, materijal):
        if not isinstance(materijal, dict):
            return QtGui.QPixmap()
        try:
            host = api_host()
        except Exception:
            host = ""
        return pix_iz_fajla(lokalni_thumb(materijal, THUMB_DIR, host))

    def _primeni_pocetno(self, pocetno):
        self.duzina.setValue(max(1, int(round(float(pocetno.get("duzina") or 1)))))
        self.sirina.setValue(max(1, int(round(float(pocetno.get("sirina") or 1)))))
        oznaci_materijal(self.materijal, pocetno.get("materijal"))
        kant = pocetno.get("kant") or {}
        for kljuc in _IVICE:
            stanje = kant.get(kljuc) or {}
            self._kant[kljuc].blockSignals(True)
            indeks = self._kant[kljuc].findData(str(stanje.get("traka") or ""))
            self._kant[kljuc].setCurrentIndex(indeks if indeks >= 0 else 0)
            self._kant[kljuc].blockSignals(False)
            self._kant_prati[kljuc] = bool(stanje.get("prati", True))
        self._osvezi_kant_materijale()
        for kljuc in _IVICE:
            stanje = kant.get(kljuc) or {}
            if stanje.get("prati", True) or not stanje.get("materijal"):
                continue
            combo = self._kant_materijal[kljuc]
            indeks = combo.findText(str(stanje.get("materijal") or ""))
            if indeks >= 0:
                combo.setCurrentIndex(indeks)
        self._okret = int(pocetno.get("okret") or 0) % 2
        self._osvezi_crtez()

    def _postavi_korpus(self):
        natpis = str((self._projekat or {}).get("carcass_material") or "").strip()
        if not natpis:
            return
        indeks = self.materijal.findText(natpis)
        if indeks < 0:
            return
        if indeks == self.materijal.currentIndex():
            self._materijal_izabran()
            return
        self.materijal.setCurrentIndex(indeks)

    def _natpis_izabranog(self):
        materijal = self.materijal.currentData()
        if isinstance(materijal, dict):
            return _natpis_materijala(materijal)
        return ""

    def _osvezi_kant_materijale(self):
        element = self._natpis_izabranog()
        dozvoljeni = dozvoljeni_kant_materijali(element, self._projekat)
        for kljuc, combo in self._kant_materijal.items():
            if self._kant_prati.get(kljuc, True):
                cilj = element
            else:
                cilj = combo.currentText()
                if cilj not in dozvoljeni:
                    cilj = element
                    self._kant_prati[kljuc] = True
            combo.blockSignals(True)
            combo.clear()
            for natpis in dozvoljeni:
                combo.addItem(natpis, natpis)
            indeks = combo.findText(cilj) if cilj else -1
            combo.setCurrentIndex(indeks if indeks >= 0 else (0 if combo.count() else -1))
            combo.blockSignals(False)

    def _kant_materijal_rucno(self, kljuc):
        self._kant_prati[kljuc] = self._kant_materijal[kljuc].currentText() == self._natpis_izabranog()

    def _materijal_izabran(self, _indeks=None):
        self._pix = self._ucitaj_sliku(self.materijal.currentData())
        self._osvezi_kant_materijale()
        self._osvezi_crtez()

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

    def _okreni_teksturu(self):
        materijal = self.materijal.currentData()
        if not (isinstance(materijal, dict) and materijal.get("texture")):
            return
        self._okret = (self._okret + 1) % 2
        self._osvezi_crtez()

    def _kant_vrednosti(self):
        return {kljuc: self._kant[kljuc].currentData() or "" for kljuc in _IVICE}

    def _kant_materijali_vrednosti(self):
        vrednosti = {}
        for kljuc in _IVICE:
            if not (self._kant[kljuc].currentData() or ""):
                vrednosti[kljuc] = ""
                continue
            vrednosti[kljuc] = self._kant_materijal[kljuc].currentText().strip()
        return vrednosti

    def _osvezi_prikaz_kant_materijala(self):
        for kljuc in _IVICE:
            self._kant_materijal[kljuc].setVisible(bool(self._kant[kljuc].currentData() or ""))

    def _osvezi_crtez(self, *_args):
        self._osvezi_prikaz_kant_materijala()
        materijal = self.materijal.currentData()
        tekstura = bool(materijal.get("texture")) if isinstance(materijal, dict) else False
        if not tekstura:
            self._okret = 0
        self.crtez.okreni.setVisible(tekstura)
        okret = _okret_prikaza(materijal, self._okret)
        self.crtez.postavi(
            self.duzina.value(),
            self.sirina.value(),
            self._kant_vrednosti(),
            tekstura,
            self._pix,
            okret,
        )

    def specifikacija(self):
        materijal = self.materijal.currentData()
        if not isinstance(materijal, dict):
            materijal = None
        spec = PanelSpec(
            name="",
            length=self.duzina.value(),
            width=self.sirina.value(),
            thickness=self._debljina(),
            material=materijal,
            edges=self._kant_vrednosti(),
            edge_materials=self._kant_materijali_vrednosti(),
            texture_turn=self._okret if isinstance(materijal, dict) and materijal.get("texture") else 0,
        )
        return proveri(spec)

    def _prihvati(self):
        try:
            self.specifikacija()
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(self, "Element", str(greska))
            return
        self.accept()
