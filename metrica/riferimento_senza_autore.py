"""Ricalcolo dinamico del corpus di riferimento senza l'autore studiato.

Quando si valuta un corpus di studio rispetto a un corpus di riferimento
esterno che include anche testi dello stesso poeta studiato, questo modulo
sottrae dinamicamente i profili per poesia dell'autore studiato (senza
bisogno di rileggere i testi) così da evitare circolarità nella stima del
caso (Menichetti, Metrica italiana, 1993, p. 144).

Solo libreria standard: gira anche nella pagina HTML autonoma.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from metrica.regole import RADICE_PROGETTO, RegoleMetriche

PROFILI = "regole/corpus_di_riferimento/profili_per_poesia.json"


def _migliaia(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def carica_profili(percorso: str | Path = PROFILI) -> dict | None:
    """I profili per poesia del corpus di riferimento, o None se il file non c'è."""
    p = Path(percorso)
    if not p.exists() and not p.is_absolute():
        p = RADICE_PROGETTO / p
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def _ordinato(contatore: Counter) -> dict[str, int]:
    return dict(sorted(contatore.items(), key=lambda kv: (-kv[1], kv[0])))


# --- I nomi degli autori ---------------------------------------------------


def _parole(nome: str) -> list[str]:
    senza = "".join(c for c in unicodedata.normalize("NFD", nome) if unicodedata.category(c) != "Mn")
    return [p for p in re.split(r"[^a-z]+", senza.lower()) if p]


def _cognome_e_nomi(nome: str) -> tuple[str, frozenset[str]]:
    """«Sereni, Vittorio» e «VITTORIO SERENI» → ("sereni", {"vittorio"});
    «Sereni» → ("sereni", {})."""
    if "," in nome:
        prima, dopo = nome.split(",", 1)
        cognome = _parole(prima)
        return " ".join(cognome), frozenset(_parole(dopo))
    parole = _parole(nome)
    if not parole:
        return "", frozenset()
    return parole[-1], frozenset(parole[:-1])


def corrispondenza(autore: str, autori_del_riferimento: list[str]) -> tuple[str | None, list[str]]:
    """L'autore del corpus di riferimento che corrisponde con sicurezza a quello del
    foglio, e i candidati se la corrispondenza non è sicura. Sicura: stesso
    cognome e stessi nomi (o nomi assenti nel foglio), con un solo autore
    possibile. Il confronto non tiene conto di maiuscole, accenti, virgole e
    dell'ordine nome-cognome. Mai un'esclusione silenziosa: se non è
    sicura, si fa scegliere all'utente fra i candidati (stesso cognome)."""
    cognome, nomi = _cognome_e_nomi(autore)
    if not cognome:
        return None, []
    stessi_cognomi = []
    for altro in autori_del_riferimento:
        c, n = _cognome_e_nomi(altro)
        if c == cognome or set(_parole(altro)) == set(_parole(autore)):
            stessi_cognomi.append((altro, n))
    compatibili = [a for a, n in stessi_cognomi if not nomi or n == nomi or set(_parole(a)) == set(_parole(autore))]
    if len(compatibili) == 1:
        return compatibili[0], []
    return None, [a for a, _ in stessi_cognomi]


def autori_del_riferimento(profili: dict) -> list[tuple[str, int]]:
    """Gli autori del corpus pilota con il numero delle loro poesie, in
    ordine alfabetico."""
    conti = Counter(p["poeta"] for p in profili["poesie"])
    return sorted(conti.items())


def corrispondenze(autori_del_foglio: list[str], profili: dict) -> list[dict]:
    """Per ogni autore del foglio (nell'ordine del foglio, senza ripetizioni):
    {"autore", "nel corpus di riferimento" (o None), "candidati"}."""
    nel_riferimento = [a for a, _ in autori_del_riferimento(profili)]
    risultato = []
    for autore in dict.fromkeys(autori_del_foglio):
        sicuro, candidati = corrispondenza(autore, nel_riferimento)
        risultato.append({"autore": autore, "nel corpus di riferimento": sicuro, "candidati": candidati})
    return risultato


# --- Le frequenze senza qualcuno ------------------------------------------


def _nome_leggibile(poeta: str) -> str:
    """«VITTORIO SERENI» → «Vittorio Sereni»."""
    return " ".join(p.capitalize() for p in poeta.split())


def _etichetta_corpus(completo: RegoleMetriche) -> str:
    """Restituisce il nome leggibile del corpus di riferimento."""
    corpus = completo.dati.get("corpus")
    return str(corpus) if corpus else "corpus di riferimento"


def frequenze_senza(profili: dict, completo: RegoleMetriche, autori=(), poesie=()) -> RegoleMetriche:
    """Le frequenze del caso ricalcolate senza gli autori (come sono scritti
    nel corpus di riferimento) e senza le poesie (per id) indicati. Nessuna
    esclusione: il corpus di riferimento completo, così com'è. Il risultato ha il formato
    di regole/frequenze_ipotesi.yaml, con in più la sezione «corpus di riferimento» che lo
    descrive, e un'impronta calcolata sul suo contenuto."""
    autori = tuple(dict.fromkeys(autori))
    poesie = frozenset(poesie)
    if not autori and not poesie:
        return completo
    versi: Counter = Counter()
    lunghi = 0
    piedi_dei_lunghi: Counter = Counter()
    restano = 0
    escluse_per_autore: Counter = Counter()
    for p in profili["poesie"]:
        if p["poeta"] in autori or p["id"] in poesie:
            if p["poeta"] in autori:
                escluse_per_autore[p["poeta"]] += 1
            continue
        restano += 1
        versi.update(p["versi"])
        lunghi += p.get("versi_lunghi", 0)
        piedi_dei_lunghi.update(p.get("piedi_dei_lunghi", {}))
    n = sum(versi.values())
    dati = {k: v for k, v in completo.dati.items() if k not in ("n_versi", "versi", "versi_lunghi", "corpus di riferimento")}
    dati["n_versi"] = n
    dati["versi"] = _ordinato(versi)
    dati["versi_lunghi"] = dict(completo.dati.get("versi_lunghi") or {})
    dati["versi_lunghi"]["n_versi"] = lunghi
    dati["versi_lunghi"]["piedi"] = _ordinato(piedi_dei_lunghi)
    parti = []
    for a in autori:
        k = escluse_per_autore[a]
        parti.append(f"{_nome_leggibile(a)} ({k} {'poesia' if k == 1 else 'poesie'})")
    altre = len(poesie)
    if altre:
        parti.append(f"{altre} {'poesia scelta' if altre == 1 else 'poesie scelte'}")
    titolo_corpus = _etichetta_corpus(completo)
    dettagli = [f"{_migliaia(restano)} poesie", f"{_migliaia(n)} versi"]
    frase = f"Corpus di riferimento: {titolo_corpus} ({', '.join(dettagli)}), senza " + ", ".join(parti) + "."
    dati["corpus di riferimento"] = {
        "corpus di partenza": completo.dati.get("corpus"),
        "impronta del corpus di partenza": profili.get("impronta del corpus"),
        "impronta del corpus di riferimento completo": completo.hash,
        "autori esclusi": list(autori),
        "poesie escluse": sorted(poesie),
        "poesie": restano,
        "versi": n,
        "frase": frase,
    }
    impronta = "sha256:" + hashlib.sha256(json.dumps(dati, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    return RegoleMetriche(dati=dati, hash=impronta, percorso=Path(f"(corpus di riferimento senza {', '.join(autori) or 'poesie scelte'})"))


def frase_completo(completo: RegoleMetriche, profili: dict | None) -> str:
    """La frase del corpus di riferimento completo, con le poesie se i profili ci sono."""
    if completo is None:
        return "Corpus di riferimento non disponibile: caso non misurato."
    riferimento = completo.dati.get("corpus di riferimento") or {}
    if riferimento.get("frase"):
        return riferimento["frase"]
    titolo_corpus = _etichetta_corpus(completo)
    parti = []
    if profili is not None:
        parti.append(f"{_migliaia(len(profili['poesie']))} poesie")
    if completo.dati.get("n_versi"):
        parti.append(f"{_migliaia(completo.dati['n_versi'])} versi")
    dettaglio = f" ({', '.join(parti)})" if parti else ""
    return f"Corpus di riferimento: {titolo_corpus}{dettaglio}."


def scegli_corpus_di_riferimento(autori_del_foglio: list[str], completo: RegoleMetriche, profili: dict | None, scelte: dict | None = None, completo_voluto: bool = False):
    """Il corpus di riferimento per uno studio di corpus: per default senza tutti gli autori
    del foglio che sono nel corpus pilota (corrispondenza sicura, o scelta
    dall'utente in `scelte`: autore del foglio → autore del corpus di riferimento, o
    None per «nessuno»). Restituisce (frequenze, autori esclusi, avvisi).
    Con `completo_voluto` (l'utente torna al corpus di riferimento completo) o senza i
    profili, il corpus di riferimento completo."""
    avvisi: list[str] = []
    if profili is None:
        return completo, [], ["profili per componimento del corpus di riferimento assenti: viene impiegato il corpus di riferimento completo."]
    esclusi = []
    for c in corrispondenze(autori_del_foglio, profili):
        scelto = c["nel corpus di riferimento"]
        if scelte is not None and c["autore"] in scelte:
            scelto = scelte[c["autore"]]
        elif scelto is None and c["candidati"]:
            avvisi.append(
                f"«{c['autore']}» potrebbe corrispondere nel corpus di riferimento a " + " o ".join(f"«{x}»" for x in c["candidati"])
                + ", ma la corrispondenza non è sicura: l'autore non è stato escluso automaticamente."
            )
        if scelto and scelto not in esclusi:
            esclusi.append(scelto)
    if completo_voluto or not esclusi:
        return completo, [], avvisi
    return frequenze_senza(profili, completo, esclusi), esclusi, avvisi
