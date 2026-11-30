"""Calcola le frequenze di un corpus di riferimento scelto dallo studioso: la
misura del caso per la graduatoria delle ipotesi (`metrica/ipotesi.py`,
`metrica/corpus_di_riferimento.py`).

Il corpus è un foglio .xlsx o .csv con le colonne del corpus di studio
(autore, raccolta, componimento, testo; facoltativa «anno»), o un .jsonl.
Modello: `corpus/modello_corpus_di_riferimento.xlsx`. Il risultato è un file
.yaml di soli conteggi, da passare al programma (`--corpus-di-riferimento`)
o alla pagina HTML («Carica corpus di riferimento…»).

Uso:
    python3 scripts/calcola_corpus_di_riferimento.py mio_corpus_di_riferimento.xlsx
    python3 scripts/calcola_corpus_di_riferimento.py mio_corpus_di_riferimento.xlsx --uscita mio_corpus_di_riferimento.yaml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))

from metrica.peritesto import carica_peritesto  # noqa: E402
from metrica.regole import (  # noqa: E402
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.corpus_di_riferimento import CalcoloCorpusDiRiferimento, leggi_corpus_di_riferimento_da_percorso, testo_yaml  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Calcolo delle frequenze di un corpus di riferimento (.xlsx, .csv o .jsonl).")
    parser.add_argument("corpus", help="foglio .xlsx/.csv o file .jsonl del corpus di riferimento")
    parser.add_argument("--uscita", default=None, help="file .yaml da scrivere (di solito NOME_corpus_di_riferimento.yaml)")
    args = parser.parse_args(argv)
    corpus = Path(args.corpus).expanduser()
    if not corpus.exists():
        sys.exit(f"Non trovo il file {corpus}.")
    uscita = Path(args.uscita) if args.uscita else corpus.with_name(corpus.stem + "_corpus_di_riferimento.yaml")
    livelli = (
        carica_regole(RADICE / "regole" / "scansione.yaml"),
        carica_lessico_accenti(RADICE / "regole" / "lessico_accenti.yaml"),
        carica_desinenze_canepari(RADICE / "regole" / "desinenze_canepari.yaml"),
        carica_lessico_stimato(RADICE / "regole" / "lessico_accenti_stimato.yaml"),
        carica_lessico_phonitalia(RADICE / "regole" / "lessico_phonitalia.yaml"),
    )
    # Il peritesto (date in calce, numeri di sezione, prosa) è segnato per le
    # poesie dell'antologia (per id): sulle poesie di un foglio non tocca niente.
    peritesto = carica_peritesto(RADICE / "regole" / "peritesto_corpus.yaml")
    poesie, avvisi = leggi_corpus_di_riferimento_da_percorso(corpus)
    for avviso in avvisi:
        print("avviso:", avviso)
    if not poesie:
        sys.exit("Nessuna poesia da leggere: il corpus di riferimento non è stato calcolato.")
    calcolo = CalcoloCorpusDiRiferimento(poesie, livelli, peritesto, corpus.name)
    while not calcolo.passo(50):
        print(f"  {calcolo.fatte}/{len(poesie)} poesie, {calcolo.n} versi", end="\r", flush=True)
    dati = calcolo.risultato()
    if not dati["n_versi"]:
        sys.exit("Nessun verso valutabile: il corpus di riferimento non è stato calcolato.")
    uscita.write_text(testo_yaml(dati), encoding="utf-8")
    print(f"{uscita}: {dati['n_versi']} versi, {len(dati['versi'])} profili")


if __name__ == "__main__":
    main()
