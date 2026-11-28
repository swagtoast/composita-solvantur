"""Test della scansione sillabica e dei simboli sotto le vocali del verso
(, metrica/scansione_sillabica.py)."""

from __future__ import annotations

import pytest

from metrica.cli import main
from metrica.regole import carica_lessico_accenti, carica_regole
from metrica.reticolo import reticolo_del_verso
from metrica.scansione_sillabica import riga_dei_simboli, scansione_sillabica


@pytest.fixture(scope="module")
def regole():
    return carica_regole("regole/scansione.yaml")


@pytest.fixture(scope="module")
def lessico():
    return carica_lessico_accenti("regole/lessico_accenti.yaml")


def _letture(verso, regole, lessico):
    return reticolo_del_verso(verso, regole, lessico).letture


def test_scansione_con_la_sinalefe(regole, lessico):
    verso = "Mi ritrovai per una selva oscura"
    partenza = _letture(verso, regole, lessico)[0]
    assert scansione_sillabica(verso, partenza) == "Mi | ri | tro | vai | per | u | na | sel | va o | scu | ra"


def test_scansione_delle_letture_alternative(regole, lessico):
    verso = "Mi ritrovai per una selva oscura"
    scansioni = {scansione_sillabica(verso, l) for l in _letture(verso, regole, lessico)}
    assert "Mi | ri | tro | va | i | per | u | na | sel | va | o | scu | ra" in scansioni


def test_un_simbolo_per_posizione_sotto_le_vocali(regole, lessico):
    verso = "Mi ritrovai per una selva oscura"
    partenza = _letture(verso, regole, lessico)[0]
    riga = riga_dei_simboli(verso, partenza, regole.dati["notazione"]["forte"])
    simboli = [(i, c) for i, c in enumerate(riga) if c != " "]
    assert len(simboli) == partenza.posizioni
    assert "".join(c for _, c in simboli) == "".join(s or "?" for s in partenza.simboli)
    # Sotto la a di «vai» (non la i), sotto la a di «va» nella sinalefe «va o».
    assert verso[simboli[3][0]] == "a" and verso[simboli[3][0] + 1] == "i"
    assert verso[simboli[8][0] : simboli[8][0] + 3] == "a o"


def test_la_sinalefe_va_sotto_la_tonica(regole, lessico):
    # «ni an»: il simbolo forte della posizione va sotto la a di «anche».
    verso = "vieni anche tu"
    partenza = _letture(verso, regole, lessico)[0]
    riga = riga_dei_simboli(verso, partenza, regole.dati["notazione"]["forte"])
    assert riga[verso.index("anche")] == "´"
    assert riga[verso.index("ni") + 1] == " "


def test_apostrofo_tipografico_e_maiuscole(regole, lessico):
    verso = "Dall’orlo il ghiaccio fece cricch, più tetro..."
    partenza = _letture(verso, regole, lessico)[0]
    assert scansione_sillabica(verso, partenza).startswith("Dall | ’or | lo il | ghiac | cio")


def test_parti_in_sospeso_fra_parentesi(regole, lessico):
    verso = "«...cri...i...i...i...icch...» l’incrinatura"
    partenza = _letture(verso, regole, lessico)[0]
    assert scansione_sillabica(verso, partenza) == "[cri...i...i...i...icch] | l’in | cri | na | tu | ra"


def test_mostra_verso_stampa_simboli_e_scansione(capsys):
    main(["mostra-verso", "Mi ritrovai per una selva oscura"])
    righe = capsys.readouterr().out.splitlines()
    assert righe[0] == "verso: Mi ritrovai per una selva oscura"
    assert righe[1].strip().replace(" ", "") == "˘˘˘´˘˘˘´˘´˘"
    assert righe[1][len("verso: ") + 1] == "˘"  # sotto la i di «Mi»
    assert righe[2] == "scansione sillabica: Mi | ri | tro | vai | per | u | na | sel | va o | scu | ra"
    assert any(r.startswith("    scansione sillabica: ") for r in righe)


def test_mostra_verso_col_testo_letto(capsys):
    main(["mostra-verso", "nel 1993 la casa"])
    righe = capsys.readouterr().out.splitlines()
    assert righe[1] == "letto come: nel millenovecentonovantatré la casa"
    assert righe[2][len("letto come: ") + 1] == "˘"  # sotto la e di «nel»
