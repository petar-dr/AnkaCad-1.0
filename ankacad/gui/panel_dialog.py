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


def _ikona_okretanja(boja="#1d4e89"):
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
        self.setMinimumSize(420, 240)
        self.okreni = QtWidgets.QToolButton(self)
        self.okreni.setIcon(_ikona_okretanja())
        self.okreni.setIconSize(QtCore.QSize(18, 18))
        self.okreni.setFixedSize(28, 28)
        self.okreni.setAutoRaise(True)
        self.okreni.setCursor(QtCore.Qt.PointingHandCursor)
        self.okreni.setStyleSheet(
            "QToolButton { background: #fff; border: 1px solid #ccc; border-radius: 4px; }"
            "QToolButton:hover { background: #eef3f8; border-color: #1d4e89; }"
        )

    def postavi(self, duzina, sirina, kant, tekstura=False):
        self._duzina = max(float(duzina or 1), 1.0)
        self._sirina = max(float(sirina or 1), 1.0)
        self._kant = dict(kant or {})
        self._tekstura = bool(tekstura)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.okreni.move(self.width() - self.okreni.width() - 6, 6)
        self.okreni.raise_()

    def paintEvent(self, _event):
        slikar = QtGui.QPainter(self)
        slikar.setRenderHint(QtGui.QPainter.Antialiasing, True)
        slikar.fillRect(self.rect(), QtGui.QColor("#f7f7f5"))
        levo, desno, gore, dole = 72, 40, 22, 42
        raspolozivo_w = max(self.width() - levo - desno, 40)
        raspolozivo_h = max(self.height() - gore - dole, 40)
        duza = max(self._duzina, self._sirina, 1.0)
        skala = min(raspolozivo_w, raspolozivo_h) / duza
        rw = skala * self._duzina
        rh = skala * self._sirina
        x = levo + (raspolozivo_w - rw) / 2
        y = gore + (raspolozivo_h - rh) / 2
        rect = QtCore.QRectF(x, y, rw, rh)
        slikar.setPen(QtGui.QPen(QtGui.QColor("#222"), 1.4))
        slikar.setBrush(QtGui.QColor("#fff"))
        slikar.drawRect(rect)
        self._trake(slikar, rect)
        if self._tekstura:
            self._strelica(slikar, rect)
        slikar.setPen(QtGui.QColor("#222"))
        slikar.drawText(
            QtCore.QRectF(rect.left(), rect.bottom() + 2, rect.width(), 16),
            QtCore.Qt.AlignHCenter,
            self._mm(self._duzina),
        )
        self._mm_uspravno(slikar, rect.left() - 18, rect.top(), rect.height(), self._mm(self._sirina))
        self._oznaka(slikar, rect.center().x(), rect.bottom() + 20, "K1")
        self._oznaka(slikar, rect.center().x(), rect.top() - 18, "K2")
        self._oznaka(slikar, rect.left() - 52, rect.center().y() - 8, "K3")
        self._oznaka(slikar, rect.right() + 12, rect.center().y() - 8, "K4")
        slikar.end()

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

    def _strelica(self, slikar, rect):
        slikar.setPen(QtGui.QPen(QtGui.QColor("#1d4e89"), 1.6))
        cy = rect.center().y()
        x1 = rect.left() + rect.width() * 0.28
        x2 = rect.right() - rect.width() * 0.28
        slikar.drawLine(QtCore.QPointF(x1, cy), QtCore.QPointF(x2, cy))
        slikar.drawLine(QtCore.QPointF(x2, cy), QtCore.QPointF(x2 - 8, cy - 5))
        slikar.drawLine(QtCore.QPointF(x2, cy), QtCore.QPointF(x2 - 8, cy + 5))

    def _oznaka(self, slikar, x, y, tekst):
        slikar.setPen(QtGui.QColor("#333"))
        slikar.drawText(QtCore.QRectF(x - 14, y, 28, 16), QtCore.Qt.AlignCenter, tekst)


class PregledTeksture(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pix = QtGui.QPixmap()
        self._natpis = "bez materijala"
        self.setFixedSize(160, 160)

    def postavi(self, slika=None, natpis=""):
        self._pix = slika if slika is not None and not slika.isNull() else QtGui.QPixmap()
        self._natpis = "" if not self._pix.isNull() else (natpis or "")
        self.update()

    def paintEvent(self, _event):
        slikar = QtGui.QPainter(self)
        slikar.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)
        slikar.fillRect(self.rect(), QtGui.QColor("#f7f7f5"))
        slikar.setPen(QtGui.QPen(QtGui.QColor("#ccc"), 1))
        slikar.drawRect(self.rect().adjusted(0, 0, -1, -1))
        pix = self._pix
        if not pix.isNull():
            unutra = self.rect().adjusted(8, 8, -8, -8)
            skaliran = pix.scaled(
                unutra.size(), QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation
            )
            x = unutra.x() + (unutra.width() - skaliran.width()) // 2
            y = unutra.y() + (unutra.height() - skaliran.height()) // 2
            slikar.drawPixmap(x, y, skaliran)
        else:
            slikar.setRenderHint(QtGui.QPainter.Antialiasing, True)
            unutra = self.rect().adjusted(42, 42, -43, -43)
            slikar.setPen(QtGui.QPen(QtGui.QColor("#8a8a8a"), 3, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
            slikar.drawLine(unutra.topLeft(), unutra.bottomRight())
            slikar.drawLine(unutra.topRight(), unutra.bottomLeft())
        slikar.end()


class PanelDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None):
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

        self.pregled = PregledTeksture()
        layout.addWidget(self.pregled, 0, QtCore.Qt.AlignHCenter)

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
        self._postavi_korpus()
        self._osvezi_crtez()

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self._prihvati)
        dugmad.rejected.connect(self.reject)
        layout.addWidget(dugmad)

    def _spin(self, minimum, maximum, vrednost):
        spin = QtWidgets.QDoubleSpinBox()
        spin.setRange(minimum, maximum)
        spin.setDecimals(1)
        spin.setSuffix(" mm")
        spin.setValue(vrednost)
        return spin

    def _ucitaj_sliku(self, materijal):
        if not isinstance(materijal, dict):
            return QtGui.QPixmap()
        try:
            host = api_host()
        except Exception:
            host = ""
        return pix_iz_fajla(lokalni_thumb(materijal, THUMB_DIR, host))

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
        duzina = self.duzina.value()
        sirina = self.sirina.value()
        self.duzina.blockSignals(True)
        self.sirina.blockSignals(True)
        self.duzina.setValue(sirina)
        self.sirina.setValue(duzina)
        self.duzina.blockSignals(False)
        self.sirina.blockSignals(False)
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
        self.crtez.postavi(
            self.duzina.value(),
            self.sirina.value(),
            self._kant_vrednosti(),
            tekstura,
        )
        natpis = "" if isinstance(self.materijal.currentData(), dict) else "bez materijala"
        self.pregled.postavi(self._pix, natpis)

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
        )
        return proveri(spec)

    def _prihvati(self):
        try:
            self.specifikacija()
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(self, "Element", str(greska))
            return
        self.accept()
