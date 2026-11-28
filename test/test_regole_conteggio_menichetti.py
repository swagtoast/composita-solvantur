# Regole provvisorie del 2026-10-08, tre regole
# di conteggio tratte da Menichetti, Metrica italiana (misure in
# cartella condivisa, menichetti_risposte_2026-10-08/misure_regole_conteggio.md,
# dove si chiamano R1, R2 e R5).
#
# S17 (§D.27): in fine di verso il nesso con la prima vocale tonica vale due
#    posizioni (ma-i, vi-a, colu-i, mie-i; la-i-do sdrucciolo), salvo àu,
#    èu; la lettura con una posizione resta come alternativa.
# S18 (§D.25 a): a, e, o seguite da i o u tonica, iato di partenza.
# S11 (§D.28): -eria fuori dalla lista dei cultismi in -ia.
#
# Regola provvisoria del 2026-10-13, # S19 (§C.13, seconda parte): nelle interiezioni ahi, ohi, ahimè, ohimè la
#    h fra due vocali è muta: dentro il verso «ahi» vale una sede, «ahimè»
#    due (MI pp. 254, 273); in fine di verso «ahi» ne vale due, come
#    «mai» (p. 243, S17). La lettura «a-hi» resta come alternativa.
import dataclasses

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
from metrica.sillabazione import sillaba

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
DESINENZE = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
STIMATO = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")
PHONITALIA = carica_lessico_phonitalia("regole/lessico_phonitalia.yaml")
CULTISMI = REGOLE.dati["sineresi_dieresi_menichetti"]["desinenze_dotte_forza_iato"]
NESSI = REGOLE.dati["nessi_vocalici"]
LIVELLI = (LESSICO, DESINENZE, STIMATO, PHONITALIA)


def _con_lessici(parola, in_fine_di_verso=True, nessi=NESSI):
    return sillaba(
        parola, LESSICO, DESINENZE, STIMATO, CULTISMI, PHONITALIA, nessi_vocalici=nessi, in_fine_di_verso=in_fine_di_verso
    )


def _iato_di_partenza(r):
    """I bivi delle regole dei nessi: iato di partenza, dittongo come
    alternativa, che toglie una posizione."""
    return [(b.posizione, b.variazione) for b in r.bivi if b.letture == ("iato", "dittongo")]


def _senza(chiave):
    nessi = {k: v for k, v in NESSI.items() if k != chiave}
    return dataclasses.replace(REGOLE, dati=REGOLE.dati | {"nessi_vocalici": nessi})


# --- S17: fine del verso ---


@pytest.mark.parametrize(
    "parola, sillabe",
    [
        ("mai", ("ma", "i")),
        ("poi", ("po", "i")),
        ("noi", ("no", "i")),
        ("sei", ("se", "i")),
        ("lui", ("lu", "i")),
        ("fui", ("fu", "i")),
        ("cui", ("cu", "i")),
        ("io", ("i", "o")),
        ("dio", ("di", "o")),
        ("mio", ("mi", "o")),
        ("via", ("vi", "a")),
        ("due", ("du", "e")),
        ("miei", ("mie", "i")),  # MI p. 186
        ("suoi", ("suo", "i")),
        ("puoi", ("puo", "i")),
        ("quei", ("que", "i")),  # la u di qu non è una vocale
        ("guai", ("gua", "i")),
    ],
)
def test_s17_monosillabi_di_due_vocali_in_fine_di_verso(parola, sillabe):
    r = sillaba(parola, nessi_vocalici=NESSI, in_fine_di_verso=True)
    assert r.sillabe == sillabe
    assert r.accento_lessicale == 0
    assert r.iato_in_fine_di_verso
    # La lettura con una posizione resta come alternativa.
    assert (0, -1) in _iato_di_partenza(r)


@pytest.mark.parametrize("parola", ["più", "qui", "già", "ciò", "piè", "giù", "te", "re", "fior", "buon", "chi"])
def test_s17_monosillabi_che_restano_di_una_posizione(parola):
    # Accento sulla seconda vocale, i solo grafica, u di qu, una vocale
    # sola o il nesso chiuso da una consonante: resta tutto come prima.
    r = sillaba(parola, nessi_vocalici=NESSI, in_fine_di_verso=True)
    assert r.sillabe == sillaba(parola).sillabe
    assert not r.iato_in_fine_di_verso
    assert _iato_di_partenza(r) == []


@pytest.mark.parametrize(
    "parola, sillabe, tonica",
    [
        ("andrai", ("an", "dra", "i"), 1),  # MI p. 308
        ("colui", ("co", "lu", "i"), 1),  # MI p. 243
        ("altrui", ("al", "tru", "i"), 1),
        ("follia", ("fol", "li", "a"), 1),
        ("addio", ("ad", "di", "o"), 1),
        ("pendii", ("pen", "di", "i"), 1),
        ("acciai", ("ac", "cia", "i"), 1),  # i solo grafica dopo c
        ("laido", ("la", "i", "do"), 0),  # MI p. 308: sdrucciolo in fine
        ("siano", ("si", "a", "no"), 0),
    ],
)
def test_s17_parole_di_piu_sillabe(parola, sillabe, tonica):
    r = _con_lessici(parola)
    assert r.sillabe == sillabe
    assert r.accento_lessicale == tonica
    assert r.iato_in_fine_di_verso


@pytest.mark.parametrize("parola", ["aura", "lauro", "feudo"])
def test_s17_au_eu_restano_di_una_posizione(parola):
    # MI p. 265: con àu, èu il verso resta piano, «regola generale e
    # cautelativa».
    r = _con_lessici(parola)
    assert r.sillabe == _con_lessici(parola, in_fine_di_verso=False).sillabe
    assert not r.iato_in_fine_di_verso


@pytest.mark.parametrize("parola", ["mai", "via", "colui", "andrai", "laido"])
def test_s17_solo_in_fine_di_verso(parola):
    # Dentro il verso il nesso vale una sede (MI pp. 103, 244).
    r = _con_lessici(parola, in_fine_di_verso=False)
    assert not r.iato_in_fine_di_verso
    assert len(r.sillabe) == len(sillaba(parola, LESSICO, DESINENZE, STIMATO, CULTISMI, PHONITALIA).sillabe)


def test_s17_senza_la_sezione_nulla_cambia():
    nessi = {k: v for k, v in NESSI.items() if k != "nesso_tonico_in_fine_di_verso"}
    for parola in ("mai", "via", "colui", "andrai"):
        r = _con_lessici(parola, nessi=nessi)
        assert r.sillabe == sillaba(parola, LESSICO, DESINENZE, STIMATO, CULTISMI, PHONITALIA).sillabe


@pytest.mark.parametrize(
    "verso, posizioni_attese, clausola",
    [
        ("e riposato de la lunga via", 11, "piana"),  # MI p. 243
        ("primavera per me pur non è mai", 11, "piana"),  # RVF 9 14, MI p. 103
        ("e vidi l'ombra di colui", 9, "piana"),
    ],
)
def test_s17_il_verso_cresce_di_una_posizione_e_il_nome_non_cambia(verso, posizioni_attese, clausola):
    r = posizioni(verso, REGOLE, *LIVELLI)
    prima = posizioni(verso, _senza("nesso_tonico_in_fine_di_verso"), *LIVELLI)
    assert r.posizioni_effettive == posizioni_attese == prima.posizioni_effettive + 1
    assert r.clausola == clausola
    assert r.denominazione == prima.denominazione


@pytest.mark.parametrize(
    "verso, posizioni_attese",
    [
        ("di quell'amaro e dell'oblio", 9),  # dell'o-bli-o
        ("e sul ponte dell'addio", 8),  # dell'ad-di-o
        ("sei tu l'io", 4),  # l'i-o
    ],
)
def test_s17_vale_anche_per_la_parola_con_elisione(verso, posizioni_attese):
    # L'elisione davanti alla parola non cambia il nesso in fine di verso:
    # «dell'oblio» si divide come «oblio».
    r = posizioni(verso, REGOLE, *LIVELLI)
    prima = posizioni(verso, _senza("nesso_tonico_in_fine_di_verso"), *LIVELLI)
    assert r.posizioni_effettive == posizioni_attese == prima.posizioni_effettive + 1
    assert r.clausola == "piana"
    assert r.denominazione == prima.denominazione


def test_s17_clausola_del_monosillabo_diviso_e_verificata():
    r = posizioni("e riposato de la lunga via", REGOLE, *LIVELLI)
    assert r.clausola_verificata
    assert r.clausola_fonte == "nesso_in_fine_di_verso"


def test_s17_sdrucciolo_in_fine_di_verso():
    r = posizioni("ma non è detto che siano", REGOLE, *LIVELLI)
    assert r.clausola == "sdrucciola"
    prima = posizioni("ma non è detto che siano", _senza("nesso_tonico_in_fine_di_verso"), *LIVELLI)
    assert r.posizioni_effettive == prima.posizioni_effettive + 1
    assert r.denominazione == prima.denominazione


def test_s17_notazione_penultima_forte_ultima_debole():
    for verso in ("e riposato de la lunga via", "primavera per me pur non è mai", "e vidi l'ombra di colui"):
        r = posizioni(verso, REGOLE, *LIVELLI)
        simboli = accento(r, REGOLE, *LIVELLI)
        assert len(simboli) == r.posizioni_effettive
        assert simboli[-2:] == ("´", "˘")


@pytest.mark.parametrize(
    "parola, sillabe",
    [
        ("ragia", ("ra", "gia")),  # la i dopo g è solo grafica
        ("bragia", ("bra", "gia")),
        ("sciu", ("sciu",)),  # dopo sc
        ("lucia", ("lu", "ci", "a")),  # PhonItalia: lu.'tʃi.a, la i è tonica
    ],
)
def test_s17_la_i_solo_grafica_non_e_vocale(parola, sillabe):
    assert _con_lessici(parola).sillabe == sillabe


def test_s17_monosillabo_di_una_vocale_resta_tronco():
    # C6 resta per i monosillabi di una sola vocale.
    r = posizioni("e tu non sei con me", REGOLE, *LIVELLI)
    assert r.clausola == "tronca"


# --- S18 (§D.25 a): a, e, o seguite da i o u tonica, iato di partenza ---
# MI p. 206: «lo iato è di rigore, nella lingua come nel verso»; pp. 302,
# 308 (il tipo «beato», senza discrezionalità).


@pytest.mark.parametrize(
    "parola, sillabe, tonica",
    [
        ("paura", ("pa", "u", "ra"), 1),
        ("baule", ("ba", "u", "le"), 1),
        ("gioire", ("gio", "i", "re"), 1),  # i solo grafica dopo g
        ("guaina", ("gua", "i", "na"), 1),
        ("egoista", ("e", "go", "i", "sta"), 2),
        ("aizza", ("a", "iz", "za"), 1),
        ("abbaino", ("ab", "ba", "i", "no"), 2),
    ],
)
def test_s18_iato_di_partenza_dentro_il_verso(parola, sillabe, tonica):
    r = _con_lessici(parola, in_fine_di_verso=False)
    assert r.sillabe == sillabe
    assert r.accento_lessicale == tonica
    # Il dittongo resta come alternativa, che toglie una posizione.
    assert (tonica - 1, -1) in _iato_di_partenza(r)


def test_s18_con_l_accento_scritto():
    r = sillaba("paùra", nessi_vocalici=NESSI)
    assert r.sillabe == ("pa", "ù", "ra")
    assert r.accento_lessicale == 1


@pytest.mark.parametrize("parola", ["aura", "laico", "causa", "maestro", "fiato", "mai", "poi"])
def test_s18_non_tocca_la_vocale_forte_tonica(parola):
    r = _con_lessici(parola, in_fine_di_verso=False)
    assert r.sillabe == sillaba(parola, LESSICO, DESINENZE, STIMATO, CULTISMI, PHONITALIA).sillabe


def test_s18_nel_verso_una_posizione_in_piu():
    r = posizioni("la paura del buio", REGOLE, *LIVELLI)
    prima = posizioni("la paura del buio", _senza("iato_di_forte_e_debole_tonica"), *LIVELLI)
    assert r.posizioni_effettive == prima.posizioni_effettive + 1
    simboli = accento(r, REGOLE, *LIVELLI)
    assert len(simboli) == r.posizioni_effettive
    assert simboli[1:4] == ("˘", "´", "˘")  # pa-ù-ra


def test_s18_senza_la_sezione_nulla_cambia():
    nessi = {k: v for k, v in NESSI.items() if k != "iato_di_forte_e_debole_tonica"}
    assert _con_lessici("paura", in_fine_di_verso=False, nessi=nessi).sillabe == ("pau", "ra")


# --- S11 (§D.28): -eria fuori dalla lista dei cultismi in -ia ---
# MI pp. 189-190, 198, 201: la dieresi dei nessi in -ìa ha la sua ragione
# nei cultismi; le parole in -eria (latteria, osteria, galleria) sono
# popolari, e dentro il verso il nesso vale una sede (MI p. 244).


def test_s11_eria_non_e_fra_i_cultismi():
    assert "eria" not in CULTISMI
    assert "logia" in CULTISMI


@pytest.mark.parametrize("parola", ["galleria", "osteria", "latteria"])
def test_s11_dentro_il_verso_dittongo_di_partenza_con_lo_iato_alternativo(parola):
    r = _con_lessici(parola, in_fine_di_verso=False)
    assert r.sillabe[-1].endswith("ria")
    assert any(b.letture == ("dittongo", "iato") and b.posizione == len(r.sillabe) - 1 for b in r.bivi)


@pytest.mark.parametrize("parola", ["galleria", "osteria"])
def test_s11_in_fine_di_verso_resta_lo_iato_per_s17(parola):
    r = _con_lessici(parola)
    assert r.sillabe[-2:] == ("ri", "a")
    assert r.iato_in_fine_di_verso


@pytest.mark.parametrize(
    "verso, posizioni_attese",
    [("e torna all'osteria", 7), ("andava verso l'Ungheria", 9)],
)
def test_s11_con_elisione_in_fine_di_verso_resta_piana(verso, posizioni_attese):
    # Senza il cultismo, lo iato di «all'osteria» viene da S17, che vale
    # anche per le forme con elisione: la clausola resta piana.
    r = posizioni(verso, REGOLE, *LIVELLI)
    assert (r.posizioni_effettive, r.clausola) == (posizioni_attese, "piana")


def test_s11_i_cultismi_veri_restano():
    r = _con_lessici("biologia", in_fine_di_verso=False)
    assert r.sillabe == ("bio", "lo", "gi", "a")


# --- S19: ahi, ohi, ahimè, ohimè ---


@pytest.mark.parametrize(
    "parola, sillabe",
    [("ahi", ("ahi",)), ("ohi", ("ohi",)), ("ahimè", ("ahi", "mè")), ("ohimè", ("ohi", "mè")), ("Ahimè", ("ahi", "mè"))],
)
def test_s19_dentro_il_verso_la_h_non_divide(parola, sillabe):
    r = _con_lessici(parola, in_fine_di_verso=False)
    assert r.sillabe == sillabe


@pytest.mark.parametrize("parola", ["ahi", "ahimè"])
def test_s19_la_lettura_a_hi_resta_come_alternativa(parola):
    r = _con_lessici(parola, in_fine_di_verso=False)
    bivi = [b for b in r.bivi if b.letture == ("dittongo", "iato")]
    assert [(b.posizione, b.lettera) for b in bivi] == [(0, 0)]
    assert "273" in bivi[0].motivo


def test_s19_ahimè_tronco():
    r = _con_lessici("ahimè")
    assert (r.sillabe, r.accento_lessicale) == (("ahi", "mè"), 1)


def test_s19_ahi_in_fine_di_verso_vale_due_posizioni():
    # Come «mai» (S17): «a-hi», con la lettura unita come alternativa.
    r = _con_lessici("ahi")
    assert r.sillabe == ("a", "hi")
    assert r.iato_in_fine_di_verso
    assert _iato_di_partenza(r) == [(0, -1)]


@pytest.mark.parametrize(
    "verso, posizioni_attese, nome",
    [
        # Moretti, «A Cesena», v. 45 ().
        ("sì, sono incinta... Troppo presto, ahimè!", 10, "endecasillabo"),
        ("Ahi serva Italia, di dolore ostello,", 11, "endecasillabo"),
        ("Ahimè come ritorna", 7, "settenario"),
        ("il color vostro lo conosco ahimè", 10, "endecasillabo"),
        ("cieli dell'esistenza, ahi come intera", 11, "endecasillabo"),
    ],
)
def test_s19_nel_verso_una_posizione_in_meno(verso, posizioni_attese, nome):
    r = posizioni(verso, REGOLE, *LIVELLI)
    prima = posizioni(verso, _senza("h_muta_fra_vocali"), *LIVELLI)
    assert (r.posizioni_effettive, r.denominazione) == (posizioni_attese, nome)
    assert prima.posizioni_effettive == posizioni_attese + 1


def test_s19_senza_la_sezione_nulla_cambia():
    nessi = {k: v for k, v in NESSI.items() if k != "h_muta_fra_vocali"}
    r = _con_lessici("ahimè", in_fine_di_verso=False, nessi=nessi)
    assert r.sillabe == ("a", "hi", "mè")


@pytest.mark.parametrize("parola", ["ahia", "aha", "trahe"])
def test_s19_le_altre_parole_con_la_h_non_cambiano(parola):
    # La regola vale solo per le parole dichiarate.
    nessi = {k: v for k, v in NESSI.items() if k != "h_muta_fra_vocali"}
    for in_fine in (True, False):
        r = _con_lessici(parola, in_fine_di_verso=in_fine)
        prima = _con_lessici(parola, in_fine_di_verso=in_fine, nessi=nessi)
        assert (r.sillabe, r.bivi) == (prima.sillabe, prima.bivi)


def test_versailles_con_la_pronuncia_francese():
    # Regola S20 (2026-10-14), Menichetti, MI p. 318: Quasimodo, «nella
    # prigione di Versailles. I due» «è un normale endecasillabo».
    from metrica.regole import carica_lessico_accenti, carica_regole
    from metrica.scansione import posizioni
    from metrica.sillabazione import sillaba

    lessico = carica_lessico_accenti("regole/lessico_accenti.yaml")
    r = sillaba("Versailles", lessico)
    assert r.sillabe == ("Ver", "sailles")
    assert r.accento_lessicale == 1
    assert r.bivi == ()
    risultato = posizioni("nella prigione di Versailles. I due", carica_regole("regole/scansione.yaml"), lessico)
    assert risultato.denominazione == "endecasillabo"


# --- §D.25 b: due vocali deboli con la seconda tonica, iato di partenza ---
# MI p. 309: «ruina», «pruine» senza segno, «ritenendo infimo il rischio di
# bisillabazione»; «diurna» ha iato. Non dopo q e g (u semiconsonante), non
# con la i solo grafica, non dove PhonItalia ha la semiconsonante.


@pytest.mark.parametrize(
    "parola, sillabe",
    [
        ("luigi", ("lu", "i", "gi")),
        ("fluire", ("flu", "i", "re")),
        ("diurno", ("di", "ur", "no")),  # contro PhonItalia, con Menichetti
        ("chiunque", ("chi", "un", "que")),  # composto di «chi»
        ("ruìna", ("ru", "ì", "na")),
    ],
)
def test_iato_di_due_deboli_con_la_seconda_tonica(parola, sillabe):
    assert _con_lessici(parola, in_fine_di_verso=False).sillabe == sillabe


@pytest.mark.parametrize("parola", ["più", "qui", "guida", "seguire", "giù", "ciuffo", "fiume", "piuma", "chiuso", "lui"])
def test_iato_di_due_deboli_non_si_applica(parola):
    r = _con_lessici(parola, in_fine_di_verso=False)
    assert r.sillabe == _con_lessici(parola, in_fine_di_verso=False, nessi=_senza_voce("iato_di_due_deboli_con_la_seconda_tonica")).sillabe


def _senza_voce(voce):
    return {k: v for k, v in NESSI.items() if k != voce}


# --- §D.23: y e j ---


@pytest.mark.parametrize(
    "verso, posizioni_attese",
    [
        ("e la bella Molly", 6),  # Mol-ly, piano
        ("Molly e Lily", 4),  # Mol-ly^e Li-ly: sinalefe dopo la y finale
        ("jeri sera", 4),  # j davanti a vocale: iod
        ("in yacht", 2),
    ],
)
def test_y_e_j(verso, posizioni_attese):
    r = posizioni(verso, REGOLE, *LIVELLI)
    assert r.posizioni_effettive == posizioni_attese
    assert len(accento(r, REGOLE, *LIVELLI)) == r.posizioni_effettive


def test_bombay_senza_sinalefe():
    # Montale, Nella serra v. 8: dopo «Bombay» la y fa dittongo con la a e la
    # parola resta chiusa: nessuna sinalefe.
    r = posizioni("Bombay e altro", REGOLE, *LIVELLI)
    assert not any(b.parole == ("Bombay", "e") for b in r.bivi)


def test_zz_vale_due_battute():
    # §D.22 (MI p. 151): «Zz... Zz...» vale due battute; le altre parole
    # senza vocali restano in sospeso (T8).
    r = posizioni("Zz... Zz... e la sera", REGOLE, *LIVELLI)
    assert (r.posizioni_effettive, r.in_sospeso) == (6, ())
    assert posizioni("frrrrrr e la sera", REGOLE, *LIVELLI).in_sospeso == ("frrrrrr",)


# §A.1 a (2026-10-14): possessivo e pronome soggetto posposti tonici
# (MI pp. 403, 409, 419); prima del nome restano opzionali.
def test_possessivo_posposto_tonico():
    from metrica.scansione import posizioni

    regole = carica_regole()
    for verso, sede, atteso in (("o madre mia che piangi", 3, "´"), ("la mia casa è bella", 1, None)):
        simboli = accento(posizioni(verso, regole, *LIVELLI), regole, *LIVELLI)
        assert simboli[sede] == atteso
