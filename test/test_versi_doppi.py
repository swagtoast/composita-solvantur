# Questo file verifica i versi doppi e composti (metrica/versi_doppi.py):
# un verso lungo letto come due versi di seguito, con ogni membro contato
# come un verso a sé.
#
# , regole di Menichetti e di
# Giovannetti e Lavezzi applicate il 2026-10-14: ogni membro si conta come
# un verso (MI pp. 135-137, 169, 243); alla giuntura sinalefe e dialefe
# restano tutte e due (MI pp. 136, 152, 165, 358-359; G-L pp. 241-244);
# la cesura non si sceglie (MI p. 144; G-L pp. 242-244).
#
# Testi-cardine: Gozzano, L'amica di nonna Speranza (novenari doppi) e Le
# due strade (settenari doppi, martelliani).
import copy
import json

from metrica.ipotesi import Ipotesi, graduatoria
from _riferimento_prova import frequenze_di_prova
from metrica.regole import (
    RegoleMetriche,
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.reticolo import reticolo_del_verso
from metrica.versi_doppi import descrivi

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
LIVELLI = (
    carica_desinenze_canepari("regole/desinenze_canepari.yaml"),
    carica_lessico_stimato("regole/lessico_accenti_stimato.yaml"),
    carica_lessico_phonitalia("regole/lessico_phonitalia.yaml"),
)
FREQUENZE = frequenze_di_prova()


def _reticolo(verso, regole=REGOLE):
    return reticolo_del_verso(verso, regole, LESSICO, *LIVELLI)


def test_novenario_doppio_di_gozzano():
    # L'amica di nonna Speranza: «Loreto impagliato ed il busto | d'Alfieri,
    # di Napoleone», due novenari.
    r = _reticolo("Loreto impagliato ed il busto d'Alfieri, di Napoleone")
    coppie = {(d.membri[0].split()[-1], d.partenza) for d in r.divisioni}
    assert ("busto", (9, 9)) in coppie
    divisione = next(d for d in r.divisioni if d.partenza == (9, 9))
    assert descrivi(divisione).startswith("9 + 9 dopo «busto» (novenario + novenario")


def test_la_cesura_non_cade_dopo_una_parola_atona():
    # Il primo membro chiude con la sua clausola: mai dopo un articolo, una
    # preposizione, un pronome atono o una congiunzione.
    r = _reticolo("Nel mezzo del cammin di nostra vita")
    ultime = {d.membri[0].split()[-1] for d in r.divisioni}
    assert not ultime & {"Nel", "del", "di"}


def test_giuntura_vocalica_con_le_due_letture():
    # «Signorina Felicita, a quest'ora | scende la sera...»: due
    # endecasillabi; fra «quest'ora» e «scende» non c'è giuntura vocalica.
    r = _reticolo("Signorina Felicita, a quest'ora scende la sera nel giardino antico")
    dopo_ora = next(d for d in r.divisioni if d.membri[0].endswith("quest'ora"))
    assert dopo_ora.partenza == (11, 11)
    assert not dopo_ora.giuntura_vocalica


def test_quinario_doppio_senza_primo_membro_tronco():
    # MI p. 432: nel quinario doppio il primo membro non è tronco.
    r = _reticolo("O cavallina, cavallina storna")
    for d in r.divisioni:
        if d.nomi[0].endswith("tronco"):
            assert (5, 5) not in d.coppie()


def test_senza_la_sezione_nessuna_divisione():
    # Regola P5.
    dati = copy.deepcopy(REGOLE.dati)
    del dati["versi_doppi"]
    regole = RegoleMetriche(dati=dati, hash="prova", percorso="prova")
    assert _reticolo("Loreto impagliato ed il busto d'Alfieri, di Napoleone", regole).divisioni == ()


def test_i_versi_corti_non_si_dividono():
    # Sotto le nove posizioni (sezione versi_doppi, posizioni_minime) il
    # verso non si divide.
    assert _reticolo("La donzelletta vien dalla campagna").divisioni != ()
    assert _reticolo("in sul calar del sole").divisioni == ()


def test_gozzano_le_due_strade_settenari_doppi():
    # Guido Gozzano, Le due strade (I colloqui, 1911; pubblico dominio):
    # martelliani, cioè settenari doppi (Menichetti, Metrica italiana, pp. 135-138).
    versi_gozzano = [
        "Tra bande verdigialle d'innumeri ginestre",
        "la bella strada alpestre scendeva nella valle.",
        "Andavo con l'Amica, recando nell'ascesa",
        "la triste che già pesa nostra catena antica;",
    ]
    from pathlib import Path
    if Path("corpus/poesie_pilota.jsonl").exists():
        with open("corpus/poesie_pilota.jsonl", encoding="utf-8") as f:
            poesia = next(p for p in map(json.loads, f) if p["id"] == "0045")
        versi_gozzano = [v["testo"] for v in poesia["versi"]]
    reticoli = [_reticolo(t) for t in versi_gozzano]
    g = graduatoria(reticoli, REGOLE, FREQUENZE)
    assert g[0].ipotesi == Ipotesi("verso_doppio", (7,))
    assert g[0].nome() == "versi doppi: settenari doppi"
    assert not g[0].resistenze
