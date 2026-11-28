# Questo file verifica le parole che il programma non sa sillabare:
# sigle, abbreviazioni, simboli, numeri che non si leggono in parole e
# onomatopee senza pronuncia scritta.
#
# invece di contarle zero sillabe,
# restano in sospeso («? sillabe»). Il verso ha allora un numero di
# posizioni incompleto («5 + ?») e il suo nome resta da stabilire: sarà
# il reticolo a proporre il conteggio, guardando il resto della poesia o
# della raccolta. Esempio: Gozzano, Invernale, v. 1, in una
# poesia di endecasillabi.
import json

import pytest

from metrica.accento import accento
from metrica.cli import main
from metrica.copertura import misura_copertura
from metrica.regole import carica_lessico_accenti, carica_regole
from metrica.scansione import avviso_clausola, in_sospeso, posizioni, posizioni_in_testo, tokenizza

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")


@pytest.mark.parametrize(
    "verso, sospese",
    [
        # Sigle: due o più lettere puntate, con o senza spazi.
        ("presto voto D.C.", ("D.C.",)),
        ("di naufragare la S.S. Trinità", ("S.S.",)),
        ("«R. L. L. 3,75»", ("R. L. L.", "3,75")),
        ("e poi a Gap (H.A.), nel sole", ("H.A.",)),
        ("a F. T. Marinetti", ("F. T.",)),
        # Numeri che non si leggono in parole: percentuali decimali, decimali.
        ("Offerta al 3,75%", ("3,75%",)),
        # Parole senza vocali che non sono elisioni: abbreviazioni, sigle
        # in maiuscolo, simboli, onomatopee.
        ("Eran dipinte sui muri della camera n. diciannove", ("n",)),
        ("Alta cm. centocinquanta", ("cm",)),
        ("c/mobilitazioni dimostrative", ("c",)),
        ("Con l’ala aperta W Spezia", ("W",)),
        ("«Vedo una cosa che comincia per GN»", ("GN",)),
        ("Frrrrrr frrrrrr frrrrrr affogo", ("Frrrrrr", "frrrrrr", "frrrrrr")),
        # Onomatopea con le vocali, scritta a pezzi: Gozzano, Invernale, v. 1.
        ("«...cri...i...i...i...icch...» l’incrinatura", ("cri...i...i...i...icch",)),
        # La stessa regola su un'onomatopea inventata (2026-10-28): non è
        # più un elenco chiuso con la sola parola di Gozzano.
        ("e il trr...a...a...ac del treno", ("trr...a...a...ac",)),
        ("zi…i…i…ip fece", ("zi…i…i…ip",)),
        # Lettere di altri alfabeti (2026-10-28, limite L5): in sospeso,
        # non più zero sillabe senza avviso.
        ("πρὸς τίνα ἀπϵλϵυσόμϵθα", ("πρὸς", "τίνα", "ἀπϵλϵυσόμϵθα")),
        ("e l’Ελλάς di Omero", ("Ελλάς",)),
    ],
)
def test_parole_in_sospeso(verso, sospese):
    r = posizioni(verso, REGOLE, LESSICO)
    assert r.in_sospeso == sospese
    assert r.denominazione == "da stabilire"
    assert sum(1 for p in tokenizza(verso) if in_sospeso(p)) == len(sospese)


@pytest.mark.parametrize(
    "verso",
    [
        # Le elisioni senza vocali non sono in sospeso: non formano una
        # sillaba, e lo si sa (Gozzano, Torino, vv. 13 e 77).
        "«...se ‘l Cônt ai ciapa ai rangia për le rime...»",
        # Parole solo spezzate dai puntini: restano parole e si contano.
        "ten...ga dis...corsi",
        "A l’è questiôn d’ nen piessla... Dici bene,",
        # I richiami di nota attaccati a una parola non si leggono (Erba).
        "le prugne bianche di Boemia1",
        # Le parole spezzate dai puntini restano parole (balbettii, pause).
        "ten...ga la mano",
        # Un verso qualunque.
        "Nel mezzo del cammin di nostra vita",
    ],
)
def test_nessuna_parola_in_sospeso(verso):
    r = posizioni(verso, REGOLE, LESSICO)
    assert r.in_sospeso == ()
    assert r.denominazione != "da stabilire"
    assert posizioni_in_testo(r) == str(r.posizioni_effettive)


def test_invernale_di_gozzano():
    # «l’incrinatura» conta 5 posizioni, piana; l'onomatopea è in sospeso.
    # Il reticolo potrà proporre 6 posizioni per fare l'endecasillabo.
    r = posizioni("«...cri...i...i...i...icch...» l’incrinatura", REGOLE, LESSICO)
    assert r.posizioni_effettive == 5
    assert posizioni_in_testo(r) == "5 + ?"
    assert r.clausola == "piana"


def test_le_posizioni_contate_sono_quelle_delle_altre_parole():
    # «Ribassi del» conta 4 posizioni (ri-bas-si del); «3,75%» resta fuori.
    r = posizioni("Ribassi del 3,75%", REGOLE, LESSICO)
    assert r.posizioni_effettive == 4
    assert posizioni_in_testo(r) == "4 + ?"


def test_nessuna_sinalefe_attraverso_una_parola_in_sospeso():
    # Fra «la» e «e» c'è una parola che non si sa leggere: le due vocali
    # non sono vicine, quindi nessuna sinalefe.
    r = posizioni("la 3,75% e il resto", REGOLE, LESSICO)
    assert [b.parole for b in r.bivi if b.tipo == "sinalefe_dialefe"] == [("e", "il")]


def test_ultima_parola_in_sospeso_clausola_da_stabilire():
    # Se il verso finisce con la parola in sospeso, non si sa come finisce.
    r = posizioni("presto voto D.C.", REGOLE, LESSICO)
    assert r.clausola == "da stabilire"
    assert r.clausola_fonte is None
    assert avviso_clausola(r) is None


@pytest.mark.parametrize(
    "verso",
    ["«...cri...i...i...i...icch...» l’incrinatura", "e poi a Gap (H.A.), nel sole", "– Zz... Zz..."],
)
def test_un_simbolo_per_ogni_posizione_contata(verso):
    # La notazione ha un simbolo per ogni posizione contata: le parole in
    # sospeso non ne hanno.
    r = posizioni(verso, REGOLE, LESSICO)
    assert len(accento(r, REGOLE, LESSICO)) == r.posizioni_effettive


def test_mostra_verso_stampa_le_parole_in_sospeso(capsys):
    main(["mostra-verso", "«...cri...i...i...i...icch...» l’incrinatura"])
    uscita = capsys.readouterr().out
    assert "posizioni effettive: 5 + ?" in uscita
    assert "denominazione tradizionale: da stabilire" in uscita
    assert "in sospeso: «cri...i...i...i...icch» (? sillabe)" in uscita


def test_scandisci_scrive_le_parole_in_sospeso(tmp_path):
    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(
        json.dumps(
            {"id": "0001", "poeta": "A", "titolo": "T", "raccolta": "R",
             "versi": [{"n": 1, "testo": "presto voto D.C."}, {"n": 2, "testo": "nostra amata terra"}]},
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    uscita = tmp_path / "scansione.jsonl"
    main(["scandisci", str(corpus), "-o", str(uscita)])
    righe = [json.loads(r) for r in uscita.read_text(encoding="utf-8").splitlines()]
    assert righe[0]["in_sospeso"] == ["D.C."]
    assert righe[0]["denominazione"] == "da stabilire"
    assert righe[1]["in_sospeso"] == []


def test_diagnostica_conta_i_versi_in_sospeso(tmp_path):
    # Il verso che finisce con «D.C.» non ha una clausola presunta: è in
    # sospeso, e lo si conta a parte.
    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(
        json.dumps(
            {"id": "0001", "poeta": "A", "titolo": "T", "raccolta": "R",
             "versi": [{"n": 1, "testo": "presto voto D.C."}, {"n": 2, "testo": "Offerta al 3,75%"},
                       {"n": 3, "testo": "nostra amata terra"}]},
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    m = misura_copertura(str(corpus), REGOLE, LESSICO)
    assert m["n_versi_in_sospeso"] == 2
    assert m["n_clausole_presunte"] == sum(
        1 for v in ("nostra amata terra",) if posizioni(v, REGOLE, LESSICO).clausola_fonte is None
    )
