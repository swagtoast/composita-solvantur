# Questo file verifica il caricamento dei file di regole/lessico da disco
# (metrica/regole.py): che il codice identificativo (hash) sia calcolato
# correttamente e resti stabile, che il contenuto dei file sia letto come
# atteso, e che un file mancante dia un errore chiaro invece di proseguire
# in silenzio con dati assenti.
import pytest

from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)


def test_carica_regole_espone_hash_sha256():
    # Il codice identificativo deve avere sempre la forma attesa: il
    # prefisso "sha256:" seguito da 64 caratteri esadecimali.
    regole = carica_regole("regole/scansione.yaml")
    assert regole.hash.startswith("sha256:")
    assert len(regole.hash) == len("sha256:") + 64


def test_carica_regole_hash_stabile_a_parita_di_contenuto():
    # Caricando due volte lo stesso file, senza che sia cambiato nel
    # frattempo, il codice identificativo deve risultare identico.
    a = carica_regole("regole/scansione.yaml")
    b = carica_regole("regole/scansione.yaml")
    assert a.hash == b.hash


def test_carica_regole_espone_dati_dichiarati():
    # Il contenuto del file YAML deve essere leggibile come una normale
    # struttura di dati, con le voci previste raggiungibili per nome.
    regole = carica_regole("regole/scansione.yaml")
    assert regole.dati["sinalefe"]["applicazione_default"] == "sempre_se_fonicamente_possibile"
    assert "il" in regole.dati["parole_senza_accento_strutturale"]["articoli"]


def test_carica_regole_file_mancante_solleva_errore():
    # Chiedere un file che non esiste deve fermarsi con un errore
    # esplicito, non restituire un risultato vuoto o inventato.
    with pytest.raises(FileNotFoundError):
        carica_regole("regole/non_esiste.yaml")


def test_carica_lessico_accenti_contiene_voci_seed():
    lessico = carica_lessico_accenti("regole/lessico_accenti.yaml")
    assert lessico.hash.startswith("sha256:")
    assert "voglio" in lessico.dati["voci"]


def test_carica_desinenze_canepari_espone_fonte_e_regole():
    desinenze = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
    assert desinenze.hash.startswith("sha256:")
    assert "canepari" in desinenze.dati["fonte"].lower()
    assert "zione" in desinenze.dati["regole"]


def test_carica_lessico_stimato_espone_fonte_e_voci():
    # Il lessico stimato copre un vocabolario molto ampio: si verifica
    # solo che sia stato generato dalla fonte giusta e che contenga
    # decisamente più di poche voci (un controllo di plausibilità, non un
    # numero esatto).
    stimato = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")
    assert stimato.hash.startswith("sha256:")
    assert "espeak" in stimato.dati["fonte"].lower()
    assert len(stimato.dati["voci"]) > 1000


def test_carica_lessico_phonitalia_espone_fonte_e_voci():
    phonitalia = carica_lessico_phonitalia("regole/lessico_phonitalia.yaml")
    assert phonitalia.hash.startswith("sha256:")
    assert "phonitalia" in phonitalia.dati["fonte"].lower()
    assert len(phonitalia.dati["voci"]) > 1000
    # Parola sdrucciola comune, verificata a mano contro la pronuncia nota:
    # "tavolo" è TA-vo-lo, accento sulla prima sillaba (indice 0).
    assert phonitalia.dati["voci"]["tavolo"] == 0


def test_indice_delle_parole_contiene_solo_parole():
    # In YAML «no», «on», «yes» senza virgolette diventano valori veri o
    # falsi: ogni voce dell'indice delle parole deve restare una parola.
    regole = carica_regole("regole/scansione.yaml")
    indice = regole.dati["accento_di_frase"]
    for gruppo in ("atone", "toniche", "opzionali"):
        for elenco in indice[gruppo].values():
            assert all(isinstance(p, str) and p for p in elenco), (gruppo, elenco)
    for elenco in regole.dati["parole_senza_accento_strutturale"].values():
        assert all(isinstance(p, str) for p in elenco)


def test_indice_delle_parole_senza_doppioni_fra_gruppi():
    # Una parola sta in un gruppo solo: atona, tonica od opzionale.
    regole = carica_regole("regole/scansione.yaml")
    indice = regole.dati["accento_di_frase"]
    visti = {}
    for gruppo in ("atone", "toniche", "opzionali"):
        for elenco in indice[gruppo].values():
            for p in elenco:
                assert visti.setdefault(p, gruppo) == gruppo, (p, visti[p], gruppo)


def test_sillabe_del_lessico_verificato_come_il_sillabatore():
    # La lista "sillabe" è solo documentaria (il codice legge "tonica"),
    # ma dal 2026-10-07 corrisponde in ogni voce alla divisione del
    # sillabatore, con le virgolette: senza, YAML leggeva «no» come falso.
    from metrica.sillabazione import sillaba

    regole = carica_regole()
    cultismi = regole.dati["sineresi_dieresi_menichetti"]["desinenze_dotte_forza_iato"]
    lessico = carica_lessico_accenti()
    diverse = [
        parola
        for parola, voce in lessico.dati["voci"].items()
        if list(voce["sillabe"]) != list(sillaba(parola, None, None, None, cultismi).sillabe)
    ]
    assert diverse == []


# §C.12 (2026-10-14): i blocchi in prosa escono dalla scansione.
def test_prosa_fuori_dalla_scansione():
    from metrica.peritesto import carica_peritesto, versi_da_scandire, versi_in_prosa

    peritesto = carica_peritesto()
    poesia = {"id": "0149", "versi": [{"n": 1, "testo": "prosa"}, {"n": 2, "testo": "prosa"}, {"n": 3, "testo": "verso"}]}
    assert versi_in_prosa(poesia, peritesto) == {1, 2}
    assert [v["n"] for v, _ in versi_da_scandire(poesia, peritesto)] == [3]
