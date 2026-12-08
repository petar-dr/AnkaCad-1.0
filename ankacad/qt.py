try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets


def _zastava(ime):
    try:
        return getattr(QtCore.Qt, ime)
    except Exception:
        return getattr(QtCore.Qt.WindowType, ime)


def samo_zatvori(prozor):
    """Naslovna traka ima samo dugme za zatvaranje."""
    zastavice = prozor.windowFlags()
    zastavice |= _zastava("CustomizeWindowHint")
    zastavice |= _zastava("WindowTitleHint")
    zastavice |= _zastava("WindowCloseButtonHint")
    zastavice &= ~_zastava("WindowMinimizeButtonHint")
    zastavice &= ~_zastava("WindowMaximizeButtonHint")
    try:
        zastavice &= ~_zastava("WindowFullscreenButtonHint")
    except Exception:
        pass
    prozor.setWindowFlags(zastavice)


__all__ = ["QtCore", "QtGui", "QtWidgets", "samo_zatvori"]
