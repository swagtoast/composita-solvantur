"""Verifica il ricalcolo del corpus di riferimento senza l'autore studiato
(`metrica/riferimento_senza_autore.py`) su testi di pubblico dominio:
i profili per poesia ricostruiscono esattamente il corpus completo, l'esclusione
sottrae solo le poesie dell'autore indicato e la corrispondenza dei nomi è
tollerante ma mai silenziosa nei casi ambigui."""

from collections import Counter

import pytest

from metrica.riferimento_senza_autore import (
    autori_del_riferimento,
    corrispondenza,
    frase_completo,
    frequenze_senza,
    scegli_corpus_di_riferimento,
)
from _riferimento_prova import frequenze_di_prova, profili_di_prova


@pytest.fixture(scope="module")
def completo():
    return frequenze_di_prova()


@pytest.fixture(scope="module")
def profili():
    return profili_di_prova()


def test_i_profili_rifanno_il_corpus_di_riferimento_completo(completo, profili):
    assert len(profili["poesie"]) == 7
    somma = Counter()
    for p in profili["poesie"]:
        somma.update(p["versi"])
    assert dict(somma) == completo.dati["versi"]
    assert sum(somma.values()) == completo.dati["n_versi"]
    assert sum(p["versi_lunghi"] for p in profili["poesie"]) == completo.dati["versi_lunghi"]["n_versi"]
    assert profili["generato_con"] == completo.dati["generato_con"]


def test_senza_nessuno_e_senza_un_assente(completo, profili):
    assert frequenze_senza(profili, completo) is completo
    assente = frequenze_senza(profili, completo, ["MARIO ROSSI"])
    for chiave in ("versi", "n_versi"):
        assert assente.dati[chiave] == completo.dati[chiave]
    assert assente.dati["versi_lunghi"] == completo.dati["versi_lunghi"]


def test_senza_leopardi_toglie_solo_leopardi(completo, profili):
    ridotto = frequenze_senza(profili, completo, ["GIACOMO LEOPARDI"])
    leopardi = Counter()
    for p in profili["poesie"]:
        if p["poeta"] == "GIACOMO LEOPARDI":
            leopardi.update(p["versi"])
    atteso = Counter(completo.dati["versi"])
    atteso.subtract(leopardi)
    assert ridotto.dati["versi"] == {k: v for k, v in atteso.items() if v > 0}
    assert ridotto.dati["n_versi"] == completo.dati["n_versi"] - sum(leopardi.values())
    riferimento = ridotto.dati["corpus di riferimento"]
    assert riferimento["poesie"] == 7 - 2 and riferimento["versi"] == ridotto.dati["n_versi"]
    assert "senza Giacomo Leopardi (2 poesie)." in riferimento["frase"]
    assert ridotto.hash != completo.hash and ridotto.hash == frequenze_senza(profili, completo, ["GIACOMO LEOPARDI"]).hash


def test_senza_un_elenco_di_poesie(profili, completo):
    prime = [p["id"] for p in profili["poesie"][:2]]
    ridotto = frequenze_senza(profili, completo, poesie=prime)
    assert ridotto.dati["corpus di riferimento"]["poesie"] == 5
    assert "2 poesie scelte" in ridotto.dati["corpus di riferimento"]["frase"]


def test_nomi(profili):
    nomi = [a for a, _ in autori_del_riferimento(profili)]
    for scritto in ("Giacomo Leopardi", "Leopardi, Giacomo", "LEOPARDI", "leopardi giacomo"):
        assert corrispondenza(scritto, nomi) == ("GIACOMO LEOPARDI", [])
    assert corrispondenza("Cardùcci", nomi) == ("GIOSUÈ CARDUCCI", [])
    assert corrispondenza("Mario Rossi", nomi) == (None, [])
    assert corrispondenza("Monaldi Leopardi", nomi) == (None, ["GIACOMO LEOPARDI"])


def test_scegli_corpus_di_riferimento(completo, profili):
    ridotto, esclusi, avvisi = scegli_corpus_di_riferimento(["Giacomo Leopardi", "Mario Rossi"], completo, profili)
    assert esclusi == ["GIACOMO LEOPARDI"] and not avvisi
    assert ridotto.dati["corpus di riferimento"]["autori esclusi"] == ["GIACOMO LEOPARDI"]
    stesso, esclusi, avvisi = scegli_corpus_di_riferimento(["Monaldi Leopardi"], completo, profili)
    assert stesso is completo and not esclusi and "non è sicura" in avvisi[0]
    _, esclusi, _ = scegli_corpus_di_riferimento(
        ["Monaldi Leopardi"], completo, profili, {"Monaldi Leopardi": "GIACOMO LEOPARDI"}
    )
    assert esclusi == ["GIACOMO LEOPARDI"]
    stesso, _, _ = scegli_corpus_di_riferimento(["Giacomo Leopardi"], completo, profili, completo_voluto=True)
    assert stesso is completo


def test_frase_del_corpus_di_riferimento_completo(completo, profili):
    frase = frase_completo(completo, profili)
    assert frase.startswith("Corpus di riferimento: corpus_classici_pubblico_dominio (7 poesie, ")
