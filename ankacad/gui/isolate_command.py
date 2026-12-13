"""Izolacija jednog elementa u 3D prikazu. Stavke idu na vrh kontekstnog menija."""

import FreeCAD
import FreeCADGui

from ankacad.objects.assembly import izabrani_elementi, je_sklop
from ankacad.objects.panel import je_element
from ankacad.qt import QtCore, QtGui, QtWidgets

try:
    _PRIKAZ = QtCore.QEvent.Show
except Exception:
    _PRIKAZ = QtCore.QEvent.Type.Show

_STANJE = None
_filter = None
_u_toku = False


def _prikaz(obj):
    return getattr(obj, "ViewObject", None)


def _vidljivost(obj):
    prikaz = _prikaz(obj)
    if prikaz is None or not hasattr(prikaz, "Visibility"):
        return None
    return bool(prikaz.Visibility)


def _postavi(obj, vidljiv):
    prikaz = _prikaz(obj)
    if prikaz is None or not hasattr(prikaz, "Visibility"):
        return
    if bool(prikaz.Visibility) == bool(vidljiv):
        return
    prikaz.Visibility = bool(vidljiv)


def _u_elementu(obj, element):
    """Objekat je sam element ili leži u njegovoj grupi (kutija, ose)."""
    vidjeni = set()
    red = [obj]
    while red:
        trenutni = red.pop()
        if trenutni is element:
            return True
        ime = str(getattr(trenutni, "Name", "") or "")
        if not ime or ime in vidjeni:
            continue
        vidjeni.add(ime)
        for roditelj in getattr(trenutni, "InList", []) or []:
            if trenutni in list(getattr(roditelj, "Group", []) or []):
                red.append(roditelj)
    return False


def _sklop_od(element):
    for roditelj in getattr(element, "InList", []) or []:
        if je_sklop(roditelj):
            return roditelj
    return None


def _snimi(doc):
    snimak = []
    for obj in list(getattr(doc, "Objects", []) or []):
        vidljiv = _vidljivost(obj)
        if vidljiv is None:
            continue
        snimak.append((obj.Name, vidljiv))
    return snimak


def izoluj(element):
    """Sakriva sve osim izabranog elementa. Sklop-roditelj ostaje, inače se krije i element."""
    global _STANJE
    doc = getattr(element, "Document", None)
    if doc is None:
        return
    if _STANJE is None:
        _STANJE = (doc.Name, _snimi(doc))
    sklop = _sklop_od(element)
    doc.openTransaction("Izoluj element")
    try:
        for obj in list(doc.Objects):
            if _vidljivost(obj) is None:
                continue
            if obj is element or obj is sklop:
                _postavi(obj, True)
                continue
            if _u_elementu(obj, element):
                continue
            _postavi(obj, False)
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()


def _vidljivi_elementi(doc):
    vidljivi = []
    ima_skriven = False
    for obj in list(getattr(doc, "Objects", []) or []):
        if not je_element(obj) or _vidljivost(obj) is None:
            continue
        if _vidljivost(obj):
            vidljivi.append(obj)
        else:
            ima_skriven = True
    return vidljivi, ima_skriven


def prikazi_sve():
    """Vraća vidljivost od pre izolacije, ili ponovo prikazuje sve elemente."""
    global _STANJE
    if _STANJE:
        ime_dok, snimak = _STANJE
        try:
            doc = FreeCAD.getDocument(ime_dok)
        except Exception:
            doc = None
        if doc is None:
            _STANJE = None
            return
        doc.openTransaction("Prikaži sve")
        try:
            for ime, vidljiv in snimak:
                obj = doc.getObject(ime)
                if obj is not None:
                    _postavi(obj, vidljiv)
        except Exception:
            doc.abortTransaction()
            raise
        doc.commitTransaction()
        _STANJE = None
        return
    doc = FreeCAD.ActiveDocument
    if doc is None:
        return
    doc.openTransaction("Prikaži sve")
    try:
        for obj in list(doc.Objects):
            if je_element(obj) or je_sklop(obj):
                _postavi(obj, True)
    except Exception:
        doc.abortTransaction()
        raise
    doc.commitTransaction()


def _izbor():
    try:
        return izabrani_elementi(FreeCADGui.Selection.getSelection())
    except Exception:
        return []


def _u_traci(meni):
    vidjeni = set()
    trenutni = meni
    while trenutni is not None and id(trenutni) not in vidjeni:
        vidjeni.add(id(trenutni))
        if isinstance(trenutni, QtWidgets.QMenuBar):
            return True
        roditelj = trenutni.parentWidget() if hasattr(trenutni, "parentWidget") else None
        if isinstance(roditelj, (QtWidgets.QMenu, QtWidgets.QMenuBar)):
            trenutni = roditelj
            continue
        return False
    return False


def _oznaka_akcije(akcija):
    tekstovi = []
    for metod in ("objectName", "data"):
        fn = getattr(akcija, metod, None)
        if fn is None:
            continue
        try:
            tekstovi.append(str(fn() or ""))
        except Exception:
            pass
    return tekstovi


def _roditelj_je_pogled(meni):
    vidzet = meni.parentWidget()
    while vidzet is not None:
        try:
            ime = vidzet.metaObject().className()
        except Exception:
            ime = type(vidzet).__name__
        if any(kljuc in ime for kljuc in ("Tree", "View3D", "Inventor", "Quarter")):
            return True
        if isinstance(vidzet, (QtWidgets.QMenuBar, QtWidgets.QToolBar)):
            return False
        vidzet = vidzet.parentWidget()
    return False


def _je_kontekst(meni):
    if _u_traci(meni):
        return False
    if _roditelj_je_pogled(meni):
        return True
    for akcija in meni.actions():
        if akcija is None or akcija.isSeparator():
            continue
        for oznaka in _oznaka_akcije(akcija):
            if oznaka.startswith("Std_"):
                return True
    return False


def _sam_na_prikazu():
    try:
        doc = FreeCAD.ActiveDocument
    except Exception:
        return False
    if doc is None:
        return False
    vidljivi, ima_skriven = _vidljivi_elementi(doc)
    return ima_skriven and len(vidljivi) == 1


def _stavke():
    stavke = []
    try:
        from ankacad.gui.edit_command import stavke as stavke_izmene

        stavke.extend(stavke_izmene())
    except Exception as greska:
        FreeCAD.Console.PrintWarning(f"AnkaCad: {greska}\n")
    try:
        from ankacad.gui.body_command import stavka_menija

        kreiraj = stavka_menija()
    except Exception:
        kreiraj = None
    if kreiraj:
        stavke.append(kreiraj)
    elementi = _izbor()
    sam = _sam_na_prikazu()
    if len(elementi) == 1 and not sam:
        telo = elementi[0]
        stavke.append(("Izoluj element", lambda telo=telo: izoluj(telo)))
    if sam:
        stavke.append(("Prikaži sve", prikazi_sve))
    if len(elementi) >= 2:
        stavke.append(("Kreiraj sklop", lambda: FreeCADGui.runCommand("AnkaCad1_Sklop")))
    return stavke


def _ocisti(meni):
    for akcija in list(meni.actions()):
        if akcija is not None and bool(akcija.property("ankacadStavka")):
            meni.removeAction(akcija)


def _ubaci(meni):
    global _u_toku
    if _u_toku or not isinstance(meni, QtWidgets.QMenu):
        return
    _u_toku = True
    try:
        if not _je_kontekst(meni):
            return
        _ocisti(meni)
        stavke = _stavke()
        if not stavke:
            return
        postojece = [akcija for akcija in meni.actions() if akcija is not None]
        prva = postojece[0] if postojece else None
        nove = []
        for natpis, poziv in stavke:
            akcija = QtGui.QAction(natpis, meni)
            akcija.setProperty("ankacadStavka", True)
            akcija.triggered.connect(lambda _cek=False, fn=poziv: fn())
            nove.append(akcija)
        if prva is None:
            meni.addActions(nove)
            return
        sidro = prva
        for akcija in reversed(nove):
            meni.insertAction(sidro, akcija)
            sidro = akcija
        razmak = meni.insertSeparator(prva)
        razmak.setProperty("ankacadStavka", True)
    finally:
        _u_toku = False


class _Filter(QtCore.QObject):
    def eventFilter(self, obj, event):
        if event.type() == _PRIKAZ:
            _ubaci(obj)
        return False


def registruj():
    global _filter
    if _filter is not None:
        return
    aplikacija = QtWidgets.QApplication.instance()
    if aplikacija is None:
        return
    _filter = _Filter()
    aplikacija.installEventFilter(_filter)
