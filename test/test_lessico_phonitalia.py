# Questo file verifica come scripts/genera_lessico_phonitalia.py trova la
# sillaba tonica di una parola in PhonItalia, e il lessico che ne esce
# (regole/lessico_phonitalia.yaml).
#
# Dal 2026-10-06 l'accento non si conta più dalla fine della parola ma si
# trova allineando la vocale tonica di PhonItalia alle lettere della
# parola. Contare dalla fine sbagliava quando PhonItalia e il nostro
# sillabatore dividono diversamente le sillabe dopo la tonica: PhonItalia
# ha «fol.li.a», noi «fol-lia» (dittongo di default), e l'accento cadeva
# su «fol» .
import sys
from pathlib import Path

import pytest

from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.scansione import posizioni
from metrica.sillabazione import sillaba

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from genera_lessico_phonitalia import indice_tonico_allineato  # noqa: E402

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
DESINENZE = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
STIMATO = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")
PHONITALIA = carica_lessico_phonitalia("regole/lessico_phonitalia.yaml")
CULTISMI = REGOLE.dati["sineresi_dieresi_menichetti"]["desinenze_dotte_forza_iato"]


def _sillabe(parola):
    # La sillabazione usata davvero nella scansione (con i cultismi).
    return sillaba(parola, None, None, None, CULTISMI, None).sillabe


@pytest.mark.parametrize(
    "parola, sillabe_pi, tonica_pi, attesa",
    [
        # Parola, colonna PhoneSyll, colonna StressedSyllable (da 1), indice
        # atteso nelle NOSTRE sillabe (da 0). Righe vere di PhonItalia 1.10.
        ("follia", "fol.li.a", 2, 1),  # fol-lìa
        ("addio", "ad.di.o", 2, 1),  # ad-dìo
        ("andai", "an.da.i", 2, 1),  # an-dài
        ("acciai", "ac.ca.i", 2, 1),  # i solo grafica dopo c
        ("malinconia", "ma.lin.ko.ni.a", 4, 3),
        ("poesia", "po.e.si.a", 3, 2),
        ("ripensai", "ri.pen.sa.i", 3, 2),
        ("innocua", "in.nO.ku.a", 2, 1),
        ("compaiono", "kom.pa.i.o.no", 2, 1),  # com-pà-io-no, sdrucciola
        ("aereo", "a.E.re.o", 2, 1),
        ("guida", "Gwi.da", 1, 0),  # u semiconsonante (w)
        ("tavolo", "ta.vo.lo", 1, 0),
    ],
)
def test_vocale_tonica_allineata_alle_lettere(parola, sillabe_pi, tonica_pi, attesa):
    assert indice_tonico_allineato(parola, _sillabe(parola), sillabe_pi, tonica_pi) == attesa


def test_sillaba_di_phonitalia_con_due_vocali_non_si_allinea():
    # Ogni sillaba di PhonItalia deve avere una vocale sola: altrimenti la
    # parola si scarta invece di indovinare.
    assert indice_tonico_allineato("paura", _sillabe("paura"), "pau.ra", 1) is None


def test_lettere_che_non_corrispondono_non_si_allineano():
    # Una vocale di PhonItalia che non è fra le lettere della parola (una
    # pronuncia straniera, un refuso): la parola si scarta.
    assert indice_tonico_allineato("tavolo", _sillabe("tavolo"), "ta.vu.lo", 1) is None


@pytest.mark.parametrize(
    "parola, indice",
    [
        ("follia", 1),
        ("addio", 1),
        ("malinconia", 3),
        ("poesia", 2),
        ("oblio", 1),
        ("andai", 1),
        ("pensai", 1),
        ("ripensai", 2),
        # Corrette a mano il 2026-09-28: il metodo nuovo le ritrova da sé.
        ("acciai", 1),
        ("lasciai", 1),
        ("schiacciai", 1),
    ],
)
def test_lessico_rigenerato(parola, indice):
    assert PHONITALIA.dati["voci"][parola] == indice


def test_follia_in_fine_di_verso():
    # e, la, fol, lia: 4 posizioni col dittongo di default, l'accento
    # sull'ultima, quindi verso tronco e quinario, come «fol-lì-a» letto
    # con lo iato (5 posizioni, piano). Prima del 2026-10-06 l'accento
    # cadeva su «fol» e il verso usciva quaternario.
    # Dal 2026-10-08 (regola S17, §D.27) la lettura di partenza in fine
    # di verso è proprio «fol-lì-a»: 5 posizioni, piano, quinario.
    r = posizioni("e la follia", REGOLE, LESSICO, DESINENZE, STIMATO, PHONITALIA)
    assert r.posizioni_effettive == 5
    assert r.clausola == "piana"
    assert r.denominazione == "quinario"


def test_compaiono_in_fine_di_verso_e_sdrucciolo():
    # com-pà-io-no: l'accento torna sulla sillaba giusta, verso sdrucciolo.
    r = posizioni("ora compaiono", REGOLE, LESSICO, DESINENZE, STIMATO, PHONITALIA)
    assert r.clausola == "sdrucciola"


# Dal 2026-10-07 (correzione «Tutte
# insieme»): il lessico contiene tutte le parole di PhonItalia, non solo il
# vocabolario del pilota; anche quelle coperte da una desinenza di
# Canepari, che prima vinceva anche dove sbagliava; e le righe di tutti i
# codici documentati della colonna "checked", che segna le modifiche fra
# due versioni del lessico, non un controllo degli autori.
@pytest.mark.parametrize(
    "parola, indice",
    [
        # Coperte da una desinenza, che le leggeva sdrucciole.
        ("antico", 1),
        ("amico", 1),
        ("piacere", 1),
        # Codice 2 (prima escluse: tutte le parole con /g/).
        ("guerra", 0),
        ("luogo", 0),
        # Fuori dal vocabolario del pilota (benchmark su Montale).
        ("zenzero", 0),
        ("bambole", 0),
        ("zoccoli", 0),
    ],
)
def test_lessico_con_tutte_le_parole(parola, indice):
    assert PHONITALIA.dati["voci"][parola] == indice


def test_codici_della_colonna_checked():
    from genera_lessico_phonitalia import CODICI, estrai_voci

    assert CODICI == {"1", "2", "11", "12", "101", "102", "111", "112"}
    intestazione = "word\tPhoneSyll\tchecked\tSumSylls\tStressedSyllable"
    righe = [
        "guerra\tGwEr.ra\t2\t2\t1",  # nessuna modifica fra 1.01 e 1.10
        "invase\tin.va.se\t12\t3\t2",  # accento corretto nella 1.10
        "strana\tstra.na\t13\t2\t1",  # codice non documentato
    ]
    letture = estrai_voci("\n".join([intestazione] + righe))
    assert set(letture) == {"guerra", "invase"}


def test_desinenza_non_vince_su_phonitalia():
    # «antico» letto sdrucciolo dalla desinenza: il verso usciva con una
    # sillaba in meno nel nome .
    r = posizioni("un amico antico", REGOLE, LESSICO, DESINENZE, STIMATO, PHONITALIA)
    assert r.clausola == "piana"
    w = sillaba("antico", LESSICO, DESINENZE, STIMATO, CULTISMI, PHONITALIA)
    assert w.fonte_accento == "phonitalia"
