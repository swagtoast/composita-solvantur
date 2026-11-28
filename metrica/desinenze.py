"""Applicazione delle regole di desinenza (Canepari, §1.12) a una parola.

Trova la desinenza nota più lunga che corrisponde alla fine della parola
e restituisce la distanza dell'accento dalla fine, da cui l'indice
tonico si ricava combinandola col conteggio sillabico del nostro
sillabatore (stesso principio usato per il livello "stimato").

Nota per chi non programma: una "desinenza" è la parte finale di una
parola (es. "-zione", "-issimo"). Molte desinenze italiane portano sempre
l'accento nello stesso punto, a prescindere dalla parola specifica (tutte
le parole che finiscono in "-zione" sono accentate sulla "o": azio-NE).
Questo file usa un elenco di desinenze note (preparato altrove a partire
dal lavoro di Canepari) per dedurre l'accento di parole che non compaiono
nel lessico verificato a mano.
"""

from __future__ import annotations


def trova_regola(parola: str, desinenze) -> dict | None:
    """Cerca, fra le desinenze note, quella più lunga con cui finisce la
    parola data (es. per "istruzione" si preferisce "-zione" a un'eventuale
    desinenza più corta come "-one", perché più specifica). Restituisce i
    dati di quella regola, oppure None se nessuna desinenza corrisponde."""
    parola_lower = parola.lower()
    regole = desinenze.dati.get("regole", {})
    migliore = None
    for desinenza, dati in regole.items():
        if parola_lower.endswith(desinenza) and len(parola_lower) > len(desinenza):
            if migliore is None or len(desinenza) > len(migliore[0]):
                migliore = (desinenza, dati)
    return migliore[1] if migliore else None


def indice_tonico_da_desinenza(n_sillabe: int, distanza_da_fine: int) -> int | None:
    """Converte "l'accento cade a N sillabe dalla fine" (dato dalla regola
    di desinenza) in "l'accento cade sulla sillaba numero X", usando il
    numero totale di sillabe della parola. Se il numero che ne risulta non
    è una sillaba valida della parola, restituisce None invece di un
    valore inventato."""
    indice = n_sillabe - 1 - distanza_da_fine
    if 0 <= indice < n_sillabe:
        return indice
    return None
