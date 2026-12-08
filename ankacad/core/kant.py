import json
import os

_POCETNE = ["0.5", "1", "2"]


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
    return {"trake": trake, "podrazumevana": podrazumevana}
