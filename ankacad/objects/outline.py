"""Čitanje konture Part Design tela i upis svojstava elementa. Oblik se ne menja."""

import math
import re

import FreeCAD

from ankacad.core.kant import zapis
from ankacad.core.outline import oblik_konture
from ankacad.core.panel import sledeca_oznaka

_PODRAZUMEVANO = re.compile(r"^(Body|Pad|Sketch|Part|Feature)\d*$", re.I)
_KLJUCEVI = ("K1", "K2", "K3", "K4")


def lokalni_oblik(body):
    """Shape u lokalnim koordinatama tela. Coin crta pre Placement-a."""
    oblik = body.Shape.copy()
    try:
        oblik.transformShape(body.Placement.inverse().toMatrix())
    except Exception:
        pass
    return oblik


def procitaj_oblik(oblik):
    """Kontura lica upravnog na tanku osu. None ako nije trougao, krug ni pravougaonik."""
    solid = _solid(oblik)
    if solid is None:
        return None
    try:
        duzina_osa, duzina, sirina_osa, sirina, debljina_osa, debljina = _gabarit(solid)
    except Exception:
        return None
    if min(duzina, sirina, debljina) < 0.2:
        return None
    lice = _lice(solid, debljina_osa)
    if lice is None:
        return None
    try:
        zica = lice.OuterWire
    except Exception:
        zice = list(getattr(lice, "Wires", []) or [])
        zica = zice[0] if zice else None
    if zica is None:
        return None
    grane = [grana for grana in list(zica.Edges or []) if _duzina_grane(grana) >= 0.2]
    if not grane:
        return None
    normala = _normala(lice) or _vektor_ose(debljina_osa)
    if _sve_krug(grane):
        return _krug(grane, duzina_osa, duzina, sirina_osa, sirina, debljina, debljina_osa, normala)
    if not all(_prava(grana) for grana in grane):
        return None
    opis = []
    for indeks, grana in enumerate(grane):
        sledeca = grane[(indeks + 1) % len(grane)]
        opis.append({"krug": False, "prava": True, "ugao": _ugao(grana, sledeca)})
    vrsta = oblik_konture(opis)
    if vrsta not in ("trougao", "pravougaonik"):
        return None
    ivice = [_ivica_prave(grana, debljina_osa, normala, grane) for grana in grane]
    smerovi2 = [_smer_ose(duzina_osa, debljina_osa), _smer_ose(sirina_osa, debljina_osa)]
    smerovi3 = []
    if vrsta == "trougao":
        smerovi2 = [ivica["smer2"] for ivica in ivice]
        smerovi3 = [(ivica["smer_s"], ivica["smer_t"]) for ivica in ivice]
    return {
        "oblik": vrsta,
        "duzina": duzina,
        "sirina": sirina,
        "debljina": debljina,
        "osa_duzine": duzina_osa,
        "osa_sirine": sirina_osa,
        "normala": (normala.x, normala.y, normala.z),
        "ivice": ivice,
        "smerovi2": smerovi2,
        "smerovi3": smerovi3,
        "krug": None,
    }


def smer_teksture(body):
    """(smer S, smer T) za žicu trougla ili kruga. None za pravougaonik."""
    oblik = str(getattr(body, "Outline", "") or "")
    if oblik not in ("trougao", "krug"):
        return None
    try:
        kontura = procitaj_oblik(lokalni_oblik(body))
    except Exception:
        return None
    if not kontura or kontura.get("oblik") != oblik:
        return None
    smerovi = kontura.get("smerovi3") or []
    if not smerovi:
        return None
    if oblik == "krug":
        return smerovi[0]
    indeks = int(getattr(body, "TextureTurn", 0) or 0) % len(smerovi)
    return smerovi[indeks]


def pretvori(body, kontura, izbor):
    """Upisuje svojstva elementa na postojeće telo. Solid ostaje Part Design oblik."""
    from ankacad.objects.panel import odlozi_izgled, osiguraj_svojstva, primeni_izgled
    from ankacad.objects.project import vezi_slotove

    materijal = izbor.get("materijal") or {}
    odlozi_izgled(True)
    try:
        osiguraj_svojstva(body)
        oznaka = _oznaka(body)
        body.Key = "loose"
        body.Outline = kontura["oblik"]
        body.NameSr = oznaka
        body.Label = oznaka
        body.AssemblyCode = ""
        body.Length = float(kontura["duzina"])
        body.Width = float(kontura["sirina"])
        body.Thickness = float(kontura["debljina"])
        body.AxisLength = kontura["osa_duzine"]
        body.AxisWidth = kontura["osa_sirine"]
        body.Grain = 0
        body.TextureTurn = int(izbor.get("okret") or 0)
        debljina = float(kontura["debljina"])
        trake = izbor.get("ivice") or {}
        natpisi = izbor.get("materijali") or {}
        for kljuc in _KLJUCEVI:
            traka = str(trake.get(kljuc) or "")
            natpis = str(natpisi.get(kljuc) or "")
            sifra = natpis.split()[0] if natpis else ""
            setattr(body, f"Edge{kljuc}", zapis(sifra, debljina, traka) if traka else "")
        body.MaterialId = str(materijal.get("id") or "")
        body.MaterialCode = str(materijal.get("decor_code") or "")
        body.MaterialName = str(materijal.get("name") or "")
        body.MaterialMaker = str(materijal.get("manufacturer") or "")
        vezi_slotove(body)
    finally:
        odlozi_izgled(False)
    primeni_izgled(body)
    return body


def azuriraj(body, izbor):
    """Menja materijal, kant i smer teksture. Oblik i naziv ostaju."""
    from ankacad.core.panel import PanelSpec
    from ankacad.objects.panel import _mm
    from ankacad.objects.panel import azuriraj as azuriraj_plocu

    azuriraj_plocu(
        body,
        PanelSpec(
            name=str(body.NameSr or body.Label or ""),
            length=_mm(body.Length),
            width=_mm(body.Width),
            thickness=_mm(body.Thickness),
            material=izbor.get("materijal"),
            edges=izbor.get("ivice") or {},
            edge_materials=izbor.get("materijali") or {},
            key=str(body.Key or "loose"),
            axis_length=str(body.AxisLength or "x"),
            axis_width=str(body.AxisWidth or "y"),
            texture_turn=int(izbor.get("okret") or 0),
        ),
        pun_okret=True,
    )
    return body


def _oznaka(body):
    natpis = str(getattr(body, "Label", "") or "").strip()
    if natpis and not _PODRAZUMEVANO.match(natpis):
        return natpis
    imena = []
    for obj in getattr(body.Document, "Objects", []) or []:
        imena.append(str(getattr(obj, "Label", "") or ""))
        imena.append(str(getattr(obj, "Name", "") or ""))
        if "NameSr" in getattr(obj, "PropertiesList", []):
            imena.append(str(obj.NameSr or ""))
    return sledeca_oznaka(imena)


def _solid(oblik):
    if oblik is None:
        return None
    try:
        if oblik.isNull():
            return None
    except Exception:
        return None
    solidi = list(getattr(oblik, "Solids", []) or [])
    if solidi:
        return solidi[0]
    if list(getattr(oblik, "Faces", []) or []):
        return oblik
    return None


def _gabarit(oblik):
    kutija = oblik.BoundBox
    mere = [("x", kutija.XLength), ("y", kutija.YLength), ("z", kutija.ZLength)]
    mere.sort(key=lambda stavka: (stavka[1], stavka[0]))
    debljina_osa, debljina = mere[0]
    sirina_osa, sirina = mere[1]
    duzina_osa, duzina = mere[2]
    return duzina_osa, duzina, sirina_osa, sirina, debljina_osa, debljina


def _lice(oblik, osa):
    osa_vektor = _vektor_ose(osa)
    najbolje = None
    povrsina = -1.0
    for lice in list(oblik.Faces or []):
        normala = _normala(lice)
        if normala is None or abs(abs(normala.dot(osa_vektor)) - 1.0) > 0.08:
            continue
        try:
            velicina = float(lice.Area)
        except Exception:
            continue
        if velicina > povrsina:
            povrsina = velicina
            najbolje = lice
    return najbolje


def _normala(lice):
    try:
        u1, u2, v1, v2 = lice.ParameterRange
        normala = lice.normalAt((u1 + u2) / 2.0, (v1 + v2) / 2.0)
    except Exception:
        return None
    if normala.Length <= 1e-9:
        return None
    normala.normalize()
    return normala


def _vektor_ose(osa):
    if osa == "x":
        return FreeCAD.Vector(1, 0, 0)
    if osa == "y":
        return FreeCAD.Vector(0, 1, 0)
    return FreeCAD.Vector(0, 0, 1)


def _duzina_grane(grana):
    try:
        return float(grana.Length)
    except Exception:
        return 0.0


def _tip(grana):
    try:
        return str(grana.Curve.TypeId or "")
    except Exception:
        return ""


def _prava(grana):
    return "Line" in _tip(grana)


def _kruznica(grana):
    return "Circle" in _tip(grana)


def _sve_krug(grane):
    if not grane or not all(_kruznica(grana) for grana in grane):
        return False
    try:
        centar = grane[0].Curve.Center
        poluprecnik = float(grane[0].Curve.Radius)
    except Exception:
        return False
    for grana in grane[1:]:
        try:
            if grana.Curve.Center.distanceToPoint(centar) > 0.2:
                return False
            if abs(float(grana.Curve.Radius) - poluprecnik) > 0.2:
                return False
        except Exception:
            return False
    return True


def _krajevi(grana):
    temena = list(grana.Vertexes or [])
    if len(temena) < 1:
        return None, None
    if len(temena) == 1:
        return temena[0].Point, temena[0].Point
    return temena[0].Point, temena[-1].Point


def _ugao(grana, sledeca):
    a1, b1 = _krajevi(grana)
    a2, b2 = _krajevi(sledeca)
    if a1 is None or a2 is None:
        return None
    prvi = b1 - a1
    drugi = b2 - a2
    if prvi.Length <= 1e-9 or drugi.Length <= 1e-9:
        return None
    prvi.normalize()
    drugi.normalize()
    kosinus = max(-1.0, min(1.0, abs(prvi.dot(drugi))))
    return math.degrees(math.acos(kosinus))


def _projekcija(tacka, osa):
    if osa == "x":
        return (tacka.y, tacka.z)
    if osa == "y":
        return (tacka.x, tacka.z)
    return (tacka.x, tacka.y)


def _smer_ose(osa, osa_debljine):
    ostale = [kandidat for kandidat in ("x", "y", "z") if kandidat != osa_debljine]
    if osa == ostale[0]:
        return (1.0, 0.0)
    return (0.0, 1.0)


def _skaliran(vektor, duzina):
    if duzina <= 1e-6:
        return None
    return (vektor.x / duzina, vektor.y / duzina, vektor.z / duzina)


def _smer_teksture(tangenta, normala, duzina, tacke):
    pravac = FreeCAD.Vector(tangenta)
    if pravac.Length <= 1e-9:
        return None, None
    pravac.normalize()
    uspravno = normala.cross(pravac)
    if uspravno.Length <= 1e-9:
        return None, None
    uspravno.normalize()
    projekcije = [FreeCAD.Vector(*tacka).dot(uspravno) for tacka in tacke]
    sirina = max(projekcije) - min(projekcije) if projekcije else 0.0
    if sirina < 1e-6:
        sirina = duzina
    # T je uspravna žica na fotografiji i ide duž ivice. S ide popreko.
    return _skaliran(uspravno, sirina), _skaliran(pravac, duzina)


def _tacke_grane(grana):
    try:
        return [FreeCAD.Vector(tacka) for tacka in grana.discretize(48)]
    except Exception:
        a, b = _krajevi(grana)
        if a is None:
            return []
        return [a, b]


def _ivica_prave(grana, osa_debljine, normala, grane):
    a, b = _krajevi(grana)
    pravac = b - a
    duzina = pravac.Length
    sve = []
    for druga in grane:
        pocetak, _kraj = _krajevi(druga)
        if pocetak is not None:
            sve.append((pocetak.x, pocetak.y, pocetak.z))
    smer_s, smer_t = _smer_teksture(pravac, normala, duzina, sve)
    a2 = _projekcija(a, osa_debljine)
    b2 = _projekcija(b, osa_debljine)
    smer2 = (b2[0] - a2[0], b2[1] - a2[1])
    return {
        "duzina": duzina,
        "a2": a2,
        "b2": b2,
        "smer2": smer2,
        "tacke": [(a.x, a.y, a.z), (b.x, b.y, b.z)],
        "smer_s": smer_s,
        "smer_t": smer_t,
    }


def _krug(grane, duzina_osa, duzina, sirina_osa, sirina, debljina, debljina_osa, normala):
    try:
        centar = grane[0].Curve.Center
        poluprecnik = float(grane[0].Curve.Radius)
    except Exception:
        return None
    tacke = []
    for grana in grane:
        tacke.extend(_tacke_grane(grana))
    if len(tacke) >= 2:
        prva = tacke[0]
        poslednja = tacke[-1]
        if prva.distanceToPoint(poslednja) > 0.2:
            tacke.append(prva)
    smer_t = _skaliran(_vektor_ose(duzina_osa), duzina)
    smer_s = _skaliran(_vektor_ose(sirina_osa), sirina)
    return {
        "oblik": "krug",
        "duzina": duzina,
        "sirina": sirina,
        "debljina": debljina,
        "osa_duzine": duzina_osa,
        "osa_sirine": sirina_osa,
        "normala": (normala.x, normala.y, normala.z),
        "ivice": [
            {
                "duzina": 2.0 * math.pi * poluprecnik,
                "a2": _projekcija(centar, debljina_osa),
                "b2": _projekcija(centar, debljina_osa),
                "smer2": _smer_ose(duzina_osa, debljina_osa),
                "tacke": [(tacka.x, tacka.y, tacka.z) for tacka in tacke],
                "smer_s": smer_s,
                "smer_t": smer_t,
            }
        ],
        "smerovi2": [_smer_ose(duzina_osa, debljina_osa)],
        "smerovi3": [(smer_s, smer_t)] if smer_s and smer_t else [],
        "krug": {"centar2": _projekcija(centar, debljina_osa), "r": poluprecnik},
    }
