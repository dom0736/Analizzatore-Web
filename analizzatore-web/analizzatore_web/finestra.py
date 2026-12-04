"""Finestra principale: barra laterale e pagine."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from . import NOME, VERSIONE
from .browser import PaginaBrowser
from .cattura import Cattura
from .componenti import Toast, sfuma
from .impostazioni import Impostazioni
from .pagine import PaginaFile, PaginaImpostazioni, PaginaInfo, PaginaProgetti, PaginaRegistro
from .progetto import (crea_progetto, crea_temporaneo, elimina_progetto, pulisci_temporanei)
from .tema import stile


class Finestra(QMainWindow):
    def __init__(self, porta: int):
        super().__init__()
        self.imp = Impostazioni()
        self.progetto = None
        self._chiusura = False
        self._forza = False
        QApplication.instance().setStyleSheet(stile(self.imp["tema"]))
        self.setWindowTitle(NOME)
        self.resize(1280, 800)
        self.setMinimumSize(960, 600)

        self.cattura = Cattura(porta, self)
        centrale = QWidget()
        self.setCentralWidget(centrale)
        riga = QHBoxLayout(centrale)
        riga.setContentsMargins(0, 0, 0, 0)
        riga.setSpacing(0)

        # ---- barra laterale ----
        lat = QFrame()
        lat.setObjectName("laterale")
        lat.setFixedWidth(176)
        ll = QVBoxLayout(lat)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(2)
        logo = QLabel(NOME)
        logo.setObjectName("logo")
        ll.addWidget(logo)

        self.toast = Toast(centrale)
        self.pagine = QStackedWidget()
        self.pagine.setObjectName("pagine")
        self.browser = PaginaBrowser(self.imp, self.cattura, self.ottieni_progetto)
        self.registro = PaginaRegistro(self.ottieni_progetto, self.toast)
        self.file = PaginaFile(self.ottieni_progetto, self.toast)
        self.progetti = PaginaProgetti(self.imp, self.ottieni_progetto)
        self.impostazioni = PaginaImpostazioni(self.imp)
        self.info = PaginaInfo(self.imp)

        gruppo = QButtonGroup(self)
        self.bottoni = []
        voci = [("Browser", self.browser), ("Registro", self.registro), ("File", self.file),
                ("Progetti", self.progetti), ("Impostazioni", self.impostazioni), ("Info", self.info)]
        for i, (testo, pagina) in enumerate(voci):
            b = QPushButton(testo)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.clicked.connect(lambda _c=False, i=i: self._vai(i))
            gruppo.addButton(b)
            ll.addWidget(b)
            self.bottoni.append(b)
            self.pagine.addWidget(pagina)
        ll.addStretch(1)
        v = QLabel(f"v{VERSIONE}")
        v.setObjectName("versione")
        ll.addWidget(v)
        riga.addWidget(lat)
        riga.addWidget(self.pagine, 1)
        self.bottoni[0].setChecked(True)

        # ---- collegamenti ----
        self.cattura.evento.connect(self.registro.aggiungi)
        self.cattura.conteggi.connect(lambda *_: self.file.richiedi_aggiornamento())
        self.browser.titolo_cambiato.connect(self._titolo)
        self.impostazioni.tema_cambiato.connect(lambda t: QApplication.instance().setStyleSheet(stile(t)))
        self.progetti.crea_richiesto.connect(self._crea)
        self.progetti.apri_richiesto.connect(self._apri)
        self.progetti.elimina_richiesto.connect(self._elimina)
        self.progetti.sessione_richiesta.connect(self._nuova_sessione)
        self.progetti.salva_sessione.connect(self._salva_sessione)
        self.progetti.chiusura_elimina.connect(self._chiudi_eliminando)
        self.progetti.chiusura_annulla.connect(lambda: setattr(self, "_chiusura", False))
        QTimer.singleShot(900, self.cattura.collega)

    # ---------- navigazione ----------
    def _vai(self, i: int) -> None:
        self.pagine.setCurrentIndex(i)
        self.bottoni[i].setChecked(True)
        if i != 0:  # la vista web non va con gli effetti grafici
            sfuma(self.pagine.currentWidget())

    def _titolo(self, t: str) -> None:
        base = self.progetto.nome if self.progetto else NOME
        self.setWindowTitle(f"{t} — {base}" if t else base)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.toast.riposiziona()

    # ---------- progetto corrente ----------
    @property
    def radice(self) -> Path:
        return Path(self.imp["radice"])

    def ottieni_progetto(self):
        if self.progetto is None:
            self._imposta(crea_temporaneo(self.radice))
        return self.progetto

    def _imposta(self, prog) -> None:
        if self.cattura.stato != "fermo":
            self.cattura.ferma()
        self.progetto = prog
        self.cattura.progetto = prog
        self.registro.carica(prog)
        self.browser.imposta_progetto(prog)
        self.file.aggiorna()
        self.progetti.aggiorna()
        self.setWindowTitle(f"{prog.nome} — {NOME}" if prog else NOME)

    def _crea(self, nome: str) -> None:
        try:
            p = crea_progetto(self.radice, nome)
        except ValueError:
            self.toast.mostra("Nome non valido")
            return
        self._imposta(p)
        self.toast.mostra(f"Progetto «{p.nome}» creato")
        self._vai(0)

    def _apri(self, prog) -> None:
        self._imposta(prog)
        self._vai(0)

    def _elimina(self, prog) -> None:
        if self.progetto and prog.cartella == self.progetto.cartella:
            if self.cattura.stato != "fermo":
                self.cattura.ferma()
            self.progetto = None
            self.cattura.progetto = None
            self.registro.carica(None)
            self.browser.imposta_progetto(None)
            self.file.aggiorna()
        elimina_progetto(prog)
        self.progetti.aggiorna()
        self.toast.mostra("Progetto eliminato")

    def _nuova_sessione(self) -> None:
        self._imposta(crea_temporaneo(self.radice))
        self._vai(0)

    def _salva_sessione(self, nome: str) -> None:
        if not (self.progetto and self.progetto.temporaneo):
            return
        if self.cattura.stato != "fermo":
            self.cattura.ferma()
        try:
            nuovo = self.progetto.promuovi(self.radice, nome)
        except ValueError:
            self.toast.mostra("Scrivi un nome")
            return
        self._imposta(nuovo)
        self.toast.mostra(f"Salvato come «{nuovo.nome}»")
        if self._chiusura:
            self._forza = True
            self.close()

    # ---------- chiusura ----------
    def _chiudi_eliminando(self) -> None:
        if self.progetto and self.progetto.temporaneo:
            elimina_progetto(self.progetto)
        self._forza = True
        self.close()

    def closeEvent(self, e):
        p = self.progetto
        if not self._forza and p and p.temporaneo and self.imp["pulisci_temp"] and p.ha_contenuto():
            e.ignore()
            self._chiusura = True
            self._vai(3)
            self.progetti.mostra_chiusura()
            return
        if self.cattura.stato != "fermo":
            self.cattura.ferma()
        if self.imp["pulisci_temp"]:
            pulisci_temporanei(self.radice)
        self.browser.chiudi()
        e.accept()
