# Questo file verifica metrica/giunture.py: quali lettere sono vocali nella
# giuntura fra due parole e quale di esse porta l'accento di frase, come in
# Menichetti, Metrica italiana, cap. 4 (p. 342 e la griglia delle pp.
# 343-347). v = vocale atona, v́ = vocale tonica, vv = due vocali, «?» =
# accento opzionale o sconosciuto.
import pytest

from metrica.giunture import lettera_tonica, vocali_finali, vocali_iniziali
from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.sillabazione import sillaba

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
DESINENZE = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
STIMATO = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")
PHONITALIA = carica_lessico_phonitalia("regole/lessico_phonitalia.yaml")
CULTISMI = REGOLE.dati["sineresi_dieresi_menichetti"]["desinenze_dotte_forza_iato"]


def _sillaba(parola):
    return sillaba(parola, LESSICO, DESINENZE, STIMATO, CULTISMI, PHONITALIA)


def _fine(parola):
    return vocali_finali(parola, _sillaba(parola), REGOLE).etichetta()


def _inizio(parola):
    return vocali_iniziali(parola, _sillaba(parola), REGOLE).etichetta()


@pytest.mark.parametrize(
    "parola, attesa",
    [
        ("faccia", "v"),  # i solo grafica (p. 342)
        ("figlio", "v"),
        ("lingua", "v"),  # u dopo g (p. 342)
        ("acqua", "v"),
        ("dubbio", "v"),  # i semiconsonante dopo consonante doppia (p. 342)
        ("gioia", "v"),  # i fra due vocali
        ("patria", "vv"),  # nesso scindibile: due vocali (p. 342)
        ("città", "v́"),
        ("voi", "v́v"),  # pronome tonico
        ("lui", "v́v"),
        ("tuoi", "vv?"),  # possessivo: accento opzionale (p. 354); u semiconsonante
        ("più", "v?"),  # i semiconsonante (p. 342), accento opzionale
        ("mio", "vv?"),
        ("e", "v"),  # congiunzione atona
        ("è", "v?"),  # accento opzionale (p. 342: «tranello»)
        ("una", "v"),  # articolo
        ("della", "v"),  # preposizione articolata
    ],
)
def test_vocali_finali(parola, attesa):
    assert _fine(parola) == attesa


@pytest.mark.parametrize(
    "parola, attesa",
    [
        ("anima", "v́"),
        ("amata", "v"),
        ("ieri", "v́"),  # i semiconsonante (p. 342)
        ("uomo", "v́"),
        ("aereo", "vv́"),  # griglia, tipo 14: «delle^ aeree»
        ("aiuto", "v"),  # i fra due vocali: la giuntura vede la a
        ("una", "v"),  # articolo: atono (p. 336)
        ("alla", "v"),
        ("io", "vv?"),  # pronome soggetto: accento opzionale (p. 335)
        ("ha", "v?"),  # la h non conta
        ("hanno", "v́"),
        ("oh", "v́"),  # interiezione tonica (p. 354)
    ],
)
def test_vocali_iniziali(parola, attesa):
    assert _inizio(parola) == attesa


def test_vocale_tonica_in_fine_di_parola_senza_accento_scritto():
    # «oblìo» con l'accento scritto: la i è tonica.
    assert lettera_tonica("oblìo", _sillaba("oblìo")) == 3
    # «andai»: la a della sillaba finale, se l'accento è sull'ultima.
    r = sillaba("andai", lessico_stimato=None)
    assert lettera_tonica("andai", r) is None  # accento sconosciuto senza lessici
