"""Il peritesto del corpus: righe, o parti di riga, estranee al computo metrico.

Date in calce, numeri di sezione, dediche, epigrafi e prose inserite nei
componimenti sono elementi peritestuali o prosastici privi di pertinenza
versificatoria (Menichetti, Metrica italiana, 1993, pp. 1, 5) e vengono
esclusi dalla scansione tramite l'elenco dichiarativo `regole/peritesto_corpus.yaml`.
"""

from __future__ import annotations

from collections.abc import Iterator

from metrica.regole import RegoleMetriche, _carica_yaml


def carica_peritesto(percorso: str = "regole/peritesto_corpus.yaml") -> RegoleMetriche:
    """Carica l'elenco del peritesto, con la sua impronta."""
    return _carica_yaml(percorso)


def _indice(peritesto: RegoleMetriche | None) -> dict[tuple[str, int], list[str]]:
    if peritesto is None:
        return {}
    indice: dict[tuple[str, int], list[str]] = {}
    for voce in peritesto.dati.get("voci") or []:
        indice.setdefault((str(voce["poesia"]), int(voce["verso"])), []).append(voce["togli"])
    return indice


def testo_senza_peritesto(testo: str, da_togliere: list[str]) -> str:
    """Il testo del verso senza le parti di peritesto, che devono esserne
    l'inizio, la fine o il tutto. Una parte che non c'è è un errore: il
    corpus è cambiato e l'elenco va rivisto."""
    for parte in da_togliere:
        if testo.strip() == parte:
            testo = ""
        elif testo.startswith(parte):
            testo = testo[len(parte) :].lstrip()
        elif testo.rstrip().endswith(parte):
            testo = testo.rstrip()[: -len(parte)].rstrip()
        else:
            raise ValueError(f"peritesto non trovato nel verso: {parte!r} in {testo!r}")
    return testo


def versi_in_prosa(poesia: dict, peritesto: RegoleMetriche | None) -> frozenset[int]:
    """I numeri dei versi della poesia che sono prosa (sezione prosa
    dell'elenco, §C.12: «la prosa non è materia metrica», MI pp. 1, 5)."""
    if peritesto is None:
        return frozenset()
    numeri: set[int] = set()
    for voce in peritesto.dati.get("prosa") or []:
        if str(voce["poesia"]) == str(poesia.get("id")):
            numeri.update(int(n) for n in voce["versi"])
    return frozenset(numeri)


def versi_da_scandire(poesia: dict, peritesto: RegoleMetriche | None) -> Iterator[tuple[dict, str]]:
    """I versi della poesia da scandire, ciascuno col testo da scandire
    (senza il peritesto). I versi che sono solo peritesto non ci sono."""
    indice = _indice(peritesto)
    prosa = versi_in_prosa(poesia, peritesto)
    for verso in poesia.get("versi", []):
        if int(verso["n"]) in prosa:
            continue
        da_togliere = indice.get((str(poesia["id"]), int(verso["n"])))
        testo = testo_senza_peritesto(verso["testo"], da_togliere) if da_togliere else verso["testo"]
        if testo.strip():
            yield verso, testo
