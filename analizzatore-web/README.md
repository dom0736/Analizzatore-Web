# Analizzatore Web

Un browser che registra tutto ciò che una pagina carica: pagine, file, click, errori, download e, a scelta, le schermate.
Tutto finisce in una cartella per progetto, senza file sparsi.

## Provarlo
```
pip install -r requirements.txt
python main.py
```

## Creare l'exe
Carica la cartella su GitHub: l'azione **Build Windows** crea `AnalizzatoreWeb-windows.zip`
(in *Actions → Artifacts*, oppure nelle *Releases* se pubblichi un tag come `v1.0.0`).
Se nella cartella c'è `icona.ico`, viene usata come icona.

## Cartelle
```
Documenti/Analizzatore Web/
  Progetti/<nome>/
    registro.jsonl      tutto quello che è successo
    file/<sito>/...     i file caricati dalla pagina
    screenshot/         le schermate (se attive)
    download/           i file scaricati dal browser
  Temporanei/           sessioni senza nome (si cancellano alla chiusura)
```
Le impostazioni sono nel registro di Windows, non in file.

## Note
- Il browser è Chromium (Qt WebEngine). La cattura usa il suo protocollo DevTools su una porta locale casuale (solo 127.0.0.1).
- Non registra password né dati dei moduli: solo indirizzi, risposte del server, click (posizione e testo breve) ed errori.
- I file salvati possono contenere dati personali: attenzione prima di condividerli.
