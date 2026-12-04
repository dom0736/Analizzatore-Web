"""Progetti: cartelle, registro e file catturati. Nessuna dipendenza da Qt."""
from __future__ import annotations

import csv
import hashlib
import json
import mimetypes
import re
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

DIR_PROGETTI = "Progetti"
DIR_TEMP = "Temporanei"

_ESTENSIONI = {
    "text/html": ".html", "text/css": ".css", "application/json": ".json",
    "text/javascript": ".js", "application/javascript": ".js",
    "image/svg+xml": ".svg", "image/webp": ".webp", "image/png": ".png",
    "image/jpeg": ".jpg", "image/gif": ".gif", "font/woff2": ".woff2",
    "font/woff": ".woff", "application/pdf": ".pdf", "text/plain": ".txt",
}


def pulisci_nome(nome: str) -> str:
    nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", nome or "")
    return nome.strip(" .")[:60]


def libero(percorso: Path, cartella: bool = False) -> Path:
    """Restituisce un percorso che non esiste ancora (non si sovrascrive mai)."""
    if not percorso.exists():
        return percorso
    n = 2
    while True:
        if cartella:
            nuovo = percorso.with_name(f"{percorso.name} ({n})")
        else:
            nuovo = percorso.with_name(f"{percorso.stem} ({n}){percorso.suffix}")
        if not nuovo.exists():
            return nuovo
        n += 1


def peso(n: float) -> str:
    n = float(n)
    for u in ("B", "KB", "MB"):
        if n < 1024:
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}".replace(".", ",")
        n /= 1024
    return f"{n:.1f} GB".replace(".", ",")


def _segmento(s: str) -> str:
    return re.sub(r"[^\w.\-@+]", "_", s)[:80].strip(" .") or "_"


def percorso_file(base: Path, url: str, mime: str | None = None) -> Path:
    """Trasforma un URL in un percorso di file dentro 'base' (host/percorso/nome)."""
    u = urlparse(url)
    host = re.sub(r"[^\w.-]", "_", u.netloc) or "locale"
    parti = [_segmento(s) for s in u.path.split("/") if s not in ("", ".", "..")]
    nome = parti.pop() if parti else "index"
    p = Path(nome)
    ext = p.suffix
    stem = p.stem if ext else nome
    if u.query:
        stem += "_" + hashlib.md5(u.query.encode()).hexdigest()[:6]
    if not ext and mime:
        m = mime.split(";")[0].strip().lower()
        ext = _ESTENSIONI.get(m) or mimetypes.guess_extension(m) or ""
    ris = base.joinpath(host, *parti, stem + ext)
    if len(str(ris)) > 220:  # limite dei percorsi su Windows
        ris = base / host / (hashlib.md5(url.encode()).hexdigest()[:16] + ext)
    return ris


class Progetto:
    def __init__(self, cartella: Path, temporaneo: bool = False):
        self.cartella = Path(cartella)
        self.temporaneo = temporaneo
        self.dir_file = self.cartella / "file"
        self.dir_shot = self.cartella / "screenshot"
        self.dir_down = self.cartella / "download"
        self.log_path = self.cartella / "registro.jsonl"
        for d in (self.dir_file, self.dir_shot, self.dir_down):
            d.mkdir(parents=True, exist_ok=True)
        self._n_shot = sum(1 for _ in self.dir_shot.glob("*.png"))

    @property
    def nome(self) -> str:
        return self.cartella.name

    def _rel(self, p: Path) -> str:
        return p.relative_to(self.cartella).as_posix()

    # ---- registro ----
    def scrivi(self, tipo: str, testo: str, **extra) -> dict:
        e = {"ora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "tipo": tipo, "testo": testo}
        e.update({k: v for k, v in extra.items() if v is not None})
        try:
            self.cartella.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        except OSError:
            pass
        return e

    def leggi_registro(self) -> list[dict]:
        if not self.log_path.exists():
            return []
        eventi = []
        with self.log_path.open(encoding="utf-8", errors="replace") as f:
            for riga in f:
                try:
                    eventi.append(json.loads(riga))
                except ValueError:
                    continue
        return eventi

    def cancella_registro(self) -> None:
        try:
            self.log_path.unlink()
        except FileNotFoundError:
            pass

    def esporta_registro(self, formato: str, destinazione: Path, eventi: list[dict] | None = None) -> Path:
        eventi = self.leggi_registro() if eventi is None else eventi
        out = libero(Path(destinazione) / f"registro_{self.nome}.{formato}")
        if formato == "json":
            out.write_text(json.dumps(eventi, ensure_ascii=False, indent=2), encoding="utf-8")
        elif formato == "csv":
            with out.open("w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f, delimiter=";")
                w.writerow(["ora", "tipo", "dettaglio", "stato", "peso", "url", "file"])
                for e in eventi:
                    w.writerow([e.get("ora", ""), e.get("tipo", ""), e.get("testo", ""),
                                e.get("stato", ""), e.get("peso", ""), e.get("url", ""), e.get("file", "")])
        else:
            righe = [f"{e.get('ora', '')}  {e.get('tipo', ''):<12} {e.get('testo', '')}" for e in eventi]
            out.write_text("\n".join(righe) + "\n", encoding="utf-8")
        return out

    # ---- file ----
    def salva_file(self, url: str, corpo: bytes, mime: str | None = None) -> tuple[str | None, str]:
        sha = hashlib.sha256(corpo).hexdigest()
        host = re.sub(r"[^\w.-]", "_", urlparse(url).netloc) or "locale"
        ext = percorso_file(self.dir_file, url, mime).suffix
        candidati = (percorso_file(self.dir_file, url, mime),
                     self.dir_file / host / (hashlib.md5(url.encode()).hexdigest()[:16] + ext))
        for dest in candidati:
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists():
                    if dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == sha:
                        return self._rel(dest), sha  # già salvato, identico
                    dest = libero(dest)
                dest.write_bytes(corpo)
                return self._rel(dest), sha
            except OSError:
                continue
        return None, sha

    def salva_screenshot(self, png: bytes, etichetta: str) -> str:
        self._n_shot += 1
        dest = self.dir_shot / f"{self._n_shot:04d}_{datetime.now():%H%M%S}_{etichetta}.png"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(png)
        return self._rel(dest)

    def elenco(self) -> dict[str, list[Path]]:
        def lista(d: Path) -> list[Path]:
            return sorted(p for p in d.rglob("*") if p.is_file()) if d.exists() else []
        return {"file": lista(self.dir_file), "screenshot": lista(self.dir_shot), "download": lista(self.dir_down)}

    def ha_contenuto(self) -> bool:
        return any(self.elenco().values())

    def dimensione(self) -> int:
        return sum(p.stat().st_size for v in self.elenco().values() for p in v)

    def elimina(self, percorsi: list[Path]) -> None:
        radici = {self.dir_file, self.dir_shot, self.dir_down}
        for p in percorsi:
            try:
                p.unlink()
            except OSError:
                continue
            for padre in p.parents:  # toglie le cartelle rimaste vuote
                if padre in radici or padre == self.cartella:
                    break
                try:
                    padre.rmdir()
                except OSError:
                    break

    def esporta(self, percorsi: list[Path], destinazione: Path, come_zip: bool) -> Path:
        destinazione = Path(destinazione)
        if come_zip:
            out = libero(destinazione / f"{self.nome}.zip")
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
                for p in percorsi:
                    z.write(p, p.relative_to(self.cartella).as_posix())
        else:
            out = libero(destinazione / self.nome, cartella=True)
            for p in percorsi:
                t = out / p.relative_to(self.cartella)
                t.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, t)
        return out

    def promuovi(self, radice: Path, nome: str) -> "Progetto":
        """Trasforma una sessione temporanea in un progetto con nome."""
        nome = pulisci_nome(nome)
        if not nome:
            raise ValueError("Nome non valido")
        dest = libero(Path(radice) / DIR_PROGETTI / nome, cartella=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(self.cartella), str(dest))
        return Progetto(dest)


def crea_progetto(radice: Path, nome: str) -> Progetto:
    nome = pulisci_nome(nome)
    if not nome:
        raise ValueError("Nome non valido")
    dest = libero(Path(radice) / DIR_PROGETTI / nome, cartella=True)
    return Progetto(dest)


def crea_temporaneo(radice: Path) -> Progetto:
    nome = datetime.now().strftime("Sessione %Y-%m-%d %H.%M.%S")
    return Progetto(libero(Path(radice) / DIR_TEMP / nome, cartella=True), temporaneo=True)


def elenco_progetti(radice: Path) -> list[Progetto]:
    base = Path(radice) / DIR_PROGETTI
    if not base.exists():
        return []
    cartelle = [d for d in base.iterdir() if d.is_dir()]
    cartelle.sort(key=lambda d: d.stat().st_mtime, reverse=True)
    return [Progetto(d) for d in cartelle]


def elimina_progetto(p: Progetto) -> None:
    shutil.rmtree(p.cartella, ignore_errors=True)


def pulisci_temporanei(radice: Path) -> None:
    shutil.rmtree(Path(radice) / DIR_TEMP, ignore_errors=True)
