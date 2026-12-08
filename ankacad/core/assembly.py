import re

TOLERANCIJA = 0.1
DUBINA_PROLAZA = 1.0

_OZNAKA = re.compile(r"^S(\d+)$")


def sledeca_oznaka(imena):
    """Sledeća slobodna oznaka sklopa: S1, pa prvi broj veći od postojećih."""
    najveci = 0
    for ime in imena or []:
        poklapanje = _OZNAKA.match(str(ime or "").strip())
        if poklapanje:
            najveci = max(najveci, int(poklapanje.group(1)))
    return f"S{najveci + 1}"


def odnos(rastojanje, najmanji_preklop, tolerancija=TOLERANCIJA, dubina=DUBINA_PROLAZA):
    """Dodir, prolazak jednog tela kroz drugo, ili razmak."""
    if rastojanje > tolerancija:
        return "razmak"
    if najmanji_preklop > dubina:
        return "prolaz"
    return "dodir"


def _spoj(imena):
    imena = list(imena)
    if len(imena) == 1:
        return imena[0]
    if len(imena) == 2:
        return f"{imena[0]} i {imena[1]}"
    return ", ".join(imena[:-1]) + f" i {imena[-1]}"


def izvestaj(imena, odnosi):
    """Da li izabrani elementi smeju u jedan sklop.

    `odnosi` su trojke (i, j, 'dodir'|'prolaz'|'razmak') za i < j.
    """
    imena = list(imena or [])
    for i, j, vrsta in odnosi or []:
        if vrsta == "prolaz":
            return False, f"Elementi {_spoj((imena[i], imena[j]))} prolaze jedan kroz drugi."

    n = len(imena)
    roditelj = list(range(n))

    def nadji(indeks):
        while roditelj[indeks] != indeks:
            roditelj[indeks] = roditelj[roditelj[indeks]]
            indeks = roditelj[indeks]
        return indeks

    for i, j, vrsta in odnosi or []:
        if vrsta != "dodir":
            continue
        a, b = nadji(i), nadji(j)
        if a != b:
            roditelj[b] = a

    komponente = {}
    for indeks in range(n):
        komponente.setdefault(nadji(indeks), []).append(indeks)
    if len(komponente) <= 1:
        return True, ""

    glavna = max(komponente, key=lambda kljuc: (len(komponente[kljuc]), -min(komponente[kljuc])))
    odvojeni = [
        imena[indeks]
        for kljuc, grupa in komponente.items()
        if kljuc != glavna
        for indeks in grupa
    ]
    if len(odvojeni) == 1:
        return False, f"Element {odvojeni[0]} se ne dodiruje sa ostalima."
    return False, f"Elementi {_spoj(odvojeni)} se ne dodiruju sa ostalima."


def _klasteri(vrednosti, tolerancija):
    grupe = []
    for vrednost in sorted(vrednosti):
        if grupe and vrednost - grupe[-1][0] <= tolerancija:
            grupe[-1].append(vrednost)
        else:
            grupe.append([vrednost])
    return [sum(grupa) / len(grupa) for grupa in grupe]


def _najbliza(ravni, vrednost, tolerancija):
    izbor = min(ravni, key=lambda ravan: abs(ravan - vrednost))
    if abs(izbor - vrednost) > tolerancija:
        return None
    return izbor


def primeni_os(elementi, novi, tolerancija=TOLERANCIJA):
    """Nova mera duž jedne ose. Debljina ostaje, ostalo raste srazmerno.

    Svaki element je rečnik: id, min, size, flex, mera.
    Vraća id → {min, size, flex, mera}, ili None ako nova mera ne može.
    """
    elementi = list(elementi or [])
    if len(elementi) < 2 or novi <= tolerancija:
        return None
    for element in elementi:
        if element["size"] <= tolerancija:
            return None

    tacke = []
    for element in elementi:
        tacke.append(element["min"])
        tacke.append(element["min"] + element["size"])
    ravni = _klasteri(tacke, tolerancija)
    if len(ravni) < 2:
        return None

    usidreni = []
    for element in elementi:
        pocetak = _najbliza(ravni, element["min"], tolerancija)
        kraj = _najbliza(ravni, element["min"] + element["size"], tolerancija)
        if pocetak is None or kraj is None or ravni.index(kraj) <= ravni.index(pocetak):
            return None
        usidreni.append((element, ravni.index(pocetak), ravni.index(kraj)))

    segmenti = [{"duzina": ravni[i + 1] - ravni[i], "flex": True} for i in range(len(ravni) - 1)]
    for element, pocetak, kraj in usidreni:
        for indeks in range(pocetak, kraj):
            if not element["flex"]:
                segmenti[indeks]["flex"] = False

    raspon = ravni[-1] - ravni[0]
    if abs(novi - raspon) <= tolerancija:
        return {
            element["id"]: {
                "min": element["min"],
                "size": element["size"],
                "flex": element["flex"],
                "mera": element["mera"],
            }
            for element in elementi
        }

    fleks = sum(segment["duzina"] for segment in segmenti if segment["flex"])
    if fleks <= tolerancija:
        return None
    delta = novi - raspon
    nove = []
    for segment in segmenti:
        if segment["flex"]:
            duzina = segment["duzina"] + delta * (segment["duzina"] / fleks)
            if duzina <= tolerancija:
                return None
        else:
            duzina = segment["duzina"]
        nove.append(duzina)

    polozaji = [ravni[0]]
    for duzina in nove:
        polozaji.append(polozaji[-1] + duzina)

    rezultat = {}
    for element, pocetak, kraj in usidreni:
        rezultat[element["id"]] = {
            "min": polozaji[pocetak],
            "size": polozaji[kraj] - polozaji[pocetak],
            "flex": element["flex"],
            "mera": element["mera"],
        }
    return rezultat
