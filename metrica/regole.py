"""Caricamento delle regole metriche e dei lessici di accenti da file YAML.

Ogni regola prosodica o metrica vive nei file ``regole/*.yaml`` anziché essere
cablata nel codice. Ad ogni caricamento viene calcolata l'impronta SHA-256 del
contenuto grezzo del file, allegata a ogni risultato di scansione per garantire
la piena riproducibilità filologica dell'analisi.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import yaml

RADICE_PROGETTO = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class RegoleMetriche:
    """Il contenuto di un file di regole già caricato.

    - dati: il contenuto del file, già trasformato in una struttura che il
      programma può interrogare (l'equivalente dell'aprire il file e
      leggerne l'indice).
    - hash: il codice identificativo del contenuto esatto del file (vedi
      sopra).
    - percorso: dove si trova il file sul disco, per riferimento.
    """

    dati: dict
    hash: str
    percorso: Path


def _hash_file(percorso: Path) -> str:
    """Calcola il codice identificativo (hash) del contenuto grezzo di un
    file: basta cambiare un solo carattere nel file perché il codice
    risultante cambi completamente."""
    contenuto = percorso.read_bytes()
    return "sha256:" + hashlib.sha256(contenuto).hexdigest()


# File già letti in questa esecuzione, per percorso e impronta del
# contenuto: il lessico PhonItalia, con tutte le parole (2026-10-07), ha
# quasi 90.000 voci e richiede qualche secondo a ogni lettura. Un file
# cambiato ha un'impronta diversa e si rilegge, quindi il risultato non
# dipende mai dalla copia in memoria. Chi usa i dati non li modifica.
_GIA_LETTI: dict[tuple[Path, str], dict] = {}


def _risolvi_percorso(percorso: str | Path) -> Path:
    p = Path(percorso)
    if p.exists() or p.is_absolute():
        return p
    candidato = RADICE_PROGETTO / p
    return candidato if candidato.exists() else p


def _carica_yaml(percorso: str | Path) -> RegoleMetriche:
    """Legge un file di regole in formato YAML e restituisce sia il suo
    contenuto sia il suo codice identificativo SHA-256."""
    percorso_originale = Path(percorso)
    percorso_risolto = _risolvi_percorso(percorso)
    if not percorso_risolto.exists():
        raise FileNotFoundError(f"file di regole non trovato: {percorso_originale}")
    impronta = _hash_file(percorso_risolto)
    chiave = (percorso_risolto.resolve(), impronta)
    if chiave not in _GIA_LETTI:
        _GIA_LETTI[chiave] = yaml.safe_load(percorso_risolto.read_text(encoding="utf-8"))
    return RegoleMetriche(dati=_GIA_LETTI[chiave], hash=impronta, percorso=percorso_risolto)


def carica_regole(percorso: str | Path = "regole/scansione.yaml") -> RegoleMetriche:
    """Carica le regole generali di scansione (sinalefe, notazione ritmica,
    parole senza accento strutturale, eccetera)."""
    return _carica_yaml(percorso)


def carica_lessico_accenti(percorso: str | Path = "regole/lessico_accenti.yaml") -> RegoleMetriche:
    """Carica il lessico "verificato": parole controllate a mano, con
    indicazione certa di dove cade il loro accento tonico."""
    return _carica_yaml(percorso)


def carica_desinenze_canepari(percorso: str | Path = "regole/desinenze_canepari.yaml") -> RegoleMetriche:
    """Carica le regole di desinenza (Canepari): permettono di dedurre
    l'accento di una parola dalla sua terminazione, quando la parola in sé
    non è nel lessico verificato."""
    return _carica_yaml(percorso)


def carica_lessico_stimato(percorso: str | Path = "regole/lessico_accenti_stimato.yaml") -> RegoleMetriche:
    """Carica il lessico "stimato": accenti calcolati automaticamente da un
    programma esterno (espeak-ng), usato solo come ultimo ripiego quando
    non c'è nient'altro di più affidabile."""
    return _carica_yaml(percorso)


def carica_lessico_phonitalia(percorso: str | Path = "regole/lessico_phonitalia.yaml") -> RegoleMetriche:
    """Carica il lessico da PhonItalia: un dizionario fonologico aperto
    (vedi scripts/genera_lessico_phonitalia.py), più autorevole di una
    stima automatica ma non verificato dal progetto stesso — un livello
    intermedio fra il lessico verificato a mano e le desinenze di
    Canepari."""
    return _carica_yaml(percorso)
