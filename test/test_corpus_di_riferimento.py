# Il corpus di riferimento costruito da un foglio .xlsx (metrica/corpus_di_riferimento.py).

import subprocess
import sys

import yaml

from metrica.ipotesi import carica_frequenze
from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.corpus_di_riferimento import CalcoloCorpusDiRiferimento, descrizione, leggi_corpus_di_riferimento_da_percorso
from metrica.corpus_di_riferimento import testo_yaml as file_yaml

MODELLO = "corpus/modello_corpus_di_riferimento.xlsx"


def _livelli():
    return (
        carica_regole(),
        carica_lessico_accenti(),
        carica_desinenze_canepari("regole/desinenze_canepari.yaml"),
        carica_lessico_stimato("regole/lessico_accenti_stimato.yaml"),
        carica_lessico_phonitalia("regole/lessico_phonitalia.yaml"),
    )


def test_il_modello_si_legge():
    poesie, avvisi = leggi_corpus_di_riferimento_da_percorso(MODELLO)
    assert avvisi == []
    assert [p["titolo"] for p in poesie] == ["L’infinito", "Lavandare", "Titolo del componimento"]
    assert [p["n_strofe"] for p in poesie] == [1, 3, 2]


def test_calcolo_a_pezzi_uguale_al_calcolo_intero(tmp_path):
    poesie, _ = leggi_corpus_di_riferimento_da_percorso(MODELLO)
    livelli = _livelli()
    intero = CalcoloCorpusDiRiferimento(poesie, livelli, None, "modello_corpus_di_riferimento.xlsx").calcola()
    a_pezzi = CalcoloCorpusDiRiferimento(poesie, livelli, None, "modello_corpus_di_riferimento.xlsx")
    while not a_pezzi.passo(1):
        pass
    assert a_pezzi.risultato() == intero
    assert intero["n_versi"] == 28
    assert sum(intero["versi"].values()) == 28
    percorso = tmp_path / "s.yaml"
    percorso.write_text(file_yaml(intero), encoding="utf-8")
    assert descrizione(carica_frequenze(str(percorso))) == "corpus di riferimento: modello_corpus_di_riferimento.xlsx, 28 versi"


def test_script_con_un_foglio(tmp_path):
    uscita = tmp_path / "mio.yaml"
    subprocess.run(
        [sys.executable, "scripts/calcola_corpus_di_riferimento.py", MODELLO, "--uscita", str(uscita)],
        check=True,
        capture_output=True,
    )
    dati = yaml.safe_load(uscita.read_text(encoding="utf-8"))
    assert dati["corpus"] == "modello_corpus_di_riferimento.xlsx"
    assert dati["n_versi"] == 28
