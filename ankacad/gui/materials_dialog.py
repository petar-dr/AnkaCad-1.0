import os
from datetime import datetime

from ankacad import CACHE_PATH, THUMB_DIR
from ankacad.core.materials import (
    DEFAULT_API_HOST,
    apsolutni_url,
    azuriraj,
    lokalni_thumb,
    sacuvaj_zapis,
    ucitaj,
    ucitaj_thumb_bajtove,
    upisi_thumb,
)
from ankacad.qt import QtCore, QtGui, QtWidgets, samo_zatvori
from ankacad.settings import api_host, sacuvaj_api_host, sacuvaj_username, username

THUMB_VELICINA = 48
KOLONA_DEKOR = 7


def fmt_datum(kada):
    if not kada:
        return ""
    tekst = str(kada).strip()
    try:
        if tekst.endswith("Z"):
            tekst = tekst[:-1] + "+00:00"
        dt = datetime.fromisoformat(tekst)
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)
        return dt.strftime("%d.%m.%Y. %H:%M")
    except Exception:
        return str(kada)


def pix_iz_bajtova(data):
    pix = QtGui.QPixmap()
    if not data:
        return pix
    if not pix.loadFromData(data):
        img = QtGui.QImage()
        if img.loadFromData(data):
            pix = QtGui.QPixmap.fromImage(img)
    return pix


def pix_iz_fajla(put):
    if not put or not os.path.isfile(put):
        return QtGui.QPixmap()
    try:
        with open(put, "rb") as f:
            data = f.read()
    except Exception:
        return QtGui.QPixmap()
    pix = pix_iz_bajtova(data)
    if pix.isNull():
        pix = QtGui.QPixmap(put)
    return pix


class ThumbNit(QtCore.QThread):
    stigli = QtCore.Signal(str, bytes)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lock = QtCore.QMutex()
        self._red = []
        self._vidjeno = set()

    def zatrazi(self, url):
        if not url:
            return
        locker = QtCore.QMutexLocker(self._lock)
        if url in self._vidjeno:
            return
        self._vidjeno.add(url)
        self._red.append(url)
        pokreni = not self.isRunning()
        del locker
        if pokreni:
            self.start()

    def run(self):
        while not self.isInterruptionRequested():
            locker = QtCore.QMutexLocker(self._lock)
            if not self._red:
                break
            url = self._red.pop(0)
            del locker
            data = ucitaj_thumb_bajtove(url, THUMB_DIR)
            if not self.isInterruptionRequested():
                self.stigli.emit(url, data)


class CentriranaIkonaDelegate(QtWidgets.QStyledItemDelegate):
    def paint(self, painter, option, index):
        opt = QtWidgets.QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        dek = index.data(QtCore.Qt.DecorationRole)
        tekst = opt.text
        opt.icon = QtGui.QIcon()
        opt.text = ""
        widget = option.widget
        stil = widget.style() if widget is not None else QtWidgets.QApplication.style()
        stil.drawControl(QtWidgets.QStyle.CE_ItemViewItem, opt, painter, widget)

        pix = QtGui.QPixmap()
        if isinstance(dek, QtGui.QPixmap):
            pix = dek
        elif isinstance(dek, QtGui.QIcon) and not dek.isNull():
            pix = dek.pixmap(QtCore.QSize(THUMB_VELICINA, THUMB_VELICINA))
        vel = QtCore.QSize(THUMB_VELICINA, THUMB_VELICINA)
        if not pix.isNull():
            pix = pix.scaled(vel, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
            celija = option.rect
            x = celija.x() + max(0, (celija.width() - pix.width()) // 2)
            y = celija.y() + max(0, (celija.height() - pix.height()) // 2)
            painter.drawPixmap(x, y, pix)
        elif tekst:
            painter.setPen(opt.palette.color(QtGui.QPalette.Text))
            painter.drawText(option.rect, QtCore.Qt.AlignCenter, str(tekst))


class LevaIvicaDelegate(QtWidgets.QStyledItemDelegate):
    def paint(self, painter, option, index):
        opt = QtWidgets.QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.rect.adjust(1, 0, 0, 0)
        QtWidgets.QStyledItemDelegate.paint(self, painter, opt, index)
        painter.save()
        boja = option.palette.color(QtGui.QPalette.Mid)
        painter.setPen(QtGui.QPen(boja, 1))
        x = option.rect.left() if option.rect.left() > 0 else 1
        painter.drawLine(x, option.rect.top(), x, option.rect.bottom())
        painter.restore()


class TabelaMaterijala(QtWidgets.QTableWidget):
    def __init__(self, rows=0, cols=0, parent=None):
        super().__init__(rows, cols, parent)
        self._hover_red = -1
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.viewport().installEventFilter(self)

    def sizeHint(self):
        w = 2 * self.frameWidth() + 2
        w += self.style().pixelMetric(QtWidgets.QStyle.PM_ScrollBarExtent)
        for i in range(self.columnCount()):
            w += self.columnWidth(i)
        h = super().sizeHint().height()
        return QtCore.QSize(w, h)

    def minimumSizeHint(self):
        return self.sizeHint()

    def eventFilter(self, obj, event):
        if obj is self.viewport():
            tip = event.type()
            if tip == QtCore.QEvent.MouseMove:
                idx = self.indexAt(event.position().toPoint() if hasattr(event, "position") else event.pos())
                self._set_hover(idx.row() if idx.isValid() else -1)
            elif tip == QtCore.QEvent.Leave:
                self._set_hover(-1)
        return super().eventFilter(obj, event)

    def _set_hover(self, row):
        if row == self._hover_red:
            return
        stari = self._hover_red
        self._hover_red = row
        for r in (stari, row):
            if r is None or r < 0:
                continue
            for c in range(self.columnCount()):
                item = self.item(r, c)
                if item is None:
                    continue
                if r == row:
                    item.setBackground(self._boja_hovera())
                else:
                    item.setBackground(QtGui.QBrush())

    def _boja_hovera(self):
        """Svetla tema zadržava plavi red. Crna dobija tamniji red da svetao tekst ostane čitljiv."""
        osnova = self.palette().color(QtGui.QPalette.Base)
        if osnova.lightness() >= 128:
            return QtGui.QColor(220, 232, 246)
        return QtGui.QColor(
            min(255, osnova.red() + 36),
            min(255, osnova.green() + 44),
            min(255, osnova.blue() + 58),
        )


class LoginDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Prijava na API")
        samo_zatvori(self)
        self.setMinimumWidth(420)

        layout = QtWidgets.QFormLayout(self)
        self.api_host = QtWidgets.QLineEdit(api_host())
        self.api_host.setPlaceholderText(DEFAULT_API_HOST)
        self.api_host.setToolTip("Adresa servera sa API-jem, npr. 192.168.1.58:8742")
        layout.addRow("API adresa:", self.api_host)

        self.username = QtWidgets.QLineEdit(username())
        layout.addRow("Korisničko ime:", self.username)

        self.password = QtWidgets.QLineEdit()
        self.password.setEchoMode(QtWidgets.QLineEdit.Password)
        layout.addRow("Lozinka:", self.password)

        dugmad = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        dugmad.accepted.connect(self.accept)
        dugmad.rejected.connect(self.reject)
        layout.addRow(dugmad)

    def vrednosti(self):
        return {
            "api_host": self.api_host.text().strip(),
            "username": self.username.text().strip(),
            "password": self.password.text(),
        }


class MaterijaliDijalog(QtWidgets.QDialog):
    def __init__(self, parent=None, ugradjen=False):
        super().__init__(parent)
        self.setWindowTitle("Materijali")
        self._ugradjen = ugradjen
        if ugradjen:
            self.setWindowFlags(QtCore.Qt.Widget)
            self.setMinimumWidth(0)
        else:
            samo_zatvori(self)
            self.resize(1200, 540)

        layout = QtWidgets.QVBoxLayout(self)

        self.pretraga = QtWidgets.QLineEdit()
        self.pretraga.setPlaceholderText("Pretraži materijale po svim atributima...")
        self.pretraga.setClearButtonEnabled(True)
        self.pretraga.textChanged.connect(self._filtriraj)
        layout.addWidget(self.pretraga)

        filtri = QtWidgets.QHBoxLayout()
        self.filter_proizvodjac = self._napravi_filter(filtri, "Proizvođač:")
        self.filter_tip = self._napravi_filter(filtri, "Tip:")
        self.filter_tekstura = self._napravi_filter(filtri, "Tekstura:")
        self.filter_debljina = self._napravi_filter(filtri, "Debljina:")
        self.filter_dimenzije = self._napravi_filter(filtri, "Dimenzije:")
        filtri.addStretch()
        layout.addLayout(filtri)

        vrh = QtWidgets.QHBoxLayout()
        self.status = QtWidgets.QLabel("")
        vrh.addWidget(self.status)
        vrh.addStretch()
        vrh.addWidget(QtWidgets.QLabel("API:"))
        self.api_host = QtWidgets.QLineEdit(api_host())
        self.api_host.setPlaceholderText(DEFAULT_API_HOST)
        self.api_host.setMinimumWidth(220)
        self.api_host.setToolTip("IP ili URL servera sa API-jem. Možeš izmeniti, npr. 192.168.1.58:8742")
        self.api_host.editingFinished.connect(self._sacuvaj_api_host)
        vrh.addWidget(self.api_host)
        self.btn_azuriraj = QtWidgets.QPushButton("Ažuriraj")
        self.btn_azuriraj.clicked.connect(self._azuriraj)
        vrh.addWidget(self.btn_azuriraj)
        layout.addLayout(vrh)

        self.tabela = TabelaMaterijala(0, 8)
        self.tabela.setHorizontalHeaderLabels(
            ["Šifra", "Naziv", "Tip", "Proizvođač", "Tekstura", "Debljina", "Dimenzije", "Dekori"]
        )
        self.tabela.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tabela.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.tabela.setAlternatingRowColors(True)
        self.tabela.setIconSize(QtCore.QSize(THUMB_VELICINA, THUMB_VELICINA))
        self.tabela.setShowGrid(True)
        self.tabela.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        vh = self.tabela.verticalHeader()
        vh.hide()
        vh.setDefaultSectionSize(THUMB_VELICINA + 10)
        header = self.tabela.horizontalHeader()
        header.setStretchLastSection(False)
        self._sirine_kolona = (130, 180, 110, 120, 80, 80, 130, 80)
        for i, w in enumerate(self._sirine_kolona):
            header.setSectionResizeMode(i, QtWidgets.QHeaderView.Fixed)
            self.tabela.setColumnWidth(i, w)
        dekor_naslov = QtWidgets.QTableWidgetItem("Dekori")
        dekor_naslov.setTextAlignment(QtCore.Qt.AlignCenter)
        self.tabela.setHorizontalHeaderItem(KOLONA_DEKOR, dekor_naslov)
        self.tabela.setItemDelegateForColumn(0, LevaIvicaDelegate(self.tabela))
        self.tabela.setItemDelegateForColumn(KOLONA_DEKOR, CentriranaIkonaDelegate(self.tabela))
        self.tabela.setSizePolicy(
            QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Expanding
        )
        red_tabele = QtWidgets.QHBoxLayout()
        red_tabele.setContentsMargins(8, 0, 8, 0)
        red_tabele.addStretch(1)
        red_tabele.addWidget(self.tabela)
        red_tabele.addStretch(1)
        layout.addLayout(red_tabele, 1)

        zatvori = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Close)
        zatvori.rejected.connect(self.reject)
        zatvori.setVisible(not ugradjen)
        layout.addWidget(zatvori)

        self._zapis = {"azurirano": None, "materijali": []}
        self._thumbs = {}
        self._kes_prljav = False
        self._thumb_nit = ThumbNit(self)
        self._thumb_nit.stigli.connect(self._stigli_thumb)
        self._popuni(ucitaj(CACHE_PATH))

    def _fmt_broj(self, v):
        if v is None or v == "":
            return ""
        try:
            f = float(v)
            if f.is_integer():
                return str(int(f))
            return str(f)
        except Exception:
            return str(v)

    def _napravi_filter(self, red, naslov):
        red.addWidget(QtWidgets.QLabel(naslov))
        combo = QtWidgets.QComboBox()
        combo.setMinimumWidth(110)
        combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToContents)
        combo.currentIndexChanged.connect(self._filtriraj)
        red.addWidget(combo)
        return combo

    def _dimenzije_tekst(self, m):
        duzina = self._fmt_broj(m.get("length"))
        sirina = self._fmt_broj(m.get("width"))
        if duzina or sirina:
            return f"{duzina} × {sirina}".strip(" ×")
        return ""

    def _napuni_combo(self, combo, vrednosti, svi_tekst="Svi"):
        stari = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(svi_tekst, None)
        for v in vrednosti:
            combo.addItem(str(v), v)
        idx = combo.findData(stari)
        combo.setCurrentIndex(idx if idx >= 0 else 0)
        combo.blockSignals(False)

    def _osvezi_filtere(self, svi):
        proizvodjaci = sorted(
            {
                str(m.get("manufacturer") or "").strip()
                for m in svi
                if str(m.get("manufacturer") or "").strip()
            },
            key=str.casefold,
        )
        debljine_mapa = {}
        for m in svi:
            tekst = self._fmt_broj(m.get("thickness"))
            if not tekst:
                continue
            try:
                debljine_mapa[float(m.get("thickness"))] = tekst
            except Exception:
                debljine_mapa[tekst] = tekst
        debljine = [debljine_mapa[k] for k in sorted(debljine_mapa, key=lambda x: (isinstance(x, str), x))]
        dimenzije = sorted(
            {self._dimenzije_tekst(m) for m in svi if self._dimenzije_tekst(m)},
            key=lambda t: t,
        )
        tipovi = sorted(
            {str(m.get("panel_type") or "").strip() for m in svi if str(m.get("panel_type") or "").strip()},
            key=str.casefold,
        )
        self._napuni_combo(self.filter_proizvodjac, proizvodjaci)
        self._napuni_combo(self.filter_tip, tipovi)
        self.filter_tekstura.blockSignals(True)
        stara_tekstura = self.filter_tekstura.currentData()
        self.filter_tekstura.clear()
        self.filter_tekstura.addItem("Sve", None)
        self.filter_tekstura.addItem("Da", True)
        self.filter_tekstura.addItem("Ne", False)
        idx = self.filter_tekstura.findData(stara_tekstura)
        self.filter_tekstura.setCurrentIndex(idx if idx >= 0 else 0)
        self.filter_tekstura.blockSignals(False)
        self._napuni_combo(self.filter_debljina, debljine, "Sve")
        self._napuni_combo(self.filter_dimenzije, dimenzije, "Sve")

    def _filter_aktivan(self):
        if (self.pretraga.text() or "").strip():
            return True
        for combo in (
            self.filter_proizvodjac,
            self.filter_tip,
            self.filter_tekstura,
            self.filter_debljina,
            self.filter_dimenzije,
        ):
            if combo.currentData() is not None:
                return True
        return False

    def _tekst_pretrage(self, m):
        delovi = []
        for v in (m or {}).values():
            if v is None or v is False or v == "":
                continue
            if v is True:
                delovi.append("tekstura da")
                continue
            delovi.append(str(v))
        duzina = self._fmt_broj(m.get("length"))
        sirina = self._fmt_broj(m.get("width"))
        if duzina or sirina:
            delovi.append(f"{duzina}x{sirina} {duzina} × {sirina}")
        return " ".join(delovi).casefold()

    def _popuni(self, zapis):
        self._zapis = zapis or {"azurirano": None, "materijali": []}
        self._osvezi_filtere(self._zapis.get("materijali") or [])
        self._filtriraj()

    def _prolazi_filtere(self, m, upit):
        if upit and not all(rec in self._tekst_pretrage(m) for rec in upit):
            return False
        proiz = self.filter_proizvodjac.currentData()
        if proiz is not None and (m.get("manufacturer") or "") != proiz:
            return False
        tip = self.filter_tip.currentData()
        if tip is not None and str(m.get("panel_type") or "").strip() != tip:
            return False
        tekstura = self.filter_tekstura.currentData()
        if tekstura is not None and bool(m.get("texture")) != bool(tekstura):
            return False
        deblj = self.filter_debljina.currentData()
        if deblj is not None and self._fmt_broj(m.get("thickness")) != deblj:
            return False
        dim = self.filter_dimenzije.currentData()
        if dim is not None and self._dimenzije_tekst(m) != dim:
            return False
        return True

    def _filtriraj(self, _tekst=None):
        svi = self._zapis.get("materijali") or []
        upit = (self.pretraga.text() or "").casefold().split()
        prikaz = [m for m in svi if self._prolazi_filtere(m, upit)]

        self.tabela.setRowCount(len(prikaz))
        for i, m in enumerate(prikaz):
            dimenzije = self._dimenzije_tekst(m)
            vrednosti = [
                m.get("decor_code") or "",
                m.get("name") or "",
                m.get("panel_type") or "",
                m.get("manufacturer") or "",
                "→" if m.get("texture") else "✕",
                self._fmt_broj(m.get("thickness")),
                dimenzije,
            ]
            for c, tekst in enumerate(vrednosti):
                item = QtWidgets.QTableWidgetItem(str(tekst))
                if c in (0, 2, 3, 4, 5, 6):
                    item.setTextAlignment(QtCore.Qt.AlignCenter)
                self.tabela.setItem(i, c, item)
            self._stavi_dekor(i, m)

        kada = fmt_datum(self._zapis.get("azurirano"))
        if not svi:
            self.status.setText("Nema lokalnih materijala. Klikni Ažuriraj.")
        elif self._filter_aktivan():
            osnova = f"{len(prikaz)} / {len(svi)} materijala"
            self.status.setText(f"{osnova}  •  ažurirano {kada}" if kada else osnova)
        elif kada:
            self.status.setText(f"{len(svi)} materijala  •  ažurirano {kada}")
        else:
            self.status.setText(f"{len(svi)} materijala")

    def _skaliraj_thumb(self, pix):
        if pix is None or pix.isNull():
            return pix
        return pix.scaled(
            THUMB_VELICINA,
            THUMB_VELICINA,
            QtCore.Qt.KeepAspectRatio,
            QtCore.Qt.SmoothTransformation,
        )

    def _pix_sa_diska(self, put):
        if not put:
            return QtGui.QPixmap()
        kes = self._thumbs.get(put)
        if kes is not None:
            return kes
        pix = self._skaliraj_thumb(pix_iz_fajla(put))
        if pix is not None and not pix.isNull():
            self._thumbs[put] = pix
        return pix

    def _stavi_dekor(self, red, materijal):
        self.tabela.removeCellWidget(red, KOLONA_DEKOR)
        item = QtWidgets.QTableWidgetItem()
        item.setTextAlignment(QtCore.Qt.AlignCenter)
        item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
        item.setData(QtCore.Qt.UserRole + 1, str(materijal.get("id") or ""))
        host = api_host()
        put = lokalni_thumb(materijal, THUMB_DIR, host)
        if put:
            pix = self._pix_sa_diska(put)
            if pix is not None and not pix.isNull():
                item.setData(QtCore.Qt.DecorationRole, pix)
                self.tabela.setItem(red, KOLONA_DEKOR, item)
                if not materijal.get("thumb_local"):
                    materijal["thumb_local"] = os.path.basename(put)
                    self._kes_prljav = True
                return
        url = apsolutni_url(materijal.get("thumb_url") or materijal.get("image_url") or "", host)
        if url:
            item.setData(QtCore.Qt.UserRole, url)
            pix = self._thumbs.get(url)
            if pix is not None and not pix.isNull():
                item.setData(QtCore.Qt.DecorationRole, pix)
            else:
                item.setText("…")
                self._thumb_nit.zatrazi(url)
        self.tabela.setItem(red, KOLONA_DEKOR, item)

    def _stigli_thumb(self, url, data):
        pix = self._skaliraj_thumb(pix_iz_bajtova(data))
        if pix is not None and not pix.isNull():
            self._thumbs[url] = pix
        ids = set()
        for r in range(self.tabela.rowCount()):
            item = self.tabela.item(r, KOLONA_DEKOR)
            if item is None or item.data(QtCore.Qt.UserRole) != url:
                continue
            item.setText("")
            if pix is not None and not pix.isNull():
                item.setData(QtCore.Qt.DecorationRole, pix)
            mid = item.data(QtCore.Qt.UserRole + 1)
            if mid:
                ids.add(str(mid))
        if data and ids:
            for m in self._zapis.get("materijali") or []:
                if str(m.get("id") or "") in ids:
                    upisi_thumb(m, data, url, THUMB_DIR)
                    self._kes_prljav = True

    def _sacuvaj_kes_ako_treba(self):
        if not self._kes_prljav:
            return
        try:
            if not self._zapis.get("azurirano"):
                self._zapis["azurirano"] = datetime.now().isoformat(timespec="seconds")
            sacuvaj_zapis(CACHE_PATH, self._zapis)
            self._kes_prljav = False
        except Exception:
            pass

    def closeEvent(self, event):
        self._sacuvaj_kes_ako_treba()
        try:
            self._thumb_nit.requestInterruption()
            self._thumb_nit.wait(800)
        except Exception:
            pass
        super().closeEvent(event)

    def _sacuvaj_api_host(self):
        host = sacuvaj_api_host(self.api_host.text())
        if self.api_host.text().strip() != host:
            self.api_host.blockSignals(True)
            self.api_host.setText(host)
            self.api_host.blockSignals(False)
        return host

    def _osvezi_teksture(self):
        try:
            import FreeCAD

            from ankacad.objects.panel import je_element, primeni_izgled
        except Exception:
            return
        doc = FreeCAD.ActiveDocument
        if doc is None:
            return
        for obj in doc.Objects:
            if je_element(obj):
                primeni_izgled(obj)

    def _azuriraj(self):
        self._sacuvaj_api_host()
        login = LoginDijalog(self)
        if login.exec() != QtWidgets.QDialog.Accepted:
            return
        v = login.vrednosti()
        host = sacuvaj_api_host(v.get("api_host") or self.api_host.text())
        self.api_host.blockSignals(True)
        self.api_host.setText(host)
        self.api_host.blockSignals(False)
        self.btn_azuriraj.setEnabled(False)
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            zapis = azuriraj(host, v["username"], v["password"], CACHE_PATH, THUMB_DIR)
            sacuvaj_username(v["username"])
            self._popuni(zapis)
            self._osvezi_teksture()
            QtWidgets.QMessageBox.information(
                self,
                "Materijali",
                f"Sačuvano {len(zapis.get('materijali') or [])} materijala.",
            )
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Materijali", str(e))
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
            self.btn_azuriraj.setEnabled(True)
