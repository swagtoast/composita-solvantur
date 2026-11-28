# Questo file verifica la notazione ritmica ˘/´ (metrica/accento.py):
# lunghezza corretta, articoli/preposizioni sempre deboli, accento
# lessicale marcato dove noto, e nessun simbolo indovinato dove non lo è.
import json

import pytest

from metrica.accento import accento
from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.scansione import posizioni

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")


def test_lunghezza_sempre_pari_alle_posizioni_effettive():
    # La sequenza di simboli deve avere sempre un simbolo per ogni
    # posizione del verso, mai uno di più o uno di meno.
    r = posizioni("Nel mezzo del cammin di nostra vita", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert len(simboli) == r.posizioni_effettive


def test_articolo_non_ha_accento_strutturale():
    # "il" (posizione 0) è un articolo: nessun ictus per regola dichiarata,
    # indipendentemente dal lessico.
    r = posizioni("il mare", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert simboli[0] == "˘"


def test_parola_in_lessico_marca_la_sillaba_tonica():
    # Due parole comuni, entrambe nel lessico verificato: ci si aspetta il
    # simbolo forte esattamente sulla sillaba tonica di ciascuna.
    r = posizioni("nostra vita", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    # "nostra" (nos-tra, tonica su "nos") + "vita" (vi-ta, tonica su "vi")
    assert simboli == ("´", "˘", "´", "˘")


def test_parola_sconosciuta_resta_indeterminata():
    # Parole non presenti in nessun lessico: tutti i simboli devono
    # restare assenti (None), mai indovinati per riempire lo schema.
    r = posizioni("sdilinquimento vasto", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert all(s is None for s in simboli)


def test_lunghezza_pari_alle_posizioni_con_gruppi_di_vocali():
    # Stessa invariante sui versi con i gruppi di tre vocali corretti il
    # 2026-09-28 (vuoi, quïete): un simbolo per ogni posizione contata.
    for verso in ["vuoi.» «Perché piangi?» La novizia tace.", "in sublime quïete,"]:
        r = posizioni(verso, REGOLE, LESSICO)
        simboli = accento(r, REGOLE, LESSICO)
        assert len(simboli) == r.posizioni_effettive


# --- Sinalefi di seguito (2026-09-28) ---
# Con due o più sinalefi di seguito tre o più sillabe formano una sola
# posizione («la casa è in fiamme»: sa‿è‿in). La notazione ne fondeva solo
# due alla volta e usciva con un simbolo di troppo: 697 versi del corpus
# pilota. .


def test_due_sinalefi_di_seguito_un_simbolo_solo():
    # la, ca, sa‿è‿in, fiam, me. La regola di fusione vale per tutta la
    # catena: sa e in sono deboli, è resta ignota, quindi la posizione
    # fusa è debole.
    r = posizioni("la casa è in fiamme", REGOLE, LESSICO)
    assert r.posizioni_effettive == 5
    assert accento(r, REGOLE, LESSICO) == ("˘", "´", "˘", None, None)


def test_sinalefi_di_seguito_davanti_a_h_muta():
    # «che ha il cuore»: che‿ha‿il è una posizione sola, debole per
    # l'articolo; poi cuo-re.
    r = posizioni("che ha il cuore", REGOLE, LESSICO)
    assert r.posizioni_effettive == 3
    assert accento(r, REGOLE, LESSICO) == ("˘", "´", "˘")


def test_nella_catena_il_forte_prevale():
    # ca, sa‿e‿a, ni, ma: la sillaba tonica di "anima" sta in fondo alla
    # catena e rende forte la posizione fusa, come nella fusione di due.
    r = posizioni("casa e anima", REGOLE, LESSICO)
    assert r.posizioni_effettive == 4
    assert accento(r, REGOLE, LESSICO) == ("´", "´", "˘", "˘")


def test_un_simbolo_per_posizione_in_tutto_il_corpus_pilota():
    # Invariante strutturale: esattamente un simbolo ritmico per ogni
    # posizione metrica contata, con tutti i livelli del lessico.
    from pathlib import Path
    import yaml
    desinenze = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
    stimato = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")
    phonitalia = carica_lessico_phonitalia("regole/lessico_phonitalia.yaml")
    sbagliati = []
    if Path("corpus/poesie_pilota.jsonl").exists():
        with open("corpus/poesie_pilota.jsonl", encoding="utf-8") as f:
            for riga in f:
                poesia = json.loads(riga)
                for verso in poesia["versi"]:
                    r = posizioni(verso["testo"], REGOLE, LESSICO, desinenze, stimato, phonitalia)
                    simboli = accento(r, REGOLE, LESSICO, desinenze, stimato, phonitalia)
                    if len(simboli) != r.posizioni_effettive:
                        sbagliati.append((poesia["id"], verso["n"], verso["testo"]))
    else:
        for file_yaml in sorted(Path("test/metrica_nota/testi_interi").glob("*.yaml")):
            for n, testo in enumerate(yaml.safe_load(file_yaml.read_text(encoding="utf-8"))["versi"], 1):
                r = posizioni(testo, REGOLE, LESSICO, desinenze, stimato, phonitalia)
                simboli = accento(r, REGOLE, LESSICO, desinenze, stimato, phonitalia)
                if len(simboli) != r.posizioni_effettive:
                    sbagliati.append((file_yaml.stem, n, testo))
    assert sbagliati == [], f"{len(sbagliati)} versi, per esempio {sbagliati[:3]}"


def test_accento_scritto_nella_notazione():
    # «fólgore»: l'accento scritto dal poeta dà la sillaba forte. Dal
    # 2026-10-06 «se» è una congiunzione atona dell'indice delle parole
    # (debole), «tu» ha l'accento opzionale e resta senza simbolo.
    r = posizioni("se tu fólgore", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert r.posizioni_effettive == 5
    assert simboli == ("˘", None, "´", "˘", "˘")


def test_monosillabo_accentato_dentro_un_elisione_resta_senza_simbolo():
    # «Com’è»: la è elisa resta un monosillabo, e la sua accentazione
    # è ancora da decidere (§A.1).
    r = posizioni("Com’è bella una via,", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert simboli[:2] == (None, None)


def test_parola_senza_vocali_non_ha_simbolo():
    # L'articolo eliso «'l» non forma una sillaba: nessuna posizione e
    # nessun simbolo.
    r = posizioni("se ‘l Cônt", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert r.posizioni_effettive == 2
    assert len(simboli) == 2


# --- Monosillabi in coda di verso (2026-10-05) ---
# Regola del 2026-09-28: ogni monosillabo in coda di verso porta l'accento,
# atoni compresi . Dentro il verso non cambia nulla.


def test_monosillabo_in_coda_e_forte_anche_se_preposizione():
    # «su» è una preposizione, debole per convenzione; in coda di verso è
    # forte, e il verso è un endecasillabo tronco di 10 posizioni.
    r = posizioni("e il fumo andava piano verso su", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert len(simboli) == r.posizioni_effettive == 10
    assert simboli[-1] == "´"
    assert r.denominazione == "endecasillabo"


def test_monosillabo_atono_in_coda_e_forte():
    # Moretti, A Cesena: «che» in coda di verso.
    r = posizioni("«La mamma nostra t'avrà detto che...", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert simboli[-1] == "´"


def test_monosillabi_dentro_il_verso_secondo_l_indice():
    # Dentro il verso decide l'indice delle parole (2026-10-06): «mi» è un
    # pronome atono, quindi debole; «fu» ha l'accento opzionale e resta
    # senza simbolo, per impostazione predefinita.1,
    # punto b).
    r = posizioni("Sempre caro mi fu quest'ermo colle", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert simboli[4:6] == ("˘", None)


# --- Indice delle parole per l'accento di frase (2026-10-06) ---
# sul punto D2 del quadro su Menichetti, cap. 4:
# un indice delle parole brevi in tre gruppi, atone, toniche e con
# accento opzionale, in regole/scansione.yaml (sezione accento_di_frase).


def test_parole_atone_dell_indice_sono_deboli():
    # «non» e «ti»: negazione e pronome atono, proclitici (p. 334).
    r = posizioni("non ti vedo", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert simboli[:2] == ("˘", "˘")


def test_pronome_tonico_e_forte():
    # «a me»: la preposizione è debole, il pronome tonico è forte.
    r = posizioni("ora a me tocca", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    # o, ra‿a, me, toc, ca
    assert simboli[2] == "´"


def test_accento_opzionale_resta_senza_simbolo():
    # «è» ha l'accento di frase opzionale (pp. 331-333 e 342): il programma
    # non sceglie.
    r = posizioni("questa notte è chiara", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    # que, sta, not, te‿è, chia, ra: la sinalefe con «te» (debole) dà una
    # posizione debole, perché «è» non porta simbolo.
    assert len(simboli) == r.posizioni_effettive == 6
    assert simboli[3] == "˘"


def test_parola_elisa_segue_la_parola_dopo_l_apostrofo():
    # «d'un»: conta l'articolo «un», atono.
    r = posizioni("d'un tratto", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert simboli[0] == "˘"


def test_preposizione_articolata_e_debole():
    # Il protocollo del progetto (§5) dice «articoli e preposizioni»: le
    # preposizioni articolate non portano accento strutturale.
    r = posizioni("della vita", REGOLE, LESSICO)
    simboli = accento(r, REGOLE, LESSICO)
    assert simboli == ("˘", "˘", "´", "˘")


def test_senza_l_indice_i_monosillabi_restano_senza_simbolo():
    # L'indice vive nel file delle regole: senza la sua sezione «mi» torna
    # senza simbolo, come prima del 2026-10-06.
    import dataclasses

    dati = {k: v for k, v in REGOLE.dati.items() if k != "accento_di_frase"}
    regole = dataclasses.replace(REGOLE, dati=dati)
    r = posizioni("Sempre caro mi fu quest'ermo colle", regole, LESSICO)
    simboli = accento(r, regole, LESSICO)
    assert simboli[4:6] == (None, None)


@pytest.mark.parametrize("parola", ["quel", "quei", "gran", "bel", "bei", "buon"])
def test_aggettivi_brevi_hanno_l_accento_opzionale(parola):
    # 2026-10-08, MI pp. 405, 407, 410: «quel», «gran», «bel», «buon» e
    # simili sono fra le parole che possono perdere l'accento nella frase.
    from metrica.accento_frase import OPZIONALE, classe_accento_frase

    assert classe_accento_frase(parola, REGOLE) == OPZIONALE


# --- Forme con elisione (2026-10-07) ---
# L'accento viene dalla parola dopo l'apostrofo; la parte prima è debole se
# è atona (articoli, preposizioni, pronomi atoni, «che»: sezione
# forme_con_elisione di regole/scansione.yaml), altrimenti resta senza
# simbolo, per impostazione predefinita.


def test_elisione_prende_l_accento_dalla_parola_dopo_l_apostrofo():
    # il / fon / do / dell / 'a / ni / ma: «dell'» è debole come «della».
    r = posizioni("il fondo dell'anima", REGOLE, LESSICO)
    assert accento(r, REGOLE, LESSICO) == ("˘", "´", "˘", "˘", "´", "˘", "˘")


def test_elisione_con_parola_piena_prima_dell_apostrofo():
    # «quest'» è una parola piena: la sua sillaba resta senza simbolo.
    r = posizioni("quest'anima", REGOLE, LESSICO)
    assert accento(r, REGOLE, LESSICO) == (None, "´", "˘", "˘")


def test_elisione_con_due_apostrofi():
    # «d'un'anima»: «d'» e «un'» sono atoni; «d'» non fa sillaba da sé.
    r = posizioni("d'un'anima", REGOLE, LESSICO)
    assert accento(r, REGOLE, LESSICO) == ("˘", "´", "˘", "˘")


def test_elisione_senza_la_sezione_delle_regole():
    # La lista delle parti atone vive nel file delle regole: senza la sua
    # sezione anche «dell'» resta senza simbolo.
    import dataclasses

    dati = {k: v for k, v in REGOLE.dati.items() if k != "forme_con_elisione"}
    regole = dataclasses.replace(REGOLE, dati=dati)
    r = posizioni("dell'anima", regole, LESSICO)
    assert accento(r, regole, LESSICO) == (None, "´", "˘", "˘")
