import FreeCAD

from ankacad.core.materials import DEFAULT_API_HOST, normalizuj_api_host

PREF_GRUPA = "User parameter:BaseApp/Preferences/Mod/AnkaCad"


def _prefs():
    return FreeCAD.ParamGet(PREF_GRUPA)


def api_host():
    return normalizuj_api_host(
        _prefs().GetString("MaterijaliApiHost", DEFAULT_API_HOST) or DEFAULT_API_HOST
    )


def sacuvaj_api_host(tekst):
    host = normalizuj_api_host(tekst)
    _prefs().SetString("MaterijaliApiHost", host)
    return host


def username():
    return _prefs().GetString("MaterijaliUsername", "")


def sacuvaj_username(ime):
    _prefs().SetString("MaterijaliUsername", str(ime or "").strip())
