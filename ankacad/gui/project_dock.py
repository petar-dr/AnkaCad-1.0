import FreeCAD
import FreeCADGui

from ankacad import DATA_DIR
from ankacad.core.project import ime_dokumenta, ucitaj_sifarnik
from ankacad.gui.project_dialog import CreateProjectDialog
from ankacad.gui.toolbar import zakazi_natpis
from ankacad.objects.project import get_project_data, upisi
from ankacad.qt import QtCore, QtWidgets

NASLOV = "Projekat"
_IME = "AnkaCadProjekat"
_OVERLAYI = (
    "User parameter:BaseApp/MainWindow/DockWindows/OverlayLeft",
    "User parameter:BaseApp/MainWindow/DockWindows/OverlayRight",
    "User parameter:BaseApp/MainWindow/DockWindows/OverlayTop",
    "User parameter:BaseApp/MainWindow/DockWindows/OverlayBottom",
)
_dock = None
_posmatrac = None
_miruje = False


def _sacuvaj():
    global _miruje
    forma = getattr(_dock, "forma", None) if _dock is not None else None
    if forma is None or not forma.spremno():
        return
    podaci = forma.podaci()
    doc = FreeCAD.ActiveDocument
    stari = get_project_data(doc) if doc is not None else None
    sacuvano = False
    _miruje = True
    try:
        if doc is None:
            from ankacad.gui.project_command import _novi_dokument

            doc = _novi_dokument(podaci["name"], podaci.get("position") or "")
        doc.openTransaction("Projekat")
        try:
            upisi(doc, podaci)
            if stari:
                from ankacad.objects.project import uskladi_instance

                uskladi_instance(doc, stari, podaci)
            doc.Label = ime_dokumenta(podaci["name"], podaci.get("position") or "")
            doc.recompute()
        except Exception as greska:
            doc.abortTransaction()
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), NASLOV, str(greska))
            return
        doc.commitTransaction()
        zakazi_natpis()
        sacuvano = True
    finally:
        _miruje = False
    if sacuvano:
        from ankacad.gui.konfigurator_dock import zakazi_osvezi

        zakazi_osvezi()


def osvezi():
    if _miruje or _dock is None:
        return
    try:
        doc = FreeCAD.ActiveDocument
    except Exception:
        doc = None
    stara = getattr(_dock, "forma", None)
    forma = CreateProjectDialog(
        _dock,
        ucitaj_sifarnik(DATA_DIR),
        get_project_data(doc),
        ugradjen=True,
    )
    _dock.forma = forma
    _dock.raspored.insertWidget(0, forma)
    if stara is not None:
        stara.setParent(None)
        stara.deleteLater()


def _ima_projekat():
    try:
        return get_project_data(FreeCAD.ActiveDocument) is not None
    except Exception:
        return False


class _Posmatrac:
    def slotActivateDocument(self, _doc):
        QtCore.QTimer.singleShot(0, prikazi)

    def slotDeletedDocument(self, _doc):
        QtCore.QTimer.singleShot(0, prikazi)


def _skloni_stari_konfigurator(prozor):
    stari = prozor.findChild(QtWidgets.QDockWidget, "AnkaCadKonfigurator")
    if stari is None:
        return
    prozor.removeDockWidget(stari)
    stari.hide()
    stari.deleteLater()


def _tab(indeks):
    if _dock is None or _dock.tabovi.tabText(indeks) != "Konfigurator":
        return
    from ankacad.gui.konfigurator_dock import osvezi as osvezi_konfigurator

    osvezi_konfigurator()


def _skini_overlay():
    for put in _OVERLAYI:
        try:
            grupa = FreeCAD.ParamGet(put)
            imena = [deo for deo in (grupa.GetString("Widgets") or "").split(",") if deo and deo not in (_IME, "AnkaCadKonfigurator")]
            tekst = ",".join(imena)
            if tekst != (grupa.GetString("Widgets") or ""):
                grupa.SetString("Widgets", tekst)
        except Exception:
            pass


def _task_dock(prozor):
    for kandidat in prozor.findChildren(QtWidgets.QDockWidget):
        if kandidat.objectName() == "Tasks":
            return kandidat
    for kandidat in prozor.findChildren(QtWidgets.QDockWidget):
        if str(kandidat.windowTitle() or "") in ("Tasks", "Zadaci"):
            return kandidat
    return None


def _usidri(dock):
    _skini_overlay()
    try:
        dock.setFloating(False)
        dock.setAllowedAreas(QtCore.Qt.RightDockWidgetArea)
    except Exception:
        pass
    try:
        prozor = FreeCADGui.getMainWindow()
    except Exception:
        return
    if prozor is None:
        return
    task = _task_dock(prozor)
    if task is not None and task is not dock:
        try:
            task.setFloating(False)
        except Exception:
            pass
        prozor.addDockWidget(QtCore.Qt.RightDockWidgetArea, task)
        prozor.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)
        prozor.tabifyDockWidget(task, dock)
        dock.raise_()
    else:
        prozor.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)


def prikazi():
    global _dock, _posmatrac
    try:
        prozor = FreeCADGui.getMainWindow()
    except Exception:
        return
    if prozor is None:
        return
    if _dock is None:
        _dock = QtWidgets.QDockWidget(NASLOV, prozor)
        _dock.setObjectName(_IME)
        try:
            pomeranje = QtWidgets.QDockWidget.DockWidgetMovable
            plutanje = QtWidgets.QDockWidget.DockWidgetFloatable
        except Exception:
            pomeranje = QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetMovable
            plutanje = QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetFloatable
        _dock.setFeatures(pomeranje | plutanje)
        tabovi = QtWidgets.QTabWidget()
        _dock.tabovi = tabovi
        omot = QtWidgets.QWidget()
        raspored = QtWidgets.QVBoxLayout(omot)
        raspored.setContentsMargins(6, 6, 6, 6)
        _dock.raspored = raspored
        dugme = QtWidgets.QPushButton("Sačuvaj")
        dugme.clicked.connect(_sacuvaj)
        raspored.addWidget(dugme)
        raspored.addStretch(1)
        skrol = QtWidgets.QScrollArea()
        skrol.setWidgetResizable(True)
        skrol.setFrameShape(QtWidgets.QFrame.NoFrame)
        skrol.setWidget(omot)
        tabovi.addTab(skrol, NASLOV)
        from ankacad.gui.konfigurator_dock import napravi as napravi_konfigurator

        tabovi.addTab(napravi_konfigurator(tabovi), "Konfigurator")
        tabovi.currentChanged.connect(_tab)
        _dock.setWidget(tabovi)
        _posmatrac = _Posmatrac()
        FreeCAD.addDocumentObserver(_posmatrac)
        _skloni_stari_konfigurator(prozor)
    from ankacad.gui.konfigurator_dock import osvezi as osvezi_konfigurator

    if not _ima_projekat():
        _dock.hide()
        return
    doc = FreeCAD.ActiveDocument
    tek = not _dock.isVisible()
    sveze = getattr(_dock, "dokument", None) is not doc or tek
    if sveze:
        _dock.dokument = doc
        osvezi()
        osvezi_konfigurator()
    _dock.setWindowTitle(NASLOV)
    _usidri(_dock)
    _dock.show()
    if tek:
        _dock.raise_()


def zakazi():
    QtCore.QTimer.singleShot(0, prikazi)
    QtCore.QTimer.singleShot(400, prikazi)
    QtCore.QTimer.singleShot(1000, prikazi)
