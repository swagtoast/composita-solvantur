"""Demo interattiva: "poeta, titolo" -> ricerca nel corpus pilota -> scansione.

Uso:
    python3 scripts/demo.py                                  # chiede la query
    python3 scripts/demo.py alfonso gatto, il pacchetto di nazionali
    python3 scripts/demo.py ungaretti                        # senza virgola:
                                                     cerca in poeta O titolo
    python3 scripts/demo.py --corpus corpus/poesie.jsonl ...  # corpus intero
                                                     (include i poeti dialettali
                                                     esclusi dal pilota)

Non serve mettere fra virgolette poeta/titolo: tutto quello che scrivi dopo
il nome dello script viene unito in una sola query. La virgola separa
poeta e titolo; senza virgola, il testo viene cercato in entrambi i campi.

Non fa parte di metrica/ (non è un sottocomando stabile, solo uno strumento
di dimostrazione): riusa metrica.cli.trova_poesie/analizza_poesia,
la stessa logica di "python -m metrica mostra-poesia".
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from metrica.cli import analizza_poesia, analizza_query, trova_poesie  # noqa: E402
from metrica.ipotesi import carica_frequenze  # noqa: E402
from metrica.peritesto import carica_peritesto  # noqa: E402
from metrica.regole import (  # noqa: E402
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)

CORPUS_DEFAULT = "corpus/poesie_pilota.jsonl"


def _carica_facoltativo(carica, percorso):
    """Prova a caricare un file di regole facoltativo (desinenze, lessico
    stimato, PhonItalia, peritesto): se il file non esiste ancora, la demo funziona
    comunque, semplicemente senza quel livello di informazione."""
    try:
        return carica(percorso)
    except FileNotFoundError:
        return None


def main() -> None:
    """Punto di ingresso della demo: chiede (o legge dagli argomenti) un
    poeta e/o un titolo, cerca la poesia corrispondente nel corpus e ne
    stampa la scansione completa. Se la ricerca trova più poesie, le
    elenca e chiede quale mostrare."""
    parser = argparse.ArgumentParser(description="Demo: cerca ed analizza una poesia del corpus.")
    parser.add_argument(
        "query", nargs="*", help="'poeta, titolo' (anche parziali, senza virgolette)"
    )
    parser.add_argument("--corpus", default=CORPUS_DEFAULT)
    args = parser.parse_args()

    print("Demo — analisi metrica automatica")
    print(f"(corpus: {args.corpus})\n")

    testo = " ".join(args.query).strip()
    if not testo:
        testo = input("Poeta, titolo (anche parziali; solo uno dei due se preferisci): ").strip()

    poeta, titolo, libero = analizza_query(testo)
    if not poeta and not titolo and not libero:
        print("Serve almeno un poeta o un titolo (anche parziali).")
        return

    regole = carica_regole()
    lessico = carica_lessico_accenti()
    desinenze = _carica_facoltativo(carica_desinenze_canepari, "regole/desinenze_canepari.yaml")
    stimato = _carica_facoltativo(carica_lessico_stimato, "regole/lessico_accenti_stimato.yaml")
    phonitalia = _carica_facoltativo(carica_lessico_phonitalia, "regole/lessico_phonitalia.yaml")
    peritesto = _carica_facoltativo(carica_peritesto, "regole/peritesto_corpus.yaml")
    frequenze = _carica_facoltativo(carica_frequenze, "regole/frequenze_ipotesi.yaml")

    risultati = trova_poesie(args.corpus, poeta=poeta, titolo=titolo, libero=libero)

    if not risultati:
        print(f"\nNessuna poesia trovata per {testo!r}.")
        return

    if len(risultati) > 1:
        print(f"\nTrovate {len(risultati)} poesie:\n")
        for i, p in enumerate(risultati, 1):
            print(f"  {i:2d}. {p['poeta']} — {p['titolo']}")
        scelta = input("\nQuale? (numero): ").strip()
        try:
            poesia = risultati[int(scelta) - 1]
        except (ValueError, IndexError):
            print("Scelta non valida.")
            return
    else:
        poesia = risultati[0]

    print()
    analizza_poesia(poesia, regole, lessico, desinenze, stimato, phonitalia, peritesto, frequenze)


if __name__ == "__main__":
    main()
