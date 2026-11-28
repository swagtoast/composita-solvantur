# Questo file verifica come il programma legge le cifre e le lettere
# isolate di un verso (metrica/lettura.py) e come toglie dalla scansione
# il peritesto dichiarato (regole/peritesto_corpus.yaml).
#
# , applicata il 2026-10-07: i numeri
# si leggono in parole («93» = «novantatré»), le lettere col loro nome
# («UFFICIO B»: B = «bi», un monosillabo), le date in calce sono peritesto,
# «non passibili di interpretazione metrica», e restano fuori.
import pytest

# Importata con un altro nome: pytest prenderebbe per un test una funzione
# che comincia per «test».
from metrica.lettura import numero_in_parole
from metrica.lettura import testo_da_leggere as leggi
from metrica.peritesto import carica_peritesto, versi_da_scandire
from metrica.regole import carica_lessico_accenti, carica_regole
from metrica.scansione import posizioni, tokenizza

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")


@pytest.mark.parametrize(
    "n, parole",
    [
        (0, "zero"),
        (1, "uno"),
        (3, "tre"),
        (17, "diciassette"),
        (21, "ventuno"),
        (23, "ventitré"),
        (28, "ventotto"),
        (93, "novantatré"),
        (100, "cento"),
        (104, "centoquattro"),
        (108, "centotto"),
        (183, "centottantatré"),
        (999, "novecentonovantanove"),
        (1000, "mille"),
        (1811, "milleottocentoundici"),
        (1843, "milleottocentoquarantatré"),
        (2001, "duemilauno"),
        (6207, "seimiladuecentosette"),
        (21000, "ventunomila"),
        (1000000, "un milione"),
        (2000003, "due milioni tre"),
    ],
)
def test_numero_in_parole(n, parole):
    assert numero_in_parole(n) == parole


@pytest.mark.parametrize(
    "verso, letto",
    [
        ("93", "novantatré"),
        ("dalle 2 alle 3.", "dalle due alle tre."),
        ("del 9 settembre ‘43. Oh, campane", "del nove settembre ‘quarantatré. Oh, campane"),
        ("in via Scarlatti 27 a Milano.", "in via Scarlatti ventisette a Milano."),
        ("Ribassi del 90%", "Ribassi del novanta per cento"),
        ("UFFICIO A UFFICIO B UFFICIO C", "UFFICIO A UFFICIO bi UFFICIO ci"),
        ("K. seduto come Napoleone", "cappa. seduto come Napoleone"),
        ("Persone: a, b", "Persone: a, bi"),
    ],
)
def test_testo_da_leggere(verso, letto):
    assert leggi(verso) == letto


@pytest.mark.parametrize(
    "verso",
    [
        # Casi dubbi, privi di espansione deterministica: la lettura li
        # lascia come sono. Dal 2026-10-09 sono in sospeso, «? sillabe»
        # (test/test_parole_in_sospeso.py); il richiamo di nota non conta.
        "Offerta al 3,75%",  # percentuale decimale: resta in sospeso
        "«R. L. L. 3,75»",  # sigla con gli spazi, e decimali
        "vino della S.S. Trinità",  # sigla
        "voto D.C.",
        "Eran dipinte sui muri della camera n. 19",  # abbreviazione
        "c/mobilitazioni dimostrative",
        "Con l’ala aperta W Spezia",  # W = evviva?
        "«Vedo una cosa che comincia per GN»",
        "le prugne bianche di Boemia1",  # richiamo di nota
    ],
)
def test_casi_dubbi_restano_come_sono(verso):
    letto = leggi(verso)
    for forma in ("%", "3,75", "R. L. L.", "S.S.", "D.C.", "n.", "c/", " W ", "GN", "Boemia1"):
        if forma in verso:
            assert forma in letto


def test_le_elisioni_non_sono_lettere():
    # «'l», «d'» del piemontese di Gozzano: elisioni, non lettere da
    # leggere col loro nome.
    for verso in ("«...se ‘l Cônt ai ciapa", "A l’è questiôn d’ nen piessla"):
        assert leggi(verso) == verso


def test_il_numero_conta_le_sue_sillabe():
    # Palazzeschi, La passeggiata: «93» vale «novantatré», quattro sillabe,
    # tronco (quinario). Prima contava zero.
    r = posizioni("93", REGOLE, LESSICO)
    assert r.posizioni_effettive == 4
    assert r.clausola == "tronca"
    assert r.denominazione == "quinario"
    assert tokenizza("93") == ["novantatré"]


def test_la_lettera_conta_una_sillaba():
    # Pagliarani: «UFFICIO B» = uf-fi-cio-bi, tronco.
    r = posizioni("UFFICIO B", REGOLE, LESSICO)
    assert r.posizioni_effettive == 4
    assert r.clausola == "tronca"


def test_resta_il_testo_originale_nel_risultato():
    r = posizioni("in via Scarlatti 27 a Milano.", REGOLE, LESSICO)
    assert r.verso == "in via Scarlatti 27 a Milano."


# --- Peritesto (date in calce e numeri di sezione) ---

PERITESTO = carica_peritesto("regole/peritesto_corpus.yaml")


def _poesia(id_poesia, versi):
    return {"id": id_poesia, "versi": [{"n": n, "testo": t} for n, t in versi]}


def test_data_in_calce_fuori_dalla_scansione():
    # Ungaretti, poesia 0213 dell'antologia, v. 70: la riga «Cotici il 16
    # agosto 1916» non è un verso.
    poesia = _poesia("0213", [(69, "un verso qualunque"), (70, "Cotici il 16 agosto 1916")])
    assert [(v["n"], t) for v, t in versi_da_scandire(poesia, PERITESTO)] == [(69, "un verso qualunque")]


def test_data_incollata_all_ultimo_verso():
    # Ungaretti, Dolina notturna, v. 16: l'estrattore ha incollato la data
    # all'ultimo verso («fruscio»).
    poesia = _poesia("0217", [(16, "fruscio Napoli il 26 dicembre 1916")])
    assert [t for _, t in versi_da_scandire(poesia, PERITESTO)] == ["fruscio"]


def test_numero_di_sezione_fuori_dalla_scansione():
    # Zanzotto, poesia 0530: «1 - L’un l’altro guarda...».
    poesia = _poesia("0530", [(1, "1 - L’un l’altro guarda e del suo corpo essangue")])
    assert [t for _, t in versi_da_scandire(poesia, PERITESTO)] == ["L’un l’altro guarda e del suo corpo essangue"]


def test_testo_che_non_corrisponde_e_un_errore():
    # Se il corpus cambia e il testo da togliere non c'è più, meglio un
    # errore esplicito che una riga di peritesto contata in silenzio.
    poesia = _poesia("0213", [(70, "un altro testo")])
    with pytest.raises(ValueError):
        list(versi_da_scandire(poesia, PERITESTO))


def test_senza_peritesto_tutti_i_versi():
    poesia = _poesia("9999", [(1, "uno"), (2, "due")])
    assert len(list(versi_da_scandire(poesia, None))) == 2
