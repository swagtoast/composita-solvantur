# Questo file verifica il conteggio delle posizioni metriche di un verso
# intero (metrica/scansione.py): la sinalefe fra parole, la denominazione
# tradizionale del verso, e i "testi-cardine" la cui scansione è certa
# (test/metrica_nota/), su cui il sistema deve sempre dare la risposta
# giusta prima di potersi fidare di lui su versi meno scontati.
import dataclasses
import glob

import pytest
import yaml

from metrica.regole import carica_desinenze_canepari, carica_lessico_accenti, carica_regole
from metrica.scansione import avviso_clausola, clausola, denominazione_tradizionale, posizioni, tokenizza

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")


def _casi_fixture():
    """Legge tutti i testi-cardine da test/metrica_nota/posizioni/*.yaml:
    ciascuno è un verso la cui scansione corretta è certa (endecasillabi
    danteschi, l'esempio guida del protocollo, ecc.), da
    usare come banco di prova per il programma."""
    casi = []
    for percorso in sorted(glob.glob("test/metrica_nota/posizioni/*.yaml")):
        with open(percorso, encoding="utf-8") as f:
            for caso in yaml.safe_load(f):
                caso["_fixture"] = percorso
                casi.append(caso)
    return casi


@pytest.mark.parametrize("caso", _casi_fixture(), ids=lambda c: c["verso"])
def test_fixture_metrica_nota(caso):
    # Questo unico test viene eseguito una volta per ciascun testo-cardine
    # trovato nei file di fixture: per ognuno, il programma deve trovare
    # esattamente il numero di posizioni, la clausola e la denominazione
    # attese, e i bivi previsti (se ce ne sono) devono comparire fra
    # quelli effettivamente trovati.
    risultato = posizioni(caso["verso"], REGOLE, LESSICO)
    assert risultato.posizioni_effettive == caso["posizioni_effettive"]
    assert risultato.clausola == caso["clausola"]
    assert risultato.denominazione == caso["denominazione"]
    for bivio_atteso in caso.get("bivi_attesi", []):
        assert any(
            b.tipo == bivio_atteso["tipo"] for b in risultato.bivi
        ), f"bivio atteso {bivio_atteso} non trovato in {risultato.bivi}"


def test_denominazione_tradizionale_piana():
    assert denominazione_tradizionale(11, "piana") == "endecasillabo"
    assert denominazione_tradizionale(7, "piana") == "settenario"


def test_denominazione_tradizionale_tronca_aggiunge_una_posizione():
    # un settenario tronco ha 6 posizioni effettive: 6 + 1 = 7
    assert denominazione_tradizionale(6, "tronca") == "settenario"


def test_denominazione_tradizionale_sdrucciola_toglie_una_posizione():
    # un endecasillabo sdrucciolo ha 12 posizioni effettive: 12 - 1 = 11
    assert denominazione_tradizionale(12, "sdrucciola") == "endecasillabo"


# --- Clausola bisdrucciola (2026-10-06) ---
# lo strumento deve poter analizzare anche altri
# corpora, quindi anche i versi che finiscono con una parola accentata
# sulla quartultima («àbitano») o sulla quintultima («fàbbricamelo»). È la
# stessa convenzione di tronche e sdrucciole: ogni sillaba dopo la tonica,
# oltre la prima, toglie una posizione al nome del verso.


def test_denominazione_tradizionale_bisdrucciola_toglie_due_posizioni():
    # un endecasillabo bisdrucciolo ha 13 posizioni effettive: 13 - 2 = 11
    assert denominazione_tradizionale(13, "bisdrucciola") == "endecasillabo"


def test_denominazione_tradizionale_trisdrucciola_toglie_tre_posizioni():
    assert denominazione_tradizionale(14, "trisdrucciola") == "endecasillabo"


@pytest.mark.parametrize(
    "parola, attesa",
    [
        ("àbitano", "bisdrucciola"),
        ("dìmmelo", "sdrucciola"),
        ("fàbbricamelo", "trisdrucciola"),
    ],
)
def test_clausola_dalla_distanza_dell_accento(parola, attesa):
    # L'accento scritto dice quale sillaba è tonica: la clausola dipende da
    # quante sillabe la seguono.
    assert clausola(parola, LESSICO) == (attesa, True)


def test_verso_bisdrucciolo():
    # le / ca / se / che‿à / bi / ta / no = 7 posizioni; la parola finale
    # ha tre sillabe dopo la tonica, quindi il nome toglie due posizioni:
    # quinario bisdrucciolo.
    r = posizioni("le case che àbitano", REGOLE, LESSICO)
    assert r.posizioni_effettive == 7
    assert r.clausola == "bisdrucciola"
    assert r.clausola_verificata
    assert r.denominazione == "quinario"


def test_verso_bisdrucciolo_con_accento_stimato():
    # Bontempelli, Nervi, v. 18: «sanguinano» ha l'accento sulla
    # quartultima. La stima basta per il nome, non per dirlo verificato.
    from test_sillabazione import _lessico_stimato_finto

    stimato = _lessico_stimato_finto({"sanguinano": 0})
    r = posizioni("e le gengive ti sanguinano", REGOLE, LESSICO, lessico_stimato=stimato)
    assert r.posizioni_effettive == 10
    assert r.clausola == "bisdrucciola"
    assert not r.clausola_verificata
    assert r.denominazione == "ottonario"


def test_verso_che_finisce_con_una_forma_elisa_e_sdrucciolo():
    # «dell'anima» prende l'accento da «anima» (2026-10-07): il verso è
    # sdrucciolo e il nome toglie una posizione. Prima la clausola restava
    # piana per difetto, non verificata.
    r = posizioni("il fondo dell'anima", REGOLE, LESSICO)
    assert r.posizioni_effettive == 7
    assert r.clausola == "sdrucciola"
    assert r.clausola_verificata
    assert r.denominazione == "senario"


def test_correzioni_della_clausola_coincidono_con_le_regole():
    # La tabella delle correzioni nel codice deve dire le stesse cose della
    # sezione denominazione_tradizionale di regole/scansione.yaml.
    from metrica.scansione import _CORREZIONE_CLAUSOLA

    dichiarate = {
        chiave.removeprefix("clausola_"): valore
        for chiave, valore in REGOLE.dati["denominazione_tradizionale"].items()
        if chiave.startswith("clausola_")
    }
    assert dichiarate == _CORREZIONE_CLAUSOLA


def test_regole_hash_e_lessico_hash_presenti_nel_risultato():
    # Ogni risultato deve portare con sé il codice identificativo esatto
    # dei file di regole e lessico usati, per restare sempre verificabile.
    r = posizioni("Nel mezzo del cammin di nostra vita", REGOLE, LESSICO)
    assert r.regole_hash == REGOLE.hash
    assert r.lessico_hash == LESSICO.hash


def test_clausola_non_verificata_con_solo_desinenza():
    # Anche se la desinenza dà una risposta (qui "piana"), la clausola non
    # va segnata come "verificata": solo il lessico curato a mano (o un
    # accento scritto esplicitamente) può farlo.
    from test_sillabazione import _desinenze_finte

    desinenze = _desinenze_finte({"zione": {"distanza_da_fine": 1, "esempio": "istruzione"}})
    r = posizioni("questa è una lunga attenzione", REGOLE, LESSICO, desinenze=desinenze)
    assert r.clausola == "piana"
    assert r.clausola_verificata is False


def test_verso_che_finisce_con_un_futuro_in_rai_e_tronco():
    # Canepari trascrive /doˈvrai/: il futuro in -rai ha l'accento
    # sull'ultima sillaba, come il condizionale in -rei (/vorˈrɛi/). Il
    # verso ha 7 posizioni ed è tronco, quindi è un ottonario. Dal
    # 2026-10-08 (regola S17, §D.27) «vedrai» in fine di verso è
    # «ve-dra-i» (MI p. 308: «andrai» piano a fine verso): 8 posizioni,
    # piano, sempre ottonario. Il futuro resta accentato sull'ultima
    # sillaba della lettura col dittongo.
    desinenze = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
    r = posizioni("e domani mi vedrai", REGOLE, LESSICO, desinenze=desinenze)
    assert r.posizioni_effettive == 8
    assert r.clausola == "piana"
    assert r.denominazione == "ottonario"


def test_clausola_non_verificata_con_solo_stimato():
    # Stesso principio del test sopra, ma con la fonte meno affidabile in
    # assoluto (la stima automatica).
    from test_sillabazione import _lessico_stimato_finto

    stimato = _lessico_stimato_finto({"nuvola": 0})
    r = posizioni("una grande nuvola", REGOLE, LESSICO, lessico_stimato=stimato)
    assert r.clausola == "sdrucciola"
    assert r.clausola_verificata is False


# --- Fonte della clausola e avviso (2026-10-08) ---
# la scritta «clausola non
# verificata» toglieva informazione invece di darla, perché compariva su
# tre versi su quattro. Resta un avviso solo dove il nome del verso si
# regge su una stima automatica (espeak-ng) o su nessuna fonte (piana
# presunta), con qualunque corpus. I lessici (verificato, PhonItalia) e le
# desinenze non danno avviso.


def test_fonte_della_clausola_dal_lessico_verificato():
    r = posizioni("Nel mezzo del cammin di nostra vita", REGOLE, LESSICO)
    assert r.clausola_fonte == "verificato"
    assert avviso_clausola(r) is None


def test_fonte_della_clausola_accento_scritto():
    r = posizioni("e tutto il giorno tacque la città", REGOLE, LESSICO)
    assert r.clausola_fonte == "grafico"
    assert avviso_clausola(r) is None


def test_fonte_della_clausola_monosillabo_in_coda():
    r = posizioni("dove andremo noi due, se non con te", REGOLE, LESSICO)
    assert r.clausola_fonte == "monosillabo_in_coda"
    assert avviso_clausola(r) is None


def test_nessun_avviso_con_la_desinenza():
    from test_sillabazione import _desinenze_finte

    desinenze = _desinenze_finte({"zione": {"distanza_da_fine": 1, "esempio": "istruzione"}})
    r = posizioni("questa è una lunga attenzione", REGOLE, LESSICO, desinenze=desinenze)
    assert r.clausola_fonte == "desinenza"
    assert avviso_clausola(r) is None


def test_avviso_con_la_stima_di_espeak():
    from test_sillabazione import _lessico_stimato_finto

    stimato = _lessico_stimato_finto({"nuvola": 0})
    r = posizioni("una grande nuvola", REGOLE, LESSICO, lessico_stimato=stimato)
    assert r.clausola_fonte == "stimato"
    assert avviso_clausola(r) == "clausola stimata da espeak-ng"


def test_avviso_con_la_clausola_presunta():
    # «frombula» non è in nessun lessico: il verso si presume piano.
    r = posizioni("e lanciava la sua frombula", REGOLE, LESSICO)
    assert r.clausola == "piana"
    assert r.clausola_fonte is None
    assert avviso_clausola(r) == "clausola presunta"


def test_elisione_ortografica_resta_una_sola_parola():
    # "d'iris": l'apostrofo è un fatto grafico già deciso dal poeta,
    # non un confine di sinalefe fra due parole da calcolare.
    assert tokenizza("pieno d'iris, da l'onde di crepone") == [
        "pieno", "d'iris", "da", "l'onde", "di", "crepone",
    ]


# --- Regole confermate il 2026-09-23, da Menichetti ---
# vedi regole/scansione.yaml e
# regole/scansione.yaml


def test_desinenza_dotta_forza_iato_tramite_posizioni():
    # "biologia" da sola: senza la proposta sarebbe un quaternario (4
    # posizioni, due bivi); con la desinenza dotta "logia" attivata in
    # regole/scansione.yaml diventa un quinario (5 posizioni), con un
    # solo bivio residuo (quello di "bio-", non toccato dalla proposta).
    r = posizioni("la biologia", REGOLE, LESSICO)
    assert r.posizioni_effettive == 5
    assert sum(1 for b in r.bivi if b.tipo == "sineresi_dieresi") == 1


def test_sinalefe_con_monosillabo_candidato_ha_motivo_annotato():
    # "e" seguito da "io" (tonico, posposto): Menichetti segnala questo
    # come un contesto in cui la dialefe è meno infrequente. La sinalefe
    # resta comunque applicata di default: cambia solo l'annotazione.
    r = posizioni("tu e io", REGOLE, LESSICO)
    bivi_sinalefe = [b for b in r.bivi if b.tipo == "sinalefe_dialefe"]
    assert bivi_sinalefe
    assert all(b.motivo is not None for b in bivi_sinalefe)


def test_sinalefe_senza_contesto_dichiarato_non_ha_motivo():
    # Nessuno dei contesti di Menichetti si applica qui: il motivo deve
    # restare assente, come sempre accadeva prima della proposta.
    r = posizioni("nostra amata terra", REGOLE, LESSICO)
    bivi_sinalefe = [b for b in r.bivi if b.tipo == "sinalefe_dialefe"]
    assert bivi_sinalefe
    assert all(b.motivo is None for b in bivi_sinalefe)


# --- Sinalefe davanti a h muta (2026-09-28) ---
# La "h" iniziale di ho, hai, ha, hanno non si pronuncia: fra una vocale
# finale e la vocale che segue la "h" la sinalefe è fonicamente possibile,
# quindi il protocollo del progetto la applica di default (§2) e
# registra il bivio, come per ogni altra giuntura fra vocali.


def test_sinalefe_davanti_a_h_muta():
    # "che ha la luna": che‿ha / la / lu / na = 4 posizioni, non 5.
    r = posizioni("che ha la luna", REGOLE, LESSICO)
    assert r.posizioni_effettive == 4
    bivi_sinalefe = [b for b in r.bivi if b.tipo == "sinalefe_dialefe"]
    assert len(bivi_sinalefe) == 1


def test_sinalefe_davanti_a_ha_riceve_il_motivo_di_menichetti():
    # "ha" è fra i monosillabi che Menichetti indica come favorevoli alla
    # dialefe (regola confermata il 2026-09-23): prima di questa
    # correzione l'annotazione non poteva mai scattare quando "ha" era la
    # parola seguente, perché lì la sinalefe non veniva vista.
    r = posizioni("che ha la luna", REGOLE, LESSICO)
    bivi_sinalefe = [b for b in r.bivi if b.tipo == "sinalefe_dialefe"]
    assert bivi_sinalefe
    assert all(b.motivo is not None for b in bivi_sinalefe)


def test_sinalefe_davanti_a_hanno():
    # "le stelle hanno": le / stel / le‿han / no = 4 posizioni.
    r = posizioni("le stelle hanno", REGOLE, LESSICO)
    assert r.posizioni_effettive == 4
    assert any(b.tipo == "sinalefe_dialefe" for b in r.bivi)


def test_h_iniziale_fuori_elenco_non_cambia_nulla():
    # Solo le forme dichiarate in regole/scansione.yaml hanno la "h"
    # muta: una parola straniera con "h" iniziale resta come prima
    # (nessuna sinalefe), perché lì la pronuncia della "h" non è certa.
    r = posizioni("una halo", REGOLE, LESSICO)
    assert r.posizioni_effettive == 4
    assert not any(b.tipo == "sinalefe_dialefe" for b in r.bivi)


# --- Gruppi di tre o più vocali (2026-09-28) ---
# Versi del corpus pilota che il sillabatore contava con una posizione di
# troppo prima della correzione (Menichetti, Metrica italiana, p. 187):
# vedi regole/scansione.yaml e regole/scansione.yaml.


@pytest.mark.parametrize(
    "verso, posizioni_attese",
    [
        # Moretti, Convitto del Sacro Cuore, v. 5: vuoi vale una sillaba.
        ("vuoi.» «Perché piangi?» La novizia tace.", 11),
        # Sbarbaro, [Scarsa lingua di terra che orla il mare], v. 58: tuoi.
        ("Le petraie ventose dei tuoi monti,", 11),
        # Moretti, La maestra di piano, vv. 7 e 31: la dieresi scritta su
        # inquïete separa la i dalla e, non dalla u di qu.
        ("cedere.» Sguardo. «Pallide, inquïete", 11),
        ("Non ode. Volta. Pallide, inquïete", 11),
        # Rebora, [O pioggia dei cieli distrutti], v. 23.
        ("in sublime quïete,", 7),
    ],
)
def test_gruppi_di_vocali_nei_versi_del_corpus(verso, posizioni_attese):
    assert posizioni(verso, REGOLE, LESSICO).posizioni_effettive == posizioni_attese


def test_trittongo_non_applicato():
    # Moretti, Convitto del Sacro Cuore, v. 18, l'esempio di «trittongo»
    # citato da Menichetti (p. 295). Con noia di due sillabe il verso ha 12
    # posizioni: la lettura di 11 è ancora da decidere (§C.15).
    r = posizioni("Un’altra legge e le dà noia la strana", REGOLE, LESSICO)
    assert r.posizioni_effettive == 12


# --- Lettere accentate e accento scritto dal poeta (2026-09-28) ---


def test_parole_con_lettere_accentate_restano_intere():
    # Prima: «fólgore» diventava «f» e «lgore», «rôco» «r» e «co».
    assert tokenizza("Nulla finisce, o tutto, se tu fólgore") == [
        "Nulla", "finisce", "o", "tutto", "se", "tu", "fólgore",
    ]
    assert tokenizza("Un richiamo s’alzò, querulo e rôco:")[-1] == "rôco"
    assert tokenizza("Strideva Adiós muchachos, compañeros") == [
        "Strideva", "Adiós", "muchachos", "compañeros",
    ]
    assert "Hölderlin" in tokenizza("anzi vedo a braccetto Hölderlin e Tallémant")
    assert tokenizza("dirocca i fortilizî") == ["dirocca", "i", "fortilizî"]


def test_accento_scritto_nella_clausola():
    # Montale, [Perché tardi?...], v. 7: endecasillabo sdrucciolo, e lo
    # dice l'accento scritto dal poeta.
    r = posizioni("Nulla finisce, o tutto, se tu fólgore", REGOLE, LESSICO)
    assert r.posizioni_effettive == 12
    assert r.clausola == "sdrucciola"
    assert r.clausola_verificata
    assert r.denominazione == "endecasillabo"


def test_circonflesso_nel_conteggio():
    # Montale, Falsetto, v. 40: prima «fortilizî» perdeva la sillaba finale.
    assert posizioni("dirocca i fortilizî", REGOLE, LESSICO).posizioni_effettive == 7


def test_accento_acuto_finale_rende_tronco():
    # Alcune edizioni scrivono l'accento acuto anche su i, u e o (cosí, piú).
    assert clausola("cosí", LESSICO) == ("tronca", True)
    assert clausola("peró", LESSICO) == ("tronca", True)


# --- Parole senza vocali (2026-09-28) ---


@pytest.mark.parametrize(
    "verso",
    [
        # Gozzano, Torino, vv. 13 e 77, poesia in endecasillabi: in
        # piemontese l'articolo «'l» e la preposizione «d'» sono elisi e
        # non formano una sillaba.
        "«...se ‘l Cônt ai ciapa ai rangia për le rime...»",
        "A l’è questiôn d’ nen piessla... Dici bene,",
    ],
)
def test_parole_senza_vocali_non_contano(verso):
    r = posizioni(verso, REGOLE, LESSICO)
    assert r.posizioni_effettive == 11
    assert r.denominazione == "endecasillabo"


# --- Monosillabi in coda di verso (2026-10-05) ---
# Regola del 2026-09-28 per i monosillabi tonici, estesa il 2026-10-05
# a tutti: "tutti i monosillabi in coda di verso sono da leggersi come
# tonici", atoni compresi. Il verso è tronco, quindi il suo nome ha una
# posizione in più .


@pytest.mark.parametrize(
    "verso",
    [
        # Moretti, A Cesena: i due versi del componimento il
        # 2026-10-05, con un monosillabo tonico e uno atono in coda.
        "sono a Cesena e mia sorella è qui,",
        "«La mamma nostra t'avrà detto che...",
    ],
)
def test_monosillabo_in_coda_rende_il_verso_tronco(verso):
    r = posizioni(verso, REGOLE, LESSICO)
    assert r.posizioni_effettive == 10
    assert r.clausola == "tronca"
    assert r.clausola_verificata
    assert r.denominazione == "endecasillabo"


def test_monosillabo_in_coda_con_il_bivio_dello_iato():
    # «mia» conta una sillaba nella lettura di partenza (dittongo), con il
    # bivio per lo iato: in coda di verso è un monosillabo e il verso è
    # tronco. La lettura con lo iato (mì-a, piana) dà lo stesso nome.
    # Dal 2026-10-08 (regola S17, §D.27) le parti si invertono: «mi-a»
    # è la lettura di partenza (9 posizioni, piana), il dittongo il bivio.
    r = posizioni("è questa la sorella mia", REGOLE, LESSICO)
    assert r.posizioni_effettive == 9
    assert r.clausola == "piana"
    assert r.denominazione == "novenario"
    assert any(b.tipo == "sineresi_dieresi" and b.posizione == 7 for b in r.bivi)


def test_parola_di_due_sillabe_in_coda_non_cambia():
    # La regola tocca solo i monosillabi: «dove» resta piana come prima.
    r = posizioni("corsa tra voi; e dici, dici dove,", REGOLE, LESSICO)
    assert r.clausola == "piana"


def test_senza_la_regola_il_monosillabo_in_coda_resta_piano():
    # La regola vive nel file delle regole: senza la sua sezione il verso
    # torna piano e non verificato, come prima del 2026-10-05.
    dati = {k: v for k, v in REGOLE.dati.items() if k != "monosillabi_in_coda_di_verso"}
    regole = dataclasses.replace(REGOLE, dati=dati)
    r = posizioni("sono a Cesena e mia sorella è qui,", regole, LESSICO)
    assert r.clausola == "piana"
    assert not r.clausola_verificata
    assert r.denominazione == "decasillabo"


# --- Motivi dei bivi di giuntura secondo Menichetti, cap. 4 (2026-10-06) ---
# Correzioni A1, A2, A3 del quadro su sinalefe e dialefe e domande D4, D5,
# D6, applicate per . Le regole del 2026-09-23
# restano quelle; cambia come il programma riconosce le parole.

_MOTIVO_MONOSILLABO = "p. 57: dialefe meno infrequente in presenza di questi monosillabi"
_MOTIVO_DUE_VOCALI = "dopo parola tronca o terminante in due vocali"
_MOTIVO_INIZIALE_TONICA = "davanti a vocale iniziale tonica"


def _motivo_unico(verso):
    """Il motivo del solo bivio di giuntura del verso (None se non c'è)."""
    r = posizioni(verso, REGOLE, LESSICO)
    giunture = [b for b in r.bivi if b.tipo == "sinalefe_dialefe"]
    assert len(giunture) == 1, giunture
    return giunture[0].motivo


@pytest.mark.parametrize(
    "verso",
    [
        "la faccia amara",  # i solo grafica dopo c (p. 342: ciò, già, figlio)
        "un figlio amato",  # i dopo gl
        "lo specchio antico",  # i semiconsonante dopo ch
        "la lingua audace",  # u dopo g (p. 342: lingua)
        "un'acqua oscura",  # u dopo q
        "la gioia amara",  # i fra due vocali: semiconsonante
    ],
)
def test_vocali_solo_grafiche_non_fanno_due_vocali_finali(verso):
    # A1: per Menichetti (p. 342) queste parole finiscono con una vocale
    # sola, quindi il motivo «terminante in due vocali» non vale.
    motivo = _motivo_unico(verso)
    assert motivo is None or _MOTIVO_DUE_VOCALI not in motivo


@pytest.mark.parametrize("verso", ["il mio amore", "a voi ancora", "la patria amata"])
def test_due_vocali_finali_vere_restano(verso):
    # mio, voi: due vocali, la prima tonica; patria: nesso scindibile,
    # bivocalico anche per Menichetti (p. 342).
    assert _MOTIVO_DUE_VOCALI in _motivo_unico(verso)


def test_articolo_indeterminativo_non_e_vocale_iniziale_tonica():
    # A2: «una» è un articolo, senza accento strutturale (regole e p. 336).
    # La dialefe davanti all'articolo indeterminativo ha il suo motivo (D6,
    # pp. 348 e 355).
    motivo = _motivo_unico("nostra una sera")
    assert _MOTIVO_INIZIALE_TONICA not in motivo
    assert "articolo indeterminativo" in motivo


def test_preposizione_articolata_non_e_vocale_iniziale_tonica():
    assert _motivo_unico("la terra alla sera") is None


def test_parola_con_vocale_iniziale_tonica_conserva_il_motivo():
    assert _MOTIVO_INIZIALE_TONICA in _motivo_unico("nostra anima")


def test_monosillabo_con_accento_scritto_non_e_parola_tronca():
    # D5: «né» è un monosillabo; l'accento grafico è un «tranello» (p. 342).
    # La dialefe dopo «né» viene dall'attacco duro della lingua (p. 349).
    motivo = _motivo_unico("né alcuna virtute")
    assert _MOTIVO_DUE_VOCALI not in motivo
    assert "iato" in motivo


def test_parola_tronca_di_piu_sillabe_conserva_il_motivo():
    assert _MOTIVO_DUE_VOCALI in _motivo_unico("la città antica")


def test_forma_con_elisione_segue_la_parola_dopo_l_apostrofo():
    # «c'è»: conta «è», che è fra i monosillabi della regola del 23/9.
    assert _MOTIVO_MONOSILLABO in _motivo_unico("c'è ancora")


@pytest.mark.parametrize("verso", ["da un gran pruno", "su un sasso", "chi ama"])
def test_iato_nella_lingua_dopo_da_chi_e_fra_su_e_u(verso):
    # D4: dopo «da» e «chi», e fra «su» e u-, la lingua fa iato (pp.
    # 337-338; «da˅ un gran pruno», Inf. 13 32, p. 336).
    assert "iato" in _motivo_unico(verso)


def test_su_davanti_ad_altre_vocali_non_ha_il_motivo_dello_iato():
    # Qui vale solo il motivo della vocale iniziale tonica (àltri).
    motivo = _motivo_unico("su altri sassi")
    assert "iato" not in motivo
    assert _MOTIVO_INIZIALE_TONICA in motivo


# Posizione dei bivi (): il
# programma mostrava l'indice interno della sillaba, contato da 0 e prima
# delle sinalefi, come se fosse la posizione del verso. posizione_metrica
# è la posizione del verso, contata da 1 come le posizioni effettive,
# nella lettura di partenza; posizione resta l'indice interno, che serve
# a metrica/accento.py per fondere i simboli.


def test_posizione_del_bivio_prima_di_ogni_sinalefe():
    # «voi» è la 4ª posizione: l'indice interno era 3.
    r = posizioni("corsa tra voi; e dici, dici dove,", REGOLE, LESSICO)
    assert sorted((b.tipo, b.posizione_metrica, b.posizione, b.parole) for b in r.bivi) == [
        ("sinalefe_dialefe", 4, 3, ("voi", "e")),
        ("sineresi_dieresi", 4, 3, ("voi",)),
    ]


def test_posizione_dei_bivi_dopo_le_sinalefi():
    # Pavese, I mari del Sud 69: con le sinalefi di partenza le posizioni
    # sono con, le, ma, ni^al, la, schie, na^e^il, vol, to^ab, bron, za,
    # to. Le due giunture della catena cadono nella stessa posizione.
    r = posizioni("con le mani alla schiena e il volto abbronzato", REGOLE, LESSICO)
    assert r.posizioni_effettive == 12
    assert sorted((b.posizione_metrica, b.tipo, b.parole) for b in r.bivi) == [
        (4, "sinalefe_dialefe", ("mani", "alla")),
        (7, "sinalefe_dialefe", ("e", "il")),
        (7, "sinalefe_dialefe", ("schiena", "e")),
        (9, "sinalefe_dialefe", ("volto", "abbronzato")),
    ]
    # Dal 2026-10-14 «schiena» non ha più il bivio (decalogo, §C.9).
    assert sorted(b.posizione for b in r.bivi) == [3, 7, 8, 11]


def test_posizione_dei_bivi_dopo_una_dialefe_di_partenza():
    # Dopo «ah» la lettura di partenza è la dialefe: le due sillabe restano
    # due posizioni e quelle che seguono non si spostano.
    r = posizioni("ah ecco il mare", REGOLE, LESSICO)
    assert r.posizioni_effettive == 5
    assert sorted((b.posizione_metrica, b.letture[0], b.parole) for b in r.bivi) == [
        (1, "dialefe", ("ah", "ecco")),
        (3, "sinalefe", ("ecco", "il")),
    ]


@pytest.mark.parametrize("caso", _casi_fixture(), ids=lambda c: c["verso"])
def test_posizione_dei_bivi_dentro_il_verso(caso):
    # Ogni bivio cade in una posizione del verso, e i bivi fra due parole
    # seguono l'ordine del verso.
    r = posizioni(caso["verso"], REGOLE, LESSICO)
    assert all(1 <= b.posizione_metrica <= r.posizioni_effettive for b in r.bivi)
    fra_parole = [b.posizione_metrica for b in r.bivi if b.tipo == "sinalefe_dialefe"]
    assert fra_parole == sorted(fra_parole)


# --- Nessi di due vocali secondo Menichetti, cap. 3 (2026-10-07) ---
# Letture alternative, provvisorie per del
# 2026-10-07 (sezione nessi_vocalici di regole/scansione.yaml): la lettura
# di partenza non cambia, quindi nessun conteggio cambia.


def _sineresi(r):
    return [(b.posizione_metrica, b.parole) for b in r.bivi if b.letture == ("iato", "sineresi")]


def _iato_in_fine(r):
    return [(b.posizione_metrica, b.parole) for b in r.bivi if b.motivo and "p. 243" in b.motivo]


def test_sineresi_dentro_il_verso_ma_non_in_fine():
    # Petrarca, RVF 329 13 (MI p. 242): -ea «la prima volta monosillabica
    # e invece bisillabica a fine verso». Il programma conta 12 posizioni;
    # con la sineresi su «fea» il verso ne ha 11.
    r = posizioni("che mi fea non veder quel ch'i' vedea", REGOLE, LESSICO)
    assert r.posizioni_effettive == 12
    assert _sineresi(r) == [(3, ("fea",))]
    bivio = next(b for b in r.bivi if b.letture == ("iato", "sineresi"))
    assert r.posizioni_effettive + bivio.variazione == 11


def test_iato_in_fine_di_verso_per_colui():
    # MI p. 243: in fine di verso «colu-i» vale due sedi. Dal 2026-10-08
    # (regola S17) è la lettura di partenza quando l'accento è noto; qui,
    # senza PhonItalia, non lo è, e resta il bivio di S16.
    r = posizioni("e vidi l'ombra di colui", REGOLE, LESSICO)
    assert _iato_in_fine(r) == [(8, ("colui",))]


def test_iato_delle_vocali_deboli_non_dentro_il_verso():
    assert _iato_in_fine(posizioni("lui che venne a me", REGOLE, LESSICO)) == []


def test_senza_la_sezione_dei_nessi_nessuna_alternativa_nuova():
    dati = {k: v for k, v in REGOLE.dati.items() if k != "nessi_vocalici"}
    regole = dataclasses.replace(REGOLE, dati=dati)
    for verso in ("che mi fea non veder quel ch'i' vedea", "e vidi l'ombra di colui"):
        con, senza = posizioni(verso, REGOLE, LESSICO), posizioni(verso, regole, LESSICO)
        assert _sineresi(senza) == [] and _iato_in_fine(senza) == []
        assert (con.posizioni_effettive, con.clausola, con.denominazione) == (
            senza.posizioni_effettive,
            senza.clausola,
            senza.denominazione,
        )


# --- Impronta di tutti i file (2026-10-07) ---


def test_impronte_di_tutti_i_livelli():
    # Prima l'impronta copriva solo le regole e il lessico verificato: due
    # scansioni con lessici PhonItalia diversi risultavano uguali.
    from metrica.regole import carica_desinenze_canepari, carica_lessico_phonitalia, carica_lessico_stimato

    d = carica_desinenze_canepari()
    s = carica_lessico_stimato()
    p = carica_lessico_phonitalia()
    r = posizioni("nel mezzo del cammin", REGOLE, LESSICO, d, s, p)
    assert dict(r.impronte) == {
        "regole": REGOLE.hash,
        "lessico_verificato": LESSICO.hash,
        "desinenze": d.hash,
        "lessico_stimato": s.hash,
        "lessico_phonitalia": p.hash,
    }
    # Un livello non usato non c'è.
    assert [nome for nome, _ in posizioni("nel mezzo", REGOLE, LESSICO).impronte] == ["regole", "lessico_verificato"]


@pytest.mark.parametrize(
    "verso, mediana",
    [("vado a amare", "a"), ("questo ho amato", "ho"), ("la casa ai alberi", "ai"), ("tu sempre hai avuto", "hai")],
)
def test_catene_con_a_ho_ai_hai(verso, mediana):
    # §D.17 (regola di Menichetti, 2026-10-14): fra le parole mediane delle
    # catene ci sono anche «a», «ho», «ai», «hai» (MI p. 313); quel che
    # conta è che si occupino due sedi (p. 358), e il reticolo tiene tutte
    # le letture, con l'ordine del profilo accentuale.
    r = posizioni(verso, REGOLE, LESSICO)
    catena = [b for b in r.bivi if b.giuntura is not None and b.giuntura.catena is not None]
    assert len(catena) == 2
    assert {b.parole[1] for b in catena} | {b.parole[0] for b in catena} >= {mediana}
