"""Pet ploča korpusa unutar gabarita. Bez FreeCAD-a."""

import re
from dataclasses import dataclass

_OZNAKA = re.compile(r"^K(\d+)$")
_ULOG = re.compile(r"^(Donja ploča|Gornja ploča|Leva stranica|Desna stranica|Leđa)(?: \d+)?$")
ULOGE = ("Donja ploča", "Gornja ploča", "Leva stranica", "Desna stranica", "Leđa")
STRANE = ("Donja ploča", "Gornja ploča", "Leva stranica", "Desna stranica")
TIPOVI_LEDJA = ("preklopna", "uvucena", "ufalcovana")


def dozvoljen_materijal_ledja(tip, materijal):
    """Uvučena leđa nisu HDF. Ufalcovana leđa nisu univer."""
    vrsta = str((materijal or {}).get("panel_type") or "").strip().casefold()
    if tip == "uvucena":
        return vrsta != "hdf"
    if tip == "ufalcovana":
        return vrsta != "univer"
    return True


def uloga_iz_natpisa(natpis):
    """Donja ploča 2 i dalje znači donju ploču. Prazan string ako natpis nije uloga."""
    poklapanje = _ULOG.match(str(natpis or "").strip())
    if not poklapanje:
        return ""
    return poklapanje.group(1)


def tip_iz_polozaja(sirina, visina, donja_duzina, donja_x, ledja_duzina, ledja_sirina):
    """Donji ima dno pune širine. Preklopna leđa pokrivaju celu zadnju stranu."""
    donji = abs(float(donja_duzina) - float(sirina)) <= 0.5 and abs(float(donja_x)) <= 0.5
    preklop = abs(float(ledja_sirina) - float(sirina)) <= 0.5 and abs(float(ledja_duzina) - float(visina)) <= 0.5
    return ("donji" if donji else "gornji"), ("preklopna" if preklop else "uvucena")


def sledeca_oznaka(imena):
    """Sledeća slobodna oznaka korpusa: K1, pa prvi broj veći od postojećih."""
    najveci = 0
    for ime in imena or []:
        poklapanje = _OZNAKA.match(str(ime or "").strip())
        if poklapanje:
            najveci = max(najveci, int(poklapanje.group(1)))
    return f"K{najveci + 1}"


@dataclass
class Dzep:
    """Skica falca u lokalnim koordinatama ploče. Džep ide u materijal."""

    polozaj: tuple
    okret: str
    duzina: float
    sirina: float
    dubina: float


def _mere_ploce(deo):
    mere = {deo.osa_duzine: float(deo.duzina), deo.osa_sirine: float(deo.sirina)}
    mera_debljine = ({"x", "y", "z"} - set(mere)).pop()
    mere[mera_debljine] = float(deo.debljina)
    return mere


def dzep_falca(deo, pozicija, sirina_falca, dubina_falca):
    """Pocket na unutrašnjoj strani. None za leđa."""
    if deo.naziv not in STRANE:
        return None
    mere = _mere_ploce(deo)
    y0 = mere["y"] - float(pozicija) - float(sirina_falca)
    zleb = float(sirina_falca)
    dubina = float(dubina_falca)
    if deo.naziv == "Donja ploča":
        return Dzep((0.0, y0, mere["z"]), "", mere["x"], zleb, dubina)
    if deo.naziv == "Gornja ploča":
        return Dzep((0.0, y0 + zleb, 0.0), "x180", mere["x"], zleb, dubina)
    if deo.naziv == "Leva stranica":
        return Dzep((mere["x"], y0, mere["z"]), "y90", mere["z"], zleb, dubina)
    return Dzep((0.0, y0, 0.0), "y-90", mere["z"], zleb, dubina)


@dataclass
class Deo:
    naziv: str
    duzina: float
    sirina: float
    debljina: float
    osa_duzine: str
    osa_sirine: str
    x: float
    y: float
    z: float


def normalizuj_falc(falc=None):
    """Širina 4 mm, dubina 8 mm, odmak od zadnje strane 15 mm, sve četiri strane."""
    falc = falc if isinstance(falc, dict) else {}
    strane_ulaz = falc.get("strane") if isinstance(falc.get("strane"), dict) else {}

    def broj(kljuc, podrazumevano):
        try:
            return float(falc.get(kljuc, podrazumevano))
        except (TypeError, ValueError):
            return float(podrazumevano)

    return {
        "sirina": broj("sirina", 4),
        "dubina": broj("dubina", 8),
        "pozicija": broj("pozicija", 15),
        "strane": {ime: bool(strane_ulaz.get(ime, True)) for ime in STRANE},
    }


def argumenti_falca(falc):
    falc = normalizuj_falc(falc)
    return {
        "sirina_falca": falc["sirina"],
        "dubina_falca": falc["dubina"],
        "pozicija_falca": falc["pozicija"],
        "falc": falc["strane"],
    }


def parovi_falca(falc):
    """Leđa smeju da uđu u falc čekirane strane i da pređu preko nečekirane."""
    normalizuj_falc(falc)
    return [frozenset(("Leđa", ime)) for ime in STRANE]


def delovi(
    vrsta,
    ledja,
    sirina,
    dubina,
    visina,
    debljina,
    debljina_ledja,
    donja=None,
    gornja=None,
    leva=None,
    desna=None,
    sirina_falca=4,
    dubina_falca=8,
    pozicija_falca=15,
    falc=None,
):
    """Gornji: stranice preko obe ploče. Donji: dno preko stranica, stranice preko vrha.

    Uvučena leđa stoje između ostalih ploča. Preklopna leđa zatvaraju zadnju stranu.
    Ufalcovana leđa stoje u falcu: čekirana strana ostaje pune dubine i leđa ulaze u nju,
    a nečekirana se skraćuje otpozadi do početka falca. Sve ploče ostaju unutar gabarita.
    """
    vrsta = str(vrsta or "").strip()
    ledja = str(ledja or "").strip()
    sirina = float(sirina)
    dubina = float(dubina)
    visina = float(visina)
    debljina_ledja = float(debljina_ledja)
    donja = float(debljina if donja is None else donja)
    gornja = float(debljina if gornja is None else gornja)
    leva = float(debljina if leva is None else leva)
    desna = float(debljina if desna is None else desna)
    if vrsta not in ("gornji", "donji"):
        raise ValueError("Tip korpusa mora biti gornji ili donji.")
    if ledja not in TIPOVI_LEDJA:
        raise ValueError("Leđa moraju biti uvučena, preklopna ili ufalcovana.")
    if min(sirina, dubina, visina, donja, gornja, leva, desna, debljina_ledja) <= 0:
        raise ValueError("Mere i debljine moraju biti veće od nule.")
    if sirina <= leva + desna or visina <= donja + gornja:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj širinu ili visinu.")

    strane = {ime: True for ime in STRANE}
    if ledja == "ufalcovana":
        podaci = normalizuj_falc(
            {
                "sirina": sirina_falca,
                "dubina": dubina_falca,
                "pozicija": pozicija_falca,
                "strane": falc,
            }
        )
        sirina_falca = podaci["sirina"]
        dubina_falca = podaci["dubina"]
        pozicija_falca = podaci["pozicija"]
        strane = podaci["strane"]
        if min(sirina_falca, dubina_falca, pozicija_falca) <= 0:
            raise ValueError("Širina, dubina i pozicija falca moraju biti veće od nule.")
        if pozicija_falca + debljina_ledja >= dubina:
            raise ValueError("Korpus ne staje u zadate mere. Povećaj dubinu.")
        debljine_strana = {
            "Donja ploča": donja,
            "Gornja ploča": gornja,
            "Leva stranica": leva,
            "Desna stranica": desna,
        }
        for ime, ukljucena in strane.items():
            if not ukljucena:
                continue
            if dubina_falca >= debljine_strana[ime]:
                raise ValueError("Korpus ne staje u zadate mere. Smanji dubinu falca.")
            if pozicija_falca + sirina_falca > dubina:
                raise ValueError("Korpus ne staje u zadate mere. Povećaj dubinu.")
        if not all(strane.values()) and pozicija_falca + sirina_falca >= dubina:
            raise ValueError("Korpus ne staje u zadate mere. Povećaj dubinu.")
    elif ledja in ("preklopna", "uvucena") and dubina <= debljina_ledja:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj dubinu.")

    def dubina_strane(ime):
        if ledja == "uvucena":
            return dubina
        if ledja == "preklopna":
            return dubina - debljina_ledja
        if strane[ime]:
            return dubina
        return dubina - pozicija_falca - sirina_falca

    unutrasnja = sirina - leva - desna
    if vrsta == "gornji":
        ploce = [
            _ploce("Donja ploča", unutrasnja, dubina_strane("Donja ploča"), donja, "x", "y", leva, 0, 0),
            _ploce("Gornja ploča", unutrasnja, dubina_strane("Gornja ploča"), gornja, "x", "y", leva, 0, visina - gornja),
            _ploce("Leva stranica", visina, dubina_strane("Leva stranica"), leva, "z", "y", 0, 0, 0),
            _ploce("Desna stranica", visina, dubina_strane("Desna stranica"), desna, "z", "y", sirina - desna, 0, 0),
        ]
    else:
        ploce = [
            _ploce("Donja ploča", sirina, dubina_strane("Donja ploča"), donja, "x", "y", 0, 0, 0),
            _ploce("Gornja ploča", unutrasnja, dubina_strane("Gornja ploča"), gornja, "x", "y", leva, 0, visina - gornja),
            _ploce("Leva stranica", visina - donja, dubina_strane("Leva stranica"), leva, "z", "y", 0, 0, donja),
            _ploce("Desna stranica", visina - donja, dubina_strane("Desna stranica"), desna, "z", "y", sirina - desna, 0, donja),
        ]
    if ledja == "uvucena":
        ploce.append(
            _ploce(
                "Leđa",
                visina - donja - gornja,
                unutrasnja,
                debljina_ledja,
                "z",
                "x",
                leva,
                dubina - debljina_ledja,
                donja,
            )
        )
    elif ledja == "preklopna":
        ploce.append(
            _ploce("Leđa", visina, sirina, debljina_ledja, "z", "x", 0, dubina - debljina_ledja, 0)
        )
    else:
        x0 = (leva - dubina_falca) if strane["Leva stranica"] else 0
        x1 = (sirina - desna + dubina_falca) if strane["Desna stranica"] else sirina
        z0 = (donja - dubina_falca) if strane["Donja ploča"] else 0
        z1 = (visina - gornja + dubina_falca) if strane["Gornja ploča"] else visina
        ploce.append(
            _ploce(
                "Leđa",
                z1 - z0,
                x1 - x0,
                debljina_ledja,
                "z",
                "x",
                x0,
                dubina - pozicija_falca - debljina_ledja,
                z0,
            )
        )
    return ploce


def vlasnici_razmaka(kolicine):
    """Kojoj ploči pripada svaki razmak.

    Ploča drži razmak ispred sebe i razmake između svojih kopija.
    Poslednja drži i razmak do kraja.
    """
    kolicine = [max(1, int(vrednost or 1)) for vrednost in (kolicine or [])]
    vlasnici = []
    for indeks, kolicina in enumerate(kolicine):
        vlasnici.extend([indeks] * kolicina)
    if kolicine:
        vlasnici.append(len(kolicine) - 1)
    return vlasnici


def vlasnici_polja(kolicine):
    """Svaka ploča u svom polju drži razmak ispred, između kopija i iza sebe."""
    vlasnici = []
    for indeks, kolicina in enumerate(kolicine or []):
        vlasnici.extend([indeks] * (max(1, int(kolicina or 1)) + 1))
    return vlasnici


def razmaci_po_plocama(razmaci, kolicine):
    """Razdvaja niz na po jednu listu rastojanja za svaku ploču u polju.

    Dužina mora biti zbir (količina + 1). Inače svaka ploča dobija None.
    """
    kolicine = [max(1, int(kolicina or 1)) for kolicina in (kolicine or [])]
    if not razmaci or len(razmaci) != sum(kolicina + 1 for kolicina in kolicine):
        return [None] * len(kolicine)
    rezultat = []
    kursor = 0
    for kolicina in kolicine:
        rezultat.append(list(razmaci[kursor : kursor + kolicina + 1]))
        kursor += kolicina + 1
    return rezultat


def slozi_polozaje(pocetak, kraj, debljine, razmaci=None):
    """Početne koordinate ploča u jednom rasponu.

    Bez zadatih rastojanja razmaci su jednaki. Zbir sme da odstupi do 1 mm.
    """
    debljine = [float(vrednost) for vrednost in (debljine or [])]
    if not debljine:
        return []
    if any(vrednost <= 0 for vrednost in debljine):
        raise ValueError("Debljina ploče mora biti veća od nule.")
    pocetak = float(pocetak)
    kraj = float(kraj)
    otvor = kraj - pocetak
    if otvor <= sum(debljine):
        raise ValueError("Ploče ne staju u izabrano polje.")
    slobodno = otvor - sum(debljine)
    if razmaci is None:
        razmak = slobodno / (len(debljine) + 1)
        razmaci = [razmak] * (len(debljine) + 1)
    else:
        if len(razmaci) != len(debljine) + 1:
            raise ValueError("Broj rastojanja ne odgovara broju ploča u polju.")
        razmaci = [float(vrednost) for vrednost in razmaci]
        if any(vrednost < -0.01 for vrednost in razmaci):
            raise ValueError("Rastojanje ne može biti negativno.")
        if abs(sum(razmaci) - slobodno) > 1.0:
            raise ValueError("Rastojanja ne staju u izabrano polje.")
    mesto = pocetak + razmaci[0]
    polozaji = []
    for indeks, debljina in enumerate(debljine):
        polozaji.append(mesto)
        mesto += debljina + razmaci[indeks + 1]
    return polozaji


def jednaki_razmaci(slobodno, broj):
    """Celi milimetri čiji je zbir slobodno, međusobno što bliži."""
    broj = int(broj or 0)
    if broj <= 0:
        return []
    slobodno = int(round(float(slobodno)))
    if slobodno < 0:
        slobodno = 0
    osnovni, ostatak = divmod(slobodno, broj)
    return [osnovni + (1 if indeks < ostatak else 0) for indeks in range(broj)]


def preracunaj_razmake(razmaci, indeks, nova, slobodno):
    """Drži izmenjeni razmak. Ostale deli jednako tako da zbir ispuni korpus."""
    razmaci = list(razmaci or [])
    broj = len(razmaci)
    slobodno = int(round(float(slobodno)))
    if slobodno < 0:
        slobodno = 0
    if broj <= 0:
        return []
    if broj == 1:
        return [slobodno]
    indeks = max(0, min(int(indeks), broj - 1))
    nova = max(0, min(int(round(float(nova))), slobodno))
    ostali = jednaki_razmaci(slobodno - nova, broj - 1)
    rezultat = []
    redni = 0
    for i in range(broj):
        if i == indeks:
            rezultat.append(nova)
        else:
            rezultat.append(ostali[redni])
            redni += 1
    return rezultat


def uklopi_razmake(razmaci, slobodno):
    """Skala postojećih razmaka na novu slobodnu širinu. Zbir ostaje tačan."""
    razmaci = [max(0, int(round(float(vrednost)))) for vrednost in (razmaci or [])]
    slobodno = int(round(float(slobodno)))
    if slobodno < 0:
        slobodno = 0
    if not razmaci:
        return []
    if sum(razmaci) <= 0:
        return jednaki_razmaci(slobodno, len(razmaci))
    if abs(sum(razmaci) - slobodno) <= len(razmaci):
        razmaci = list(razmaci)
        razmaci[-1] += slobodno - sum(razmaci)
        if razmaci[-1] >= 0:
            return razmaci
        return jednaki_razmaci(slobodno, len(razmaci))
    sirovi = [vrednost * slobodno / sum(razmaci) for vrednost in razmaci]
    celi = [int(vrednost) for vrednost in sirovi]
    ostatak = slobodno - sum(celi)
    redosled = sorted(range(len(sirovi)), key=lambda i: (sirovi[i] - celi[i], -i), reverse=True)
    for i in redosled[:ostatak]:
        celi[i] += 1
    return celi


def podrazumevana_automatika(razmaci):
    """Jednaka rastojanja su sva automatska. Inače je automatsko samo poslednje."""
    razmaci = [int(round(float(vrednost))) for vrednost in (razmaci or [])]
    if not razmaci:
        return []
    if max(razmaci) - min(razmaci) <= 1:
        return [True] * len(razmaci)
    return [False] * (len(razmaci) - 1) + [True]


def raspodeli_razmake(vrednosti, automatski, slobodno, indeks=None):
    """Upisana rastojanja ostaju. Uključena se dele jednako da zbir ispuni korpus.

    Bar jedno rastojanje je uključeno. Ako upis prelazi širinu, sužava se
    izmenjeno polje, a kad se menja korpus — sva upisana, srazmerno.
    """
    vrednosti = [max(0, int(round(float(vrednost)))) for vrednost in (vrednosti or [])]
    broj = len(vrednosti)
    if broj == 0:
        return []
    slobodno = int(round(float(slobodno)))
    if slobodno < 0:
        slobodno = 0
    if not automatski or len(automatski) != broj:
        automatski = [True] * broj
    else:
        automatski = [bool(vrednost) for vrednost in automatski]
    if not any(automatski):
        automatski[-1] = True
    rucni = [i for i in range(broj) if not automatski[i]]
    if indeks is not None and 0 <= int(indeks) < broj and int(indeks) in rucni:
        indeks = int(indeks)
        ostali = sum(vrednosti[i] for i in rucni if i != indeks)
        vrednosti[indeks] = max(0, min(vrednosti[indeks], slobodno - ostali))
    elif rucni and sum(vrednosti[i] for i in rucni) > slobodno:
        suzeni = uklopi_razmake([vrednosti[i] for i in rucni], slobodno)
        for i, nova in zip(rucni, suzeni):
            vrednosti[i] = nova
    ostatak = slobodno - sum(vrednosti[i] for i in rucni)
    if ostatak < 0:
        ostatak = 0
    for i, nova in zip([i for i in range(broj) if automatski[i]], jednaki_razmaci(ostatak, sum(automatski))):
        vrednosti[i] = nova
    return vrednosti


def izmeri_razmake(x0, polozaji, debljine, x1):
    """Razmaci od leve stranice, između vertikala i do desne stranice."""
    razmaci = []
    levo = float(x0)
    for x, debljina in zip(polozaji, debljine):
        razmaci.append(float(x) - levo)
        levo = float(x) + float(debljina)
    razmaci.append(float(x1) - levo)
    return razmaci


def _granice(ploce):
    po_imenu = {deo.naziv: deo for deo in ploce}
    x0 = po_imenu["Leva stranica"].x + po_imenu["Leva stranica"].debljina
    x1 = po_imenu["Desna stranica"].x
    z0 = po_imenu["Donja ploča"].z + po_imenu["Donja ploča"].debljina
    z1 = po_imenu["Gornja ploča"].z
    return po_imenu, x0, x1, z0, z1


def otvor_izmedju_stranica(
    vrsta,
    ledja,
    sirina,
    dubina,
    visina,
    donja,
    gornja,
    leva,
    desna,
    debljina_ledja,
    sirina_falca=4,
    dubina_falca=8,
    pozicija_falca=15,
    falc=None,
):
    """Unutrašnje x leve i desne stranice, između kojih stoje vertikale."""
    ploce = delovi(
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        donja,
        debljina_ledja,
        donja=donja,
        gornja=gornja,
        leva=leva,
        desna=desna,
        sirina_falca=sirina_falca,
        dubina_falca=dubina_falca,
        pozicija_falca=pozicija_falca,
        falc=falc,
    )
    _po_imenu, x0, x1, _z0, _z1 = _granice(ploce)
    return x0, x1


def vertikale(
    vrsta,
    ledja,
    sirina,
    dubina,
    visina,
    donja,
    gornja,
    leva,
    desna,
    debljina_ledja,
    debljina,
    broj,
    prednje=0,
    zadnje=0,
    nazivi=None,
    sirina_falca=4,
    dubina_falca=8,
    pozicija_falca=15,
    falc=None,
    debljine=None,
    razmaci=None,
    opsezi=None,
):
    """Uspravne ploče između dna i vrha.

    Bez zadatih rastojanja dele širinu jednako. Inače rastojanja idu redom:
    od leve stranice, između vertikala i do desne stranice.
    Dubina ide od prednje ivice, umanjena za uvlačenje, do unutrašnje strane leđa.
    Prazan broj ne dodaje ništa.
    """
    if debljine is not None:
        debljine = [float(vrednost) for vrednost in debljine]
    else:
        debljine = [float(debljina)] * int(broj or 0)
    if not debljine:
        return []
    if any(vrednost <= 0 for vrednost in debljine):
        raise ValueError("Debljina vertikale mora biti veća od nule.")
    prednje = float(prednje or 0)
    zadnje = float(zadnje or 0)
    if prednje < 0 or zadnje < 0:
        raise ValueError("Uvlačenje ne može biti negativno.")
    ploce = delovi(
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        donja,
        debljina_ledja,
        donja=donja,
        gornja=gornja,
        leva=leva,
        desna=desna,
        sirina_falca=sirina_falca,
        dubina_falca=dubina_falca,
        pozicija_falca=pozicija_falca,
        falc=falc,
    )
    po_imenu, x0, x1, z0, z1 = _granice(ploce)
    raspolozivo = po_imenu["Leđa"].y - prednje - zadnje
    otvor = x1 - x0
    if otvor <= sum(debljine):
        raise ValueError("Vertikale ne staju u širinu. Smanji broj vertikala.")
    if z1 <= z0:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj visinu.")
    if raspolozivo <= 0:
        raise ValueError("Vertikala ne staje u dubinu. Smanji uvlačenje.")
    imena = [str(naziv or "").strip() for naziv in (nazivi or [])]
    if len(imena) != len(debljine):
        imena = [f"Vertikala {indeks + 1}" for indeks in range(len(debljine))]
    slobodno = otvor - sum(debljine)
    if razmaci is None:
        razmak = slobodno / (len(debljine) + 1)
        razmaci = [razmak] * (len(debljine) + 1)
    else:
        if len(razmaci) != len(debljine) + 1:
            raise ValueError("Broj rastojanja ne odgovara broju vertikala.")
        razmaci = [float(vrednost) for vrednost in razmaci]
        if any(vrednost < -0.01 for vrednost in razmaci):
            raise ValueError("Rastojanje ne može biti negativno.")
        if abs(sum(razmaci) - slobodno) > 1.0:
            raise ValueError("Rastojanja vertikala ne staju u širinu korpusa.")
    if opsezi is not None and len(opsezi) != len(debljine):
        raise ValueError("Broj polja ne odgovara broju vertikala.")
    x = x0 + razmaci[0]
    rezultat = []
    for indeks, (ime, debljina_i) in enumerate(zip(imena, debljine)):
        if opsezi is None:
            zz0, zz1 = z0, z1
        else:
            zz0, zz1 = opsezi[indeks]
        if float(zz1) - float(zz0) <= 0:
            raise ValueError("Polje je preusko za vertikalu.")
        rezultat.append(_ploce(ime, float(zz1) - float(zz0), raspolozivo, debljina_i, "z", "y", x, prednje, zz0))
        x += debljina_i + razmaci[indeks + 1]
    return rezultat


def polja_izmedju(pocetak, poreklja, kraj):
    """Praznine između ploča. poreklja su (početak, debljina), redom duž ose."""
    uredjene = sorted((float(orig), float(debljina)) for orig, debljina in poreklja)
    rezultat = []
    levo = float(pocetak)
    for orig, debljina in uredjene:
        rezultat.append((levo, orig))
        levo = orig + debljina
    rezultat.append((levo, float(kraj)))
    return rezultat


def proveri_polja(polja, broj_polja):
    """Svaka ploča bira jedno ili više polja. Isto polje ne može dvaput."""
    if not polja:
        return []
    if isinstance(polja[0], (list, tuple)):
        grupe = [list(grupa) for grupa in polja]
    else:
        grupe = [[vrednost] for vrednost in polja]
    vidjeno = set()
    rezultat = []
    for grupa in grupe:
        if not grupa:
            raise ValueError("Izaberi polje.")
        cista = []
        for vrednost in grupa:
            indeks = int(vrednost)
            if indeks < 0 or indeks >= int(broj_polja):
                raise ValueError("Izabrano polje ne postoji.")
            if indeks in vidjeno:
                raise ValueError("Dve ploče ne mogu u isto polje.")
            vidjeno.add(indeks)
            cista.append(indeks)
        rezultat.append(cista)
    return rezultat


def prosiri_kolicine(stavke, kolicine):
    """Svaku stavku ponavlja onoliko puta kolika joj je količina.

    Bez količina lista ostaje ista. Količina manja od 1 računa se kao 1.
    """
    stavke = list(stavke or [])
    if not kolicine:
        return stavke
    rezultat = []
    for indeks, stavka in enumerate(stavke):
        puta = max(1, int(kolicine[indeks])) if indeks < len(kolicine) else 1
        rezultat.extend([stavka] * puta)
    return rezultat


def segmenti_u_poljima(delovi, rasponi, osa):
    """Jedna ploča u više polja postaje po jedan komad u svakom polju.

    Komadi dele položaj duž niza ploča. osa 'z' menja visinu vertikale,
    osa 'x' menja širinu horizontale.
    """
    if len(rasponi) != len(delovi):
        raise ValueError("Broj polja ne odgovara broju ploča.")
    rezultat = []
    for deo, grupa in zip(delovi, rasponi):
        if not grupa:
            rezultat.append(deo)
            continue
        for a, b in sorted((float(pocetak), float(kraj)) for pocetak, kraj in grupa):
            if b - a <= 0:
                raise ValueError("Polje je preusko za ploču.")
            if osa == "z":
                rezultat.append(Deo(deo.naziv, b - a, deo.sirina, deo.debljina, deo.osa_duzine, deo.osa_sirine, deo.x, deo.y, a))
            else:
                rezultat.append(Deo(deo.naziv, b - a, deo.sirina, deo.debljina, deo.osa_duzine, deo.osa_sirine, a, deo.y, deo.z))
    return rezultat


def komadi_po_poljima(uzorak, nazivi, kolicine, grupe, polja, pocetak, kraj, osa, razmaci_ploca=None):
    """Svaka ploča se slaže samo u svojim poljima.

    osa 'z': polja su (x0, x1), slaganje ide po visini.
    osa 'x': polja su (z0, z1), slaganje ide po širini.
    Redosled komada: ploča, pa kopija, pa polje sleva nadesno.
    """
    nazivi = [str(naziv or "").strip() for naziv in (nazivi or [])]
    kolicine = [max(1, int(kolicina or 1)) for kolicina in (kolicine or [])]
    if len(kolicine) < len(nazivi):
        kolicine = kolicine + [1] * (len(nazivi) - len(kolicine))
    grupe = [list(grupa) for grupa in (grupe or [])]
    if len(grupe) != len(nazivi):
        raise ValueError("Izaberi polje.")
    if razmaci_ploca is not None and len(razmaci_ploca) != len(nazivi):
        razmaci_ploca = None
    rezultat = []
    for indeks, naziv in enumerate(nazivi):
        if not grupe[indeks]:
            raise ValueError("Izaberi polje.")
        razmaci = None if not razmaci_ploca else razmaci_ploca[indeks]
        mesta = slozi_polozaje(pocetak, kraj, [uzorak.debljina] * kolicine[indeks], razmaci)
        rasponi = []
        for polje in grupe[indeks]:
            if polje < 0 or polje >= len(polja):
                raise ValueError("Izabrano polje ne postoji.")
            a, b = polja[polje]
            rasponi.append((float(a), float(b)))
        for mesto in mesta:
            for a, b in sorted(rasponi):
                if b - a <= 0:
                    raise ValueError("Polje je preusko za ploču.")
                if osa == "z":
                    rezultat.append(Deo(naziv, b - a, uzorak.sirina, uzorak.debljina, "x", "y", a, uzorak.y, mesto))
                else:
                    rezultat.append(Deo(naziv, b - a, uzorak.sirina, uzorak.debljina, "z", "y", mesto, uzorak.y, a))
    return rezultat


def horizontale(
    vrsta,
    ledja,
    sirina,
    dubina,
    visina,
    donja,
    gornja,
    leva,
    desna,
    debljina_ledja,
    debljina,
    broj,
    prednje=0,
    zadnje=0,
    nazivi=None,
    sirina_falca=4,
    dubina_falca=8,
    pozicija_falca=15,
    falc=None,
    debljine=None,
    razmaci=None,
    opsezi=None,
):
    """Vodoravne ploče između stranica.

    Bez zadatih rastojanja dele visinu jednako. Rastojanja idu od donje ploče,
    između horizontala, do gornje ploče. opsezi su (x0, x1) kad horizontala
    stoji u jednom polju između vertikala.
    """
    if debljine is not None:
        debljine = [float(vrednost) for vrednost in debljine]
    else:
        debljine = [float(debljina)] * int(broj or 0)
    if not debljine:
        return []
    if any(vrednost <= 0 for vrednost in debljine):
        raise ValueError("Debljina horizontale mora biti veća od nule.")
    prednje = float(prednje or 0)
    zadnje = float(zadnje or 0)
    if prednje < 0 or zadnje < 0:
        raise ValueError("Uvlačenje ne može biti negativno.")
    ploce = delovi(
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        donja,
        debljina_ledja,
        donja=donja,
        gornja=gornja,
        leva=leva,
        desna=desna,
        sirina_falca=sirina_falca,
        dubina_falca=dubina_falca,
        pozicija_falca=pozicija_falca,
        falc=falc,
    )
    po_imenu, x0, x1, z0, z1 = _granice(ploce)
    raspolozivo = po_imenu["Leđa"].y - prednje - zadnje
    otvor = z1 - z0
    if otvor <= sum(debljine):
        raise ValueError("Horizontale ne staju u visinu. Smanji broj horizontala.")
    if x1 <= x0:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj širinu.")
    if raspolozivo <= 0:
        raise ValueError("Horizontala ne staje u dubinu. Smanji uvlačenje.")
    imena = [str(naziv or "").strip() for naziv in (nazivi or [])]
    if len(imena) != len(debljine):
        imena = [f"Horizontala {indeks + 1}" for indeks in range(len(debljine))]
    slobodno = otvor - sum(debljine)
    if razmaci is None:
        razmak = slobodno / (len(debljine) + 1)
        razmaci = [razmak] * (len(debljine) + 1)
    else:
        if len(razmaci) != len(debljine) + 1:
            raise ValueError("Broj rastojanja ne odgovara broju horizontala.")
        razmaci = [float(vrednost) for vrednost in razmaci]
        if any(vrednost < -0.01 for vrednost in razmaci):
            raise ValueError("Rastojanje ne može biti negativno.")
        if abs(sum(razmaci) - slobodno) > 1.0:
            raise ValueError("Rastojanja horizontala ne staju u visinu korpusa.")
    if opsezi is not None and len(opsezi) != len(debljine):
        raise ValueError("Broj polja ne odgovara broju horizontala.")
    z = z0 + razmaci[0]
    rezultat = []
    for indeks, (ime, debljina_i) in enumerate(zip(imena, debljine)):
        if opsezi is None:
            xx0, xx1 = x0, x1
        else:
            xx0, xx1 = opsezi[indeks]
        if float(xx1) - float(xx0) <= 0:
            raise ValueError("Polje je preusko za horizontalu.")
        rezultat.append(
            _ploce(ime, float(xx1) - float(xx0), raspolozivo, debljina_i, "x", "y", xx0, prednje, z)
        )
        z += debljina_i + razmaci[indeks + 1]
    return rezultat


def unutrasnjost(
    vrsta,
    ledja,
    sirina,
    dubina,
    visina,
    donja,
    gornja,
    leva,
    desna,
    debljina_ledja,
    sirina_falca=4,
    dubina_falca=8,
    pozicija_falca=15,
    falc=None,
):
    """Unutrašnje ivice: x leve, x desne, z dna i z vrha."""
    ploce = delovi(
        vrsta,
        ledja,
        sirina,
        dubina,
        visina,
        donja,
        debljina_ledja,
        donja=donja,
        gornja=gornja,
        leva=leva,
        desna=desna,
        sirina_falca=sirina_falca,
        dubina_falca=dubina_falca,
        pozicija_falca=pozicija_falca,
        falc=falc,
    )
    _po_imenu, x0, x1, z0, z1 = _granice(ploce)
    return x0, x1, z0, z1


def _ploce(naziv, duzina, sirina, debljina, osa_duzine, osa_sirine, x, y, z):
    if duzina <= 0 or sirina <= 0:
        raise ValueError("Korpus ne staje u zadate mere. Povećaj širinu, visinu ili dubinu.")
    return Deo(naziv, duzina, sirina, debljina, osa_duzine, osa_sirine, x, y, z)
