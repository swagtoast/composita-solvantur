# Questo file controlla i testi-cardine delle giunture fra parole
# (test/metrica_nota/giunture/): versi citati da Menichetti, Metrica
# italiana, cap. 4, con la lettura che lui segna (^ sinalefe, ˅ dialefe).
#
# Per ogni verso:
# 1. ogni giuntura che Menichetti segna deve essere un bivio del programma;
# 2. applicando i suoi segni alle giunture (e la lettura di partenza alle
#    giunture dove non segna nulla), il verso deve poter avere il nome
#    atteso, con i bivi dentro le parole liberi di andare in un senso o
#    nell'altro: la lettura giusta deve essere raggiungibile nel reticolo,
#    anche se non è quella di partenza.
# I versi «in_attesa» hanno il problema dentro una parola: falliscono
# per impostazione predefinita.
import glob
import re

import pytest
import yaml

from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.scansione import _PATTERN_PAROLA, denominazione_tradizionale, indici_giunture, posizioni, tokenizza

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
DESINENZE = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
STIMATO = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")
PHONITALIA = carica_lessico_phonitalia("regole/lessico_phonitalia.yaml")

_SINALEFE = "^"
_DIALEFE = "˅"


def _casi():
    casi = []
    for percorso in sorted(glob.glob("test/metrica_nota/giunture/*.yaml")):
        with open(percorso, encoding="utf-8") as f:
            for caso in yaml.safe_load(f):
                marchi = [pytest.mark.xfail(strict=True, reason=caso["in_attesa"])] if "in_attesa" in caso else []
                casi.append(pytest.param(caso, id=caso["fonte"], marks=marchi))
    return casi


def _leggi_segni(segnato):
    """Il verso senza i segni, e i segni di Menichetti per giuntura:
    {i: "sinalefe" o "dialefe"} per la giuntura fra la parola i e la i + 1."""
    testo = segnato.replace("’", "'")
    parole = list(_PATTERN_PAROLA.finditer(testo))
    segni = {}
    for i, (a, b) in enumerate(zip(parole, parole[1:])):
        in_mezzo = testo[a.end() : b.start()]
        if _SINALEFE in in_mezzo:
            segni[i] = "sinalefe"
        elif _DIALEFE in in_mezzo:
            segni[i] = "dialefe"
    verso = re.sub(r"\s+", " ", testo.replace(_SINALEFE, "").replace(_DIALEFE, ""))
    return verso, segni


@pytest.mark.parametrize("caso", _casi())
def test_lettura_di_menichetti_raggiungibile(caso):
    verso, segni = _leggi_segni(caso["segni"])
    r = posizioni(verso, REGOLE, LESSICO, DESINENZE, STIMATO, PHONITALIA)
    giunture = indici_giunture(tokenizza(verso), REGOLE)
    bivi = [b for b in r.bivi if b.tipo == "sinalefe_dialefe"]
    assert len(giunture) == len(bivi)
    # 1. Le giunture che Menichetti segna sono tutte bivi del programma.
    assert set(segni) <= set(giunture), f"giunture non viste: {sorted(set(segni) - set(giunture))}"
    # 2. Con i suoi segni il verso può avere il nome atteso.
    posizioni_lettura = r.posizioni_effettive
    for i, b in zip(giunture, bivi):
        if segni.get(i, b.letture[0]) != b.letture[0]:
            posizioni_lettura += b.variazione
    dentro_le_parole = [b.variazione for b in r.bivi if b.tipo == "sineresi_dieresi"]
    possibili = {posizioni_lettura}
    for variazione in dentro_le_parole:
        possibili |= {n + variazione for n in possibili}
    nomi = {denominazione_tradizionale(n, r.clausola) for n in possibili}
    assert caso["denominazione"] in nomi, f"posizioni possibili: {sorted(possibili)}, clausola {r.clausola}"


def _versi():
    """I versi dei testi-cardine senza i segni, per i controlli che non
    dipendono dalla lettura di Menichetti."""
    versi = []
    for percorso in sorted(glob.glob("test/metrica_nota/giunture/*.yaml")):
        with open(percorso, encoding="utf-8") as f:
            for caso in yaml.safe_load(f):
                versi.append(pytest.param(_leggi_segni(caso["segni"])[0], id=caso["fonte"]))
    return versi


@pytest.mark.parametrize("verso", _versi())
def test_posizione_dei_bivi_dentro_il_verso(verso):
    # Ogni bivio cade in una posizione del verso, contata da 1 nella
    # lettura di partenza, e i bivi fra due parole seguono l'ordine del
    # verso (posizione dei bivi, 2026-10-06).
    r = posizioni(verso, REGOLE, LESSICO, DESINENZE, STIMATO, PHONITALIA)
    assert all(1 <= b.posizione_metrica <= r.posizioni_effettive for b in r.bivi)
    fra_parole = [b.posizione_metrica for b in r.bivi if b.tipo == "sinalefe_dialefe"]
    assert fra_parole == sorted(fra_parole)
