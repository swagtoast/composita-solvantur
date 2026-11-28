# Composita solvantur

Strumento di analisi metrica assistita e di metricologia computazionale *corpus-based* a scala variabile (*close reading* e *scalable reading*) per la poesia italiana contemporanea, in omaggio a Franco Fortini (*Composita solvantur*, 1994) e fondato sul quadro teorico di Aldo Menichetti (*Metrica italiana*, Padova, Antenore, 1993).

## Uso rapido con doppio clic (Windows e macOS, senza terminale)

1. Apri con un **doppio clic** il file `Composita Solvantur.html` in qualsiasi browser moderno (Safari, Chrome, Edge, Firefox). Non serve installare Python, né usare il terminale, né inserire codici di accesso.
2. Scegli con un clic:
   - **Lettura ravvicinata** (*close reading*): scandisci un verso singolo o carica un corpus di studio `.xlsx` per sfogliarne i componimenti e le raccolte (con distinzione cromatica fra testo versale e apparato prosodico, clic diretto su ogni verso per esaminarne bivi, giunture e gradi dell'ictus, e dossier bibliografico puntuale delle regole e dei lessici applicati);
   - **Lettura a scala variabile** (*scalable & distant reading*): carica un corpus di studio `.xlsx`, scegli se utilizzare il corpus di studio stesso anche come corpus di riferimento oppure caricare un corpus di riferimento esterno (`.xlsx` o `.yaml`), avvia **Studia il corpus** ed esplora grafici interattivi, tabelle CSV per Excel, test di permutazione e albero dei componimenti con rimando diretto alla lettura ravvicinata.
3. I modelli pronti da compilare in Excel o LibreOffice sono scaricabili direttamente dai pulsanti in basso nell'applicazione oppure disponibili nella cartella `corpus/`:
   - `corpus/modello_corpus_di_studio.xlsx`: modello per il corpus poetico da studiare (`autore`, `raccolta`, `sezione`, `componimento`, `testo`, `anno`, `redazione`);
   - `corpus/modello_corpus_di_riferimento.xlsx`: modello per calcolare un proprio corpus di riferimento (sfondo statistico delle frequenze).

I testi caricati nell'interfaccia restano interamente nella memoria locale del browser e non vengono mai trasmessi in rete.

## Uso da terminale e sviluppo (opzionale)

Richiede Python 3.11+ e `PyYAML`:

```bash
pip install -e ".[dev]"
pytest
composita-solvantur --help   # oppure: python3 -m metrica --help
```

Per rigenerare il file singolo auto-contenuto `Composita Solvantur.html` dopo modifiche a regole o codice:

```bash
python3 scripts/costruisci_applicazione.py
```

## Riferimenti teorici e risorse linguistiche nel codice

- **Metrica e prosodia**: Aldo Menichetti, *Metrica italiana. Fondamenti metrici, prosodia, rima*, Padova, Antenore, 1993; Id., *Prima lezione di metrica*, Roma-Bari, Laterza, 2013; Paolo Giovannetti, Gianfranca Lavezzi, *La metrica italiana contemporanea*, Roma, Carocci, 2010.
- **Fonologia e pronuncia**: Luciano Canepari, *Manuale di pronuncia italiana*, Bologna, Zanichelli, 1999²; Id., *Dizionario di pronuncia italiana* (*DiPI*), Bologna, Zanichelli, 1999 (appendice § 1.12); Luca Serianni, *Grammatica italiana*, Torino, UTET, 1988, cap. I e VI.
- **Lessico fonologico aperto**: Goslin, Galluzzi, Romani, *PhonItalia: a phonological lexicon for Italian*, «Behavior Research Methods», 46, 2014, pp. 872–886 (licenza CC BY 4.0).
- **Inferenza statistica**: Sture Holm, *A Simple Sequentially Rejective Multiple Test Procedure*, «Scandinavian Journal of Statistics», 6, 1979, pp. 65–70; Belinda Phipson, Gordon K. Smyth, *Permutation P-values Should Never Be Zero*, «Statistical Applications in Genetics and Molecular Biology», 9, 2010.
