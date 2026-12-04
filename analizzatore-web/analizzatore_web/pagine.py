"""Pagine: Registro, File, Progetti, Impostazioni, Info."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
                               QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QToolButton,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from . import NOME, VERSIONE
from .componenti import BottoneConferma, etichetta
from .impostazioni import MOTORI
from .progetto import elenco_progetti, peso


def _apri(percorso: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(percorso)))


def _intestazione(titolo: str) -> QHBoxLayout:
    r = QHBoxLayout()
    r.addWidget(etichetta(titolo, titolo=True))
    r.addStretch(1)
    return r


def _base(w: QWidget) -> QVBoxLayout:
    lay = QVBoxLayout(w)
    lay.setContentsMargins(26, 22, 26, 22)
    lay.setSpacing(14)
    return lay


# =============================== REGISTRO ===============================
CATEGORIE = {
    "risorsa": "Risorse", "redirect": "Risorse", "pagina": "Pagine", "navigazione": "Pagine",
    "click": "Click", "errore": "Errori", "errore JS": "Errori", "screenshot": "Schermate",
}
COLORI = {
    "Risorse": "#A78BFA", "Pagine": "#34D399", "Click": "#FB923C",
    "Errori": "#F87171", "Schermate": "#38BDF8", "Altro": "#9B93BA",
}


class PaginaRegistro(QWidget):
    def __init__(self, ottieni_progetto, toast):
        super().__init__()
        self.ottieni_progetto, self.toast = ottieni_progetto, toast
        lay = _base(self)
        top = _intestazione("Registro")
        self.filtro = QComboBox()
        self.filtro.addItems(["Tutto", "Risorse", "Pagine", "Click", "Errori", "Schermate", "Altro"])
        self.cerca = QLineEdit()
        self.cerca.setPlaceholderText("Cerca")
        self.cerca.setFixedWidth(200)
        self.b_esporta = QToolButton()
        self.b_esporta.setObjectName("menu")
        self.b_esporta.setText("Scarica")
        self.b_esporta.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        m = QMenu(self.b_esporta)
        for f in ("txt", "csv", "json"):
            m.addAction(f.upper(), lambda f=f: self._esporta(f))
        self.b_esporta.setMenu(m)
        self.b_svuota = BottoneConferma("Svuota")
        for w in (self.filtro, self.cerca, self.b_esporta, self.b_svuota):
            top.addWidget(w)
        lay.addLayout(top)

        self.tab = QTableWidget(0, 4)
        self.tab.setHorizontalHeaderLabels(["Ora", "Tipo", "Dettaglio", "Peso"])
        self.tab.verticalHeader().hide()
        self.tab.setShowGrid(False)
        self.tab.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tab.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        h = self.tab.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        lay.addWidget(self.tab, 1)

        self.filtro.currentIndexChanged.connect(self._applica)
        self.cerca.textChanged.connect(self._applica)
        self.b_svuota.confermato.connect(self._svuota)
        self.tab.cellDoubleClicked.connect(self._apri_riga)

    @staticmethod
    def _cat(e: dict) -> str:
        return CATEGORIE.get(e.get("tipo", ""), "Altro")

    def _visibile(self, e: dict) -> bool:
        f = self.filtro.currentText()
        if f != "Tutto" and self._cat(e) != f:
            return False
        q = self.cerca.text().strip().lower()
        return not q or q in f"{e.get('tipo', '')} {e.get('testo', '')} {e.get('url', '')}".lower()

    def carica(self, prog) -> None:
        self.tab.setRowCount(0)
        if prog:
            for e in prog.leggi_registro()[-5000:]:
                self.aggiungi(e, scorri=False)
            self.tab.scrollToBottom()

    def aggiungi(self, e: dict, scorri: bool = True) -> None:
        barra = self.tab.verticalScrollBar()
        in_fondo = barra.value() >= barra.maximum() - 4
        r = self.tab.rowCount()
        self.tab.insertRow(r)
        cat = self._cat(e)
        vals = [e.get("ora", "")[11:], e.get("tipo", ""), e.get("testo", ""),
                peso(e["peso"]) if isinstance(e.get("peso"), (int, float)) else ""]
        for c, v in enumerate(vals):
            it = QTableWidgetItem(v)
            if c == 1:
                it.setForeground(QColor(COLORI[cat]))
            if c == 0:
                it.setData(Qt.ItemDataRole.UserRole, e)
            self.tab.setItem(r, c, it)
        self.tab.setRowHidden(r, not self._visibile(e))
        if self.tab.rowCount() > 8000:
            self.tab.removeRow(0)
        if scorri and in_fondo:
            self.tab.scrollToBottom()

    def _applica(self) -> None:
        for r in range(self.tab.rowCount()):
            e = self.tab.item(r, 0).data(Qt.ItemDataRole.UserRole)
            self.tab.setRowHidden(r, not self._visibile(e))

    def _apri_riga(self, r: int, _c: int) -> None:
        e = self.tab.item(r, 0).data(Qt.ItemDataRole.UserRole)
        prog = self.ottieni_progetto()
        if prog and e.get("file"):
            p = prog.cartella / e["file"]
            if p.exists():
                _apri(p)

    def _esporta(self, formato: str) -> None:
        prog = self.ottieni_progetto()
        cartella = QFileDialog.getExistingDirectory(self, "Dove salvare?")
        if prog and cartella:
            self.toast.mostra(f"Salvato: {prog.esporta_registro(formato, Path(cartella)).name}")

    def _svuota(self) -> None:
        prog = self.ottieni_progetto()
        if prog:
            prog.cancella_registro()
        self.tab.setRowCount(0)
        self.toast.mostra("Registro svuotato")


# ================================ FILE ================================
class PaginaFile(QWidget):
    def __init__(self, ottieni_progetto, toast):
        super().__init__()
        self.ottieni_progetto, self.toast = ottieni_progetto, toast
        lay = _base(self)
        top = _intestazione("File")
        self.b_tutti = QPushButton("Tutti")
        self.b_nessuno = QPushButton("Nessuno")
        self.b_cartella = QPushButton("Cartella")
        self.b_elimina = BottoneConferma("Elimina")
        self.zip = QCheckBox("ZIP")
        self.zip.setChecked(True)
        self.b_esporta = QPushButton("Scarica")
        self.b_esporta.setProperty("primario", True)
        for w in (self.b_tutti, self.b_nessuno, self.b_cartella, self.b_elimina, self.zip, self.b_esporta):
            top.addWidget(w)
        lay.addLayout(top)

        self.albero = QTreeWidget()
        self.albero.setColumnCount(3)
        self.albero.setHeaderLabels(["Nome", "Tipo", "Peso"])
        self.albero.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.albero.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.albero.header().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        lay.addWidget(self.albero, 1)
        self.l_info = etichetta("", muted=True)
        lay.addWidget(self.l_info)

        self.b_tutti.clicked.connect(lambda: self._segna(True))
        self.b_nessuno.clicked.connect(lambda: self._segna(False))
        self.b_cartella.clicked.connect(self._cartella)
        self.b_elimina.confermato.connect(self._elimina)
        self.b_esporta.clicked.connect(self._esporta)
        self.albero.itemDoubleClicked.connect(self._doppio)

        self._rinvio = QTimer(self)
        self._rinvio.setSingleShot(True)
        self._rinvio.timeout.connect(self.aggiorna)

    def richiedi_aggiornamento(self) -> None:
        if self.isVisible() and not self._rinvio.isActive():
            self._rinvio.start(1200)

    def showEvent(self, e):
        super().showEvent(e)
        self.aggiorna()

    def _scelti(self) -> list[Path]:
        out = []
        for i in range(self.albero.topLevelItemCount()):
            g = self.albero.topLevelItem(i)
            for j in range(g.childCount()):
                c = g.child(j)
                if c.checkState(0) == Qt.CheckState.Checked:
                    out.append(c.data(0, Qt.ItemDataRole.UserRole))
        return out

    def aggiorna(self) -> None:
        prog = self.ottieni_progetto()
        scelti = {str(p) for p in self._scelti()}
        self.albero.clear()
        if not prog:
            self.l_info.setText("")
            return
        gruppi = prog.elenco()
        per_host: dict[str, list[Path]] = {}
        for p in gruppi["file"]:
            per_host.setdefault(p.relative_to(prog.dir_file).parts[0], []).append(p)
        radici = [(h, l, prog.dir_file / h) for h, l in sorted(per_host.items())]
        if gruppi["screenshot"]:
            radici.append(("Schermate", gruppi["screenshot"], prog.dir_shot))
        if gruppi["download"]:
            radici.append(("Download", gruppi["download"], prog.dir_down))
        totale = 0
        for titolo, lista, base in radici:
            g = QTreeWidgetItem([titolo, f"{len(lista)} file", peso(sum(p.stat().st_size for p in lista))])
            g.setFlags(g.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsAutoTristate)
            g.setCheckState(0, Qt.CheckState.Unchecked)
            for p in lista:
                c = QTreeWidgetItem([p.relative_to(base).as_posix(), p.suffix.lstrip(".").lower(), peso(p.stat().st_size)])
                c.setFlags(c.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                c.setCheckState(0, Qt.CheckState.Checked if str(p) in scelti else Qt.CheckState.Unchecked)
                c.setData(0, Qt.ItemDataRole.UserRole, p)
                g.addChild(c)
                totale += 1
            self.albero.addTopLevelItem(g)
        if totale < 80:
            self.albero.expandAll()
        self.l_info.setText(f"{totale} file · {peso(prog.dimensione())}")

    def _segna(self, si: bool) -> None:
        stato = Qt.CheckState.Checked if si else Qt.CheckState.Unchecked
        for i in range(self.albero.topLevelItemCount()):
            self.albero.topLevelItem(i).setCheckState(0, stato)

    def _cartella(self) -> None:
        prog = self.ottieni_progetto()
        if prog:
            _apri(prog.cartella)

    def _doppio(self, item, _col) -> None:
        p = item.data(0, Qt.ItemDataRole.UserRole)
        if p:
            _apri(p)

    def _esporta(self) -> None:
        prog, scelti = self.ottieni_progetto(), self._scelti()
        if not scelti:
            self.toast.mostra("Spunta i file da scaricare")
            return
        cartella = QFileDialog.getExistingDirectory(self, "Dove salvare?")
        if prog and cartella:
            prog.esporta(scelti, Path(cartella), self.zip.isChecked())
            self.toast.mostra(f"Salvati {len(scelti)} file")

    def _elimina(self) -> None:
        prog, scelti = self.ottieni_progetto(), self._scelti()
        if prog and scelti:
            prog.elimina(scelti)
            self.toast.mostra(f"Eliminati {len(scelti)} file")
            self.aggiorna()


# =============================== PROGETTI ===============================
class PaginaProgetti(QWidget):
    crea_richiesto = Signal(str)
    apri_richiesto = Signal(object)
    elimina_richiesto = Signal(object)
    sessione_richiesta = Signal()
    salva_sessione = Signal(str)
    chiusura_elimina = Signal()
    chiusura_annulla = Signal()

    def __init__(self, imp, ottieni_progetto):
        super().__init__()
        self.imp, self.ottieni_progetto = imp, ottieni_progetto
        lay = _base(self)
        lay.addLayout(_intestazione("Progetti"))

        # banner mostrato quando si chiude con una sessione non salvata
        self.banner = QFrame()
        self.banner.setObjectName("banner")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(16, 12, 16, 12)
        bl.addWidget(etichetta("Sessione non salvata", sezione=True))
        bl.addStretch(1)
        b_salva = QPushButton("Salva col nome sotto")
        b_salva.setProperty("primario", True)
        b_elim = QPushButton("Elimina e chiudi")
        b_ann = QPushButton("Annulla")
        for b in (b_ann, b_elim, b_salva):
            bl.addWidget(b)
        b_salva.clicked.connect(lambda: self.salva_sessione.emit(self.nome.text()))
        b_elim.clicked.connect(self.chiusura_elimina)
        b_ann.clicked.connect(self._annulla)
        self.banner.hide()
        lay.addWidget(self.banner)

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        self.l_corrente = etichetta("", sezione=True)
        cl.addWidget(self.l_corrente)
        riga = QHBoxLayout()
        self.nome = QLineEdit()
        self.nome.setPlaceholderText("Nome del progetto")
        self.b_crea = QPushButton("Nuovo progetto")
        self.b_crea.setProperty("primario", True)
        self.b_salva = QPushButton("Salva sessione")
        self.b_temp = QPushButton("Senza progetto")
        riga.addWidget(self.nome, 1)
        for b in (self.b_crea, self.b_salva, self.b_temp):
            riga.addWidget(b)
        cl.addLayout(riga)
        lay.addWidget(card)

        self.lista = QListWidget()
        lay.addWidget(self.lista, 1)
        riga2 = QHBoxLayout()
        self.b_apri = QPushButton("Apri")
        self.b_cartella = QPushButton("Cartella")
        self.b_elimina = BottoneConferma("Elimina")
        riga2.addStretch(1)
        for b in (self.b_cartella, self.b_elimina, self.b_apri):
            riga2.addWidget(b)
        lay.addLayout(riga2)

        self.nome.returnPressed.connect(self._crea)
        self.b_crea.clicked.connect(self._crea)
        self.b_salva.clicked.connect(lambda: self.salva_sessione.emit(self.nome.text()))
        self.b_temp.clicked.connect(self.sessione_richiesta)
        self.b_apri.clicked.connect(self._apri)
        self.lista.itemDoubleClicked.connect(lambda _i: self._apri())
        self.b_cartella.clicked.connect(self._cartella)
        self.b_elimina.confermato.connect(self._elimina)

    def _crea(self) -> None:
        if self.nome.text().strip():
            self.crea_richiesto.emit(self.nome.text())
            self.nome.clear()

    def _selezionato(self):
        it = self.lista.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _apri(self) -> None:
        p = self._selezionato()
        if p:
            self.apri_richiesto.emit(p)

    def _cartella(self) -> None:
        p = self._selezionato()
        _apri(p.cartella if p else Path(self.imp["radice"]))

    def _elimina(self) -> None:
        p = self._selezionato()
        if p:
            self.elimina_richiesto.emit(p)

    def _annulla(self) -> None:
        self.banner.hide()
        self.chiusura_annulla.emit()

    def mostra_chiusura(self) -> None:
        self.banner.show()
        self.nome.setFocus()

    def showEvent(self, e):
        super().showEvent(e)
        self.aggiorna()

    def aggiorna(self) -> None:
        prog = self.ottieni_progetto()
        if prog is None:
            self.l_corrente.setText("Nessun progetto aperto")
        else:
            self.l_corrente.setText(f"Aperto: {prog.nome}" + ("  ·  senza nome" if prog.temporaneo else ""))
        self.b_salva.setVisible(bool(prog and prog.temporaneo))
        self.lista.clear()
        for p in elenco_progetti(Path(self.imp["radice"])):
            n = len(p.elenco()["file"])
            it = QListWidgetItem(f"{p.nome}    ·    {n} file    ·    {peso(p.dimensione())}")
            it.setData(Qt.ItemDataRole.UserRole, p)
            self.lista.addItem(it)


# ============================== IMPOSTAZIONI ==============================
class PaginaImpostazioni(QWidget):
    tema_cambiato = Signal(str)

    def __init__(self, imp):
        super().__init__()
        self.imp = imp
        lay = _base(self)
        lay.addLayout(_intestazione("Impostazioni"))
        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 16, 20, 16)
        cl.setSpacing(14)

        def riga(nome: str, widget: QWidget, nota: str = "") -> None:
            r = QHBoxLayout()
            r.addWidget(QLabel(nome))
            if nota:
                r.addWidget(etichetta(nota, muted=True))
            r.addStretch(1)
            r.addWidget(widget)
            cl.addLayout(r)

        self.l_radice = etichetta(imp["radice"], muted=True)
        self.l_radice.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        b_radice = QPushButton("Cambia")
        b_radice.clicked.connect(self._cambia_radice)
        rr = QHBoxLayout()
        rr.addWidget(self.l_radice)
        rr.addWidget(b_radice)
        w_radice = QWidget()
        w_radice.setLayout(rr)
        riga("Cartella principale", w_radice)

        self.tema = QComboBox()
        self.tema.addItems(["Scuro", "Chiaro"])
        self.tema.setCurrentText(imp["tema"].capitalize())
        self.tema.currentTextChanged.connect(self._tema)
        riga("Tema", self.tema)

        self.motore = QComboBox()
        self.motore.addItems(list(MOTORI))
        self.motore.setCurrentText(imp["motore"])
        self.motore.currentTextChanged.connect(lambda v: imp.__setitem__("motore", v))
        riga("Ricerca", self.motore)

        self.salva = self._check("salva_file", "Salva i file, non solo il registro")
        riga("File", self.salva)
        self.mb = QSpinBox()
        self.mb.setRange(1, 2000)
        self.mb.setSuffix(" MB")
        self.mb.setValue(imp["max_mb"])
        self.mb.valueChanged.connect(lambda v: imp.__setitem__("max_mb", v))
        riga("Peso massimo per file", self.mb)
        riga("Accesso", self._check("sessione", "Ricorda i login"), "dal prossimo avvio")
        riga("Temporanei", self._check("pulisci_temp", "Cancella le sessioni senza nome"), "alla chiusura")
        lay.addWidget(card)
        lay.addStretch(1)

    def _check(self, chiave: str, testo: str) -> QCheckBox:
        c = QCheckBox(testo)
        c.setChecked(self.imp[chiave])
        c.toggled.connect(lambda v: self.imp.__setitem__(chiave, v))
        return c

    def _tema(self, testo: str) -> None:
        self.imp["tema"] = testo.lower()
        self.tema_cambiato.emit(testo.lower())

    def _cambia_radice(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Cartella principale", self.imp["radice"])
        if d:
            self.imp["radice"] = d
            self.l_radice.setText(d)


# ================================= INFO =================================
class PaginaInfo(QWidget):
    def __init__(self, imp):
        super().__init__()
        self.imp = imp
        lay = _base(self)
        lay.addLayout(_intestazione("Info"))
        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 16, 20, 16)
        cl.setSpacing(10)
        cl.addWidget(etichetta(f"{NOME}  ·  v{VERSIONE}", sezione=True))
        cl.addWidget(etichetta("Un browser che registra tutto ciò che una pagina carica.", muted=True))
        cl.addSpacing(6)
        cl.addWidget(etichetta("Cosa registra", sezione=True))
        cl.addWidget(etichetta("Pagine, risorse e file, click, errori, download e, a scelta, le schermate.\n"
                               "Non registra password né dati dei moduli.", muted=True))
        cl.addSpacing(6)
        cl.addWidget(etichetta("Dove salva", sezione=True))
        self.l_dove = etichetta(imp["radice"], muted=True)
        cl.addWidget(self.l_dove)
        b = QPushButton("Apri cartella")
        b.clicked.connect(lambda: _apri(Path(self.imp["radice"])))
        riga = QHBoxLayout()
        riga.addWidget(b)
        riga.addStretch(1)
        cl.addLayout(riga)
        cl.addSpacing(6)
        cl.addWidget(etichetta("Attenzione", sezione=True))
        cl.addWidget(etichetta("I file salvati possono contenere dati personali.\n"
                               "Per siti sospetti usa una macchina virtuale.", muted=True))
        cl.addSpacing(6)
        cl.addWidget(etichetta("Scorciatoie", sezione=True))
        cl.addWidget(etichetta("Ctrl+L  indirizzo      F5  ricarica", muted=True))
        cl.addSpacing(6)
        cl.addWidget(etichetta("Basato su Qt e PySide6 (LGPL).", muted=True))
        lay.addWidget(card)
        lay.addStretch(1)

    def showEvent(self, e):
        super().showEvent(e)
        self.l_dove.setText(self.imp["radice"])
