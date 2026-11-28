"""Calcolo incrementale di un corpus di riferimento per la misura empirica del caso
(`regole/frequenze_ipotesi.yaml`, `metrica/ipotesi.py`).

Per ciascun verso valutabile si registra il profilo prosodico-metrico completo
(misura di partenza, misure del reticolo, sequenze podiche, classi del profilo
accentuale, divisioni in emistichi e isotonia) sia in aggregato sia poesia per
poesia (senza conservare alcun testo poetico), consentendo anche su corpora
personali `.xlsx` l'esclusione automatica dell'autore oggetto di studio
(`metrica/riferimento_senza_autore.py`). Il corpus di riferimento stima
esclusivamente la distribuzione casuale di sfondo e non costituisce mai un
macrotesto.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import yaml

from metrica.corpus_nuovo import leggi_file
from metrica.ipotesi import _valutabile, profilo_del_verso
from metrica.peritesto import versi_da_scandire
from metrica.reticolo import reticolo_del_verso
from metrica.scansione import impronte

INTESTAZIONE = "# File generato da scripts/calcola_corpus_di_riferimento.py: non modificarlo a mano.\n"


def leggi_corpus_di_riferimento(nome: str, dati: bytes) -> tuple[list[dict], list[str]]:
    """Le poesie del corpus di riferimento e gli avvisi. Si leggono un foglio .xlsx o
    .csv (le colonne del corpus nuovo) e un file .jsonl come
    corpus/poesie_pilota.jsonl (una poesia per riga)."""
    if nome.lower().endswith(".jsonl"):
        poesie = [json.loads(riga) for riga in dati.decode("utf-8").splitlines() if riga.strip()]
        return poesie, ([] if poesie else ["Il file non contiene nessuna poesia."])
    return leggi_file(nome, dati)


def leggi_corpus_di_riferimento_da_percorso(percorso: str | Path) -> tuple[list[dict], list[str]]:
    percorso = Path(percorso)
    return leggi_corpus_di_riferimento(percorso.name, percorso.read_bytes())


def _ordinato(contatore: Counter[str]) -> dict[str, int]:
    return dict(sorted(contatore.items(), key=lambda kv: (-kv[1], kv[0])))


class CalcoloCorpusDiRiferimento:
    """Le frequenze di un corpus di riferimento, calcolate una poesia alla volta.

    `livelli` sono, nell'ordine, regole, lessico verificato, desinenze,
    lessico stimato, lessico PhonItalia (come in scripts/demo_menu.py)."""

    def __init__(self, poesie: list[dict], livelli, peritesto=None, nome: str = "") -> None:
        self.poesie = poesie
        self.livelli = tuple(livelli)
        self.peritesto = peritesto
        self.nome = nome
        self.fatte = 0
        self.n = 0
        self.versi: Counter[str] = Counter()
        regole = self.livelli[0]
        # Regola H8: i piedi dei versi lunghi, per la misura del caso del
        # verso lungo.
        self.oltre = regole.dati["reticolo"]["ipotesi"]["verso_lungo"]["oltre"]
        self.lunghi = 0
        self.piedi_dei_lunghi: Counter[str] = Counter()
        self.per_poesia: list[dict] = []

    @property
    def finito(self) -> bool:
        return self.fatte >= len(self.poesie)

    def passo(self, quante: int = 1) -> bool:
        """Calcola le prossime `quante` poesie; True quando ha finito."""
        regole = self.livelli[0]
        for poesia in self.poesie[self.fatte : self.fatte + quante]:
            questa: Counter[str] = Counter()
            lunghi_qui = 0
            piedi_qui: Counter[str] = Counter()
            for _, testo in versi_da_scandire(poesia, self.peritesto):
                reticolo = reticolo_del_verso(testo, *self.livelli)
                if not _valutabile(reticolo):
                    continue
                self.n += 1
                profilo = profilo_del_verso(reticolo, regole)
                self.versi[profilo] += 1
                questa[profilo] += 1
                partenza = reticolo.letture[0]
                if partenza.misura > self.oltre:
                    self.lunghi += 1
                    lunghi_qui += 1
                    piedi = {s.piede for s in partenza.piedi}
                    self.piedi_dei_lunghi.update(piedi)
                    piedi_qui.update(piedi)
            self.per_poesia.append(
                {
                    "id": poesia["id"],
                    "poeta": poesia["poeta"],
                    "versi": _ordinato(questa),
                    "versi_lunghi": lunghi_qui,
                    "piedi_dei_lunghi": _ordinato(piedi_qui),
                }
            )
            self.fatte += 1
        return self.finito

    def calcola(self) -> dict:
        while not self.passo(50):
            pass
        return self.risultato()

    def profili_per_poesia(
        self,
        impronta_corpus: str | None = None,
        fonte: str = "scripts/calcola_corpus_di_riferimento.py",
    ) -> dict:
        """I profili conteggiati poesia per poesia (nessun testo), pronti per
        metrica/riferimento_senza_autore.py."""
        dati = {
            "fonte": fonte,
            "uso": (
                "I conteggi delle frequenze poesia per poesia (nessun testo), per ricostruire "
                "il corpus di riferimento senza l'autore studiato o senza un elenco di poesie "
                "(metrica/riferimento_senza_autore.py)."
            ),
            "corpus": self.nome,
            "generato_con": dict(impronte(*self.livelli)),
            "poesie": list(self.per_poesia),
        }
        if impronta_corpus is not None:
            dati["impronta del corpus"] = impronta_corpus
        return dati

    def risultato(self) -> dict:
        return {
            "fonte": "scripts/calcola_corpus_di_riferimento.py",
            "corpus": self.nome,
            "uso": (
                "Misura del caso per la graduatoria delle ipotesi (metrica/ipotesi.py): quanto spesso "
                "un verso qualunque sostiene un'ipotesi, in partenza o con una lettura alternativa. "
                "Il corpus di riferimento misura solo la distribuzione empirica di sfondo e non costituisce un macrotesto."
            ),
            "stato": "provvisorio",
            "generato_con": dict(impronte(*self.livelli)),
            "n_versi": self.n,
            "formato": (
                "misura di partenza | misure di tutte le letture | piedi della lettura di partenza "
                "| piedi di tutte le letture | misure delle letture di profilo canonico "
                "| misure delle letture di profilo canonico o distorto; per i versi che si dividono in due "
                "membri (versi doppi e composti) anche | d: le coppie di misure dei membri nella loro lettura "
                "di partenza | D: le coppie in una lettura qualunque; per l'isotonia | i: i numeri di accenti "
                "della lettura di partenza | I: i numeri di accenti di una lettura qualunque: numero di versi"
            ),
            "versi": _ordinato(self.versi),
            "versi_lunghi": {
                "uso": (
                    "Verso lungo (regola H8): fra i versi la cui lettura di partenza supera `oltre`, "
                    "quanti hanno nella lettura di partenza almeno una sequenza di ciascun piede."
                ),
                "oltre": self.oltre,
                "n_versi": self.lunghi,
                "piedi": _ordinato(self.piedi_dei_lunghi),
            },
        }


def testo_yaml(dati: dict) -> str:
    """Il file delle frequenze, nello stesso formato di regole/frequenze_ipotesi.yaml."""
    return INTESTAZIONE + yaml.safe_dump(dati, allow_unicode=True, sort_keys=False, width=100)


def descrizione(frequenze) -> str:
    """Riga descrittiva che dichiara il corpus di riferimento e la sua consistenza."""
    dati = frequenze.dati
    corpus = dati.get("corpus") or "(non indicato)"
    n = f"{dati.get('n_versi', 0):,}".replace(",", ".")
    return f"corpus di riferimento: {corpus}, {n} versi"
