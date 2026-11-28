"""Genera regole/lessico_accenti_stimato.yaml: livello "stimato" (espeak-ng),
ultimo ripiego dopo il lessico verificato a mano e le desinenze di Canepari.

Vocabolario del corpus pilota (corpus/poesie_pilota.jsonl). Esclusi: i
monosillabi (la loro accentabilità resta la domanda §A.2, non un fatto
lessicale da stimare), le parole già coperte dal lessico verificato o da
una desinenza nota (quei livelli hanno priorità e restano più affidabili).

Metodo: dalla trascrizione IPA di espeak-ng si contano solo le sillabe che
seguono quella tonica, combinate col conteggio del sillabatore. Se l'indice
risultante non è valido, la parola viene scartata, non forzata.

Uno script una tantum: non fa parte di metrica/ (nessun codice a runtime
lo richiama).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _ipa import indice_tonico, sillabe_dopo_accento, trascrivi_ipa_batch  # noqa: E402
from metrica.desinenze import trova_regola  # noqa: E402
from metrica.regole import carica_desinenze_canepari, carica_lessico_accenti  # noqa: E402
from metrica.scansione import in_sospeso, tokenizza  # noqa: E402
from metrica.sillabazione import sillaba  # noqa: E402

LOTTO = 2000  # invocazioni di espeak-ng a blocchi, per non superare limiti di riga di comando


def vocabolario_corpus(percorso_jsonl: str) -> set[str]:
    """Raccoglie l'insieme di tutte le parole distinte che compaiono nel
    corpus (una sola volta ciascuna, senza distinguere maiuscole e
    minuscole)."""
    parole = set()
    with open(percorso_jsonl, encoding="utf-8") as f:
        for riga in f:
            poesia = json.loads(riga)
            for verso in poesia.get("versi", []):
                for w in tokenizza(verso["testo"]):
                    if not in_sospeso(w):  # sigle e simboli (2026-10-09)
                        parole.add(w.lower())
    return parole


def main() -> None:
    """Genera il file regole/lessico_accenti_stimato.yaml.

    Passo per passo:
    1. Si raccoglie il vocabolario di tutto il corpus pilota.
    2. Si scartano subito le parole che non serve stimare: quelle con
       un'elisione già scritta (apostrofo), i monosillabi (questione
       ancora aperta, non compito di questo script) e quelle già coperte
       da un livello più affidabile (lessico verificato o desinenza nota).
    3. Le parole rimaste vengono mandate a espeak-ng a blocchi (non tutte
       insieme, per non superare i limiti del programma), e per ciascuna
       si ricava, come negli altri script, la posizione della sillaba
       tonica secondo la nostra numerazione. Le parole per cui il calcolo
       non dà un risultato valido vengono scartate, non salvate a caso.
    4. Il risultato viene scritto nel file YAML finale.
    """
    lessico_verificato = carica_lessico_accenti()
    desinenze = carica_desinenze_canepari()

    vocabolario = vocabolario_corpus(str(RADICE / "corpus" / "poesie_pilota.jsonl"))

    da_stimare = []
    for parola in sorted(vocabolario):
        if "'" in parola:
            continue  # composti con elisione: gestiti a mano se serve, non qui
        r = sillaba(parola, lessico_verificato, desinenze)
        if len(r.sillabe) <= 1:
            continue  # monosillabi: regolati da metrica/accento_frase.py
        if r.fonte_accento is not None:
            continue  # già coperta da un livello con priorità più alta
        da_stimare.append(parola)

    print(f"Parole da stimare: {len(da_stimare)} (su {len(vocabolario)} nel vocabolario)")

    voci: dict[str, int] = {}
    scartate = 0
    # Si procede a blocchi di LOTTO parole per volta: espeak-ng non
    # gestirebbe bene un'unica richiesta con tutto il vocabolario insieme.
    for inizio in range(0, len(da_stimare), LOTTO):
        blocco = da_stimare[inizio : inizio + LOTTO]
        trascrizioni = trascrivi_ipa_batch(blocco)
        for parola, ipa in zip(blocco, trascrizioni):
            r = sillaba(parola)
            n = len(r.sillabe)
            dopo = sillabe_dopo_accento(ipa)
            if dopo is None:
                scartate += 1
                continue
            indice = indice_tonico(n, dopo)
            if indice is None:
                scartate += 1
                continue
            voci[parola] = indice
        print(f"  ... {min(inizio + LOTTO, len(da_stimare))}/{len(da_stimare)}")

    righe = [
        "# Livello \"stimato\": ultimo ripiego dopo il lessico verificato a mano,",
        "# PhonItalia e le desinenze di Canepari. Generato con espeak-ng",
        "# (licenza GPL-3, eseguito offline, mai a runtime del pacchetto metrica).",
        "# Non conta come \"clausola verificata\".",
        "#",
        "# Limite noto: sugli omografi accentuali italiani (es. \"ancora\" / \"àncora\")",
        "# espeak-ng seleziona una sola lettura senza segnalare l'ambiguità.",
        "#",
        "# \"voci\" è una mappa piatta parola -> indice della sillaba tonica.",
        'versione: "2026-09-02"',
        'fonte: "espeak-ng, vocabolario di corpus/poesie_pilota.jsonl"',
        "voci:",
    ]
    for parola in sorted(voci):
        righe.append(f'  "{parola}": {voci[parola]}')
    righe.append("")

    percorso = RADICE / "regole" / "lessico_accenti_stimato.yaml"
    percorso.write_text("\n".join(righe), encoding="utf-8")

    print(f"Scritte {len(voci)} voci in {percorso}")
    print(f"Scartate {scartate} (indice non valido o nessun accento marcato)")


if __name__ == "__main__":
    main()
