import FreeCAD
import FreeCADGui

from ankacad.core.project import obavezno_popunjeno
from ankacad.objects.project import IME, get_project_data
from ankacad.qt import QtCore, QtGui, QtWidgets

TOOLBAR = "AnkaCad 1.0"
MENU = "AnkaCad 1.0"

_KREIRAJ = "CmdCreateProject"
_OSTALI = (
    "AnkaCad1_Element",
    "AnkaCad1_Korpus",
    "AnkaCad1_Vrata",
    "AnkaCad1_KrojnaLista",
    "AnkaCad1_Podesavanja",
    "AnkaCad1_Reset",
)
_NATPISI = {
    _KREIRAJ: "Kreiraj projekat",
    "AnkaCad1_Element": "Element",
    "AnkaCad1_Korpus": "Korpus",
    "AnkaCad1_Vrata": "Vrata",
    "AnkaCad1_Kantovanje": "Kantovanje",
    "AnkaCad1_Sklop": "Kreiraj sklop",
    "AnkaCad1_KrojnaLista": "Lista elemenata",
    "AnkaCad1_Materijali": "Materijali",
    "AnkaCad1_Podesavanja": "Podešavanja",
    "AnkaCad1_Reset": "Reset",
}
_posmatrac = None
_sacuvane = {}


def _projekat_spreman():
    try:
        return obavezno_popunjeno(get_project_data(FreeCAD.ActiveDocument))
    except Exception:
        return False


def _komanda(akcija):
    polja = []
    for metod in ("objectName", "text", "iconText", "toolTip", "statusTip", "whatsThis"):
        fn = getattr(akcija, metod, None)
        if fn is None:
            continue
        try:
            polja.append(str(fn() or "").replace("&", "").strip())
        except Exception:
            pass
    try:
        polja.append(str(akcija.data() or "").strip())
    except Exception:
        pass
    for tekst in polja:
        if tekst in _NATPISI:
            return tekst
        for komanda, natpis in _NATPISI.items():
            if tekst == natpis:
                return komanda
    return ""


def _nadji(komanda):
    akcija = _sacuvane.get(komanda)
    if akcija is not None:
        return akcija
    try:
        prozor = FreeCADGui.getMainWindow()
    except Exception:
        return None
    if prozor is None:
        return None
    for akcija in prozor.findChildren(QtGui.QAction):
        if _komanda(akcija) == komanda:
            _sacuvane[komanda] = akcija
            return akcija
    return None


def _uskladi(traka, spreman):
    zeljene = list(_OSTALI) if spreman else [_KREIRAJ]
    nepoznate = []
    ima_poznatih = False
    for akcija in list(traka.actions()):
        if akcija is None or akcija.isSeparator():
            continue
        komanda = _komanda(akcija)
        if not komanda:
            nepoznate.append(akcija)
            continue
        ima_poznatih = True
        _sacuvane[komanda] = akcija
        if komanda not in zeljene:
            traka.removeAction(akcija)
    if not spreman and not ima_poznatih:
        for akcija in nepoznate[1:]:
            traka.removeAction(akcija)
    prisutne = []
    for akcija in traka.actions():
        if akcija is None or akcija.isSeparator():
            continue
        komanda = _komanda(akcija)
        if komanda:
            prisutne.append(komanda)
            _sacuvane[komanda] = akcija
    for komanda in zeljene:
        if komanda in prisutne:
            continue
        akcija = _nadji(komanda)
        if akcija is not None:
            traka.addAction(akcija)


def natpis_na_traci():
    try:
        prozor = FreeCADGui.getMainWindow()
    except Exception:
        return
    if prozor is None:
        return
    spreman = _projekat_spreman()
    prazna = QtGui.QIcon()
    for traka in prozor.findChildren(QtWidgets.QToolBar):
        naslov = (traka.windowTitle() or "") + " " + (traka.objectName() or "")
        if TOOLBAR not in naslov and "AnkaCad_1.0" not in naslov:
            continue
        _uskladi(traka, spreman)
        for akcija in traka.actions():
            if akcija is None or akcija.isSeparator():
                continue
            tekst = str(akcija.text() or "").replace("&", "").strip()
            akcija.setIcon(prazna)
            dugme = traka.widgetForAction(akcija)
            if dugme is None:
                continue
            try:
                dugme.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
                dugme.setIcon(prazna)
                if tekst:
                    dugme.setText(tekst)
            except Exception:
                pass


def zakazi_natpis():
    QtCore.QTimer.singleShot(0, natpis_na_traci)
    QtCore.QTimer.singleShot(300, natpis_na_traci)
    QtCore.QTimer.singleShot(1000, natpis_na_traci)


class _Posmatrac:
    def slotActivateDocument(self, _doc):
        zakazi_natpis()

    def slotCreatedDocument(self, _doc):
        zakazi_natpis()

    def slotDeletedDocument(self, _doc):
        zakazi_natpis()

    def slotUndoDocument(self, _doc):
        zakazi_natpis()

    def slotRedoDocument(self, _doc):
        zakazi_natpis()

    def slotDeletedObject(self, _obj):
        zakazi_natpis()

    def slotChangedObject(self, obj, prop):
        if prop in ("ProjectName", "CarcassMaterial", "FrontMaterial") and getattr(obj, "Name", "") == IME:
            zakazi_natpis()


def prati_dokumente():
    global _posmatrac
    if _posmatrac is not None:
        return
    _posmatrac = _Posmatrac()
    FreeCAD.addDocumentObserver(_posmatrac)
