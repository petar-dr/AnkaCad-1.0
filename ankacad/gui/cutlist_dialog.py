import FreeCAD

from ankacad.core.cutlist import KOLONE, redovi
from ankacad.objects.panel import specifikacije
from ankacad.qt import QtCore, QtGui, QtWidgets, samo_zatvori

_prozor = None
_SREDINA = {"rb", "kolicina", "duzina", "sirina", "debljina", "sklop", "k1", "k2", "k3", "k4"}
_TEZINA = {
    "rb": 2,
    "oznaka": 4,
    "duzina": 4,
    "k1": 5,
    "k2": 5,
    "sirina": 4,
    "k3": 5,
    "k4": 5,
    "materijal": 12,
    "debljina": 4,
    "kolicina": 4,
    "sklop": 4,
}


class KrojnaListaProzor(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Lista elemenata")
        try:
            self.setWindowModality(QtCore.Qt.ApplicationModal)
        except Exception:
            self.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.setWindowFlag(QtCore.Qt.Window, True)
        samo_zatvori(self)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
        self.setMinimumSize(1200, 520)
        self.resize(1400, 640)
        raspored = QtWidgets.QVBoxLayout(self)
        raspored.setContentsMargins(0, 0, 0, 0)
        raspored.setSpacing(0)
        self.traka = QtWidgets.QToolBar()
        self.traka.setObjectName("AnkaCadKrojnaListaTraka")
        self.traka.setMovable(False)
        self.traka.setFloatable(False)
        self.traka.setMinimumHeight(36)
        raspored.addWidget(self.traka)
        omot = QtWidgets.QWidget()
        unutra = QtWidgets.QVBoxLayout(omot)
        unutra.setContentsMargins(8, 8, 8, 8)
        self.tabela = QtWidgets.QTableWidget(0, len(KOLONE))
        self.tabela.setHorizontalHeaderLabels([naslov for _kljuc, naslov in KOLONE])
        self.tabela.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tabela.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tabela.setAlternatingRowColors(True)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setWordWrap(True)
        self.tabela.setTextElideMode(QtCore.Qt.ElideNone)
        self.tabela.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        zaglavlje = self.tabela.horizontalHeader()
        try:
            zaglavlje.setSectionResizeMode(QtWidgets.QHeaderView.Fixed)
        except Exception:
            zaglavlje.setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Fixed)
        zaglavlje.setStretchLastSection(False)
        zaglavlje.setMinimumSectionSize(1)
        self._hover_red = -1
        self.tabela.setMouseTracking(True)
        self.tabela.viewport().setMouseTracking(True)
        self.tabela.cellEntered.connect(self._hover)
        self.tabela.viewport().installEventFilter(self)
        unutra.addWidget(self.tabela)
        raspored.addWidget(omot, 1)

    def showEvent(self, event):
        self.osvezi()
        super().showEvent(event)

    def osvezi(self):
        try:
            doc = FreeCAD.ActiveDocument
        except Exception:
            doc = None
        stavke = redovi(specifikacije(doc))
        self._hover_red = -1
        self.tabela.setRowCount(len(stavke))
        for red_indeks, red in enumerate(stavke):
            for kolona, (kljuc, _naslov) in enumerate(KOLONE):
                celija = QtWidgets.QTableWidgetItem(red.get(kljuc, ""))
                celija.setFlags(celija.flags() & ~QtCore.Qt.ItemIsEditable)
                if kljuc in _SREDINA:
                    celija.setTextAlignment(QtCore.Qt.AlignHCenter | QtCore.Qt.AlignVCenter)
                else:
                    celija.setTextAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
                self.tabela.setItem(red_indeks, kolona, celija)
        self._rasporedi_kolone()

    def eventFilter(self, obj, event):
        try:
            izlaz = QtCore.QEvent.Leave
        except Exception:
            izlaz = QtCore.QEvent.Type.Leave
        if obj is self.tabela.viewport() and event.type() == izlaz:
            self._hover(-1, 0)
        return super().eventFilter(obj, event)

    def _hover(self, red, _kolona):
        if red == self._hover_red:
            return
        self._oboj(self._hover_red, None)
        self._hover_red = red
        self._oboj(red, self._boja_hovera())

    def _boja_hovera(self):
        paleta = self.tabela.palette()
        try:
            osnova = paleta.color(QtGui.QPalette.Base)
            akcenat = paleta.color(QtGui.QPalette.Highlight)
        except Exception:
            osnova = paleta.color(QtGui.QPalette.ColorRole.Base)
            akcenat = paleta.color(QtGui.QPalette.ColorRole.Highlight)
        return QtGui.QColor(
            int(osnova.red() * 0.78 + akcenat.red() * 0.22),
            int(osnova.green() * 0.78 + akcenat.green() * 0.22),
            int(osnova.blue() * 0.78 + akcenat.blue() * 0.22),
        )

    def _oboj(self, red, boja):
        if red < 0 or red >= self.tabela.rowCount():
            return
        for kolona in range(self.tabela.columnCount()):
            celija = self.tabela.item(red, kolona)
            if celija is None:
                continue
            if boja is None:
                celija.setData(QtCore.Qt.BackgroundRole, None)
            else:
                celija.setBackground(boja)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._rasporedi_kolone()

    def _rasporedi_kolone(self, ponovo=True):
        sirina = self.tabela.viewport().width()
        if sirina <= 0:
            return
        tezina = sum(_TEZINA[kljuc] for kljuc, _naslov in KOLONE) or 1
        iskorisceno = 0
        poslednja = len(KOLONE) - 1
        for indeks, (kljuc, _naslov) in enumerate(KOLONE):
            if indeks == poslednja:
                deo = max(sirina - iskorisceno, 1)
            else:
                deo = max(int(sirina * _TEZINA[kljuc] / tezina), 1)
                iskorisceno += deo
            self.tabela.setColumnWidth(indeks, deo)
        self.tabela.resizeRowsToContents()
        if ponovo and self.tabela.viewport().width() != sirina:
            self._rasporedi_kolone(False)


def otvori(parent=None):
    global _prozor
    _prozor = KrojnaListaProzor(parent)
    _prozor.destroyed.connect(_zaboravi)
    _prozor.exec()
    return _prozor


def _zaboravi(*_args):
    global _prozor
    _prozor = None
