"""Cattura di tutto ciò che la pagina carica, tramite il protocollo DevTools (CDP)
esposto dal Chromium di QtWebEngine su una porta locale (127.0.0.1)."""
from __future__ import annotations

import base64
import json
from urllib.parse import urlparse

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtNetwork import (QAbstractSocket, QNetworkAccessManager, QNetworkProxy,
                               QNetworkReply, QNetworkRequest)
from PySide6.QtWebSockets import QWebSocket

from .progetto import Progetto

# Registra i click della pagina (solo posizione, tag e testo breve: mai i dati dei form).
CLICK_JS = """(()=>{if(window.__awHook)return;window.__awHook=true;
addEventListener('click',e=>{try{const t=e.target;
window.__awClick(JSON.stringify({x:e.clientX,y:e.clientY,tag:t.tagName,
testo:(t.innerText||t.alt||t.title||'').trim().slice(0,60),
href:((t.closest&&t.closest('a'))||{}).href||''}))}catch(_){}},true);})();"""

OPZIONI = {"salva_file": True, "shot_carica": False, "shot_click": False, "max_mb": 50}


def _nome_breve(url: str) -> str:
    u = urlparse(url)
    ultimo = u.path.rstrip("/").split("/")[-1]
    return f"{u.netloc}/{ultimo}" if ultimo else f"{u.netloc}/"


class Cattura(QObject):
    evento = Signal(dict)          # nuova riga di registro
    stato_cambiato = Signal(str)   # "fermo" | "rec" | "pausa"
    conteggi = Signal(int, int)    # risorse salvate, screenshot

    def __init__(self, porta: int, parent=None):
        super().__init__(parent)
        self.porta = porta
        self.progetto: Progetto | None = None
        self.stato = "fermo"
        self.opz = dict(OPZIONI)
        self.n_risorse = 0
        self.n_shot = 0
        self._id = 0
        self._cb: dict = {}
        self._req: dict = {}
        self._nam = QNetworkAccessManager(self)
        self._nam.setProxy(QNetworkProxy(QNetworkProxy.ProxyType.NoProxy))
        self._ws = QWebSocket()
        self._ws.connected.connect(self._connesso)
        self._ws.disconnected.connect(self._disconnesso)
        self._ws.textMessageReceived.connect(self._messaggio)

    # ---------- collegamento ----------
    def collega(self) -> None:
        if self._ws.state() != QAbstractSocket.SocketState.UnconnectedState:
            return
        # Richiesta asincrona: il server DevTools ha bisogno del thread principale libero.
        r = self._nam.get(QNetworkRequest(QUrl(f"http://127.0.0.1:{self.porta}/json/list")))
        r.finished.connect(lambda: self._lista_pronta(r))

    def _lista_pronta(self, r: QNetworkReply) -> None:
        dati = bytes(r.readAll())
        errore = r.error()
        r.deleteLater()
        try:
            if errore != QNetworkReply.NetworkError.NoError:
                raise ValueError
            pagine = [t for t in json.loads(dati.decode("utf-8"))
                      if t.get("type") == "page" and "devtools" not in t.get("url", "")]
            self._ws.open(QUrl(pagine[0]["webSocketDebuggerUrl"]))
        except Exception:
            QTimer.singleShot(1000, self.collega)

    def _connesso(self) -> None:
        self._cmd("Network.enable")
        self._cmd("Page.enable")
        self._cmd("Log.enable")
        self._cmd("Runtime.enable")
        self._cmd("Runtime.addBinding", {"name": "__awClick"})
        self._cmd("Page.addScriptToEvaluateOnNewDocument", {"source": CLICK_JS})
        self._cmd("Runtime.evaluate", {"expression": CLICK_JS})
        self._cmd("Target.setAutoAttach", {"autoAttach": True, "waitForDebuggerOnStart": False, "flatten": True})

    def _disconnesso(self) -> None:
        self._req.clear()
        QTimer.singleShot(1000, self.collega)

    def _cmd(self, metodo: str, params: dict | None = None, sessione: str | None = None, cb=None) -> None:
        self._id += 1
        msg = {"id": self._id, "method": metodo, "params": params or {}}
        if sessione:
            msg["sessionId"] = sessione
        if cb:
            self._cb[self._id] = cb
        self._ws.sendTextMessage(json.dumps(msg))

    def _messaggio(self, testo: str) -> None:
        try:
            d = json.loads(testo)
        except ValueError:
            return
        if "id" in d:
            cb = self._cb.pop(d["id"], None)
            if cb:
                cb(d.get("result"), d.get("error"))
            return
        try:
            self._evento(d.get("method", ""), d.get("params", {}), d.get("sessionId"))
        except Exception as e:  # un evento strano non deve mai bloccare la cattura
            print("Errore cattura:", e)

    # ---------- controlli ----------
    def avvia(self, progetto: Progetto, opz: dict | None = None) -> None:
        self.progetto = progetto
        if opz:
            self.opz.update(opz)
        self.n_risorse = self.n_shot = 0
        self._imposta("rec")
        self._log("controllo", "Registrazione avviata")
        self.conteggi.emit(0, 0)

    def pausa(self) -> None:
        if self.stato == "rec":
            self._log("controllo", "In pausa")
            self._imposta("pausa")

    def riprendi(self) -> None:
        if self.stato == "pausa":
            self._imposta("rec")
            self._log("controllo", "Ripresa")

    def ferma(self) -> None:
        if self.stato != "fermo":
            if self.stato == "pausa":
                self.stato = "rec"
            self._log("controllo", "Registrazione ferma")
            self._imposta("fermo")

    def _imposta(self, s: str) -> None:
        self.stato = s
        self.stato_cambiato.emit(s)

    def _log(self, tipo: str, testo: str, prog: Progetto | None = None, **extra) -> None:
        prog = prog or self.progetto
        if prog:
            self.evento.emit(prog.scrivi(tipo, testo, **extra))

    def registra_download(self, prog: Progetto, nome: str, url: str, rel: str) -> None:
        if self.stato == "rec":
            self._log("download", f"Scaricato {nome}", prog, url=url, file=rel)

    # ---------- eventi del browser ----------
    def _evento(self, m: str, p: dict, sid: str | None) -> None:
        if m == "Target.attachedToTarget":
            figlio = p["sessionId"]
            self._cmd("Network.enable", None, figlio)
            self._cmd("Target.setAutoAttach", {"autoAttach": True, "waitForDebuggerOnStart": False, "flatten": True}, figlio)
            self._cmd("Runtime.runIfWaitingForDebugger", None, figlio)
            return
        if self.stato != "rec" and m not in ("Network.loadingFinished", "Network.loadingFailed"):
            return

        if m == "Network.requestWillBeSent":
            url = p["request"]["url"]
            if not url.startswith(("http://", "https://")):
                return
            if p.get("redirectResponse"):
                rr = p["redirectResponse"]
                self._log("redirect", f"{rr['status']} → {_nome_breve(url)}", url=url, stato=rr["status"])
            self._req[(sid, p["requestId"])] = {
                "url": url, "metodo": p["request"]["method"], "tipo": p.get("type", "Other"),
                "rec": self.stato == "rec", "prog": self.progetto, "stato": 0, "mime": "",
            }
        elif m == "Network.responseReceived":
            r = self._req.get((sid, p["requestId"]))
            if r:
                r["stato"] = p["response"]["status"]
                r["mime"] = p["response"].get("mimeType", "")
        elif m == "Network.loadingFinished":
            r = self._req.pop((sid, p["requestId"]), None)
            if r and r["rec"]:
                self._risorsa_finita(sid, p["requestId"], r, int(p.get("encodedDataLength", 0)))
        elif m == "Network.loadingFailed":
            r = self._req.pop((sid, p["requestId"]), None)
            if r and r["rec"] and not p.get("canceled"):
                self._log("errore", f"{r['metodo']} {_nome_breve(r['url'])}: {p.get('errorText', 'errore')}",
                          r["prog"], url=r["url"])
        elif m == "Network.webSocketCreated":
            self._log("websocket", f"WebSocket {p['url']}", url=p["url"])
        elif m == "Page.frameNavigated" and sid is None:
            fr = p["frame"]
            if "parentId" not in fr and fr["url"].startswith(("http://", "https://")):
                self._log("navigazione", f"Apre {fr['url']}", url=fr["url"])
        elif m == "Page.loadEventFired" and sid is None:
            self._log("pagina", "Pagina caricata")
            if self.opz["shot_carica"]:
                QTimer.singleShot(400, lambda: self._scatta("caricata"))
        elif m == "Runtime.bindingCalled" and p.get("name") == "__awClick":
            try:
                c = json.loads(p["payload"])
            except ValueError:
                return
            cosa = f"{c.get('tag', '?').lower()} “{c['testo']}”" if c.get("testo") else c.get("tag", "?").lower()
            self._log("click", f"Click su {cosa}", x=c.get("x"), y=c.get("y"), url=c.get("href") or None)
            if self.opz["shot_click"]:
                QTimer.singleShot(300, lambda: self._scatta("click"))
        elif m == "Runtime.exceptionThrown":
            d = p.get("exceptionDetails", {})
            desc = (d.get("exception", {}) or {}).get("description") or d.get("text", "errore")
            self._log("errore JS", desc.splitlines()[0][:200])
        elif m == "Log.entryAdded":
            e = p.get("entry", {})
            if e.get("level") == "error":
                self._log("errore", f"{e.get('source', '')}: {e.get('text', '')}"[:220], url=e.get("url"))

    def _risorsa_finita(self, sid, rid, r: dict, dimensione: int) -> None:
        prog: Progetto = r["prog"]

        def scrivi(rel=None, sha=None, nota="", dim=None):
            dim = dimensione if dim is None else dim
            self.n_risorse += 1
            testo = f"{r['metodo']} {r['stato']} {_nome_breve(r['url'])}"
            self._log("risorsa", testo + nota, prog, url=r["url"], stato=r["stato"], peso=dim,
                      mime=r["mime"], file=rel, sha256=sha, risorsa=r["tipo"])
            self.conteggi.emit(self.n_risorse, self.n_shot)

        if not self.opz["salva_file"] or r["stato"] in (204, 304) or r["metodo"] == "HEAD":
            scrivi()
            return

        def corpo_pronto(res, err):
            if not res:
                scrivi(nota=" – corpo non disponibile")
                return
            raw = res.get("body", "")
            dati = base64.b64decode(raw) if res.get("base64Encoded") else raw.encode("utf-8")
            if len(dati) > self.opz["max_mb"] * 1024 * 1024:
                scrivi(nota=" – troppo grande, non salvato")
                return
            rel, sha = prog.salva_file(r["url"], dati, r["mime"])
            scrivi(rel, sha, dim=len(dati))

        self._cmd("Network.getResponseBody", {"requestId": rid}, sid, corpo_pronto)

    def _scatta(self, etichetta: str) -> None:
        prog = self.progetto
        if self.stato != "rec" or not prog:
            return

        def fatto(res, err):
            if not res:
                return
            rel = prog.salva_screenshot(base64.b64decode(res["data"]), etichetta)
            self.n_shot += 1
            self._log("screenshot", f"Schermata ({etichetta})", prog, file=rel)
            self.conteggi.emit(self.n_risorse, self.n_shot)

        self._cmd("Page.captureScreenshot", {"format": "png"}, None, fatto)
