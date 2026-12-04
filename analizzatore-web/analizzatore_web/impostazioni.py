"""Impostazioni salvate con QSettings (nel registro di Windows: nessun file sparso)."""
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

from . import NOME


def _documenti() -> str:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) or str(Path.home())
    return str(Path(base) / NOME)


MOTORI = {
    "DuckDuckGo": "https://duckduckgo.com/?q=",
    "Google": "https://www.google.com/search?q=",
    "Bing": "https://www.bing.com/search?q=",
}


class Impostazioni:
    def __init__(self):
        self._q = QSettings("AnalizzatoreWeb", "AnalizzatoreWeb")
        self.default = {
            "radice": _documenti(), "tema": "scuro", "motore": "DuckDuckGo",
            "salva_file": True, "shot_carica": False, "shot_click": False, "max_mb": 50,
            "sessione": False, "pulisci_temp": True,
        }

    def __getitem__(self, chiave):
        d = self.default[chiave]
        return self._q.value(chiave, d, type=type(d))

    def __setitem__(self, chiave, valore):
        self._q.setValue(chiave, valore)
