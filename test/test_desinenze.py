# Questo file verifica le regole di desinenza (metrica/desinenze.py): che
# venga trovata la desinenza giusta anche quando più di una potrebbe
# corrispondere, e che i casi limite (nessuna corrispondenza, o un
# risultato che uscirebbe dai confini della parola) siano gestiti senza
# inventare una risposta.
import pytest

from metrica.desinenze import indice_tonico_da_desinenza, trova_regola
from metrica.regole import carica_desinenze_canepari
from metrica.sillabazione import sillaba

DESINENZE = carica_desinenze_canepari("regole/desinenze_canepari.yaml")


def test_trova_regola_desinenza_nota():
    regola = trova_regola("istruzione", DESINENZE)
    assert regola is not None
    assert regola["distanza_da_fine"] == 1  # piana: istru-ZIO-ne


def test_trova_regola_sceglie_la_corrispondenza_piu_lunga():
    # "emisfero" termina sia in "-fero" (sdrucciola) sia nella più
    # specifica "-sfero" (piana): deve vincere quella più lunga.
    regola = trova_regola("emisfero", DESINENZE)
    assert regola is not None
    assert regola["distanza_da_fine"] == 1


def test_trova_regola_nessuna_corrispondenza():
    # Una sequenza di lettere che non è una parola italiana e non
    # corrisponde a nessuna desinenza nota: nessuna regola deve scattare.
    assert trova_regola("xyz", DESINENZE) is None


def test_trova_regola_non_su_parola_uguale_alla_desinenza():
    # "rai" non deve far scattare la desinenza "-rai" se non c'è un
    # radicale davanti (evita corrispondenze degeneri).
    assert trova_regola("rai", DESINENZE) is None


def test_indice_tonico_da_desinenza_valori_validi():
    # Conversione "distanza dalla fine" -> "numero della sillaba", nei
    # casi normali in cui il risultato cade dentro la parola.
    assert indice_tonico_da_desinenza(4, 1) == 2
    assert indice_tonico_da_desinenza(2, 0) == 1


def test_indice_tonico_da_desinenza_fuori_intervallo():
    # Se la distanza dichiarata è troppo grande per la parola (più
    # sillabe di quante ne abbia davvero), il risultato deve essere None,
    # non un numero negativo o comunque privo di senso.
    assert indice_tonico_da_desinenza(2, 5) is None


# Correzioni del 2026-10-05, verificate sulla trascrizione di Canepari: in otto desinenze il
# valore calcolato da espeak-ng sulla parola di esempio non coincideva con
# la trascrizione che Canepari stesso dà nell'appendice (§1.12). Ogni
# parola di esempio deve ricevere dalla sua desinenza la sillaba tonica
# della trascrizione di Canepari, citata a fianco (in maiuscolo la tonica
# nella nostra divisione in sillabe).
CASI_TRASCRIZIONE_CANEPARI = [
    ("microcefalo", "mikroˈtʃɛfalo", 2),  # mi-cro-CE-fa-lo
    ("fedifrago", "feˈdifrago", 1),  # fe-DI-fra-go
    ("transfuga", "ˈtransfuga", 0),  # TRANS-fu-ga
    ("febbrifugo", "febˈbrifugo", 1),  # feb-BRI-fu-go
    ("bigamo", "ˈbigamo", 0),  # BI-ga-mo
    ("osteotomo", "osteˈɔtomo", 2),  # o-ste-O-to-mo
    ("baritono", "baˈritono", 1),  # ba-RI-to-no
    ("dovrai", "doˈvrai", 1),  # do-VRAI: tronca, come vorrei
    # Corretta il 2026-10-09, verificata sulla trascrizione di Canepari: -fito è sdrucciola.
    ("tallofito", "talˈlɔfito", 1),  # tal-LO-fi-to
    # Invariata, anche se Canepari trascrive /ˈdiodo/ con lo iato: la
    # nostra divisione di partenza fa di «io» un dittongo (dio-do,
    # pe-rio-do), e con la distanza 2 l'accento cadrebbe fuori dalla
    # parola (diodo) o sulla sillaba sbagliata (PE-rio-do).
    ("diodo", "ˈdiodo", 0),  # DIO-do
    # Invariata: Canepari trascrive -iatra piana. Con la distanza 2 la
    # nostra divisione psi-chia-tra metterebbe l'accento su «psi».
    ("psichiatra", "psiˈkjatra", 1),  # psi-CHIA-tra
]


@pytest.mark.parametrize(
    "parola, trascrizione, tonica", CASI_TRASCRIZIONE_CANEPARI, ids=[c[0] for c in CASI_TRASCRIZIONE_CANEPARI]
)
def test_desinenza_come_la_trascrizione_di_canepari(parola, trascrizione, tonica):
    r = sillaba(parola, desinenze=DESINENZE)
    assert r.fonte_accento == "desinenza"
    assert r.accento_lessicale == tonica


# Parole del corpus che prendono l'accento da quelle desinenze, con la
# sillaba tonica che dà PhonItalia (Bergamo non c'è, ma è certa).
CASI_CORPUS = [
    ("mettono", 0),  # MET-to-no
    ("permettono", 1),  # per-MET-to-no
    ("monotono", 1),  # mo-NO-to-no
    ("sarai", 1),  # sa-RAI
    ("entrai", 1),  # en-TRAI
    ("dimenticherai", 4),  # di-men-ti-che-RAI
    ("bergamo", 0),  # BER-ga-mo
]


@pytest.mark.parametrize("parola, tonica", CASI_CORPUS)
def test_desinenza_corretta_sulle_parole_del_corpus(parola, tonica):
    r = sillaba(parola, desinenze=DESINENZE)
    assert r.fonte_accento == "desinenza"
    assert r.accento_lessicale == tonica


# Altre parole con le stesse due desinenze (2026-10-09), fuori
# dall'appendice: -fito sdrucciola, -iodo con la tonica sulla i.
@pytest.mark.parametrize("parola, tonica", [("neofito", 1), ("epifito", 1), ("periodo", 1), ("triodo", 0)])
def test_fito_e_iodo_su_altre_parole(parola, tonica):
    r = sillaba(parola, desinenze=DESINENZE)
    assert r.fonte_accento == "desinenza"
    assert r.accento_lessicale == tonica
