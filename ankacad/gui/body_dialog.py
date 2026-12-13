"""Prozor za telo iz Part Design-a: isti izbor kao element, kontura ostaje oblik tela."""

import math
import os

from ankacad import CACHE_PATH, DATA_DIR, THUMB_DIR
from ankacad.core.kant import ucitaj as ucitaj_kant
from ankacad.core.materials import lokalni_thumb, ucitaj as ucitaj_materijale
from ankacad.core.outline import broj_smerova, sledeci_smer
from ankacad.core.panel import dozvoljeni_kant_materijali, materijali_elementa
from ankacad.gui.materials_dialog import pix_iz_fajla
from ankacad.gui.panel_dialog import _ikona_okretanja, _natpis_materijala, _projekat_dokumenta, oznaci_materijal
from ankacad.qt import QtCore, QtGui, QtWidgets, samo_zatvori
from ankacad.settings import api_host

KANT_PATH = os.path.join(DATA_DIR, "kant.json")


def _mm(vrednost):
    broj = round(float(vrednost), 1)
    if broj == int(broj):
        return f"{int(broj)} mm"
    return f"{broj:.1f} mm"


class CrtezKonture(QtWidgets.QWidget):
    """Kontura tela. Žica trougla ide duž izabrane ivice. Krug ima jedan smer."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._kontura = None
        self._kant = {}
        self._okret = 0
        self._pix = QtGui.QPixmap()
        self._tekstura = False
        self.setMinimumSize(420, 240)
        self.okreni = QtWidgets.QToolButton(self)
        self.okreni.setIcon(_ikona_okretanja())
        self.okreni.setIconSize(QtCore.QSize(18, 18))
        self.okreni.setFixedSize(28, 28)
        self.okreni.setAutoRaise(True)
        self.okreni.setToolTip("Smer teksture")
        self.okreni.setCursor(QtCore.Qt.PointingHandCursor)

    def postavi(self, kontura, kant, okret, tekstura, slika):
        self._kontura = kontura
        self._kant = dict(kant or {})
        self._okret = int(okret or 0)
        self._tekstura = bool(tekstura)
        self._pix = slika if slika is not None and not slika.isNull() else QtGui.QPixmap()
        self.okreni.setVisible(self._tekstura and broj_smerova((kontura or {}).get("oblik")) > 1)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.okreni.move(self.width() - self.okreni.width() - 6, 6)
        self.okreni.raise_()

    def paintEvent(self, _event):
        slikar = QtGui.QPainter(self)
        slikar.setRenderHint(QtGui.QPainter.Antialiasing, True)
        slikar.fillRect(self.rect(), QtGui.QColor("#f4f4f2"))
        kontura = self._kontura or {}
        mapa, centar = self._mapa(kontura)
        if mapa is None:
            slikar.end()
            return
        tekst = QtGui.QColor("#1a1a1a")
        self._ispuna(slikar, kontura, mapa)
        slikar.setPen(QtGui.QPen(tekst, 1.4))
        slikar.setBrush(QtCore.Qt.NoBrush)
        if kontura.get("oblik") == "krug" and kontura.get("krug"):
            krug = kontura["krug"]
            poluprecnik = self._skala * float(krug["r"])
            sredina = mapa(*krug["centar2"])
            slikar.drawEllipse(sredina, poluprecnik, poluprecnik)
            if self._kant.get("K1"):
                slikar.setPen(QtGui.QPen(QtGui.QColor("#c47b2b"), 7))
                slikar.drawEllipse(sredina, poluprecnik, poluprecnik)
            slikar.setPen(tekst)
            slikar.drawText(
                QtCore.QRectF(sredina.x() - 40, sredina.y() + poluprecnik + 8, 80, 16),
                QtCore.Qt.AlignCenter,
                "K1",
            )
        else:
            for indeks, ivica in enumerate(kontura.get("ivice") or []):
                a = mapa(*ivica["a2"])
                b = mapa(*ivica["b2"])
                if self._kant.get(f"K{indeks + 1}"):
                    slikar.setPen(QtGui.QPen(QtGui.QColor("#c47b2b"), 7, QtCore.Qt.SolidLine, QtCore.Qt.FlatCap))
                    slikar.drawLine(a, b)
            slikar.setPen(QtGui.QPen(tekst, 1.4))
            for ivica in kontura.get("ivice") or []:
                slikar.drawLine(mapa(*ivica["a2"]), mapa(*ivica["b2"]))
            slikar.setPen(tekst)
            for indeks, ivica in enumerate(kontura.get("ivice") or []):
                self._oznaka(slikar, mapa, centar, ivica, f"K{indeks + 1}")
        if self._tekstura and kontura.get("oblik") == "trougao":
            self._strelica(slikar, kontura, mapa, centar)
        slikar.end()

    def _mapa(self, kontura):
        tacke = []
        if kontura.get("oblik") == "krug" and kontura.get("krug"):
            cx, cy = kontura["krug"]["centar2"]
            r = float(kontura["krug"]["r"])
            tacke = [(cx - r, cy - r), (cx + r, cy + r)]
        else:
            for ivica in kontura.get("ivice") or []:
                tacke.append(ivica["a2"])
                tacke.append(ivica["b2"])
        if not tacke:
            return None, None
        minx = min(tacka[0] for tacka in tacke)
        maxx = max(tacka[0] for tacka in tacke)
        miny = min(tacka[1] for tacka in tacke)
        maxy = max(tacka[1] for tacka in tacke)
        sirina = max(maxx - minx, 1.0)
        visina = max(maxy - miny, 1.0)
        margina = 42
        polje_w = max(self.width() - 2 * margina, 40)
        polje_h = max(self.height() - 2 * margina, 40)
        self._skala = min(polje_w / sirina, polje_h / visina)
        ox = margina + (polje_w - sirina * self._skala) / 2
        oy = margina + (polje_h - visina * self._skala) / 2

        def mapa(x, y):
            return QtCore.QPointF(ox + (x - minx) * self._skala, oy + (maxy - y) * self._skala)

        sredina = mapa((minx + maxx) / 2.0, (miny + maxy) / 2.0)
        return mapa, sredina

    def _putanja(self, kontura, mapa):
        putanja = QtGui.QPainterPath()
        if kontura.get("oblik") == "krug" and kontura.get("krug"):
            cx, cy = kontura["krug"]["centar2"]
            r = float(kontura["krug"]["r"])
            sredina = mapa(cx, cy)
            poluprecnik = self._skala * r
            putanja.addEllipse(sredina, poluprecnik, poluprecnik)
            return putanja
        ivice = kontura.get("ivice") or []
        if not ivice:
            return putanja
        prva = mapa(*ivice[0]["a2"])
        putanja.moveTo(prva)
        for ivica in ivice:
            putanja.lineTo(mapa(*ivica["b2"]))
        putanja.closeSubpath()
        return putanja

    def _ispuna(self, slikar, kontura, mapa):
        putanja = self._putanja(kontura, mapa)
        if putanja.isEmpty():
            return
        if self._pix.isNull():
            slikar.save()
            slikar.setClipPath(putanja)
            slikar.fillPath(putanja, QtGui.QColor("#fff"))
            slikar.restore()
            return
        smerovi = kontura.get("smerovi2") or [(1.0, 0.0)]
        indeks = 0 if broj_smerova(kontura.get("oblik")) <= 1 else self._okret % len(smerovi)
        dx, dy = smerovi[indeks]
        ugao = math.degrees(math.atan2(-dy, dx)) - 90
        okvir = putanja.boundingRect()
        slikar.save()
        slikar.setClipPath(putanja)
        slikar.translate(okvir.center())
        slikar.rotate(ugao)
        cilj = QtCore.QSize(max(int(okvir.width()), 1), max(int(okvir.height()), 1))
        skaliran = self._pix.scaled(cilj, QtCore.Qt.KeepAspectRatioByExpanding, QtCore.Qt.SmoothTransformation)
        slikar.drawPixmap(-skaliran.width() // 2, -skaliran.height() // 2, skaliran)
        slikar.restore()

    def _oznaka(self, slikar, mapa, centar, ivica, tekst):
        a = mapa(*ivica["a2"])
        b = mapa(*ivica["b2"])
        sredina = QtCore.QPointF((a.x() + b.x()) / 2.0, (a.y() + b.y()) / 2.0)
        od = sredina - centar
        duzina = math.hypot(od.x(), od.y()) or 1.0
        spolja = QtCore.QPointF(sredina.x() + od.x() / duzina * 16, sredina.y() + od.y() / duzina * 16)
        slikar.drawText(QtCore.QRectF(spolja.x() - 16, spolja.y() - 8, 32, 16), QtCore.Qt.AlignCenter, tekst)

    def _strelica(self, slikar, kontura, mapa, centar):
        ivice = kontura.get("ivice") or []
        if not ivice:
            return
        ivica = ivice[self._okret % len(ivice)]
        a = mapa(*ivica["a2"])
        b = mapa(*ivica["b2"])
        dx, dy = b.x() - a.x(), b.y() - a.y()
        duzina = math.hypot(dx, dy) or 1.0
        dx, dy = dx / duzina, dy / duzina
        start = QtCore.QPointF(centar.x() - dx * 18, centar.y() - dy * 18)
        kraj = QtCore.QPointF(centar.x() + dx * 22, centar.y() + dy * 22)
        slikar.setPen(QtGui.QPen(QtGui.QColor("#1a1a1a"), 1.6))
        slikar.drawLine(start, kraj)
        levo = QtCore.QPointF(kraj.x() - dx * 8 - dy * 4, kraj.y() - dy * 8 + dx * 4)
        desno = QtCore.QPointF(kraj.x() - dx * 8 + dy * 4, kraj.y() - dy * 8 - dx * 4)
        slikar.setBrush(QtGui.QColor("#1a1a1a"))
        slikar.drawPolygon([kraj, levo, desno])


class ElementIzTelaDijalog(QtWidgets.QDialog):
    def __init__(self, kontura, parent=None, pocetno=None):
        super().__init__(parent)
        self.setWindowTitle("Element")
        samo_zatvori(self)
        self.setMinimumWidth(640)
        self.resize(640, 620)
        self._kontura = kontura
        self._projekat = _projekat_dokumenta()
        self._materijali = materijali_elementa(
            ucitaj_materijale(CACHE_PATH).get("materijali") or [],
            self._projekat,
        )
        self._kljucevi = [f"K{indeks + 1}" for indeks in range(len(kontura.get("ivice") or []))]
        self._kant_prati = {kljuc: True for kljuc in self._kljucevi}
        katalog = ucitaj_kant(KANT_PATH)
        self._pix = QtGui.QPixmap()
        self._okret = 0

        raspored = QtWidgets.QVBoxLayout(self)
        forma = QtWidgets.QFormLayout()
        forma.addRow("Dužina:", self._mera(kontura["duzina"]))
        forma.addRow("Širina:", self._mera(kontura["sirina"]))
        forma.addRow("Debljina:", self._mera(kontura["debljina"]))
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
        raspored.addLayout(forma)

        self.crtez = CrtezKonture()
        self.crtez.okreni.clicked.connect(self._okreni)
        raspored.addWidget(self.crtez, 1)

        grupa = QtWidgets.QGroupBox("Kant trake")
        kant_forma = QtWidgets.QFormLayout(grupa)
        kant_forma.setContentsMargins(10, 14, 10, 10)
        kant_forma.setSpacing(12)
        self._kant = {}
        self._kant_materijal = {}
        for indeks, kljuc in enumerate(self._kljucevi):
            combo = QtWidgets.QComboBox()
            combo.addItem("bez", "")
            for traka in katalog["trake"]:
                combo.addItem(f"{traka} mm", traka)
            combo.currentIndexChanged.connect(self._osvezi)
            self._kant[kljuc] = combo
            izbor = QtWidgets.QComboBox()
            izbor.setMinimumWidth(220)
            izbor.setToolTip("Materijal kant trake")
            izbor.setVisible(False)
            izbor.currentIndexChanged.connect(lambda _i, k=kljuc: self._rucno(k))
            self._kant_materijal[kljuc] = izbor
            red = QtWidgets.QWidget()
            red_raspored = QtWidgets.QHBoxLayout(red)
            red_raspored.setContentsMargins(0, 0, 0, 0)
            red_raspored.addWidget(combo)
            red_raspored.addWidget(izbor, 1)
            natpis = f"{kljuc}  ({_mm(kontura['ivice'][indeks]['duzina'])})"
            kant_forma.addRow(natpis + ":", red)
        self._osvezi_kant_materijale()
        raspored.addWidget(grupa)
        if pocetno:
            self._primeni_pocetno(pocetno)
        else:
            self._postavi_korpus()
            self._osvezi()

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self._prihvati)
        dugmad.rejected.connect(self.reject)
        raspored.addWidget(dugmad)

    def _mera(self, vrednost):
        polje = QtWidgets.QSpinBox()
        polje.setRange(1, 10000)
        polje.setSuffix(" mm")
        polje.setValue(max(1, int(round(float(vrednost)))))
        polje.setEnabled(False)
        return polje

    def _ucitaj_sliku(self, materijal):
        if not isinstance(materijal, dict):
            return QtGui.QPixmap()
        try:
            host = api_host()
        except Exception:
            host = ""
        return pix_iz_fajla(lokalni_thumb(materijal, THUMB_DIR, host))

    def _primeni_pocetno(self, pocetno):
        oznaci_materijal(self.materijal, pocetno.get("materijal"))
        kant = pocetno.get("kant") or {}
        for kljuc in self._kljucevi:
            stanje = kant.get(kljuc) or {}
            self._kant[kljuc].blockSignals(True)
            indeks = self._kant[kljuc].findData(str(stanje.get("traka") or ""))
            self._kant[kljuc].setCurrentIndex(indeks if indeks >= 0 else 0)
            self._kant[kljuc].blockSignals(False)
            self._kant_prati[kljuc] = bool(stanje.get("prati", True))
        self._osvezi_kant_materijale()
        for kljuc in self._kljucevi:
            stanje = kant.get(kljuc) or {}
            if stanje.get("prati", True) or not stanje.get("materijal"):
                continue
            combo = self._kant_materijal[kljuc]
            indeks = combo.findText(str(stanje.get("materijal") or ""))
            if indeks >= 0:
                combo.setCurrentIndex(indeks)
        self._okret = int(pocetno.get("okret") or 0)
        self._osvezi()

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

    def _rucno(self, kljuc):
        self._kant_prati[kljuc] = self._kant_materijal[kljuc].currentText() == self._natpis_izabranog()

    def _materijal_izabran(self, _indeks=None):
        self._pix = self._ucitaj_sliku(self.materijal.currentData())
        self._osvezi_kant_materijale()
        self._osvezi()

    def _okreni(self):
        materijal = self.materijal.currentData()
        if not (isinstance(materijal, dict) and materijal.get("texture")):
            return
        self._okret = sledeci_smer(self._kontura.get("oblik"), self._okret)
        self._osvezi()

    def _osvezi(self, *_args):
        for kljuc in self._kljucevi:
            self._kant_materijal[kljuc].setVisible(bool(self._kant[kljuc].currentData() or ""))
        materijal = self.materijal.currentData()
        tekstura = bool(materijal.get("texture")) if isinstance(materijal, dict) else False
        if not tekstura or self._kontura.get("oblik") == "krug":
            self._okret = 0
        self.crtez.postavi(
            self._kontura,
            {kljuc: self._kant[kljuc].currentData() or "" for kljuc in self._kljucevi},
            self._okret,
            tekstura,
            self._pix,
        )

    def vrednosti(self):
        materijal = self.materijal.currentData()
        if not isinstance(materijal, dict):
            raise ValueError("Izaberi materijal.")
        oblik = self._kontura.get("oblik")
        okret = 0
        if oblik != "krug" and materijal.get("texture"):
            okret = int(self._okret or 0) % broj_smerova(oblik)
        ivice = {}
        natpisi = {}
        for kljuc in _svi_kljucevi():
            traka = ""
            natpis = ""
            if kljuc in self._kant:
                traka = str(self._kant[kljuc].currentData() or "")
                if traka:
                    natpis = self._kant_materijal[kljuc].currentText().strip()
            ivice[kljuc] = traka
            natpisi[kljuc] = natpis
        return {"materijal": materijal, "okret": okret, "ivice": ivice, "materijali": natpisi}

    def _prihvati(self):
        try:
            self.vrednosti()
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(self, "Element", str(greska))
            return
        self.accept()


def _svi_kljucevi():
    return ("K1", "K2", "K3", "K4")
