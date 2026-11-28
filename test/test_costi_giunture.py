# Questo file verifica i dati che il programma scrive su ogni giuntura fra
# due parole (proposte B1, C1, C3, C4 e D8 del quadro su Menichetti,
# Metrica italiana, cap. 4; ,
# provvisorie):
# - il tipo della griglia di Menichetti (pp. 343-347): v = vocale atona,
#   v́ = vocale tonica, vv = due vocali, «?» = accento opzionale o ignoto;
# - l'interpunzione fra le due parole;
# - la catena, quando una parola fatta di sole vocali sta fra due giunture;
# - il costo della dialefe, nell'ordine della griglia (1 = la dialefe più
#   naturale, 6 = la più costosa), e i fattori che lo spostano dentro il
#   suo grado;
# - «oh», «ah», «eh» davanti a vocale: dialefe di partenza, sinalefe come
#   alternativa (p. 354).
# Nessuno di questi dati cambia il conteggio delle posizioni.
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
from metrica.sillabazione import Bivio

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
DESINENZE = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
STIMATO = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")
PHONITALIA = carica_lessico_phonitalia("regole/lessico_phonitalia.yaml")


def _scansione(verso):
    return posizioni(verso, REGOLE, LESSICO, DESINENZE, STIMATO, PHONITALIA)


def _giunture(verso):
    return [b.giuntura for b in _scansione(verso).bivi if b.tipo == "sinalefe_dialefe"]


def _unica(verso):
    giunture = _giunture(verso)
    assert len(giunture) == 1, giunture
    return giunture[0]


@pytest.mark.parametrize(
    "verso, tipo, costo",
    [
        # La scala della proposta C1, dalla dialefe più costosa alla più
        # naturale (annotazioni alla griglia, pp. 347-356).
        ("glorioso acquisto", "v v", 6),  # «La sinalefe è di rigore» (p. 347)
        ("la patria antica", "vv v", 5),  # nesso scindibile: due vocali (p. 342)
        ("la nostra aurora", "v vv", 5),
        ("la nostra anima", "v v́", 4),
        ("la patria alta", "vv v́", 4),
        ("la città antica", "v́ v", 3),
        ("follia eterna", "v́v v", 2),  # «È frequente la dialefe» (p. 355)
        ("la città alta", "v́ v́", 1),  # «Si ha quasi sempre dialefe» (p. 353)
    ],
)
def test_tipo_e_costo_nell_ordine_della_griglia(verso, tipo, costo):
    g = _unica(verso)
    assert g.tipo == tipo
    assert g.costo == costo


def test_accento_opzionale_non_ha_costo():
    # «è» ha l'accento di frase opzionale: il tipo resta incerto e il
    # costo aspetta la lettura dell'accento (domande D1 e §A.1).
    g = _unica("forse è vero")
    assert g.tipo == "v v?"
    assert g.costo is None
    assert g.chiave() is None


def test_pausa_dopo_vocale_tonica_abbassa_il_costo():
    # p. 349 e p. 355: la dialefe è agevolata dalla pausa dopo una vocale
    # tonica.
    g = _unica("la città, antica")
    assert g.pausa
    assert ("pausa_dopo_vocale_tonica", -1) in g.fattori
    assert g.chiave() == (3, -1)


def test_pausa_fra_due_atone_non_conta():
    # p. 352: fra due atone la sinalefe «passa praticamente inavvertita
    # quando concomita con una pausa logica».
    g = _unica("la casa, antica")
    assert g.pausa
    assert g.fattori == ()
    assert g.chiave() == (6, 0)


def test_senza_interpunzione_nessuna_pausa():
    assert not _unica("la città antica").pausa


def test_iato_nella_lingua_e_articolo_indeterminativo():
    # «da˅ un gran pruno» (Inf. 13 32, p. 336): attacco duro dopo «da»
    # (p. 338) e articolo indeterminativo (p. 348). Restano nel grado v v.
    g = _unica("da un gran pruno")
    assert g.tipo == "v v"
    assert ("iato_nella_lingua", -1) in g.fattori
    assert ("davanti_ad_articolo_indeterminativo", -1) in g.fattori
    assert g.chiave() == (6, -2)


def test_parola_elidibile_rende_piu_costosa_la_dialefe():
    # p. 339: le atone che si possono elidere sopportano bene la sinalefe.
    assert ("elisione_possibile", 1) in _unica("di amore").fattori


def test_iniziale_aferetizzabile_rende_piu_costosa_la_dialefe():
    # p. 339: anche le iniziali che si possono aferetizzare, specie i-
    # («fu^ imposto»).
    assert ("aferesi_possibile", 1) in _unica("la casa imposto").fattori


def test_due_vocali_uguali_atone_si_fondono():
    # p. 340: «te compagna^ alla via», due a atone senza pausa.
    assert ("vocali_uguali_atone", 1) in _unica("compagna alla via").fattori


def test_fuori_catena():
    assert _unica("la città antica").catena is None


def test_catena_di_due_giunture():
    # la casa è in fiamme: sa‿è‿in, una parola di sole vocali fra due
    # giunture. Le due giunture portano lo stesso numero, quello della
    # parola di mezzo (la terza parola, indice 2).
    giunture = _giunture("la casa è in fiamme")
    assert [g.catena for g in giunture] == [2, 2]


def test_catena_in_pavese():
    # Pavese, «I mari del Sud» v. 69 (Menichetti p. 358): «schiena e il»
    # occupa due sedi, con la dialefe prima o dopo la «e».
    giunture = _giunture("con le mani alla schiena e il volto abbronzato")
    assert [g.catena for g in giunture] == [None, 5, 5, None]


# --- «oh», «ah», «eh» davanti a vocale (D8, p. 354) ---


def test_interiezione_in_h_davanti_a_vocale_ha_un_bivio():
    # «Oh˅ empj» (Manzoni, p. 354): la dialefe resta la lettura di
    # partenza, come oggi, e la sinalefe diventa l'alternativa.
    r = _scansione("oh anima mia")
    # 6 dal 2026-10-08 (regola S17, §D.27): «mia» in fine di verso vale
    # due posizioni («mi-a»); prima erano 5.
    assert r.posizioni_effettive == 6
    bivi = [b for b in r.bivi if b.tipo == "sinalefe_dialefe"]
    assert len(bivi) == 1
    assert bivi[0].letture == ("dialefe", "sinalefe")
    assert bivi[0].variazione == -1
    assert "p. 354" in bivi[0].motivo
    assert bivi[0].giuntura.tipo == "v́ v́"


def test_dopo_l_interiezione_la_notazione_non_fonde():
    r = _scansione("oh anima mia")
    simboli = accento(r, REGOLE, LESSICO, DESINENZE, STIMATO, PHONITALIA)
    assert len(simboli) == r.posizioni_effettive == 6  # 5 prima della regola S17
    assert simboli[:2] == ("´", "´")


def test_variazione_dei_bivi():
    assert Bivio("sinalefe_dialefe", 0, ("sinalefe", "dialefe")).variazione == 1
    assert Bivio("sineresi_dieresi", 0, ("dittongo", "iato")).variazione == 1
    assert Bivio("sinalefe_dialefe", 0, ("dialefe", "sinalefe")).variazione == -1


# --- Le regole nel file ---


def test_la_scala_dei_costi_e_nel_file_delle_regole():
    costi = REGOLE.dati["costi_di_giuntura"]
    assert costi["stato"].startswith("provvisorio")
    assert sorted(costi["gradi"].values()) == [1, 2, 3, 4, 4, 5, 5, 6]
    for fattore in costi["fattori"]:
        assert isinstance(fattore["peso"], int) and fattore["peso"] in (-1, 1)
        assert "p." in fattore["fonte"]


def test_senza_la_scala_nessun_costo():
    # I costi sono regole: senza la sezione nel file, il programma non li
    # inventa.
    import dataclasses

    dati = {k: v for k, v in REGOLE.dati.items() if k != "costi_di_giuntura"}
    regole = dataclasses.replace(REGOLE, dati=dati)
    r = posizioni("la città, antica", regole, LESSICO, DESINENZE, STIMATO, PHONITALIA)
    g = [b.giuntura for b in r.bivi if b.tipo == "sinalefe_dialefe"][0]
    assert g.tipo == "v́ v"
    assert g.pausa
    assert g.costo is None
    assert g.fattori == ()


# --- gli, ci davanti a vocale (2026-10-08, MI pp. 316-317) ---
# «Gli occhi di ch'io parlai», «Noi ci allegrammo»: «non si ha vera
# sinalefe, perché quell'-i non ha nessuna consistenza fonetica», e
# registrarle sotto v v́ «sarebbe ... assurdo». La giuntura ha un tipo suo,
# senza costo; la dialefe resta possibile («gli˅ uomini» in Gozzano).


@pytest.mark.parametrize("verso", ["gli occhi", "gli uomini", "noi ci allegrammo", "ci andò"])
def test_gli_e_ci_davanti_a_vocale_non_sono_una_vera_giuntura(verso):
    g = _unica(verso)
    assert g.tipo == "i grafica"
    assert g.costo is None
    assert g.fattori == ()


def test_gli_e_ci_la_dialefe_resta_un_bivio():
    r = _scansione("gli uomini")
    assert [b.tipo for b in r.bivi].count("sinalefe_dialefe") == 1


def test_le_altre_proclitiche_restano_giunture_della_griglia():
    assert _unica("la nostra anima").tipo == "v v́"
    assert _unica("mi alzo").tipo != "i grafica"


# --- catene con a, ho, ai, hai (2026-10-08, MI p. 313) ---


@pytest.mark.parametrize(
    "verso, catene",
    [
        ("ho visto e ho amato", [2, 2, 2]),
        ("va a ai lati", [1, 1]),
        ("sta e hai amato", [1, 1, 1]),
    ],
)
def test_catene_con_a_ho_ai_hai(verso, catene):
    assert [g.catena for g in _giunture(verso)] == catene
