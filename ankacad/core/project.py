import os
import sqlite3

from ankacad.core.materials import normalizuj, ucitaj

PODRAZUMEVANI_NAZIV = "Projekat"

_REZERVA = (
    {"decor_code": "U702", "name": "Kašmir", "thickness": 18},
    {"decor_code": "W980", "name": "Bela", "thickness": 18},
    {"decor_code": "HDF", "name": "HDF beli", "thickness": 3},
)


def je_hdf(materijal):
    """Ploča tipa HDF. Korpus i frontovi je ne mogu koristiti."""
    return str((materijal or {}).get("panel_type") or "").strip().casefold() == "hdf"


def natpis_materijala(materijal):
    sifra = str((materijal or {}).get("decor_code") or "").strip()
    naziv = str((materijal or {}).get("name") or "").strip()
    tekst = f"{sifra}  {naziv}".strip()
    try:
        debljina = float((materijal or {}).get("thickness") or 0)
    except (TypeError, ValueError):
        debljina = 0
    if debljina > 0:
        broj = str(int(debljina)) if debljina == int(debljina) else str(debljina)
        tekst = f"{tekst}  ({broj} mm)".strip()
    return tekst or "Materijal"


def ime_dokumenta(naziv, pozicija=""):
    """Ime dokumenta: naziv, ili naziv_pozicija kad je pozicija upisana."""
    naziv = (naziv or "").strip() or PODRAZUMEVANI_NAZIV
    pozicija = (pozicija or "").strip()
    if pozicija:
        return f"{naziv}_{pozicija}"
    return naziv


def obavezno_popunjeno(podaci):
    """Naziv, materijal korpusa i materijal frontova su upisani."""
    if not podaci:
        return False
    return all(
        str(podaci.get(kljuc) or "").strip()
        for kljuc in ("name", "carcass_material", "front_material")
    )


def spoji_dodatni(uloga, naziv):
    uloga = (uloga or "").strip()
    naziv = (naziv or "").strip()
    if not naziv:
        return ""
    if uloga:
        return f"{uloga}: {naziv}"
    return naziv


def rastavi_natpis(natpis):
    """Vraća (šifra, naziv, debljina) iz natpisa U702  Kašmir  (18 mm)."""
    tekst = str(natpis or "").strip()
    debljina = 0.0
    if tekst.endswith(")") and "(" in tekst:
        telo, _, rep = tekst.rpartition("(")
        broj = rep[:-1].replace("mm", "").strip().replace(",", ".")
        try:
            debljina = float(broj)
        except ValueError:
            debljina = 0.0
        tekst = telo.strip()
    delovi = tekst.split()
    if not delovi:
        return "", "", debljina
    return delovi[0], " ".join(delovi[1:]).strip(), debljina


def dodatni_natpisi(podaci):
    """Natpisi dodatnih materijala, redom kako su upisani."""
    red = []
    for zapis in (podaci or {}).get("extra_materials") or []:
        _uloga, natpis = rastavi_dodatni(zapis)
        natpis = str(natpis or "").strip()
        if natpis:
            red.append(natpis)
    return red


def slot_dodatnog(natpis):
    """Slot dodatnog materijala prati natpis, ne mesto u listi."""
    natpis = str(natpis or "").strip()
    if not natpis:
        return ""
    return f"dodatni:{natpis}"


def osvezi_slot(slot, projekat):
    """Stari slot dodatni:0 prelazi na natpis tog materijala."""
    slot = str(slot or "").strip()
    if not slot.startswith("dodatni:"):
        return slot
    ostatak = slot[8:]
    if not ostatak.isdigit():
        return slot
    stavke = dodatni_natpisi(projekat)
    indeks = int(ostatak)
    if 0 <= indeks < len(stavke):
        return slot_dodatnog(stavke[indeks])
    return slot


def slotovi(podaci):
    """Redosled stavki projekta: korpus, front, leđa, pa dodatni po natpisu."""
    podaci = podaci or {}
    red = []
    korpus = str(podaci.get("carcass_material") or "").strip()
    front = str(podaci.get("front_material") or "").strip()
    ledja = str(podaci.get("back_material") or "").strip()
    if korpus:
        red.append(("korpus", korpus))
    if front:
        red.append(("front", front))
    if ledja:
        red.append(("ledja", ledja))
    vidjeni = set()
    for natpis in dodatni_natpisi(podaci):
        slot = slot_dodatnog(natpis)
        if not slot or slot in vidjeni:
            continue
        vidjeni.add(slot)
        red.append((slot, natpis))
    return red


def slot_za(podaci, natpis):
    """Slot projekta čiji je natpis isti. Prazno ako materijal nije iz projekta."""
    natpis = str(natpis or "").strip()
    if not natpis:
        return ""
    for slot, tekst in slotovi(podaci):
        if tekst == natpis:
            return slot
    return ""


def zamene(stari, novi):
    """Slot čiji je materijal zamenjen: (slot, stari natpis, novi natpis)."""
    pre = dict(slotovi(stari))
    posle = dict(slotovi(novi))
    rezultat = []
    for slot, stari_natpis in slotovi(stari):
        if slot.startswith("dodatni:"):
            continue
        if slot not in posle:
            continue
        novi_natpis = posle[slot]
        if stari_natpis and novi_natpis and stari_natpis != novi_natpis and (slot, stari_natpis, novi_natpis) not in rezultat:
            if pre.get(slot) == stari_natpis:
                rezultat.append((slot, stari_natpis, novi_natpis))
    stari_dodatni = dodatni_natpisi(stari)
    novi_dodatni = dodatni_natpisi(novi)
    ostali = set(novi_dodatni)
    stari_skup = set(stari_dodatni)
    for indeks, stari_natpis in enumerate(stari_dodatni):
        if stari_natpis in ostali or indeks >= len(novi_dodatni):
            continue
        novi_natpis = novi_dodatni[indeks]
        if not novi_natpis or novi_natpis in stari_skup:
            continue
        stavka = (slot_dodatnog(stari_natpis), stari_natpis, novi_natpis)
        if stavka not in rezultat:
            rezultat.append(stavka)
    return rezultat


def rastavi_dodatni(tekst):
    tekst = (tekst or "").strip()
    if ": " in tekst:
        uloga, naziv = tekst.split(": ", 1)
        return uloga.strip(), naziv.strip()
    return "", tekst


def _cist_spisak(stavke):
    cisto = []
    vidjeno = set()
    for stavka in stavke or []:
        materijal = normalizuj(stavka) if not isinstance(stavka, dict) or "decor_code" not in stavka else stavka
        if not isinstance(materijal, dict):
            continue
        if "decor_code" not in materijal:
            materijal = normalizuj(materijal)
        if not materijal:
            continue
        natpis = natpis_materijala(materijal)
        if natpis in vidjeno:
            continue
        vidjeno.add(natpis)
        cisto.append(materijal)
    return cisto


def _iz_json(putanja):
    if not putanja or not os.path.isfile(putanja):
        return []
    return _cist_spisak(ucitaj(putanja).get("materijali") or [])


def _iz_sqlite(putanja):
    if not putanja or not os.path.isfile(putanja):
        return []
    try:
        veza = sqlite3.connect(putanja)
        veza.row_factory = sqlite3.Row
        kurzor = veza.cursor()
        tabele = [
            red[0]
            for red in kurzor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        ]
        ime = next((t for t in tabele if t.lower() in ("materials", "materijali", "material")), "")
        if not ime:
            veza.close()
            return []
        kolone = [red[1].lower() for red in kurzor.execute(f"PRAGMA table_info({ime})")]
        sifra = next((k for k in ("decor_code", "code", "sifra") if k in kolone), "")
        naziv = next((k for k in ("name", "naziv") if k in kolone), "")
        debljina = next((k for k in ("thickness", "debljina") if k in kolone), "")
        if not naziv and not sifra:
            veza.close()
            return []
        polja = [p for p in (sifra, naziv, debljina) if p]
        redovi = kurzor.execute(f"SELECT {', '.join(polja)} FROM {ime}").fetchall()
        veza.close()
    except Exception:
        return []
    stavke = []
    for red in redovi:
        stavke.append(
            {
                "decor_code": red[sifra] if sifra else "",
                "name": red[naziv] if naziv else "",
                "thickness": red[debljina] if debljina else None,
            }
        )
    return _cist_spisak(stavke)


def ucitaj_sifarnik(data_dir):
    """Lokalni šifarnik: materials.db, materials.json, pa materijali.json. Inače rezerva."""
    for ucitavac, ime in (
        (_iz_sqlite, "materials.db"),
        (_iz_json, "materials.json"),
        (_iz_json, "materijali.json"),
    ):
        stavke = ucitavac(os.path.join(data_dir or "", ime))
        if stavke:
            return stavke
    return _cist_spisak(_REZERVA)
