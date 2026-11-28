"""Test dei filtri fonologici (F1-F4), dei numerali/percentuali e della scala
graduata unificata dei costi prosodici (1..6) con clausola anti-Procruste.

Riferimenti bibliografici verificati:
- Menichetti, Metrica italiana, Padova, Antenore, 1993, capp. 3-5;
- Menichetti, Prima lezione di metrica, Roma-Bari, Laterza, 2013, pp. 39-41;
- Giovannetti e Lavezzi, La metrica italiana contemporanea, Roma, Carocci, 2010, pp. 225-229;
- Serianni, Grammatica italiana, Torino, UTET, 1988, cap. I e VI;
- Canepari, Manuale di pronuncia italiana, Bologna, Zanichelli, 1999, § 3.3;
- Rohlfs, Grammatica storica della lingua italiana. I. Fonetica, Torino, Einaudi, 1966, §§ 272-283.
"""

from __future__ import annotations

import pytest

from metrica.ipotesi import Ipotesi, letture_per_le_misure, valuta
from _riferimento_prova import frequenze_di_prova
from metrica.profilo import costo_del_bivio, costo_della_lettura
from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.reticolo import reticolo_del_verso
from metrica.scansione import posizioni
from metrica.sillabazione import sillaba

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
DESINENZE = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
STIMATO = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")
PHONITALIA = carica_lessico_phonitalia("regole/lessico_phonitalia.yaml")
LIVELLI = (DESINENZE, STIMATO, PHONITALIA)
CULTISMI = REGOLE.dati["sineresi_dieresi_menichetti"]["desinenze_dotte_forza_iato"]
NESSI = REGOLE.dati["nessi_vocalici"]
FREQUENZE = frequenze_di_prova()


def _sillaba(parola: str, in_fine: bool = False):
    return sillaba(
        parola,
        LESSICO,
        DESINENZE,
        STIMATO,
        CULTISMI,
        PHONITALIA,
        nessi_vocalici=NESSI,
        in_fine_di_verso=in_fine,
    )


def _reticolo(verso: str):
    return reticolo_del_verso(verso, REGOLE, LESSICO, *LIVELLI)


# --- Filtro F1: consonante geminata + i non tonica + vocale ---


@pytest.mark.parametrize("parola", ["faccia", "dubbio", "nebbia", "coppia", "picciola"])
def test_f1_nessuno_iato_dopo_consonante_doppia(parola):
    r = _sillaba(parola)
    assert [b for b in r.bivi if b.letture == ("dittongo", "iato")] == []


def test_f1_viaggio_conserva_primo_nesso_ed_esclude_ggio():
    r = _sillaba("viaggio")
    assert [b.lettera for b in r.bivi if b.letture == ("dittongo", "iato")] == [1]


@pytest.mark.parametrize("parola", ["follia", "addio", "leggio"])
def test_f1_conserva_i_tonica_o_omografa(parola):
    r = _sillaba(parola)
    assert any(b.letture == ("dittongo", "iato") for b in r.bivi)


# --- Filtro F2: i diacritica dopo palatale c, g, sc davanti ad a, o, u ---


@pytest.mark.parametrize(
    "parola",
    ["giorno", "bacia", "lascia", "mangia", "comincia", "ragione", "stagione", "prigione", "giovenile"],
)
def test_f2_esclude_i_diacritica_dopo_palatale(parola):
    r = _sillaba(parola)
    assert [b for b in r.bivi if b.letture == ("dittongo", "iato")] == []


@pytest.mark.parametrize(
    "parola",
    ["religione", "regione", "legione", "sociale", "provincia", "prestigio", "scienza", "specie", "effigie", "farmacia"],
)
def test_f2_conserva_latinismi_tipo_b_e_nessi_con_e_o_i_tonica(parola):
    r = _sillaba(parola)
    assert any(b.letture == ("dittongo", "iato") for b in r.bivi), parola


# --- Filtro F3: proclitici atoni in dittongo discendente dentro il verso ---


@pytest.mark.parametrize("parola", ["dei", "ai", "coi", "nei", "sui", "dai", "pei", "quei", "bei"])
def test_f3_proclitici_indivisibili_dentro_il_verso(parola):
    assert _sillaba(parola, in_fine=False).bivi == ()


def test_f3_in_fine_di_verso_resta_s17():
    r = _sillaba("quei", in_fine=True)
    assert r.sillabe == ("que", "i")
    assert r.iato_in_fine_di_verso


# --- Filtro F4: dittongo romanzo ie < ĕ tonica ---


@pytest.mark.parametrize(
    "parola",
    ["cielo", "cieco", "piede", "viene", "tiene", "pietra", "insieme", "ieri", "pieno", "fiero", "lieve", "chiesa"],
)
def test_f4_dittongo_romanzo_ie_indivisibile(parola):
    assert [b for b in _sillaba(parola).bivi if b.letture == ("dittongo", "iato")] == []


@pytest.mark.parametrize("parola", ["quiete", "oriente", "alieno", "pietà"])
def test_f4_latinismi_con_ie_conservano_bivio(parola):
    assert any(b.letture == ("dittongo", "iato") for b in _sillaba(parola).bivi), parola


# --- Numerali composti, percentuali e lettere maiuscole puntate (Palazzeschi) ---


def test_palazzeschi_percentuale_novanta_per_cento():
    r = posizioni("Ribassi del 90%", REGOLE, LESSICO, *LIVELLI)
    assert r.in_sospeso == ()
    assert r.posizioni_effettive == 10
    assert r.clausola == "piana"
    assert r.denominazione == "decasillabo"


def test_palazzeschi_1843_senza_sineresi_interna():
    ret = _reticolo("gabinetto fondato nell'anno 1843")
    l0 = ret.letture[0]
    assert l0.posizioni == 20
    assert l0.clausola == "tronca"
    assert l0.denominazione == "21-sillabo"
    assert ret.scansione.bivi == ()
    assert _sillaba("duemilauno").bivi == ()
    assert _sillaba("centouno").bivi == ()


def test_palazzeschi_26_e_26_a_puntato():
    r26 = _reticolo("26").letture[0]
    assert (r26.posizioni, r26.clausola, r26.denominazione) == (4, "piana", "quaternario")

    ret_26a = _reticolo("26 A.")
    l0 = ret_26a.letture[0]
    assert (l0.posizioni, l0.clausola, l0.denominazione, l0.misura) == (4, "tronca", "quinario", 5)
    # L'alternativa con sinalefe resta raggiungibile nel reticolo.
    assert any(l.denominazione == "quaternario" and l.posizioni == 3 for l in ret_26a.letture[1:])


# --- Scala graduale dei costi (1..6), soglia di riconduzione e anti-Procruste ---


def test_scala_graduata_dei_costi_intraverbali():
    r_lat = _reticolo("silenzi e profondissima quiete")
    idx_lat = next(i for i, b in enumerate(r_lat.scansione.bivi) if b.parole == ("quiete",))
    assert costo_del_bivio(r_lat, idx_lat, REGOLE) == 1

    r_via = _reticolo("che la diritta via era smarrita")
    idx_via = next(i for i, b in enumerate(r_via.scansione.bivi) if b.parole == ("via",))
    assert costo_del_bivio(r_via, idx_via, REGOLE) == 4

    r_ecc = _reticolo("tu sei giunto qui presso quel bosco")
    idx_sei = next(i for i, b in enumerate(r_ecc.scansione.bivi) if b.parole == ("sei",))
    assert costo_del_bivio(r_ecc, idx_sei, REGOLE) == 5

    r_inf = _reticolo("la noia scende lenta")
    idx_inf = next(
        i for i, b in enumerate(r_inf.scansione.bivi) if b.parole == ("noia",) and b.letture == ("dittongo", "iato")
    )
    assert costo_del_bivio(r_inf, idx_inf, REGOLE) == 6
    idx_trit = next(
        i for i, b in enumerate(r_inf.scansione.bivi) if b.parole == ("noia",) and b.letture == ("iato", "dittongo")
    )
    assert costo_del_bivio(r_inf, idx_trit, REGOLE) == 4


def test_dieresi_di_eccezione_interna_non_riconduce_ma_resta_nel_reticolo():
    # «sei», «mai», «noi», «via» dentro il verso restano ispezionabili in close
    # reading, ma non possono ricondurre un decasillabo a endecasillabo.
    ret = _reticolo("tu sei giunto qui presso quel bosco")
    assert len(ret.letture) == 2
    misure_ammesse = {ret.letture[k].misura for k in letture_per_le_misure(ret, REGOLE)}
    assert misure_ammesse == {10}


def test_attenuazione_graduale_e_clausola_anti_procruste():
    # 1. Attenuazione: una riconduzione con latinismo (C=1) pesa più di una
    #    riconduzione con dieresi sfavorita o dialefe dura (C=4) a parità di classe.
    r_c1 = _reticolo("silenzi e profondissima quiete")
    r_c4 = _reticolo("O ruote e carri alti come luna")
    ip_11 = Ipotesi("misura_unica", (11,))
    v_c1 = valuta(ip_11, [r_c1, _reticolo("Sempre caro mi fu quest'ermo colle")], FREQUENZE, REGOLE)
    v_c4 = valuta(ip_11, [r_c4, _reticolo("Sempre caro mi fu quest'ermo colle")], FREQUENZE, REGOLE)
    assert costo_della_lettura(r_c1, r_c1.letture[v_c1.sostegni[0].letture[0]], REGOLE) == 1
    assert costo_della_lettura(r_c4, r_c4.letture[v_c4.sostegni[0].letture[0]], REGOLE) == 4
    assert v_c1.fondatezza > v_c4.fondatezza

    # 2. Anti-Procruste: un endecasillabo già canonico in partenza ("Nel fumo
    #    ora vedo grilli e rane" -> 11 canonico, con una dialefe di costo 4
    #    che arriverebbe a 12 senza profilo canonico) resiste all'anisosillabismo 12-14.
    r_canonico_11 = _reticolo("Nel mezzo del cammin di nostra amica")  # 11 canonico, «nostra˅amica» = costo 4 -> 12
    assert r_canonico_11.letture[0].misura == 11
    ip_aniso_13 = Ipotesi("anisosillabismo", (12, 13, 14))
    val = valuta(ip_aniso_13, [r_canonico_11], FREQUENZE, REGOLE)
    assert val.resistenze == (0,)
