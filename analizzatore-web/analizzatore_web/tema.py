"""Colori e stile (QSS). Viola in gradiente con accenti arancio, come gli altri programmi della suite."""
from string import Template

SCURO = {
    "bg": "#14111F", "superficie": "#1D1930", "superficie2": "#272240", "bordo": "#342D52",
    "testo": "#EEEAF9", "muted": "#9B93BA", "selezione": "#3A2F66",
    "viola1": "#6D28D9", "viola2": "#A855F7", "viola1h": "#7C3AED", "viola2h": "#B672FA",
    "arancio": "#F97316", "rosso": "#E5484D", "verde": "#34D399",
}
CHIARO = {
    "bg": "#F5F3FB", "superficie": "#FFFFFF", "superficie2": "#EFEBF9", "bordo": "#DDD6EE",
    "testo": "#1E1A33", "muted": "#6F6890", "selezione": "#E3D9FB",
    "viola1": "#6D28D9", "viola2": "#A855F7", "viola1h": "#7C3AED", "viola2h": "#B672FA",
    "arancio": "#EA580C", "rosso": "#DC2626", "verde": "#059669",
}


def palette(nome: str) -> dict:
    return SCURO if nome == "scuro" else CHIARO


_QSS = Template("""
* { font-family: "Segoe UI", "Inter", sans-serif; font-size: 13px; }
QWidget { background: transparent; color: $testo; }
QMainWindow, QStackedWidget#pagine { background: $bg; }
QToolTip { background: $superficie2; color: $testo; border: 1px solid $bordo; padding: 4px 8px; }

QFrame#laterale { background: $superficie; border-right: 1px solid $bordo; }
QLabel#logo { font-size: 15px; font-weight: 700; padding: 18px 16px 14px 16px; }
QLabel#versione { color: $muted; padding: 10px 16px; font-size: 11px; }
QPushButton#nav { text-align: left; padding: 10px 16px; border: none; border-left: 3px solid transparent;
  border-radius: 0; background: transparent; color: $muted; font-size: 14px; }
QPushButton#nav:hover { background: $superficie2; color: $testo; }
QPushButton#nav:checked { background: $superficie2; color: $testo; border-left: 3px solid $arancio; font-weight: 600; }

QFrame#barra { background: $superficie; border-bottom: 1px solid $bordo; }
QFrame#stato { background: $superficie; border-top: 1px solid $bordo; }
QFrame#card { background: $superficie; border: 1px solid $bordo; border-radius: 12px; }
QFrame#banner { background: $superficie2; border: 1px solid $arancio; border-radius: 12px; }

QLabel[titolo="true"] { font-size: 20px; font-weight: 700; }
QLabel[sezione="true"] { font-size: 14px; font-weight: 600; }
QLabel[muted="true"] { color: $muted; }
QLabel#toast { background: $testo; color: $bg; border-radius: 14px; padding: 9px 18px; font-weight: 600; }

QPushButton { background: $superficie2; border: 1px solid $bordo; border-radius: 8px; padding: 7px 14px; }
QPushButton:hover { border-color: $viola2; }
QPushButton:disabled { color: $muted; border-color: $bordo; }
QPushButton[primario="true"] { border: none; color: white; font-weight: 600;
  background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $viola1, stop:1 $viola2); }
QPushButton[primario="true"]:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $viola1h, stop:1 $viola2h); }
QPushButton[rec="true"], QPushButton[pericolo="true"] { background: $rosso; border: none; color: white; font-weight: 600; }

QToolButton { background: transparent; border: none; border-radius: 8px; padding: 6px 10px; font-size: 16px; }
QToolButton:hover { background: $superficie2; }
QToolButton:disabled { color: $muted; }
QToolButton#menu { font-size: 13px; background: $superficie2; border: 1px solid $bordo; padding: 6px 12px; }
QToolButton#menu::menu-indicator { image: none; }

QLineEdit, QComboBox, QSpinBox { background: $superficie2; border: 1px solid $bordo; border-radius: 8px; padding: 6px 10px; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: $viola2; }
QLineEdit#indirizzo { border-radius: 15px; padding: 7px 16px; border: 1px solid transparent; }
QLineEdit#indirizzo:focus { border-color: $viola2; background: $superficie; }
QComboBox QAbstractItemView { background: $superficie; border: 1px solid $bordo; selection-background-color: $selezione; color: $testo; }
QMenu { background: $superficie; border: 1px solid $bordo; padding: 4px; }
QMenu::item { padding: 6px 22px; border-radius: 6px; }
QMenu::item:selected { background: $selezione; }

QTableWidget, QTreeWidget, QListWidget { background: $superficie; border: 1px solid $bordo; border-radius: 10px;
  gridline-color: transparent; outline: 0; alternate-background-color: $superficie; }
QTableWidget::item, QTreeWidget::item, QListWidget::item { padding: 4px 6px; border: none; }
QTableWidget::item:selected, QTreeWidget::item:selected, QListWidget::item:selected { background: $selezione; color: $testo; }
QHeaderView::section { background: $superficie; color: $muted; border: none; border-bottom: 1px solid $bordo; padding: 7px 8px; font-weight: 600; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $bordo; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $muted; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $bordo; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }

QProgressBar#carica { border: none; background: transparent; max-height: 3px; min-height: 3px; }
QProgressBar#carica::chunk { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 $viola2, stop:1 $arancio); }
""")


def stile(nome: str) -> str:
    return _QSS.substitute(palette(nome))
