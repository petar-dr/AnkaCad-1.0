"""Desni klik: Izmeni element, Izmeni vrata ili Izmeni korpus."""

import FreeCADGui

from ankacad import CACHE_PATH
from ankacad.core.materials import ucitaj as ucitaj_materijale
from ankacad.gui.body_dialog import ElementIzTelaDijalog
from ankacad.gui.korpus_dialog import KorpusDijalog
from ankacad.gui.panel_dialog import PanelDijalog, _projekat_dokumenta, materijal_sa_elementa, stanje_kanta
from ankacad.objects.korpus import (
    _grupe_ose,
    _procitaj_polja,
    _redosled_sklopa,
    _uvlacenje,
    _uvlacenje_horizontala,
    automatika_razmaka,
    horizontale_u_sklopu,
    izmereni_razmaci,
    izmereni_razmaci_horizontala,
    je_korpus,
    logicki_red,
    procitaj,
    vertikale_u_sklopu,
)
from ankacad.objects.korpus import azuriraj_sklop
from ankacad.objects.outline import azuriraj as azuriraj_konturu
from ankacad.objects.outline import lokalni_oblik, procitaj_oblik
from ankacad.objects.panel import azuriraj as azuriraj_element
from ankacad.objects.panel import je_element, je_kontura
from ankacad.qt import QtWidgets


def _katalog():
    return ucitaj_materijale(CACHE_PATH).get("materijali") or []


def _pocetno_elementa(element):
    materijal = materijal_sa_elementa(element, _katalog())
    try:
        from ankacad.objects.panel import _mm

        duzina = _mm(element.Length)
        sirina = _mm(element.Width)
    except Exception:
        duzina = sirina = 1
    return {
        "duzina": duzina,
        "sirina": sirina,
        "materijal": materijal,
        "okret": int(getattr(element, "TextureTurn", 0) or 0),
        "kant": stanje_kanta(element, materijal, _projekat_dokumenta()),
    }


def _logicke_ploce(grupe):
    """Uzastopne ploče istog imena su količina jedne ploče."""
    nazivi = []
    kolicine = []
    for grupa in grupe:
        ime = str(grupa[0].NameSr or grupa[0].Label or "")
        if nazivi and nazivi[-1] == ime:
            kolicine[-1] += 1
        else:
            nazivi.append(ime)
            kolicine.append(1)
    return nazivi, kolicine


def _stanje_korpusa(sklop):
    katalog = _katalog()
    procitano = procitaj(sklop)
    delovi = {}
    for naziv, element in (procitano.get("uloge") or {}).items():
        materijal = materijal_sa_elementa(element, katalog)
        delovi[naziv] = {
            "materijal": materijal,
            "okret": int(getattr(element, "TextureTurn", 0) or 0),
            "kant": stanje_kanta(element, materijal, _projekat_dokumenta()),
        }
    vert = _grupe_ose(vertikale_u_sklopu(sklop), "x")
    vertikala = None
    if vert:
        prvi = vert[0][0]
        materijal = materijal_sa_elementa(prvi, katalog)
        prednje, zadnje = _uvlacenje(sklop)
        razmaci = izmereni_razmaci(sklop)
        logicke = logicki_red(sklop, "Vertikala", "VerticalFields", "VerticalCounts")
        if logicke:
            nazivi, kolicine, polja = logicke
        else:
            nazivi, kolicine = _logicke_ploce(vert)
            polja = _procitaj_polja(sklop, "VerticalFields") or []
            polja = polja if len(polja) == len(nazivi) else []
        vertikala = {
            "broj": len(nazivi),
            "nazivi": nazivi,
            "kolicine": kolicine,
            "prednje": prednje,
            "zadnje": zadnje,
            "razmaci": razmaci,
            "automatski": automatika_razmaka(sklop, razmaci),
            "materijal": materijal,
            "okret": int(getattr(prvi, "TextureTurn", 0) or 0),
            "kant": stanje_kanta(prvi, materijal, _projekat_dokumenta()),
            "polja": polja,
        }
    hor = _grupe_ose(horizontale_u_sklopu(sklop), "z")
    horizontala = None
    if hor:
        prvi = hor[0][0]
        materijal = materijal_sa_elementa(prvi, katalog)
        prednje, zadnje = _uvlacenje_horizontala(sklop)
        razmaci_h = izmereni_razmaci_horizontala(sklop)
        logicke = logicki_red(sklop, "Horizontala", "HorizontalFields", "HorizontalCounts")
        if logicke:
            nazivi, kolicine, polja = logicke
        else:
            nazivi, kolicine = _logicke_ploce(hor)
            polja = _procitaj_polja(sklop, "HorizontalFields") or []
            polja = polja if len(polja) == len(nazivi) else []
        horizontala = {
            "broj": len(nazivi),
            "nazivi": nazivi,
            "kolicine": kolicine,
            "prednje": prednje,
            "zadnje": zadnje,
            "razmaci": razmaci_h,
            "automatski": automatika_razmaka(sklop, razmaci_h, "HorizontalGapAuto"),
            "materijal": materijal,
            "okret": int(getattr(prvi, "TextureTurn", 0) or 0),
            "kant": stanje_kanta(prvi, materijal, _projekat_dokumenta()),
            "polja": polja,
        }
    return {
        "ime": procitano["ime"],
        "vrsta": procitano["vrsta"],
        "ledja": procitano["ledja"],
        "falc": procitano["falc"],
        "visina": procitano["visina"],
        "sirina": procitano["sirina"],
        "dubina": procitano["dubina"],
        "delovi": delovi,
        "vertikala": vertikala,
        "horizontala": horizontala,
        "redosled": _redosled_sklopa(sklop),
    }


def _imena_bez(sklop):
    svoja = set()
    for obj in [sklop, *list(getattr(sklop, "Group", []) or [])]:
        svoja.add(str(getattr(obj, "Label", "") or ""))
        svoja.add(str(getattr(obj, "Name", "") or ""))
        svoja.add(str(getattr(obj, "NameSr", "") or ""))
    imena = []
    for obj in getattr(sklop.Document, "Objects", []) or []:
        for tekst in (
            getattr(obj, "Label", ""),
            getattr(obj, "Name", ""),
            getattr(obj, "NameSr", ""),
        ):
            tekst = str(tekst or "")
            if tekst and tekst not in svoja:
                imena.append(tekst)
    return imena


def _izabrano():
    try:
        izbor = FreeCADGui.Selection.getSelection()
    except Exception:
        return None, None
    if len(izbor) != 1:
        return None, None
    obj = izbor[0]
    if je_korpus(obj):
        return None, obj
    telo = obj if je_element(obj) else None
    if telo is None:
        for roditelj in getattr(obj, "InList", []) or []:
            if je_element(roditelj):
                telo = roditelj
                break
    sklop = None
    for roditelj in getattr(telo or obj, "InList", []) or []:
        if je_korpus(roditelj):
            sklop = roditelj
            break
    return telo, sklop


def izmeni_element(telo):
    prozor = FreeCADGui.getMainWindow()
    pocetno = _pocetno_elementa(telo)
    if je_kontura(telo):
        try:
            kontura = procitaj_oblik(lokalni_oblik(telo))
        except Exception:
            kontura = None
        if not kontura:
            QtWidgets.QMessageBox.warning(prozor, "Element", "Telo nema konturu koju mogu da izmenim.")
            return
        dijalog = ElementIzTelaDijalog(kontura, prozor, pocetno)
        if dijalog.exec() != QtWidgets.QDialog.Accepted:
            return
        unos = dijalog.vrednosti()
        upis = lambda: azuriraj_konturu(telo, unos)
    else:
        dijalog = PanelDijalog(prozor, pocetno)
        if dijalog.exec() != QtWidgets.QDialog.Accepted:
            return
        spec = dijalog.specifikacija()
        upis = lambda: azuriraj_element(telo, spec)
    doc = telo.Document
    doc.openTransaction("Element")
    try:
        upis()
        doc.recompute()
    except Exception as greska:
        doc.abortTransaction()
        QtWidgets.QMessageBox.warning(prozor, "Element", str(greska))
        return
    doc.commitTransaction()


def izmeni_korpus(sklop):
    prozor = FreeCADGui.getMainWindow()
    try:
        stanje = _stanje_korpusa(sklop)
    except Exception as greska:
        QtWidgets.QMessageBox.warning(prozor, "Korpus", str(greska))
        return
    dijalog = KorpusDijalog(prozor, stanje["ime"], _imena_bez(sklop), stanje)
    if dijalog.exec() != QtWidgets.QDialog.Accepted:
        return
    try:
        unos = dijalog.vrednosti()
    except ValueError as greska:
        QtWidgets.QMessageBox.warning(prozor, "Korpus", str(greska))
        return
    doc = sklop.Document
    doc.openTransaction("Korpus")
    try:
        azuriraj_sklop(sklop, unos)
    except Exception as greska:
        doc.abortTransaction()
        QtWidgets.QMessageBox.warning(prozor, "Korpus", str(greska))
        return
    doc.commitTransaction()


def stavke():
    from ankacad.objects.vrata import je_vrata

    telo, sklop = _izabrano()
    rezultat = []
    if telo is not None and je_vrata(telo):
        from ankacad.gui.vrata_command import izmeni_vrata

        rezultat.append(("Izmeni vrata", lambda telo=telo: izmeni_vrata(telo)))
    elif telo is not None:
        rezultat.append(("Izmeni element", lambda telo=telo: izmeni_element(telo)))
    if sklop is not None:
        rezultat.append(("Izmeni korpus", lambda sklop=sklop: izmeni_korpus(sklop)))
    return rezultat
