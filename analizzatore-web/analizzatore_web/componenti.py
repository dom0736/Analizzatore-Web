"""Piccoli componenti riusabili: bottone a doppio passaggio, toast, dissolvenza."""
from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QTimer, Signal
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QPushButton


def ripolisci(w) -> None:
    w.style().unpolish(w)
    w.style().polish(w)


def etichetta(testo: str, **proprieta) -> QLabel:
    lab = QLabel(testo)
    for k, v in proprieta.items():
        lab.setProperty(k, v)
    return lab


def sfuma(widget, ms: int = 180) -> None:
    """Dissolvenza in entrata. Da non usare sulla pagina del browser (la vista web non la gradisce)."""
    eff = QGraphicsOpacityEffect(widget)
    widget.setGraphicsEffect(eff)
    anim = QPropertyAnimation(eff, b"opacity", widget)
    anim.setDuration(ms)
    anim.setStartValue(0.0)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.finished.connect(lambda: widget.setGraphicsEffect(None))
    widget._anim = anim
    anim.start()


class BottoneConferma(QPushButton):
    """Primo clic: chiede conferma (3 secondi). Secondo clic: esegue."""
    confermato = Signal()

    def __init__(self, testo: str, parent=None):
        super().__init__(testo, parent)
        self._testo = testo
        self._armato = False
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.timeout.connect(self._reset)
        self.clicked.connect(self._clic)

    def _clic(self):
        if self._armato:
            self._reset()
            self.confermato.emit()
            return
        self._armato = True
        self.setText("Conferma?")
        self.setProperty("pericolo", True)
        ripolisci(self)
        self._t.start(3000)

    def _reset(self):
        self._armato = False
        self.setText(self._testo)
        self.setProperty("pericolo", False)
        ripolisci(self)


class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("toast")
        self._eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._eff)
        self._anim = QPropertyAnimation(self._eff, b"opacity", self)
        self._anim.setDuration(220)
        self._anim.finished.connect(self._fine)
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.timeout.connect(self._esci)
        self.hide()

    def mostra(self, testo: str) -> None:
        self.setText(testo)
        self.adjustSize()
        self.riposiziona()
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._t.start(2400)

    def riposiziona(self) -> None:
        p = self.parentWidget()
        self.move((p.width() - self.width()) // 2, p.height() - self.height() - 56)

    def _esci(self) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._eff.opacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _fine(self) -> None:
        if self._eff.opacity() < 0.05:
            self.hide()
