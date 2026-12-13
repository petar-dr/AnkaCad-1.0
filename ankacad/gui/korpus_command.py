import FreeCAD
import FreeCADGui

from ankacad.core.korpus import (
    argumenti_falca,
    delovi,
    horizontale,
    komadi_po_poljima,
    parovi_falca,
    polja_izmedju,
    prosiri_kolicine,
    proveri_polja,
    razmaci_po_plocama,
    sledeca_oznaka,
    unutrasnjost,
    vertikale,
)
from ankacad.core.panel import PanelSpec
from ankacad.gui.korpus_dialog import KorpusDijalog
from ankacad.objects.assembly import napravi as napravi_sklop
from ankacad.objects.assembly import proveri_dodir
from ankacad.objects.korpus import (
    ULOG_HORIZONTALE,
    ULOG_VERTIKALE,
    oznaci,
    postavi_falc,
    postavi_ulogu,
    upisi_automatiku,
    upisi_automatiku_horizontala,
    upisi_kolicine,
    upisi_polja,
    upisi_razmake,
    upisi_razmake_horizontala,
    upisi_redosled,
    upisi_uvlacenje,
    upisi_uvlacenje_horizontala,
)
from ankacad.objects.panel import napravi, odlozi_izgled, primeni_izgled
from ankacad.qt import QtWidgets

COMMAND = "AnkaCad1_Korpus"
NATPIS = "Korpus"


class KorpusKomanda:
    def GetResources(self):
        return {
            "Pixmap": "",
            "MenuText": NATPIS,
            "ToolTip": "Korpus od donje i gornje ploče, dve stranice i leđa",
        }

    def IsActive(self):
        return True

    def Activated(self):
        doc = FreeCAD.ActiveDocument
        predlog = sledeca_oznaka(_imena(doc))
        dijalog = KorpusDijalog(FreeCADGui.getMainWindow(), predlog, _imena(doc))
        if dijalog.exec() != QtWidgets.QDialog.Accepted:
            return
        try:
            unos = dijalog.vrednosti()
            po_nazivu = unos["delovi"]
            donja = po_nazivu["Donja ploča"][1]
            dodatno = argumenti_falca(unos["falc"]) if unos["ledja"] == "ufalcovana" else {}
            ploce = delovi(
                unos["vrsta"],
                unos["ledja"],
                unos["sirina"],
                unos["dubina"],
                unos["visina"],
                donja,
                po_nazivu["Leđa"][1],
                donja=donja,
                gornja=po_nazivu["Gornja ploča"][1],
                leva=po_nazivu["Leva stranica"][1],
                desna=po_nazivu["Desna stranica"][1],
                **dodatno,
            )
            vert = unos.get("vertikala")
            hor = unos.get("horizontala")
            uspravne, police = _pregrade(unos, donja, po_nazivu, dodatno, vert, hor)
        except ValueError as greska:
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), NATPIS, str(greska))
            return
        doc = doc or FreeCAD.newDocument("AnkaCad")
        natpis = unos["ime"].strip() or predlog
        odlozi_izgled(True)
        try:
            doc.openTransaction("Korpus")
            try:
                tela = []
                for deo in ploce:
                    materijal, _debljina, okret, ivice, materijali_ivica = po_nazivu[deo.naziv]
                    telo = napravi(
                        doc,
                        PanelSpec(
                            name=_slobodno(doc, deo.naziv),
                            length=deo.duzina,
                            width=deo.sirina,
                            thickness=deo.debljina,
                            material=materijal,
                            edges=ivice,
                            edge_materials=materijali_ivica,
                            key="korpus",
                            axis_length=deo.osa_duzine,
                            axis_width=deo.osa_sirine,
                            texture_turn=int(okret),
                        ),
                    )
                    telo.TextureTurn = int(okret)
                    from ankacad.objects.project import vezi_slotove

                    vezi_slotove(telo)
                    telo.Placement.Base = FreeCAD.Vector(deo.x, deo.y, deo.z)
                    postavi_ulogu(telo, deo.naziv)
                    postavi_falc(telo, deo, unos["falc"] if unos["ledja"] == "ufalcovana" else None)
                    tela.append(telo)
                for deo in uspravne:
                    telo = napravi(
                        doc,
                        PanelSpec(
                            name=_slobodno(doc, deo.naziv),
                            length=deo.duzina,
                            width=deo.sirina,
                            thickness=deo.debljina,
                            material=vert["materijal"],
                            edges=vert["ivice"],
                            edge_materials=vert["materijali"],
                            key="korpus",
                            axis_length=deo.osa_duzine,
                            axis_width=deo.osa_sirine,
                            texture_turn=int(vert["okret"]),
                        ),
                    )
                    telo.TextureTurn = int(vert["okret"])
                    from ankacad.objects.project import vezi_slotove

                    vezi_slotove(telo)
                    telo.Placement.Base = FreeCAD.Vector(deo.x, deo.y, deo.z)
                    telo.Label = deo.naziv
                    telo.NameSr = deo.naziv
                    postavi_ulogu(telo, ULOG_VERTIKALE)
                    tela.append(telo)
                for deo in police:
                    telo = napravi(
                        doc,
                        PanelSpec(
                            name=_slobodno(doc, deo.naziv),
                            length=deo.duzina,
                            width=deo.sirina,
                            thickness=deo.debljina,
                            material=hor["materijal"],
                            edges=hor["ivice"],
                            edge_materials=hor["materijali"],
                            key="korpus",
                            axis_length=deo.osa_duzine,
                            axis_width=deo.osa_sirine,
                            texture_turn=int(hor["okret"]),
                        ),
                    )
                    telo.TextureTurn = int(hor["okret"])
                    from ankacad.objects.project import vezi_slotove

                    vezi_slotove(telo)
                    telo.Placement.Base = FreeCAD.Vector(deo.x, deo.y, deo.z)
                    telo.Label = deo.naziv
                    telo.NameSr = deo.naziv
                    postavi_ulogu(telo, ULOG_HORIZONTALE)
                    tela.append(telo)
                doc.recompute()
                dozvola = parovi_falca(unos["falc"]) if unos["ledja"] == "ufalcovana" else None
                u_redu, poruka = proveri_dodir(tela, dozvola)
                if not u_redu:
                    raise ValueError(poruka)
                sklop = napravi_sklop(doc, tela, natpis)
                oznaci(sklop, unos["vrsta"], unos["ledja"], unos["falc"])
                upisi_redosled(sklop, unos.get("redosled"))
                if vert:
                    upisi_uvlacenje(sklop, vert["prednje"], vert["zadnje"])
                    upisi_razmake(sklop, vert.get("razmaci") or [])
                    upisi_automatiku(sklop, vert.get("automatski") or [])
                    upisi_polja(sklop, "VerticalFields", "Polja u koja idu vertikale", vert.get("polja") or [])
                    upisi_kolicine(
                        sklop,
                        "VerticalCounts",
                        "Količina svake vertikale",
                        vert.get("kolicine") or [1] * len(vert.get("nazivi") or []),
                    )
                if hor:
                    upisi_uvlacenje_horizontala(sklop, hor["prednje"], hor["zadnje"])
                    upisi_razmake_horizontala(sklop, hor.get("razmaci") or [])
                    upisi_automatiku_horizontala(sklop, hor.get("automatski") or [])
                    upisi_polja(
                        sklop, "HorizontalFields", "Polja u koja idu horizontale", hor.get("polja") or []
                    )
                    upisi_kolicine(
                        sklop,
                        "HorizontalCounts",
                        "Količina svake horizontale",
                        hor.get("kolicine") or [1] * len(hor.get("nazivi") or []),
                    )
                doc.recompute()
            except Exception as greska:
                doc.abortTransaction()
                QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), NATPIS, str(greska))
                return
            doc.commitTransaction()
        finally:
            odlozi_izgled(False)
        for telo in tela:
            primeni_izgled(telo)


def _pregrade(unos, donja, po_nazivu, dodatno, vert, hor):
    def pozovi(funkcija, stavka, opsezi):
        if not stavka:
            return []
        nazivi = prosiri_kolicine(stavka["nazivi"], stavka.get("kolicine"))
        return funkcija(
            unos["vrsta"],
            unos["ledja"],
            unos["sirina"],
            unos["dubina"],
            unos["visina"],
            donja,
            po_nazivu["Gornja ploča"][1],
            po_nazivu["Leva stranica"][1],
            po_nazivu["Desna stranica"][1],
            po_nazivu["Leđa"][1],
            stavka["debljina"],
            len(nazivi),
            stavka["prednje"],
            stavka["zadnje"],
            nazivi,
            razmaci=stavka.get("razmaci") or None,
            opsezi=opsezi,
            **dodatno,
        )

    def u_poljima(funkcija, stavka, grupe, praznine, pocetak, kraj, osa):
        uzorak = pozovi(
            funkcija,
            {**stavka, "nazivi": ["uzorak"], "kolicine": [1], "razmaci": None},
            None,
        )
        kolicine = stavka.get("kolicine") or [1] * len(stavka.get("nazivi") or [])
        razmaci = razmaci_po_plocama(stavka.get("razmaci") or [], kolicine)
        if any(deo is None for deo in razmaci):
            razmaci = None
        return komadi_po_poljima(
            uzorak[0],
            stavka["nazivi"],
            kolicine,
            grupe,
            praznine,
            pocetak,
            kraj,
            osa,
            razmaci,
        )

    if unos.get("redosled") == "horizontale" and hor and vert:
        police = pozovi(horizontale, hor, None)
        x0, x1, z0, z1 = _otvor(unos, donja, po_nazivu, dodatno)
        praznine = polja_izmedju(z0, [(deo.z, deo.debljina) for deo in police], z1)
        grupe = proveri_polja(vert.get("polja") or [], len(praznine))
        if grupe:
            uspravne = u_poljima(vertikale, vert, grupe, praznine, x0, x1, "x")
        else:
            uspravne = pozovi(vertikale, vert, None)
        return uspravne, police
    uspravne = pozovi(vertikale, vert, None)
    if hor and vert and hor.get("polja"):
        x0, x1, z0, z1 = _otvor(unos, donja, po_nazivu, dodatno)
        praznine = polja_izmedju(x0, [(deo.x, deo.debljina) for deo in uspravne], x1)
        grupe = proveri_polja(hor["polja"], len(praznine))
        police = u_poljima(horizontale, hor, grupe, praznine, z0, z1, "z")
    else:
        police = pozovi(horizontale, hor, None)
    return uspravne, police


def _otvor(unos, donja, po_nazivu, dodatno):
    return unutrasnjost(
        unos["vrsta"],
        unos["ledja"],
        unos["sirina"],
        unos["dubina"],
        unos["visina"],
        donja,
        po_nazivu["Gornja ploča"][1],
        po_nazivu["Leva stranica"][1],
        po_nazivu["Desna stranica"][1],
        po_nazivu["Leđa"][1],
        **dodatno,
    )


def _imena(doc):
    imena = []
    for obj in getattr(doc, "Objects", []) or []:
        imena.append(str(getattr(obj, "Label", "") or ""))
        imena.append(str(getattr(obj, "Name", "") or ""))
        imena.append(str(getattr(obj, "NameSr", "") or ""))
    return imena


def _slobodno(doc, naziv):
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


FreeCADGui.addCommand(COMMAND, KorpusKomanda())
