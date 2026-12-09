import FreeCAD
import FreeCADGui

from ankacad.core.korpus import argumenti_falca, delovi, parovi_falca, sledeca_oznaka
from ankacad.core.panel import PanelSpec
from ankacad.gui.korpus_dialog import KorpusDijalog
from ankacad.objects.assembly import napravi as napravi_sklop
from ankacad.objects.assembly import proveri_dodir
from ankacad.objects.korpus import oznaci, postavi_falc, postavi_ulogu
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
                doc.recompute()
                dozvola = parovi_falca(unos["falc"]) if unos["ledja"] == "ufalcovana" else None
                u_redu, poruka = proveri_dodir(tela, dozvola)
                if not u_redu:
                    raise ValueError(poruka)
                oznaci(napravi_sklop(doc, tela, natpis), unos["vrsta"], unos["ledja"], unos["falc"])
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
        from ankacad.gui.konfigurator_dock import zakazi_osvezi

        zakazi_osvezi()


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
