import json
import os

_POCETNE = ["0.5", "1", "2"]
_IVICE = ("K1", "K2", "K3", "K4")
_TIPOVI = ("donji", "gornji")
_ELEMENTI = ("Donja ploča", "Gornja ploča", "Leva stranica", "Desna stranica", "Leđa", "Vertikala", "Horizontala")


def sirina_trake(debljina_ploce):
    """Traka je 4 mm šira od ploče. Ploča 18 mm ide sa trakom 22 mm."""
    return float(debljina_ploce or 0) + 4


def _broj(vrednost):
    broj = float(vrednost or 0)
    if abs(broj - round(broj)) < 1e-6:
        return str(int(round(broj)))
    return f"{broj:.1f}".rstrip("0").rstrip(".")


def _sifra(tekst):
    tekst = str(tekst or "").strip()
    if not tekst:
        return ""
    return tekst.split()[0]


def zapis(sifra, debljina_ploce, debljina_trake):
    """Svojstvo ivice: 22/1 121FS02. Prazna traka ostaje prazna."""
    traka = fmt(debljina_trake)
    if not traka:
        return ""
    oznaka = f"{_broj(sirina_trake(debljina_ploce))}/{traka}"
    sifra = _sifra(sifra)
    if sifra:
        return f"{oznaka} {sifra}"
    return oznaka


def rastavi(tekst):
    """Vraća (šifra, debljina trake). Prihvata 121FS02 22/1, 22/1 121FS02 i staro '1'."""
    tekst = str(tekst or "").strip()
    if not tekst:
        return "", ""
    delovi = tekst.split()
    if len(delovi) >= 2 and "/" in delovi[-1]:
        return _sifra(delovi[0]), fmt(delovi[-1].split("/", 1)[1])
    if "/" in delovi[0]:
        sifra = delovi[1] if len(delovi) > 1 else ""
        return _sifra(sifra), fmt(delovi[0].split("/", 1)[1])
    return "", fmt(delovi[0])


def prikaz(tekst, debljina_ploce=None, sifra_elementa=None, u_dva_reda=False):
    """Ćelija liste: 22/1 pa šifra u sledećem redu, ili samo 22/1 kad je šifra ista kao na elementu."""
    tekst = str(tekst or "").strip()
    if not tekst:
        return ""
    delovi = tekst.split()
    oznaka = ""
    sifra = ""
    if len(delovi) >= 2 and "/" in delovi[-1]:
        oznaka = delovi[-1]
        sifra = _sifra(delovi[0])
    elif "/" in delovi[0]:
        oznaka = delovi[0]
        sifra = _sifra(delovi[1]) if len(delovi) > 1 else ""
    elif debljina_ploce is not None and fmt(delovi[0]):
        oznaka = f"{_broj(sirina_trake(debljina_ploce))}/{fmt(delovi[0])}"
    if not oznaka:
        return ""
    if sifra and sifra != _sifra(sifra_elementa):
        if u_dva_reda:
            return f"{oznaka}\n{sifra}"
        return f"{oznaka} {sifra}"
    return oznaka


def fmt(vrednost):
    tekst = str(vrednost or "").strip().replace(",", ".")
    if not tekst:
        return ""
    try:
        broj = float(tekst)
    except (TypeError, ValueError):
        return ""
    if broj <= 0:
        return ""
    if abs(broj - round(broj)) < 1e-6:
        return str(int(round(broj)))
    return f"{broj:.2f}".rstrip("0").rstrip(".")


def kutije(duzina, sirina, debljina, trake):
    """Trake unutar gabarita ploče. Svaka je (oznaka, od dužine, od širine, od debljine, dužina, širina, debljina).

    Spoljna strana trake je u ravni ivice. Debljina ide ka unutra, ne preko gabarita.
    K1 i K2 idu celom dužinom. K3 i K4 stoje između njih.
    """
    duzina = float(duzina or 0)
    sirina = float(sirina or 0)
    debljina = float(debljina or 0)
    if duzina <= 0 or sirina <= 0 or debljina <= 0:
        return []

    def deb(kljuc):
        try:
            broj = float((trake or {}).get(kljuc) or 0)
        except (TypeError, ValueError):
            return 0.0
        return broj if broj > 0 else 0.0

    t1 = min(deb("K1"), sirina)
    t2 = min(deb("K2"), max(sirina - t1, 0.0))
    t3 = min(deb("K3"), duzina)
    t4 = min(deb("K4"), max(duzina - t3, 0.0))
    rezultat = []

    def dodaj(oznaka, od_d, od_s, od_t, sd, ss, st):
        if sd <= 0 or ss <= 0 or st <= 0:
            return
        if od_d < -1e-6 or od_s < -1e-6 or od_t < -1e-6:
            return
        if od_d + sd > duzina + 1e-6 or od_s + ss > sirina + 1e-6 or od_t + st > debljina + 1e-6:
            return
        rezultat.append((oznaka, od_d, od_s, od_t, sd, ss, st))

    if t1:
        dodaj("K1", 0.0, 0.0, 0.0, duzina, t1, debljina)
    if t2:
        dodaj("K2", 0.0, sirina - t2, 0.0, duzina, t2, debljina)
    od_s = t1
    ss = sirina - t1 - t2
    if t3:
        dodaj("K3", 0.0, od_s, 0.0, t3, ss, debljina)
    if t4:
        dodaj("K4", duzina - t4, od_s, 0.0, t4, ss, debljina)
    return rezultat


def _rgb(vrednost, podrazumevano=(0.77, 0.48, 0.17)):
    try:
        if isinstance(vrednost, str) and vrednost.strip().startswith("#"):
            tekst = vrednost.strip()[1:]
            if len(tekst) == 6:
                return [int(tekst[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
        brojevi = [float(vrednost[i]) for i in range(3)]
        if max(brojevi) > 1:
            brojevi = [n / 255.0 for n in brojevi]
        return [min(1.0, max(0.0, n)) for n in brojevi]
    except Exception:
        return [float(n) for n in podrazumevano]


def _postojece(putanja):
    if not putanja or not os.path.isfile(putanja):
        return {}
    try:
        with open(putanja, encoding="utf-8") as f:
            podaci = json.load(f)
    except Exception:
        return {}
    return podaci if isinstance(podaci, dict) else {}


def ocisti_ivice(vrednost):
    """Debljina trake po ivici. Prazno znači bez kanta. Materijal se ne pamti."""
    if not isinstance(vrednost, dict):
        vrednost = {}
    return {kljuc: fmt(vrednost.get(kljuc)) for kljuc in _IVICE}


def ocisti_standard(vrednost):
    """Kantovanje je posebno za donji i gornji korpus, i posebno za svaki element."""
    if not isinstance(vrednost, dict):
        vrednost = {}
    rezultat = {}
    for tip in _TIPOVI:
        po_tipu = vrednost.get(tip)
        if not isinstance(po_tipu, dict):
            po_tipu = {}
        rezultat[tip] = {element: ocisti_ivice(po_tipu.get(element)) for element in _ELEMENTI}
    return rezultat


def sacuvaj(putanja, trake, podrazumevana=None, prikaz=None, boja=None, boja_rgb=None, standard=None):
    """Upisuje katalog debljina. Prazna lista se odbija. Prikaz, boja i standard ostaju ako nisu poslati."""
    ciste = []
    for traka in trake or []:
        vrednost = fmt(traka)
        if vrednost and vrednost not in ciste:
            ciste.append(vrednost)
    if not ciste:
        raise ValueError("Lista debljina ne može biti prazna.")
    stare = _postojece(putanja)
    pod = fmt(podrazumevana)
    if pod not in ciste:
        pod = ciste[0] if fmt(stare.get("podrazumevana")) not in ciste else fmt(stare.get("podrazumevana"))
    if prikaz is None:
        prikaz = bool(stare.get("prikaz", True))
    if boja not in ("materijal", "custom"):
        boja = stare.get("boja") if stare.get("boja") in ("materijal", "custom") else "materijal"
    rgb = _rgb(stare.get("boja_rgb") if boja_rgb is None else boja_rgb)
    if standard is None:
        standard = stare.get("standard")
    zapis_datoteke = {
        "podrazumevana": pod,
        "trake": ciste,
        "prikaz": bool(prikaz),
        "boja": boja,
        "boja_rgb": rgb,
        "standard": ocisti_standard(standard),
    }
    folder = os.path.dirname(putanja)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(putanja, "w", encoding="utf-8") as f:
        json.dump(zapis_datoteke, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return zapis_datoteke


def ucitaj(putanja):
    trake = list(_POCETNE)
    podrazumevana = "1"
    if putanja and os.path.isfile(putanja):
        try:
            with open(putanja, encoding="utf-8") as f:
                data = json.load(f)
            ciste = []
            for t in data.get("trake") or []:
                vrednost = fmt(t)
                if vrednost and vrednost not in ciste:
                    ciste.append(vrednost)
            if ciste:
                trake = ciste
            pod = fmt(data.get("podrazumevana"))
            if pod in trake:
                podrazumevana = pod
        except Exception:
            pass
    if podrazumevana not in trake:
        podrazumevana = trake[0]
    podaci = _postojece(putanja)
    boja = podaci.get("boja") if podaci.get("boja") in ("materijal", "custom") else "materijal"
    return {
        "trake": trake,
        "podrazumevana": podrazumevana,
        "prikaz": bool(podaci.get("prikaz", True)),
        "boja": boja,
        "boja_rgb": _rgb(podaci.get("boja_rgb")),
        "standard": ocisti_standard(podaci.get("standard")),
    }


def sacuvaj_standard(putanja, vrsta, element, ivice):
    """Pamti debljinu trake i ivice jednog elementa jednog tipa korpusa."""
    if vrsta not in _TIPOVI or element not in _ELEMENTI:
        raise ValueError("Nepoznat element korpusa.")
    postojece = ucitaj(putanja)
    standard = postojece["standard"]
    standard[vrsta][element] = ocisti_ivice(ivice)
    return sacuvaj(
        putanja,
        postojece["trake"],
        postojece["podrazumevana"],
        prikaz=postojece["prikaz"],
        boja=postojece["boja"],
        boja_rgb=postojece["boja_rgb"],
        standard=standard,
    )
