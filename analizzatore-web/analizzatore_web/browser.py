"""Pagina Browser: barra, vista web, controlli di registrazione."""
from __future__ import annotations

import re
import time
from pathlib import Path
from urllib.parse import quote_plus

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QMenu, QProgressBar,
                               QPushButton, QToolButton, QVBoxLayout, QWidget)

from . import NOME
from .componenti import ripolisci
from .impostazioni import MOTORI
from .progetto import libero
from .tema import palette


class PaginaSpia(QWebEnginePage):
    """Le finestre extra (target=_blank, window.open) si aprono nella stessa scheda."""

    def createWindow(self, _tipo):
        tmp = QWebEnginePage(self.profile(), self)

        def segui(url: QUrl):
            if url.scheme() in ("http", "https"):
                self.setUrl(url)
                tmp.deleteLater()

        tmp.urlChanged.connect(segui)
        return tmp


def _crea_profilo(imp, parent) -> QWebEngineProfile:
    if imp["sessione"]:
        prof = QWebEngineProfile("AnalizzatoreWeb", parent)
        dati = Path(imp["radice"]) / "profilo"
        dati.mkdir(parents=True, exist_ok=True)
        prof.setPersistentStoragePath(str(dati / "dati"))
        prof.setCachePath(str(dati / "cache"))
        prof.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.AllowPersistentCookies)
    else:
        prof = QWebEngineProfile(parent)  # senza nome = non lascia nulla sul disco
    prof.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)  # così il registro è completo
    return prof


class PaginaBrowser(QWidget):
    titolo_cambiato = Signal(str)

    def __init__(self, imp, cattura, ottieni_progetto, parent=None):
        super().__init__(parent)
        self.imp, self.cattura, self.ottieni_progetto = imp, cattura, ottieni_progetto
        self._t0 = 0.0
        self._acc = 0.0
        self._lampo = False
        self._precedente = "fermo"

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # ---- barra superiore ----
        barra = QFrame()
        barra.setObjectName("barra")
        b = QHBoxLayout(barra)
        b.setContentsMargins(12, 8, 12, 8)
        b.setSpacing(6)
        self.b_indietro = self._tasto("←", "Indietro")
        self.b_avanti = self._tasto("→", "Avanti")
        self.b_ricarica = self._tasto("⟳", "Ricarica")
        self.indirizzo = QLineEdit()
        self.indirizzo.setObjectName("indirizzo")
        self.indirizzo.setPlaceholderText("Cerca o scrivi un indirizzo")
        self.indirizzo.setClearButtonEnabled(True)
        self.b_rec = QPushButton("●  Registra")
        self.b_rec.setProperty("primario", True)
        self.b_rec.setMinimumWidth(112)
        self.b_pausa = QPushButton("Pausa")
        self.b_pausa.setEnabled(False)
        self.m_schermate = QToolButton()
        self.m_schermate.setObjectName("menu")
        self.m_schermate.setText("Schermate")
        self.m_schermate.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.m_schermate)
        self.a_carica = QAction("A ogni caricamento", menu, checkable=True)
        self.a_click = QAction("A ogni click", menu, checkable=True)
        self.a_carica.setChecked(imp["shot_carica"])
        self.a_click.setChecked(imp["shot_click"])
        menu.addAction(self.a_carica)
        menu.addAction(self.a_click)
        self.m_schermate.setMenu(menu)
        for w in (self.b_indietro, self.b_avanti, self.b_ricarica):
            b.addWidget(w)
        b.addWidget(self.indirizzo, 1)
        b.addSpacing(6)
        b.addWidget(self.m_schermate)
        b.addWidget(self.b_pausa)
        b.addWidget(self.b_rec)
        lay.addWidget(barra)

        self.progresso = QProgressBar()
        self.progresso.setObjectName("carica")
        self.progresso.setTextVisible(False)
        self.progresso.setRange(0, 100)
        lay.addWidget(self.progresso)

        # ---- vista web ----
        self.profilo = _crea_profilo(imp, self)
        self.vista = QWebEngineView()
        self.pagina = PaginaSpia(self.profilo)
        self.vista.setPage(self.pagina)
        lay.addWidget(self.vista, 1)

        # ---- barra di stato ----
        st = QFrame()
        st.setObjectName("stato")
        s = QHBoxLayout(st)
        s.setContentsMargins(14, 6, 14, 6)
        s.setSpacing(10)
        self.punto = QLabel("●")
        self.l_stato = QLabel("Fermo")
        self.l_tempo = QLabel("00:00")
        self.l_conti = QLabel("0 risorse · 0 schermate")
        self.l_progetto = QLabel("Nessun progetto")
        for lab in (self.l_tempo, self.l_conti, self.l_progetto):
            lab.setProperty("muted", True)
        s.addWidget(self.punto)
        s.addWidget(self.l_stato)
        s.addWidget(self.l_tempo)
        s.addStretch(1)
        s.addWidget(self.l_conti)
        s.addWidget(self.l_progetto)
        lay.addWidget(st)

        # ---- collegamenti ----
        self.b_indietro.clicked.connect(self.vista.back)
        self.b_avanti.clicked.connect(self.vista.forward)
        self.b_ricarica.clicked.connect(self._ricarica)
        self.indirizzo.returnPressed.connect(lambda: self.vai(self.indirizzo.text()))
        self.vista.urlChanged.connect(self._url_cambiato)
        self.vista.titleChanged.connect(self.titolo_cambiato)
        self.vista.loadStarted.connect(lambda: self.b_ricarica.setText("✕"))
        self.vista.loadFinished.connect(lambda _ok: self._fine_caricamento())
        self.vista.loadProgress.connect(self.progresso.setValue)
        self.profilo.downloadRequested.connect(self._download)
        self.b_rec.clicked.connect(self._toggle_rec)
        self.b_pausa.clicked.connect(self._toggle_pausa)
        self.a_carica.toggled.connect(lambda v: self._opzione("shot_carica", v))
        self.a_click.toggled.connect(lambda v: self._opzione("shot_click", v))
        cattura.stato_cambiato.connect(self._stato_cambiato)
        cattura.conteggi.connect(self._conteggi)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self._focus_indirizzo)
        QShortcut(QKeySequence("F5"), self, activated=self.vista.reload)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(700)
        self.mostra_iniziale()

    # ---------- utilità ----------
    def _tasto(self, testo: str, tip: str) -> QToolButton:
        t = QToolButton()
        t.setText(testo)
        t.setToolTip(tip)
        return t

    def mostra_iniziale(self) -> None:
        c = palette(self.imp["tema"])
        html = (f"<body style='margin:0;background:{c['bg']};color:{c['testo']};font-family:Segoe UI,sans-serif;"
                f"display:flex;height:100vh;align-items:center;justify-content:center;flex-direction:column'>"
                f"<div style='font-size:34px;font-weight:700;background:linear-gradient(90deg,{c['viola2']},{c['arancio']});"
                f"-webkit-background-clip:text;color:transparent'>{NOME}</div>"
                f"<div style='margin-top:10px;color:{c['muted']}'>Scrivi un indirizzo per iniziare</div></body>")
        self.vista.setHtml(html)

    def _focus_indirizzo(self) -> None:
        self.indirizzo.setFocus()
        self.indirizzo.selectAll()

    def vai(self, testo: str) -> None:
        t = testo.strip()
        if not t:
            return
        if re.match(r"^[a-z][a-z0-9+.-]*://", t, re.I) or t.startswith("about:"):
            url = t
        elif " " not in t and re.match(r"^(localhost|\d{1,3}(\.\d{1,3}){3})(:\d+)?(/.*)?$", t, re.I):
            url = "http://" + t
        elif " " not in t and "." in t:
            url = "https://" + t
        else:
            url = MOTORI.get(self.imp["motore"], MOTORI["DuckDuckGo"]) + quote_plus(t)
        self.vista.setUrl(QUrl(url))
        self.vista.setFocus()

    def _ricarica(self) -> None:
        if self.b_ricarica.text() == "✕":
            self.vista.stop()
        else:
            self.vista.reload()

    def _url_cambiato(self, url: QUrl) -> None:
        if url.scheme() in ("http", "https") and not self.indirizzo.hasFocus():
            self.indirizzo.setText(url.toString())
            self.indirizzo.setCursorPosition(0)
        elif url.scheme() not in ("http", "https"):
            self.indirizzo.clear()
        self.b_indietro.setEnabled(self.vista.history().canGoBack())
        self.b_avanti.setEnabled(self.vista.history().canGoForward())

    def _fine_caricamento(self) -> None:
        self.b_ricarica.setText("⟳")
        self.progresso.setValue(0)

    # ---------- registrazione ----------
    def _opzione(self, chiave: str, valore: bool) -> None:
        self.imp[chiave] = valore
        self.cattura.opz[chiave] = valore

    def _toggle_rec(self) -> None:
        if self.cattura.stato == "fermo":
            prog = self.ottieni_progetto()
            self.cattura.avvia(prog, {
                "salva_file": self.imp["salva_file"], "max_mb": self.imp["max_mb"],
                "shot_carica": self.a_carica.isChecked(), "shot_click": self.a_click.isChecked(),
            })
        else:
            self.cattura.ferma()

    def _toggle_pausa(self) -> None:
        if self.cattura.stato == "rec":
            self.cattura.pausa()
        elif self.cattura.stato == "pausa":
            self.cattura.riprendi()

    def _stato_cambiato(self, s: str) -> None:
        ora = time.monotonic()
        if s == "rec":
            if self._precedente == "fermo":
                self._acc = 0.0  # nuova registrazione: il tempo riparte da zero
            self._t0 = ora
        elif self._t0:  # pausa o stop: congela il tempo trascorso
            self._acc += ora - self._t0
            self._t0 = 0.0
        self._precedente = s
        attivo = s != "fermo"
        self.b_rec.setText("■  Ferma" if attivo else "●  Registra")
        self.b_rec.setProperty("rec", attivo)
        self.b_rec.setProperty("primario", not attivo)
        ripolisci(self.b_rec)
        self.b_pausa.setEnabled(attivo)
        self.b_pausa.setText("Riprendi" if s == "pausa" else "Pausa")
        self.l_stato.setText({"fermo": "Fermo", "rec": "Registrazione", "pausa": "In pausa"}[s])
        self._tick()

    def _conteggi(self, risorse: int, shot: int) -> None:
        self.l_conti.setText(f"{risorse} risorse · {shot} schermate")

    def _tick(self) -> None:
        s = self.cattura.stato
        totale = self._acc + (time.monotonic() - self._t0 if self._t0 else 0.0)
        self.l_tempo.setText(f"{int(totale // 60):02d}:{int(totale % 60):02d}")
        self._lampo = not self._lampo
        if s == "rec":
            colore = "#EF4444" if self._lampo else "#7F1D1D"
        elif s == "pausa":
            colore = "#F59E0B"
        else:
            colore = "#6B6485"
        self.punto.setStyleSheet(f"color:{colore}")

    def imposta_progetto(self, prog) -> None:
        self.l_progetto.setText(prog.nome + (" (senza nome)" if prog.temporaneo else "") if prog else "Nessun progetto")
        self._acc = 0.0
        self._t0 = 0.0
        self._conteggi(0, 0)

    # ---------- download ----------
    def _download(self, item) -> None:
        prog = self.ottieni_progetto()
        nome = libero(prog.dir_down / item.downloadFileName()).name
        item.setDownloadDirectory(str(prog.dir_down))
        item.setDownloadFileName(nome)
        item.accept()
        item.isFinishedChanged.connect(
            lambda: item.isFinished() and self.cattura.registra_download(
                prog, nome, item.url().toString(), f"download/{nome}"))

    def chiudi(self) -> None:
        """Ordine di eliminazione: vista, pagina, profilo (evita avvisi alla chiusura)."""
        self.vista.deleteLater()
        self.pagina.deleteLater()
        self.profilo.deleteLater()
