# Verifica lo studio del corpus (metrica/studio_corpus.py): la tabella verso
# per verso e quella per componimento, il CSV per Excel e il JSON. Solo testi
# liberi da diritti (Gozzano, Pascoli) in un corpus finto.
import pytest

from _riferimento_prova import frequenze_di_prova, profili_di_prova
from metrica.corpus_nuovo import leggi_righe
from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.studio_corpus import (
    COLONNE_COMPONIMENTI,
    COLONNE_VERSI,
    analizza_corpus,
    da_csv,
    da_json,
    file_dello_studio,
    in_csv,
    in_json,
)

FOGLIO = [
    ["autore", "raccolta", "componimento", "testo", "anno", "sezione"],
    [
        "Guido Gozzano",
        "I colloqui",
        "La signorina Felicita",
        "Signorina Felicita, a quest'ora\nscende la sera nel giardino antico\ndella tua casa. Nel mio cuore amico\nscende il ricordo. E ti rivedo ancora,",
        "1911",
        "Il giovenile errore",
    ],
    [
        "Giovanni Pascoli",
        "Myricae",
        "Lavandare",
        "Nel campo mezzo grigio e mezzo nero\nresta un aratro senza buoi che pare\ndimenticato, tra il vapor leggero.",
        "1891",
        "",
    ],
]


@pytest.fixture(scope="module")
def studio():
    livelli = (
        carica_regole(),
        carica_lessico_accenti(),
        carica_desinenze_canepari(),
        carica_lessico_stimato(),
        carica_lessico_phonitalia(),
    )
    poesie, avvisi = leggi_righe(FOGLIO)
    assert not avvisi
    passi = []
    risultato = analizza_corpus(poesie, livelli, None, frequenze_di_prova(), b"foglio", "prova", lambda k, n, t: passi.append((k, n, t)))
    risultato["_passi"] = passi
    return risultato


def test_righe_e_ordine(studio):
    # Le raccolte in ordine di anno: Myricae (1891) prima dei Colloqui (1911).
    assert studio["_passi"] == [(1, 2, "Lavandare"), (2, 2, "La signorina Felicita")]
    versi = studio["versi"]
    assert len(versi) == 7 and [r["n"] for r in versi] == list(range(1, 8))
    assert [r["raccolta"] for r in versi] == ["Myricae"] * 3 + ["I colloqui"] * 4
    assert all(list(r) == list(COLONNE_VERSI) for r in versi)
    assert versi[3]["sezione"] == "Il giovenile errore" and versi[3]["anno"] == 1911
    assert [r["n"] for r in studio["componimenti"]] == [1, 2]
    assert all(list(r) == list(COLONNE_COMPONIMENTI) for r in studio["componimenti"])


def test_contenuto_dei_versi(studio):
    for r in studio["versi"]:
        assert len(r["notazione"]) == r["posizioni effettive"]
        assert r["affidabilità"] in ("sicuro", "con alternative", "clausola stimata", "parole in sospeso")
        assert r["misura in numero"] in r["misure possibili"]
        assert r["ruolo del verso nell'ipotesi"] in ("sostiene", "ricondotto", "resiste", "fuori (non valutabile)")
        assert r["impronta delle regole"].startswith("sha256:") and r["impronta del foglio"].startswith("sha256:")
        assert r["corpus di riferimento"].startswith("Corpus di riferimento: corpus_classici_pubblico_dominio")
    # «Nel campo mezzo grigio e mezzo nero»: endecasillabo.
    primo = studio["versi"][0]
    assert primo["misura"] == "endecasillabo" and primo["classe del profilo"]
    assert all(r["ipotesi vincente della raccolta"] for r in studio["versi"])


def test_componimenti(studio):
    assert "misura di base" not in COLONNE_COMPONIMENTI
    assert "scarto medio in sillabe" not in COLONNE_COMPONIMENTI
    for c in studio["componimenti"]:
        assert c["versi"] >= c["versi sicuri"]
        assert c["misura minima"] <= c["misura media"] <= c["misura massima"]
        assert c["categoria dell'ipotesi"]
    assert studio["componimenti"][0]["misura minima"] == 11
    assert studio["componimenti"][0]["misura massima"] == 11
    assert studio["componimenti"][0]["misura media"] == 11.0


def test_csv_per_excel_e_rilettura(studio):
    dati = in_csv(studio["versi"], COLONNE_VERSI)
    assert dati.startswith("﻿".encode())
    testo = dati.decode("utf-8-sig")
    assert testo.splitlines()[0].split(";")[:3] == ["n", "autore", "raccolta"]
    righe = da_csv(dati)
    assert len(righe) == len(studio["versi"])
    for letta, originale in zip(righe, studio["versi"]):
        assert letta["ictus"] == (originale["ictus"] or None)
        assert letta["misure possibili"] == originale["misure possibili"]
        assert letta["forbice"] == originale["forbice"]
        assert letta["misura"] == originale["misura"]
    # Virgola decimale nella tabella per componimento.
    componimenti = in_csv(studio["componimenti"], COLONNE_COMPONIMENTI).decode("utf-8-sig")
    assert "," in componimenti.splitlines()[1].split(";")[COLONNE_COMPONIMENTI.index("fondatezza")]


def test_json_e_nomi_dei_file(studio):
    copia = {k: v for k, v in studio.items() if k != "_passi"}
    assert da_json(in_json(copia)) == copia
    nomi = [n for n, _ in file_dello_studio(copia, "Corpus prova.xlsx", "2026-11-04")]
    assert nomi == [
        "studio_Corpus-prova_versi_2026-11-04.csv",
        "studio_Corpus-prova_componimenti_2026-11-04.csv",
        "studio_Corpus-prova_analisi_2026-11-04.json",
    ]
    with pytest.raises(ValueError):
        da_json(b'{"formato": "altro"}')


def test_deterministico(studio):
    livelli = (carica_regole(), carica_lessico_accenti(), carica_desinenze_canepari(), carica_lessico_stimato(), carica_lessico_phonitalia())
    poesie, _ = leggi_righe(FOGLIO)
    di_nuovo = analizza_corpus(poesie, livelli, None, frequenze_di_prova(), b"foglio", "prova")
    assert di_nuovo["versi"] == studio["versi"] and di_nuovo["componimenti"] == studio["componimenti"]


def test_cambi_con_l_altro_riferimento():
    from metrica.riferimento_senza_autore import frequenze_senza
    from metrica.studio_corpus import frase_dei_cambi

    livelli = (carica_regole(), carica_lessico_accenti(), carica_desinenze_canepari(), carica_lessico_stimato(), carica_lessico_phonitalia())
    poesie, _ = leggi_righe(FOGLIO)
    completo = frequenze_di_prova()
    profili = profili_di_prova()
    ridotto = frequenze_senza(profili, completo, ["GUIDO GOZZANO"])
    studio = analizza_corpus(poesie, livelli, None, ridotto, b"x", "", None, completo, profili)
    assert "), senza Guido Gozzano (" in studio["provenienza"]["corpus di riferimento"]
    assert all(c["ipotesi vincente con l'altro corpus di riferimento"] for c in studio["componimenti"])
    assert isinstance(studio["cambi con l'altro corpus di riferimento"], int)
    assert frase_dei_cambi(studio).startswith("Con il corpus di riferimento completo cambierebbe l'ipotesi di")


def test_rilegge_il_formato_1():
    """I risultati salvati prima del 2026-11-05 chiamavano «sfondo» il corpus
    di riferimento: si rileggono con i nomi nuovi."""
    import json

    vecchio = {
        "formato": "metrica-novecento/studio-corpus/1",
        "versi": [{"n": 1, "sfondo del caso": "Caso misurato su: prova."}],
        "componimenti": [{"ipotesi vincente con l'altro sfondo": "misura unica"}],
        "macrotesti": [],
        "avvisi": [],
        "provenienza": {"sfondo del caso": "Caso misurato su: prova.", "altro sfondo": "Caso misurato su: altro."},
        "cambi con l'altro sfondo": 2,
    }
    studio = da_json(json.dumps(vecchio).encode())
    assert studio["versi"][0]["corpus di riferimento"] == "Corpus di riferimento: prova."
    assert studio["componimenti"][0]["ipotesi vincente con l'altro corpus di riferimento"] == "misura unica"
    assert studio["provenienza"]["altro corpus di riferimento"] == "Corpus di riferimento: altro."
    assert studio["cambi con l'altro corpus di riferimento"] == 2
