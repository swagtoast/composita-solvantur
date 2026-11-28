# Questo file verifica il riconoscimento delle sequenze di piedi ritmici
# (metrica/piedi.py): accanto al conteggio e alla notazione ˘/´, il
# programma registra le sequenze di piedi uguali che la notazione contiene.
#
# registrare, a fianco del computo
# sillabico-accentuale, gli eventuali pattern di piedi ritmici, spondeo
# incluso. I piedi sono un'annotazione: non cambiano posizioni, nome del
# verso né notazione. Le soglie sono provvisorie .
#
# Testi-cardine: i versi di Palazzeschi e di Pascoli che Menichetti legge
# come anfibrachi (MI pp. 31-32 e 47) e la lettura anapestica di Pavese,
# I mari del Sud 69, con la dialefe di Menichetti (p. 358).
import copy
import json

import pytest

from metrica.accento import accento, accento_e_parole
from metrica.cli import main
from metrica.piedi import SequenzaDiPiedi, cellule_ritmiche, descrivi, in_piedi, sequenze_di_piedi
from metrica.regole import (
    RegoleMetriche,
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.scansione import posizioni

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
# Tutti i livelli del lessico, come nei comandi e nella demo.
LIVELLI = (
    carica_desinenze_canepari("regole/desinenze_canepari.yaml"),
    carica_lessico_stimato("regole/lessico_accenti_stimato.yaml"),
    carica_lessico_phonitalia("regole/lessico_phonitalia.yaml"),
)


def _sequenze_del_verso(verso: str) -> tuple[tuple[str | None, ...], tuple[SequenzaDiPiedi, ...]]:
    r = posizioni(verso, REGOLE, LESSICO, *LIVELLI)
    simboli, parole = accento_e_parole(r, REGOLE, LESSICO, *LIVELLI)
    return simboli, sequenze_di_piedi(simboli, REGOLE, parole)


def _stringa(s: str) -> tuple[str | None, ...]:
    return tuple(None if c == "?" else c for c in s)


def test_inventario_con_lo_spondeo():
    # L'inventario chiuso del protocollo (§6) più lo spondeo, aggiunto in
    # forma provvisoria .
    cellule = cellule_ritmiche(REGOLE)
    assert cellule["giambo"] == "˘´"
    assert cellule["peonio_IV"] == "˘˘˘´"
    assert cellule["spondeo"] == "´´"
    assert len(cellule) == 10


def test_palazzeschi_quattro_anfibrachi():
    # A palazzo Oro Ror: «costruito sulla ripetizione del modulo ˘´˘»
    # (MI p. 47). La prima sequenza copre tutto il verso.
    simboli, sequenze = _sequenze_del_verso("In riva allo stagno s'innalza il palazzo")
    prima = sequenze[0]
    assert (prima.piede, prima.ripetizioni, prima.inizio, prima.fine) == ("anfibraco", 4, 1, 12)
    assert prima.tutto_il_verso
    assert (prima.anacrusi, prima.clausola, prima.posizioni_incerte) == (0, 0, 0)
    # Il primo confine cade dentro «allo»: «In rì-va^al | lo stà-gno».
    assert prima.confini_dentro_parola == 1
    assert in_piedi(simboli, prima) == "˘´˘ ˘´˘ ˘´˘ ˘´˘"


def test_palazzeschi_cinque_anfibrachi():
    _, sequenze = _sequenze_del_verso("soltanto lo stagno lo guarda perenne e lo specchia")
    assert (sequenze[0].piede, sequenze[0].ripetizioni, sequenze[0].tutto_il_verso) == ("anfibraco", 5, True)


def test_palazzeschi_con_una_posizione_incerta():
    # «Già» ha l'accento opzionale e resta senza simbolo: la sequenza la
    # attraversa e lo dice (Menichetti: le parole ad accento opzionale si
    # promuovono o si sopprimono secondo il modello, p. 372).
    simboli, sequenze = _sequenze_del_verso("Già lenta l'orchestra incomincia la danza")
    prima = sequenze[0]
    assert (prima.piede, prima.ripetizioni, prima.tutto_il_verso) == ("anfibraco", 4, True)
    assert prima.posizioni_incerte == 1
    assert in_piedi(simboli, prima) == "?´˘ ˘´˘ ˘´˘ ˘´˘"


def test_verso_breve_di_due_piedi():
    # «la notte è profonda» (Palazzeschi, MI p. 47): due anfibrachi che
    # coprono tutto il verso bastano.
    _, sequenze = _sequenze_del_verso("la notte è profonda")
    assert (sequenze[0].piede, sequenze[0].ripetizioni, sequenze[0].tutto_il_verso) == ("anfibraco", 2, True)


def test_pascoli_tripodia_di_anfibrachi():
    # «Soletto su l'orlo di un lago»: per Menichetti «una tripodia di
    # anfibrachi» (pp. 31-32), con i confini dei piedi sui confini di
    # parola. Le letture dattilica e anapestica di Contini e di Bigi
    # chiudono con un piede incompleto o cominciano con un accento: dal
    # 2026-10-14 (, §D.20) ci sono anche loro, dopo,
    # con l'accento fuori dai piedi segnalato.
    simboli, sequenze = _sequenze_del_verso("Soletto su l'orlo di un lago")
    assert [descrivi(s) for s in sequenze] == [
        "anfibraco ×3, tutto il verso",
        "dattilo ×2, tutto il verso, anacrusi 1, catalessi con accento (2)",
        "anapesto ×2, tutto il verso, anacrusi 2 con accento",
    ]
    prima = sequenze[0]
    assert (prima.piede, prima.ripetizioni, prima.tutto_il_verso, prima.confini_dentro_parola) == (
        "anfibraco",
        3,
        True,
        0,
    )
    assert in_piedi(simboli, prima) == "˘´˘ ˘´˘ ˘´˘"


def test_pavese_con_la_dialefe_di_menichetti():
    # I mari del Sud 69 letto con la dialefe (MI p. 358): accenti in 3ª,
    # 6ª, 9ª e 12ª. La stessa stringa si divide in anapesti, in anfibrachi
    # con una sillaba d'anacrusi e in tre dattili: il programma le elenca
    # tutte, e mette prima quella senza anacrusi (MI p. 32, primo criterio).
    # Dal 2026-10-14 anche i dattili coprono tutto il verso, con un piede
    # incompleto e accentato in fondo (catalessi tonica): vengono dopo.
    simboli = _stringa("˘˘´˘˘´˘˘´˘˘´˘")
    sequenze = sequenze_di_piedi(simboli, REGOLE)
    assert [(s.piede, s.ripetizioni, s.tutto_il_verso) for s in sequenze] == [
        ("anapesto", 4, True),
        ("anfibraco", 4, True),
        ("dattilo", 3, True),
    ]
    assert (sequenze[0].anacrusi, sequenze[0].clausola) == (0, 1)
    assert (sequenze[1].anacrusi, sequenze[1].clausola) == (1, 0)
    assert in_piedi(simboli, sequenze[0]) == "˘˘´ ˘˘´ ˘˘´ ˘˘´ [˘]"
    assert in_piedi(simboli, sequenze[1]) == "[˘] ˘´˘ ˘´˘ ˘´˘ ˘´˘"
    assert in_piedi(simboli, sequenze[2]) == "[˘˘] ´˘˘ ´˘˘ ´˘˘ [´˘]"


def test_sequenza_dentro_un_verso_piu_lungo():
    # «Nel mezzo del cammin di nostra vita»: accenti in 2ª, 6ª, 8ª e 10ª.
    # Dalla 5ª alla 10ª tre giambi, dalla 6ª all'11ª tre trochei: due
    # divisioni della stessa sequenza, nessuna delle due su tutto il verso.
    _, sequenze = _sequenze_del_verso("Nel mezzo del cammin di nostra vita")
    assert [(s.piede, s.ripetizioni, s.inizio, s.fine, s.tutto_il_verso) for s in sequenze] == [
        ("giambo", 3, 5, 10, False),
        ("trocheo", 3, 6, 11, False),
    ]


def test_due_piedi_uguali_in_un_verso_lungo_non_bastano():
    # Due giambi di seguito ci sono in quasi ogni verso (sul corpus pilota,
    # con due ripetizioni il 71% dei versi avrebbe una sequenza): sotto le
    # tre ripetizioni una sequenza conta solo se copre tutto il verso.
    assert sequenze_di_piedi(_stringa("´˘˘˘´˘´˘˘´˘"), REGOLE) == ()


def test_niente_finestre_sovrapposte():
    # Protocollo §6 (R2): una sequenza di tre anapesti è una sola
    # sequenza, non due coppie sovrapposte né tre finestre.
    sequenze = sequenze_di_piedi(_stringa("˘˘´˘˘´˘˘´"), REGOLE)
    anapesti = [s for s in sequenze if s.piede == "anapesto"]
    assert [(s.ripetizioni, s.inizio, s.fine) for s in anapesti] == [(3, 1, 9)]


def test_spondeo_due_posizioni_forti_di_seguito():
    # Lo spondeo ´´ si registra anche da solo: corrisponde all'accento
    # ribattuto (Menichetti, Metrica italiana, 1993, pp. 403-406).
    sequenze = sequenze_di_piedi(_stringa("˘´˘´´˘˘˘´˘"), REGOLE)
    spondei = [s for s in sequenze if s.piede == "spondeo"]
    assert [(s.ripetizioni, s.inizio, s.fine) for s in spondei] == [(1, 4, 5)]
    assert descrivi(spondei[0]) == "spondeo, posizioni 4-5"


def test_spondeo_solo_con_accenti_noti():
    # Una posizione senza simbolo accanto a una forte non fa uno spondeo:
    # sarebbe uno spondeo a ogni «è» o «più» dopo una parola tonica.
    sequenze = sequenze_di_piedi(_stringa("˘´?˘˘´˘"), REGOLE)
    assert [s for s in sequenze if s.piede == "spondeo"] == []


def test_un_piede_fatto_solo_di_posizioni_incerte_non_conta():
    assert sequenze_di_piedi(_stringa("??????"), REGOLE) == ()


def test_descrizione_breve():
    simboli = _stringa("˘˘´˘˘´˘˘´˘˘´˘")
    sequenze = sequenze_di_piedi(simboli, REGOLE)
    assert descrivi(sequenze[0]) == "anapesto ×4, tutto il verso"
    assert descrivi(sequenze[1]) == "anfibraco ×4, tutto il verso, anacrusi 1"
    assert descrivi(sequenze[2]) == "dattilo ×3, tutto il verso, anacrusi 2, catalessi con accento (2)"


def test_le_soglie_si_leggono_dalle_regole():
    # Le soglie sono regole metriche: stanno in regole/scansione.yaml,
    # non nel codice.
    dati = copy.deepcopy(REGOLE.dati)
    dati["piedi_ritmici"]["ripetizioni_minime"] = 2
    regole = RegoleMetriche(dati=dati, hash="prova", percorso="prova")
    sequenze = sequenze_di_piedi(_stringa("´˘˘˘´˘´˘˘´˘"), regole)
    assert ("giambo", 2) in [(s.piede, s.ripetizioni) for s in sequenze]


def test_senza_la_sezione_niente_piedi():
    # Regola P5: una regola provvisoria senza la sua sezione non vale.
    dati = copy.deepcopy(REGOLE.dati)
    del dati["piedi_ritmici"]
    regole = RegoleMetriche(dati=dati, hash="prova", percorso="prova")
    assert sequenze_di_piedi(_stringa("˘˘´˘˘´˘˘´˘˘´˘"), regole) == ()


def test_i_piedi_non_cambiano_la_notazione():
    r = posizioni("In riva allo stagno s'innalza il palazzo", REGOLE, LESSICO, *LIVELLI)
    simboli, _ = accento_e_parole(r, REGOLE, LESSICO, *LIVELLI)
    assert simboli == accento(r, REGOLE, LESSICO, *LIVELLI)


def test_mostra_verso_stampa_i_piedi(capsys):
    main(["mostra-verso", "Soletto su l'orlo di un lago"])
    uscita = capsys.readouterr().out
    assert "piedi: anfibraco ×3, tutto il verso" in uscita
    assert "˘´˘ ˘´˘ ˘´˘" in uscita


def test_scandisci_scrive_i_piedi(tmp_path):
    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(
        json.dumps(
            {"id": "0001", "poeta": "A", "titolo": "T", "raccolta": "R",
             "versi": [{"n": 1, "testo": "la notte è profonda"}, {"n": 2, "testo": "il mare"}]},
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    uscita = tmp_path / "scansione.jsonl"
    main(["scandisci", str(corpus), "-o", str(uscita)])
    righe = [json.loads(r) for r in uscita.read_text(encoding="utf-8").splitlines()]
    assert righe[0]["piedi"][0]["piede"] == "anfibraco"
    assert righe[0]["piedi"][0]["ripetizioni"] == 2
    assert righe[0]["piedi"][0]["tutto_il_verso"] is True
    assert righe[0]["piedi"][0]["in_piedi"] == "˘´˘ ˘´˘"
    assert righe[1]["piedi"] == []


def test_mari_del_sud_accento_prima_del_primo_piede():
    # l'accento prima
    # del primo piede è ammesso, purché segnalato e non più lungo del piede.
    # Pavese, I mari del Sud v. 17: accento di parola in 1ª, anapesti dalla
    # 3ª (MI p. 134).
    simboli = _stringa("´˘´˘˘´˘˘´˘˘´˘")
    sequenze = sequenze_di_piedi(simboli, REGOLE)
    anapesti = [s for s in sequenze if s.piede == "anapesto" and s.tutto_il_verso]
    assert anapesti
    assert (anapesti[0].anacrusi, anapesti[0].anacrusi_tonica, anapesti[0].ripetizioni) == (3, True, 3)
    assert descrivi(anapesti[0]) == "anapesto ×3, tutto il verso, anacrusi 3 con accento"
    assert in_piedi(simboli, anapesti[0]) == "[´˘´] ˘˘´ ˘˘´ ˘˘´ [˘]"


def test_anacrusi_non_piu_lunga_del_piede():
    # Quattro posizioni prima di un giambo eccedono il piede: niente «tutto
    # il verso».
    sequenze = sequenze_di_piedi(_stringa("´˘˘˘˘´˘´˘´"), REGOLE)
    assert not any(s.piede == "giambo" and s.tutto_il_verso for s in sequenze)


def test_catalessi_tonica_non_piu_lunga_del_piede():
    # Dopo l'ultimo anfibraco un tratto con un accento più lungo del piede
    # non è una catalessi.
    sequenze = sequenze_di_piedi(_stringa("˘´˘˘´˘˘´˘˘˘˘´"), REGOLE)
    assert not any(s.piede == "anfibraco" and s.tutto_il_verso for s in sequenze)


def test_senza_la_voce_anacrusi_di_sole_deboli():
    # Regola P5: senza la voce anacrusi_e_catalessi torna la regola di prima.
    dati = copy.deepcopy(REGOLE.dati)
    del dati["piedi_ritmici"]["anacrusi_e_catalessi"]
    regole = RegoleMetriche(dati=dati, hash="prova", percorso="prova")
    sequenze = sequenze_di_piedi(_stringa("´˘´˘˘´˘˘´˘˘´˘"), regole)
    assert not any(s.piede == "anapesto" and s.tutto_il_verso for s in sequenze)


def test_sostituzioni_nell_anapesto_di_pavese():
    # MI p. 134: nello schema di quattro anapesti un peone IV a metà verso
    # (˘˘˘´) e il giambo (˘´) al 2°, 3° o 4° posto.
    simboli = _stringa("˘˘´˘˘˘´˘˘´˘˘´˘")
    sequenze = sequenze_di_piedi(simboli, REGOLE)
    prima = [s for s in sequenze if s.piede == "anapesto"][0]
    assert (prima.ripetizioni, prima.tutto_il_verso, prima.sostituzioni) == (4, True, ((2, "peonio_IV"),))
    assert in_piedi(simboli, prima) == "˘˘´ ˘˘˘´ ˘˘´ ˘˘´ [˘]"
    assert descrivi(prima) == "anapesto ×4, tutto il verso, peonio_IV al 2° posto"
    simboli = _stringa("˘˘´˘´˘˘´˘˘´˘")
    prima = [s for s in sequenze_di_piedi(simboli, REGOLE) if s.piede == "anapesto"][0]
    assert (prima.ripetizioni, prima.sostituzioni) == (4, ((2, "giambo"),))


def test_il_peone_non_chiude_la_sequenza():
    # Il peone IV sta «a metà»: non è mai l'ultimo piede.
    sequenze = sequenze_di_piedi(_stringa("˘˘´˘˘´˘˘´˘˘˘´"), REGOLE)
    assert all(not s.sostituzioni or s.sostituzioni[-1][0] < s.ripetizioni for s in sequenze if s.piede == "anapesto")


def test_criterio_3_trisillabe_tronche_nell_anapesto():
    # MI p. 32, terzo criterio, come prova a favore .
    _, sequenze = _sequenze_del_verso("e ritornò, ritornò, ritornò")
    anapesti = [s for s in sequenze if s.piede == "anapesto" and s.tutto_il_verso]
    assert anapesti and anapesti[0].parole_a_favore == 3
    assert "3 trisillabe tronche nei piedi" in descrivi(anapesti[0])


def test_criterio_3_sdrucciola_nel_dattilo():
    _, sequenze = _sequenze_del_verso("Anima ignara che torni dall'acqua")
    dattili = [s for s in sequenze if s.piede == "dattilo"]
    assert dattili and dattili[0].parole_a_favore == 1
