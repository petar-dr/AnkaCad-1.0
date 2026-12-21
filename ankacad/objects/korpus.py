"""Korpus u dokumentu: oznaka, uloge ploča i primena mera. """

import FreeCAD

from ankacad.core.korpus import (
    TIPOVI_LEDJA,
    ULOGE,
    argumenti_falca,
    delovi,
    dzep_falca,
    izmeri_razmake,
    normalizuj_falc,
    otvor_izmedju_stranica,
    podrazumevana_automatika,
    tip_iz_polozaja,
    uloga_iz_natpisa,
    unutrasnjost,
    vertikale,
)

ULOG_VERTIKALE = "Vertikala"
ULOG_HORIZONTALE = "Horizontala"

_FALC_STRANE = (
    ("FalcBottom", "Donja ploča"),
    ("FalcTop", "Gornja ploča"),
    ("FalcLeft", "Leva stranica"),
    ("FalcRight", "Desna stranica"),
)
from ankacad.objects.assembly import je_sklop
from ankacad.objects.panel import je_element, uskladi_kutiju


def _mm(vrednost):
    try:
        return float(FreeCAD.Units.Quantity(vrednost).getValueAs("mm"))
    except Exception:
        return float(vrednost or 0)


def _svojstvo(obj, ime, opis, sakrij=True):
    if ime not in obj.PropertiesList:
        obj.addProperty("App::PropertyString", ime, "Sklop", opis)
    if sakrij:
        try:
            obj.setEditorMode(ime, 2)
        except Exception:
            pass


def _broj(obj, ime, opis):
    if ime not in obj.PropertiesList:
        obj.addProperty("App::PropertyFloat", ime, "Sklop", opis)
    try:
        obj.setEditorMode(ime, 2)
    except Exception:
        pass


def _zastavica(obj, ime, opis):
    if ime not in obj.PropertiesList:
        obj.addProperty("App::PropertyBool", ime, "Sklop", opis)
    try:
        obj.setEditorMode(ime, 2)
    except Exception:
        pass


def _falc_iz_objekta(part):
    svojstva = getattr(part, "PropertiesList", [])
    strane = {}
    for ime, uloga in _FALC_STRANE:
        strane[uloga] = bool(getattr(part, ime)) if ime in svojstva else True
    return normalizuj_falc(
        {
            "sirina": getattr(part, "FalcWidth", 4) if "FalcWidth" in svojstva else 4,
            "dubina": getattr(part, "FalcDepth", 8) if "FalcDepth" in svojstva else 8,
            "pozicija": getattr(part, "FalcPosition", 15) if "FalcPosition" in svojstva else 15,
            "strane": strane,
        }
    )


def _upisi_falc(part, falc):
    falc = normalizuj_falc(falc if falc is not None else _falc_iz_objekta(part))
    _broj(part, "FalcWidth", "Širina falca")
    _broj(part, "FalcDepth", "Dubina falca")
    _broj(part, "FalcPosition", "Pozicija falca od zadnje strane")
    part.FalcWidth = float(falc["sirina"])
    part.FalcDepth = float(falc["dubina"])
    part.FalcPosition = float(falc["pozicija"])
    for ime, uloga in _FALC_STRANE:
        _zastavica(part, ime, f"Falc na ploči {uloga}")
        setattr(part, ime, bool(falc["strane"][uloga]))
    return falc


def oznaci(part, vrsta, ledja, falc=None):
    if "AnkaCadKorpus" not in part.PropertiesList:
        part.addProperty("App::PropertyBool", "AnkaCadKorpus", "Sklop", "Korpus")
    part.AnkaCadKorpus = True
    try:
        part.setEditorMode("AnkaCadKorpus", 2)
    except Exception:
        pass
    _svojstvo(part, "KorpusType", "Tip korpusa, donji ili gornji")
    _svojstvo(part, "BackType", "Tip leđa, preklopna, uvučena ili ufalcovana")
    part.KorpusType = vrsta
    part.BackType = ledja
    _upisi_falc(part, falc)


def postavi_ulogu(body, uloga):
    if "KorpusRole" not in body.PropertiesList:
        body.addProperty("App::PropertyString", "KorpusRole", "AnkaCad", "Uloga u korpusu")
    body.KorpusRole = uloga
    try:
        body.setEditorMode("KorpusRole", 2)
    except Exception:
        pass


def _uloga_objekta(obj):
    if "KorpusRole" in getattr(obj, "PropertiesList", []):
        ime = str(obj.KorpusRole or "").strip()
        if ime in ULOGE:
            return ime
    return uloga_iz_natpisa(getattr(obj, "Label", "")) or uloga_iz_natpisa(getattr(obj, "NameSr", ""))


def uloge(part):
    nadjene = {}
    for obj in getattr(part, "Group", []) or []:
        if not je_element(obj):
            continue
        ime = _uloga_objekta(obj)
        if ime in ULOGE and ime not in nadjene:
            nadjene[ime] = obj
    return nadjene


def vertikale_u_sklopu(part):
    """Uspravne ploče korpusa, sleva nadesno."""
    nadjene = []
    for obj in getattr(part, "Group", []) or []:
        if not je_element(obj):
            continue
        if str(getattr(obj, "KorpusRole", "") or "") == ULOG_VERTIKALE:
            nadjene.append(obj)
    nadjene.sort(key=lambda obj: (_mm(obj.Placement.Base.x), _mm(obj.Placement.Base.z)))
    return nadjene


def horizontale_u_sklopu(part):
    """Vodoravne ploče korpusa, odozdo nagore."""
    nadjene = []
    for obj in getattr(part, "Group", []) or []:
        if not je_element(obj):
            continue
        if str(getattr(obj, "KorpusRole", "") or "") == ULOG_HORIZONTALE:
            nadjene.append(obj)
    nadjene.sort(key=lambda obj: (_mm(obj.Placement.Base.z), _mm(obj.Placement.Base.x)))
    return nadjene


def svi_elementi(part):
    return list(uloge(part).values()) + vertikale_u_sklopu(part) + horizontale_u_sklopu(part)


def upisi_uvlacenje(part, prednje, zadnje):
    _broj(part, "VerticalFront", "Uvlačenje vertikale sa prednje strane")
    _broj(part, "VerticalBack", "Uvlačenje vertikale sa zadnje strane")
    part.VerticalFront = float(prednje)
    part.VerticalBack = float(zadnje)


def upisi_razmake(part, razmaci):
    if "VerticalGaps" not in part.PropertiesList:
        part.addProperty(
            "App::PropertyFloatList",
            "VerticalGaps",
            "Sklop",
            "Rastojanja vertikala od stranica i između vertikala",
        )
    try:
        part.setEditorMode("VerticalGaps", 2)
    except Exception:
        pass
    part.VerticalGaps = [float(vrednost) for vrednost in (razmaci or [])]


def upisi_automatiku(part, automatski):
    _svojstvo(part, "VerticalGapAuto", "Koja rastojanja vertikala se sama računaju")
    part.VerticalGapAuto = ",".join("1" if vrednost else "0" for vrednost in (automatski or []))


def automatika_razmaka(part, razmaci, ime="VerticalGapAuto"):
    """Kvačice uz sačuvana rastojanja. Stari korpus bez zapisa dobija podrazumevane."""
    broj = len(razmaci or [])
    if broj and ime in getattr(part, "PropertiesList", []):
        delovi = [deo.strip() for deo in str(getattr(part, ime) or "").split(",") if deo.strip()]
        if len(delovi) == broj:
            return [deo == "1" for deo in delovi]
    return podrazumevana_automatika(razmaci)


def upisi_automatiku_horizontala(part, automatski):
    _svojstvo(part, "HorizontalGapAuto", "Koja rastojanja horizontala se sama računaju")
    part.HorizontalGapAuto = ",".join("1" if vrednost else "0" for vrednost in (automatski or []))


def upisi_razmake_horizontala(part, razmaci):
    if "HorizontalGaps" not in part.PropertiesList:
        part.addProperty(
            "App::PropertyFloatList",
            "HorizontalGaps",
            "Sklop",
            "Rastojanja horizontala od donje i gornje ploče i između horizontala",
        )
    try:
        part.setEditorMode("HorizontalGaps", 2)
    except Exception:
        pass
    part.HorizontalGaps = [float(vrednost) for vrednost in (razmaci or [])]


def upisi_uvlacenje_horizontala(part, prednje, zadnje):
    _broj(part, "HorizontalFront", "Uvlačenje horizontale sa prednje strane")
    _broj(part, "HorizontalBack", "Uvlačenje horizontale sa zadnje strane")
    part.HorizontalFront = float(prednje)
    part.HorizontalBack = float(zadnje)


def _uvlacenje_horizontala(part):
    svojstva = getattr(part, "PropertiesList", [])
    prednje = _mm(part.HorizontalFront) if "HorizontalFront" in svojstva else 0.0
    zadnje = _mm(part.HorizontalBack) if "HorizontalBack" in svojstva else 0.0
    return prednje, zadnje


def upisi_redosled(part, redosled):
    _svojstvo(part, "DividerFirst", "Šta deli korpus prvo, vertikale ili horizontale")
    part.DividerFirst = "horizontale" if redosled == "horizontale" else "vertikale"


def _redosled_sklopa(part):
    if "DividerFirst" not in getattr(part, "PropertiesList", []):
        return "vertikale"
    return "horizontale" if str(part.DividerFirst or "") == "horizontale" else "vertikale"


def upisi_kolicine(part, ime, opis, kolicine):
    _svojstvo(part, ime, opis)
    setattr(part, ime, ",".join(str(max(1, int(vrednost or 1))) for vrednost in (kolicine or [])))


def _procitaj_kolicine(part, ime):
    if ime not in getattr(part, "PropertiesList", []):
        return None
    tekst = str(getattr(part, ime) or "").strip()
    if not tekst:
        return []
    try:
        return [max(1, int(deo)) for deo in tekst.split(",") if deo.strip()]
    except ValueError:
        return None


def upisi_polja(part, ime, opis, polja):
    _svojstvo(part, ime, opis)
    setattr(part, ime, _tekst_polja(polja))


def _tekst_polja(polja):
    if not polja:
        return ""
    if isinstance(polja[0], (list, tuple)):
        return ";".join("+".join(str(int(indeks)) for indeks in grupa) for grupa in polja)
    return ",".join(str(int(vrednost)) for vrednost in polja)


def _procitaj_polja(part, ime):
    if ime not in getattr(part, "PropertiesList", []):
        return None
    tekst = str(getattr(part, ime) or "").strip()
    if not tekst:
        return []
    try:
        if ";" in tekst or "+" in tekst:
            return [[int(deo) for deo in grupa.split("+") if deo.strip()] for grupa in tekst.split(";") if grupa.strip()]
        return [[int(deo)] for deo in tekst.split(",") if deo.strip()]
    except ValueError:
        return None


def _polja_indeksi(part, ime, broj):
    grupe = _procitaj_polja(part, ime)
    if not grupe or (broj and len(grupe) != int(broj)):
        return None
    return grupe


def _grupe_ose(elementi, osa):
    """Ploče koje dele položaj duž ose su komadi iste ploče."""
    grupe = []
    for element in elementi:
        vrednost = _mm(getattr(element.Placement.Base, osa))
        if grupe and abs(vrednost - grupe[-1][0]) <= 0.6:
            grupe[-1][1].append(element)
        else:
            grupe.append([vrednost, [element]])
    return [clanovi for _vrednost, clanovi in grupe]


def _podele(elementi, grupe_polja, kolicine=None):
    kolicine = [max(1, int(vrednost or 1)) for vrednost in (kolicine or [])]
    if grupe_polja and kolicine and len(kolicine) == len(grupe_polja):
        ocekivano = sum(kolicina * max(1, len(grupa)) for kolicina, grupa in zip(kolicine, grupe_polja))
        if ocekivano == len(elementi):
            rezultat = []
            kursor = 0
            for kolicina, grupa in zip(kolicine, grupe_polja):
                komada = max(1, len(grupa))
                for _ in range(kolicina):
                    rezultat.append(elementi[kursor : kursor + komada])
                    kursor += komada
            return rezultat
    if not grupe_polja and kolicine and sum(kolicine) == len(elementi):
        rezultat = []
        kursor = 0
        for kolicina in kolicine:
            for _ in range(kolicina):
                rezultat.append([elementi[kursor]])
                kursor += 1
        return rezultat
    if grupe_polja and sum(max(1, len(grupa)) for grupa in grupe_polja) == len(elementi):
        rezultat = []
        kursor = 0
        for grupa in grupe_polja:
            broj = max(1, len(grupa))
            rezultat.append(elementi[kursor : kursor + broj])
            kursor += broj
        return rezultat
    return [[element] for element in elementi]


def _imena_komada(nazivi, polja, kolicine=None):
    nazivi = list(nazivi or [])
    kolicine = [max(1, int(vrednost or 1)) for vrednost in (kolicine or [])]
    if not polja or not isinstance(polja[0], (list, tuple)):
        polja = [[] for _ in nazivi]
    imena = []
    for indeks, naziv in enumerate(nazivi):
        puta = kolicine[indeks] if indeks < len(kolicine) else 1
        komada = max(1, len(polja[indeks])) if indeks < len(polja) and polja[indeks] else 1
        imena.extend([naziv] * (puta * komada))
    return imena


def _razmaci_sa_sklopa(part, broj, ime="VerticalGaps"):
    if ime not in getattr(part, "PropertiesList", []):
        return None
    vrednosti = [float(vrednost) for vrednost in (getattr(part, ime) or [])]
    if len(vrednosti) != int(broj) + 1:
        return None
    return vrednosti


def _elementi_uloge(part, uloga):
    nadjeni = []
    for obj in getattr(part, "Group", []) or []:
        if not je_element(obj):
            continue
        if str(getattr(obj, "KorpusRole", "") or "") == uloga:
            nadjeni.append(obj)
    return nadjeni


def logicki_red(part, uloga, ime_polja, ime_kolicine):
    """Nazivi, količine i polja kad ploče stoje u poljima. Inače None."""
    elementi = _elementi_uloge(part, uloga)
    polja = _procitaj_polja(part, ime_polja) or []
    kolicine = _procitaj_kolicine(part, ime_kolicine) or []
    if not polja or not kolicine or len(polja) != len(kolicine):
        return None
    ocekivano = sum(max(1, kolicina) * max(1, len(grupa)) for kolicina, grupa in zip(kolicine, polja))
    if ocekivano != len(elementi):
        return None
    po_imenu = {}
    redosled = []
    for element in elementi:
        ime = str(getattr(element, "NameSr", "") or getattr(element, "Label", "") or "")
        if ime not in po_imenu:
            po_imenu[ime] = []
            redosled.append(ime)
        po_imenu[ime].append(element)
    if len(redosled) != len(kolicine):
        return None
    for ime, kolicina, grupa in zip(redosled, kolicine, polja):
        if len(po_imenu[ime]) != max(1, kolicina) * max(1, len(grupa)):
            return None
    return redosled, list(kolicine), polja


def _razmaci_po_imenima(elementi, osa, pocetak, kraj):
    po_imenu = {}
    redosled = []
    for element in elementi:
        ime = str(getattr(element, "NameSr", "") or getattr(element, "Label", "") or "")
        if ime not in po_imenu:
            po_imenu[ime] = []
            redosled.append(ime)
        po_imenu[ime].append(element)
    razmaci = []
    for ime in redosled:
        tacke = []
        for element in po_imenu[ime]:
            vrednost = _mm(getattr(element.Placement.Base, osa))
            for postoji, _debljina in tacke:
                if abs(postoji - vrednost) <= 0.6:
                    break
            else:
                tacke.append((vrednost, _mm(element.Thickness)))
        tacke.sort(key=lambda par: par[0])
        razmaci.extend(
            izmeri_razmake(
                pocetak,
                [vrednost for vrednost, _debljina in tacke],
                [debljina for _vrednost, debljina in tacke],
                kraj,
            )
        )
    return razmaci


def _lista_razmaka(part, ime):
    if ime not in getattr(part, "PropertiesList", []):
        return []
    return [float(vrednost) for vrednost in (getattr(part, ime) or [])]


def izmereni_razmaci(part):
    """Rastojanja koja vertikale trenutno imaju u korpusu."""
    elementi = vertikale_u_sklopu(part)
    if not elementi:
        return []
    stanje = procitaj(part)
    clanovi = stanje["uloge"]
    dodatno = argumenti_falca(stanje["falc"]) if stanje["ledja"] == "ufalcovana" else {}

    def deb(ime):
        return _mm(clanovi[ime].Thickness)

    x0, x1 = otvor_izmedju_stranica(
        stanje["vrsta"],
        stanje["ledja"],
        stanje["sirina"],
        stanje["dubina"],
        stanje["visina"],
        deb("Donja ploča"),
        deb("Gornja ploča"),
        deb("Leva stranica"),
        deb("Desna stranica"),
        deb("Leđa"),
        **dodatno,
    )
    if logicki_red(part, ULOG_VERTIKALE, "VerticalFields", "VerticalCounts"):
        return _razmaci_po_imenima(_elementi_uloge(part, ULOG_VERTIKALE), "x", x0, x1)
    grupe = _grupe_ose(elementi, "x")
    return izmeri_razmake(
        x0,
        [_mm(grupa[0].Placement.Base.x) for grupa in grupe],
        [_mm(grupa[0].Thickness) for grupa in grupe],
        x1,
    )


def izmereni_razmaci_horizontala(part):
    """Rastojanja koja horizontale trenutno imaju u korpusu."""
    elementi = horizontale_u_sklopu(part)
    if not elementi:
        return []
    stanje = procitaj(part)
    clanovi = stanje["uloge"]
    dodatno = argumenti_falca(stanje["falc"]) if stanje["ledja"] == "ufalcovana" else {}

    def deb(ime):
        return _mm(clanovi[ime].Thickness)

    _x0, _x1, z0, z1 = unutrasnjost(
        stanje["vrsta"],
        stanje["ledja"],
        stanje["sirina"],
        stanje["dubina"],
        stanje["visina"],
        deb("Donja ploča"),
        deb("Gornja ploča"),
        deb("Leva stranica"),
        deb("Desna stranica"),
        deb("Leđa"),
        **dodatno,
    )
    if logicki_red(part, ULOG_HORIZONTALE, "HorizontalFields", "HorizontalCounts"):
        return _razmaci_po_imenima(_elementi_uloge(part, ULOG_HORIZONTALE), "z", z0, z1)
    grupe = _grupe_ose(elementi, "z")
    return izmeri_razmake(
        z0,
        [_mm(grupa[0].Placement.Base.z) for grupa in grupe],
        [_mm(grupa[0].Thickness) for grupa in grupe],
        z1,
    )


def _uvlacenje(part):
    svojstva = getattr(part, "PropertiesList", [])
    prednje = _mm(part.VerticalFront) if "VerticalFront" in svojstva else 0.0
    zadnje = _mm(part.VerticalBack) if "VerticalBack" in svojstva else 0.0
    return prednje, zadnje


def je_korpus(obj):
    if not je_sklop(obj):
        return False
    return len(uloge(obj)) == len(ULOGE)


def procitaj(part):
    clanovi = uloge(part)
    sirina = _mm(part.Width)
    dubina = _mm(part.Depth)
    visina = _mm(part.Height)
    vrsta = str(getattr(part, "KorpusType", "") or "")
    ledja = str(getattr(part, "BackType", "") or "")
    if vrsta not in ("donji", "gornji") or ledja not in TIPOVI_LEDJA:
        donja = clanovi["Donja ploča"]
        ledja_obj = clanovi["Leđa"]
        zakljucena, zakljucena_ledja = tip_iz_polozaja(
            sirina,
            visina,
            _mm(donja.Length),
            donja.Placement.Base.x,
            _mm(ledja_obj.Length),
            _mm(ledja_obj.Width),
        )
        if vrsta not in ("donji", "gornji"):
            vrsta = zakljucena
        if ledja not in TIPOVI_LEDJA:
            ledja = zakljucena_ledja
    return {
        "ime": str(part.Label or part.Name),
        "vrsta": vrsta,
        "ledja": ledja,
        "sirina": sirina,
        "dubina": dubina,
        "visina": visina,
        "falc": _falc_iz_objekta(part),
        "uloge": clanovi,
    }


def primeni(part, vrsta, ledja, sirina, dubina, visina, falc=None):
    """Ploče i gabarit prate tip i mere. Debljine čita sa ploča."""
    clanovi = uloge(part)
    if len(clanovi) != len(ULOGE):
        raise ValueError("Korpusu nedostaje neka od ploča.")
    if falc is None:
        falc = _falc_iz_objekta(part)
    falc = normalizuj_falc(falc)

    def debljina(ime):
        return _mm(clanovi[ime].Thickness)

    dodatno = argumenti_falca(falc) if str(ledja) == "ufalcovana" else {}
    ploce = delovi(
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        debljina("Donja ploča"),
        debljina("Leđa"),
        donja=debljina("Donja ploča"),
        gornja=debljina("Gornja ploča"),
        leva=debljina("Leva stranica"),
        desna=debljina("Desna stranica"),
        **dodatno,
    )
    import ankacad.objects.assembly as sklopovi

    sklopovi._miruje = True
    try:
        for deo in ploce:
            element = clanovi[deo.naziv]
            element.Length = deo.duzina
            element.Width = deo.sirina
            element.Thickness = deo.debljina
            element.AxisLength = deo.osa_duzine
            element.AxisWidth = deo.osa_sirine
            polozaj = element.Placement
            polozaj.Base = FreeCAD.Vector(deo.x, deo.y, deo.z)
            polozaj.Rotation = FreeCAD.Rotation()
            element.Placement = polozaj
            uskladi_kutiju(element)
            postavi_falc(element, deo, falc if str(ledja) == "ufalcovana" else None)
        _uskladi_pregrade(
            part,
            vrsta,
            ledja,
            sirina,
            dubina,
            visina,
            debljina("Donja ploča"),
            debljina("Gornja ploča"),
            debljina("Leva stranica"),
            debljina("Desna stranica"),
            debljina("Leđa"),
            dodatno,
        )
        oznaci(part, vrsta, ledja, falc)
        part.Width = float(sirina)
        part.Depth = float(dubina)
        part.Height = float(visina)
    finally:
        sklopovi._miruje = False
    return [clanovi[deo.naziv] for deo in ploce]


def _poreklja(elementi, osa):
    if osa == "z":
        return [(_mm(element.Placement.Base.z), _mm(element.Thickness)) for element in elementi]
    return [(_mm(element.Placement.Base.x), _mm(element.Thickness)) for element in elementi]


def _opsezi(part, primarne, pocetak, kraj, osa, ime_polja):
    from ankacad.core.korpus import polja_izmedju, prosiri_kolicine, proveri_polja

    grupe = _procitaj_polja(part, ime_polja)
    if not grupe or not primarne:
        return None
    polja = polja_izmedju(pocetak, _poreklja(primarne, osa), kraj)
    rasponi = [[polja[indeks] for indeks in grupa] for grupa in proveri_polja(grupe, len(polja))]
    ime_kolicine = "VerticalCounts" if ime_polja == "VerticalFields" else "HorizontalCounts"
    kolicine = _procitaj_kolicine(part, ime_kolicine)
    if kolicine and len(kolicine) == len(rasponi):
        return prosiri_kolicine(rasponi, kolicine)
    return rasponi


def _uskladi_pregrade(part, vrsta, ledja, sirina, dubina, visina, donja, gornja, leva, desna, ledja_deb, dodatno):
    from ankacad.core.korpus import unutrasnjost

    x0, x1, z0, z1 = unutrasnjost(
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        donja,
        gornja,
        leva,
        desna,
        ledja_deb,
        **(dodatno or {}),
    )
    vert = vertikale_u_sklopu(part)
    hor = horizontale_u_sklopu(part)
    if _redosled_sklopa(part) == "horizontale" and hor and vert:
        _uskladi_horizontale(part, vrsta, ledja, sirina, dubina, visina, donja, gornja, leva, desna, ledja_deb, dodatno)
        _uskladi_vertikale(
            part,
            vrsta,
            ledja,
            sirina,
            dubina,
            visina,
            donja,
            gornja,
            leva,
            desna,
            ledja_deb,
            dodatno,
            _opsezi(part, horizontale_u_sklopu(part), z0, z1, "z", "VerticalFields"),
        )
        return
    _uskladi_vertikale(part, vrsta, ledja, sirina, dubina, visina, donja, gornja, leva, desna, ledja_deb, dodatno)
    _uskladi_horizontale(
        part,
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        donja,
        gornja,
        leva,
        desna,
        ledja_deb,
        dodatno,
        _opsezi(part, vertikale_u_sklopu(part), x0, x1, "x", "HorizontalFields") if hor else None,
    )


def _primeni_plocu(element, deo):
    element.Length = deo.duzina
    element.Width = deo.sirina
    element.AxisLength = deo.osa_duzine
    element.AxisWidth = deo.osa_sirine
    polozaj = element.Placement
    polozaj.Base = FreeCAD.Vector(deo.x, deo.y, deo.z)
    polozaj.Rotation = FreeCAD.Rotation()
    element.Placement = polozaj
    uskladi_kutiju(element)


def _primeni_u_poljima(elementi, uzorak, polja, kolicine, rasponi, pocetak, kraj, osa, razmaci):
    from ankacad.core.korpus import komadi_po_poljima, proveri_polja, razmaci_po_plocama

    grupe = proveri_polja(polja, len(rasponi))
    nazivi = []
    kursor = 0
    for kolicina, grupa in zip(kolicine, grupe):
        element = elementi[kursor]
        nazivi.append(str(getattr(element, "NameSr", "") or getattr(element, "Label", "") or ""))
        kursor += max(1, int(kolicina or 1)) * max(1, len(grupa))
    podeljeno = razmaci_po_plocama(razmaci, kolicine)
    if any(deo is None for deo in podeljeno):
        podeljeno = None
    delovi = komadi_po_poljima(uzorak, nazivi, kolicine, grupe, rasponi, pocetak, kraj, osa, podeljeno)
    for element, deo in zip(elementi, delovi):
        _primeni_plocu(element, deo)


def _uskladi_vertikale(
    part, vrsta, ledja, sirina, dubina, visina, donja, gornja, leva, desna, ledja_deb, dodatno, opsezi=None
):
    from ankacad.core.korpus import polja_izmedju, segmenti_u_poljima, unutrasnjost

    elementi = vertikale_u_sklopu(part)
    if not elementi:
        return
    polja = _procitaj_polja(part, "VerticalFields") or []
    kolicine = _procitaj_kolicine(part, "VerticalCounts") or []
    if opsezi and polja and kolicine and len(polja) == len(kolicine):
        ocekivano = sum(max(1, kolicina) * max(1, len(grupa)) for kolicina, grupa in zip(kolicine, polja))
        if ocekivano == len(elementi):
            prednje, zadnje = _uvlacenje(part)
            uzorak = vertikale(
                vrsta,
                ledja,
                sirina,
                dubina,
                visina,
                donja,
                gornja,
                leva,
                desna,
                ledja_deb,
                _mm(elementi[0].Thickness),
                1,
                prednje,
                zadnje,
                ["uzorak"],
                **(dodatno or {}),
            )[0]
            x0, x1, z0, z1 = unutrasnjost(
                vrsta, ledja, sirina, dubina, visina, donja, gornja, leva, desna, ledja_deb, **(dodatno or {})
            )
            police = horizontale_u_sklopu(part)
            redovi = polja_izmedju(z0, [(_mm(clan.Placement.Base.z), _mm(clan.Thickness)) for clan in police], z1)
            _primeni_u_poljima(
                elementi, uzorak, polja, kolicine, redovi, x0, x1, "x", _lista_razmaka(part, "VerticalGaps")
            )
            return
    podele = _podele(
        elementi,
        _procitaj_polja(part, "VerticalFields") or [],
        _procitaj_kolicine(part, "VerticalCounts"),
    )
    prednje, zadnje = _uvlacenje(part)
    delovi_v = vertikale(
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        donja,
        gornja,
        leva,
        desna,
        ledja_deb,
        _mm(podele[0][0].Thickness),
        len(podele),
        prednje,
        zadnje,
        [str(grupa[0].NameSr or grupa[0].Label) for grupa in podele],
        debljine=[_mm(grupa[0].Thickness) for grupa in podele],
        razmaci=_razmaci_sa_sklopa(part, len(podele)),
        **(dodatno or {}),
    )
    if opsezi:
        delovi_v = segmenti_u_poljima(delovi_v, opsezi, "z")
    ravni = [element for grupa in podele for element in grupa]
    for element, deo in zip(ravni, delovi_v):
        _primeni_plocu(element, deo)


def _uskladi_horizontale(
    part, vrsta, ledja, sirina, dubina, visina, donja, gornja, leva, desna, ledja_deb, dodatno, opsezi=None
):
    from ankacad.core.korpus import horizontale, polja_izmedju, segmenti_u_poljima, unutrasnjost

    elementi = horizontale_u_sklopu(part)
    if not elementi:
        return
    polja = _procitaj_polja(part, "HorizontalFields") or []
    kolicine = _procitaj_kolicine(part, "HorizontalCounts") or []
    if opsezi and polja and kolicine and len(polja) == len(kolicine):
        ocekivano = sum(max(1, kolicina) * max(1, len(grupa)) for kolicina, grupa in zip(kolicine, polja))
        if ocekivano == len(elementi):
            prednje, zadnje = _uvlacenje_horizontala(part)
            uzorak = horizontale(
                vrsta,
                ledja,
                sirina,
                dubina,
                visina,
                donja,
                gornja,
                leva,
                desna,
                ledja_deb,
                _mm(elementi[0].Thickness),
                1,
                prednje,
                zadnje,
                ["uzorak"],
                **(dodatno or {}),
            )[0]
            x0, x1, z0, z1 = unutrasnjost(
                vrsta, ledja, sirina, dubina, visina, donja, gornja, leva, desna, ledja_deb, **(dodatno or {})
            )
            uspravne = vertikale_u_sklopu(part)
            kolone = polja_izmedju(x0, [(_mm(clan.Placement.Base.x), _mm(clan.Thickness)) for clan in uspravne], x1)
            _primeni_u_poljima(
                elementi, uzorak, polja, kolicine, kolone, z0, z1, "z", _lista_razmaka(part, "HorizontalGaps")
            )
            return
    podele = _podele(
        elementi,
        _procitaj_polja(part, "HorizontalFields") or [],
        _procitaj_kolicine(part, "HorizontalCounts"),
    )
    prednje, zadnje = _uvlacenje_horizontala(part)
    delovi_h = horizontale(
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        donja,
        gornja,
        leva,
        desna,
        ledja_deb,
        _mm(podele[0][0].Thickness),
        len(podele),
        prednje,
        zadnje,
        [str(grupa[0].NameSr or grupa[0].Label) for grupa in podele],
        debljine=[_mm(grupa[0].Thickness) for grupa in podele],
        razmaci=_razmaci_sa_sklopa(part, len(podele), "HorizontalGaps"),
        **(dodatno or {}),
    )
    if opsezi:
        delovi_h = segmenti_u_poljima(delovi_h, opsezi, "x")
    ravni = [element for grupa in podele for element in grupa]
    for element, deo in zip(ravni, delovi_h):
        _primeni_plocu(element, deo)


def _slobodan_naziv(doc, naziv):
    zauzeti = set()
    for obj in getattr(doc, "Objects", []) or []:
        zauzeti.add(str(getattr(obj, "Label", "") or ""))
        zauzeti.add(str(getattr(obj, "Name", "") or ""))
        zauzeti.add(str(getattr(obj, "NameSr", "") or ""))
    if naziv not in zauzeti:
        return naziv
    broj = 2
    while f"{naziv} {broj}" in zauzeti:
        broj += 1
    return f"{naziv} {broj}"


def _upisi_plocu(element, materijal, debljina, okret, ivice, materijali_ivica):
    from ankacad import THUMB_DIR
    from ankacad.core.kant import zapis
    from ankacad.core.materials import lokalna_tekstura
    from ankacad.objects.panel import osiguraj_svojstva
    from ankacad.objects.project import vezi_slotove

    osiguraj_svojstva(element)
    element.Thickness = float(debljina)
    okret = int(okret or 0) % 2
    if not (materijal or {}).get("texture"):
        okret = 0
    element.TextureTurn = okret
    for kljuc in ("K1", "K2", "K3", "K4"):
        traka = str((ivice or {}).get(kljuc) or "")
        natpis = str((materijali_ivica or {}).get(kljuc) or "")
        sifra = natpis.split()[0] if traka and natpis else ""
        setattr(element, f"Edge{kljuc}", zapis(sifra, debljina, traka) if traka else "")
    materijal = materijal or {}
    element.MaterialId = str(materijal.get("id") or "")
    element.MaterialCode = str(materijal.get("decor_code") or "")
    element.MaterialName = str(materijal.get("name") or "")
    element.MaterialMaker = str(materijal.get("manufacturer") or "")
    element.MaterialTexture = lokalna_tekstura(materijal, THUMB_DIR)
    vezi_slotove(element)


def _obrisi_telo(telo):
    doc = getattr(telo, "Document", None)
    if doc is None:
        return
    for dete in list(getattr(telo, "Group", []) or []):
        if je_element(dete):
            continue
        if doc.getObject(getattr(dete, "Name", "")) is not None:
            doc.removeObject(dete.Name)
    if doc.getObject(getattr(telo, "Name", "")) is not None:
        doc.removeObject(telo.Name)


def _nova_vertikala(doc, naziv, vert):
    from ankacad.core.panel import PanelSpec
    from ankacad.objects.panel import napravi

    return napravi(
        doc,
        PanelSpec(
            name=_slobodan_naziv(doc, naziv),
            length=100,
            width=100,
            thickness=float(vert["debljina"]),
            material=vert["materijal"],
            edges=vert["ivice"],
            edge_materials=vert["materijali"],
            key="korpus",
            axis_length="z",
            axis_width="y",
            texture_turn=int(vert.get("okret") or 0) % 2,
        ),
    )


def _podesi_vertikale(part, vert):
    from ankacad.objects.assembly import _ubaci

    doc = part.Document
    postojeci = vertikale_u_sklopu(part)
    if not vert:
        for element in list(postojeci):
            _obrisi_telo(element)
        upisi_razmake(part, [])
        upisi_automatiku(part, [])
        upisi_polja(part, "VerticalFields", "Polja u koja idu vertikale", [])
        upisi_kolicine(part, "VerticalCounts", "Količina svake vertikale", [])
        return
    imena = _imena_komada(vert["nazivi"], vert.get("polja") or [], vert.get("kolicine"))
    while len(postojeci) > len(imena):
        _obrisi_telo(postojeci.pop())
    while len(postojeci) < len(imena):
        naziv = imena[len(postojeci)]
        telo = _nova_vertikala(doc, naziv, vert)
        postavi_ulogu(telo, ULOG_VERTIKALE)
        _ubaci(part, telo)
        postojeci.append(telo)
    for indeks, element in enumerate(postojeci):
        _upisi_plocu(
            element,
            vert["materijal"],
            vert["debljina"],
            vert["okret"],
            vert["ivice"],
            vert["materijali"],
        )
        element.NameSr = imena[indeks]
        element.Label = imena[indeks]
        polozaj = element.Placement
        polozaj.Base = FreeCAD.Vector(float(indeks), polozaj.Base.y, polozaj.Base.z)
        element.Placement = polozaj
    upisi_uvlacenje(part, vert["prednje"], vert["zadnje"])
    upisi_razmake(part, vert.get("razmaci") or [])
    upisi_automatiku(part, vert.get("automatski") or [])
    upisi_polja(part, "VerticalFields", "Polja u koja idu vertikale", vert.get("polja") or [])
    upisi_kolicine(
        part,
        "VerticalCounts",
        "Količina svake vertikale",
        vert.get("kolicine") or [1] * len(vert.get("nazivi") or []),
    )


def _nova_horizontala(doc, naziv, hor):
    from ankacad.core.panel import PanelSpec
    from ankacad.objects.panel import napravi

    return napravi(
        doc,
        PanelSpec(
            name=_slobodan_naziv(doc, naziv),
            length=100,
            width=100,
            thickness=float(hor["debljina"]),
            material=hor["materijal"],
            edges=hor["ivice"],
            edge_materials=hor["materijali"],
            key="korpus",
            axis_length="x",
            axis_width="y",
            texture_turn=int(hor.get("okret") or 0) % 2,
        ),
    )


def _podesi_horizontale(part, hor):
    from ankacad.objects.assembly import _ubaci

    doc = part.Document
    postojeci = horizontale_u_sklopu(part)
    if not hor:
        for element in list(postojeci):
            _obrisi_telo(element)
        upisi_razmake_horizontala(part, [])
        upisi_automatiku_horizontala(part, [])
        upisi_polja(part, "HorizontalFields", "Polja u koja idu horizontale", [])
        upisi_kolicine(part, "HorizontalCounts", "Količina svake horizontale", [])
        return
    imena = _imena_komada(hor["nazivi"], hor.get("polja") or [], hor.get("kolicine"))
    while len(postojeci) > len(imena):
        _obrisi_telo(postojeci.pop())
    while len(postojeci) < len(imena):
        naziv = imena[len(postojeci)]
        telo = _nova_horizontala(doc, naziv, hor)
        postavi_ulogu(telo, ULOG_HORIZONTALE)
        _ubaci(part, telo)
        postojeci.append(telo)
    for indeks, element in enumerate(postojeci):
        _upisi_plocu(
            element,
            hor["materijal"],
            hor["debljina"],
            hor["okret"],
            hor["ivice"],
            hor["materijali"],
        )
        element.NameSr = imena[indeks]
        element.Label = imena[indeks]
        polozaj = element.Placement
        polozaj.Base = FreeCAD.Vector(polozaj.Base.x, polozaj.Base.y, float(indeks))
        element.Placement = polozaj
    upisi_uvlacenje_horizontala(part, hor["prednje"], hor["zadnje"])
    upisi_razmake_horizontala(part, hor.get("razmaci") or [])
    upisi_automatiku_horizontala(part, hor.get("automatski") or [])
    upisi_polja(part, "HorizontalFields", "Polja u koja idu horizontale", hor.get("polja") or [])
    upisi_kolicine(
        part,
        "HorizontalCounts",
        "Količina svake horizontale",
        hor.get("kolicine") or [1] * len(hor.get("nazivi") or []),
    )


def azuriraj_sklop(part, unos):
    """Menja postojeći korpus podacima iz prozora za kreiranje."""
    from ankacad.core.korpus import parovi_falca
    from ankacad.objects.assembly import proveri_dodir
    from ankacad.objects.panel import odlozi_izgled, primeni_izgled

    clanovi = uloge(part)
    if len(clanovi) != len(ULOGE):
        raise ValueError("Korpusu nedostaje neka od ploča.")
    doc = part.Document
    odlozi_izgled(True)
    try:
        for naziv in ULOGE:
            materijal, debljina, okret, ivice, materijali = unos["delovi"][naziv]
            _upisi_plocu(clanovi[naziv], materijal, debljina, okret, ivice, materijali)
        _podesi_vertikale(part, unos.get("vertikala"))
        _podesi_horizontale(part, unos.get("horizontala"))
        upisi_redosled(part, unos.get("redosled"))
        primeni(
            part,
            unos["vrsta"],
            unos["ledja"],
            unos["sirina"],
            unos["dubina"],
            unos["visina"],
            unos.get("falc"),
        )
        ime = str(unos.get("ime") or part.Label or part.Name)
        part.Label = ime
        for element in svi_elementi(part):
            element.AssemblyCode = ime
        doc.recompute()
        dozvola = parovi_falca(unos.get("falc")) if unos.get("ledja") == "ufalcovana" else None
        u_redu, poruka = proveri_dodir(svi_elementi(part), dozvola)
        if not u_redu:
            raise ValueError(poruka)
    finally:
        odlozi_izgled(False)
    for element in svi_elementi(part):
        primeni_izgled(element)
    return part


def _oblik(body):
    for dete in getattr(body, "Group", []) or []:
        if "AnkaCadOblik" in getattr(dete, "PropertiesList", []) and dete.AnkaCadOblik:
            return dete
    return None


def _oznaka_falca(obj):
    if "AnkaCadFalc" not in obj.PropertiesList:
        obj.addProperty("App::PropertyBool", "AnkaCadFalc", "AnkaCad", "Falc leđa")
    obj.AnkaCadFalc = True
    try:
        obj.setEditorMode("AnkaCadFalc", 2)
    except Exception:
        pass


def _falc_deo(body):
    return [
        dete
        for dete in list(getattr(body, "Group", []) or [])
        if "AnkaCadFalc" in getattr(dete, "PropertiesList", []) and dete.AnkaCadFalc
    ]


def _prikazi(obj):
    """Part Design sakrije prethodni vrh. Posle skidanja falca kutija mora ponovo da se vidi."""
    try:
        prikaz = obj.ViewObject
    except Exception:
        return
    if prikaz is None:
        return
    try:
        if bool(prikaz.Visibility):
            return
        prikaz.Visibility = True
    except Exception:
        pass


def _ukloni_falc(body):
    imena = []
    for dete in _falc_deo(body):
        try:
            imena.append((0 if dete.TypeId == "PartDesign::Pocket" else 1, dete.Name))
        except Exception:
            continue
    if not imena:
        return
    oblik = _oblik(body)
    if oblik is not None:
        try:
            body.Tip = oblik
        except Exception:
            pass
        _prikazi(oblik)
    dokument = body.Document
    for _red, ime in sorted(imena):
        if dokument.getObject(ime) is not None:
            dokument.removeObject(ime)
    _prikazi(body)


def _okret_skice(oznaka):
    if oznaka == "y90":
        return FreeCAD.Rotation(FreeCAD.Vector(0, 1, 0), 90)
    if oznaka == "y-90":
        return FreeCAD.Rotation(FreeCAD.Vector(0, 1, 0), -90)
    if oznaka == "x180":
        return FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), 180)
    return FreeCAD.Rotation()


def _pravougaonik(skica, duzina, sirina):
    import Part

    skica.addGeometry(Part.LineSegment(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(duzina, 0, 0)), False)
    skica.addGeometry(Part.LineSegment(FreeCAD.Vector(duzina, 0, 0), FreeCAD.Vector(duzina, sirina, 0)), False)
    skica.addGeometry(Part.LineSegment(FreeCAD.Vector(duzina, sirina, 0), FreeCAD.Vector(0, sirina, 0)), False)
    skica.addGeometry(Part.LineSegment(FreeCAD.Vector(0, sirina, 0), FreeCAD.Vector(0, 0, 0)), False)


def postavi_falc(body, deo, falc):
    """Pocket na čekiranoj strani. Bez falca skida postojeći isecak."""
    _ukloni_falc(body)
    podaci = normalizuj_falc(falc) if falc else None
    if podaci is None or not podaci["strane"].get(deo.naziv):
        oblik = _oblik(body)
        if oblik is not None:
            _prikazi(oblik)
        _prikazi(body)
        return
    dzep = dzep_falca(deo, podaci["pozicija"], podaci["sirina"], podaci["dubina"])
    if dzep is None:
        return
    skica = body.newObject("Sketcher::SketchObject", "FalcSkica")
    skica.Label = "Falc skica"
    _oznaka_falca(skica)
    skica.Placement = FreeCAD.Placement(FreeCAD.Vector(*dzep.polozaj), _okret_skice(dzep.okret))
    _pravougaonik(skica, dzep.duzina, dzep.sirina)
    try:
        skica.ViewObject.Visibility = False
        skica.ViewObject.ShowInTree = False
    except Exception:
        pass
    pocket = body.newObject("PartDesign::Pocket", "Falc")
    pocket.Label = "Falc"
    _oznaka_falca(pocket)
    pocket.Profile = skica
    pocket.Length = float(dzep.dubina)
    pocket.Reversed = False
    pocket.Type = "Length"
    try:
        body.Tip = pocket
    except Exception:
        pass
    _prikazi(pocket)
    _prikazi(body)
