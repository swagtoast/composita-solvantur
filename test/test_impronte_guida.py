"""Verifica la guida bibliografica e lessicale (`metrica/impronte_guida.py`):
- assenza totale di codici crittografici SHA-256 e di dump tecnici grezzi;
- riferimenti bibliografici puntuali per singolo verso (`spiega_verso`) e per
  intero componimento (`spiega_poesia`);
- consultazione dei lessici, delle desinenze di Canepari e ricerca per parola."""

from _riferimento_prova import frequenze_di_prova
from metrica.impronte_guida import (
    NOMI,
    TITOLI_LIVELLI,
    dove_sta_la_parola,
    elenco_impronte,
    menu_impronte,
    spiega_poesia,
    spiega_verso,
)
from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)

LIVELLI = (
    carica_regole(),
    carica_lessico_accenti(),
    carica_desinenze_canepari(),
    carica_lessico_stimato(),
    carica_lessico_phonitalia(),
)
FILE = dict(zip(NOMI, LIVELLI))


def _esegui(risposte):
    it = iter(risposte)
    righe = []
    menu_impronte(FILE, lambda _p: next(it, ""), righe.append)
    return "\n".join(righe)


def test_elenco_mostra_repertori_senza_hash():
    righe = []
    elenco_impronte(FILE, righe.append)
    testo = "\n".join(righe)
    for nome in NOMI:
        assert TITOLI_LIVELLI[nome] in testo
    assert "sha256" not in testo
    assert FILE["regole"].hash.removeprefix("sha256:")[:12] not in testo


def test_lessico_verificato_sillaba_accentata_in_maiuscolo():
    assert "a-SCOL-ta-mi" in _esegui(["2", "ascolt"])


def test_desinenze_si_cercano_per_terminazione():
    assert "terzultima" in _esegui(["3", "abile"])


def test_regole_mostrano_bibliografia_e_non_stato_provvisorio():
    testo = _esegui(["1", "2"])
    assert "Menichetti" in testo
    assert "Nessi vocalici intraverbali" in testo
    assert "provvisoria" not in testo
    assert "sha256" not in testo


def test_parola_dice_da_quale_livello_viene_l_accento():
    righe = []
    dove_sta_la_parola("ascoltami", FILE, righe.append)
    testo = "\n".join(righe)
    assert "lessico prosodico verificato manualmente" in testo
    assert "sha256" not in testo


def test_spiega_verso_cita_fonti_puntuali_senza_rumore():
    righe = []
    spiega_verso("Sempre caro mi fu quest'ermo colle,", LIVELLI, righe.append)
    testo = "\n".join(righe)
    assert "sha256" not in testo
    assert "elisione grafica interna" in testo
    assert "Menichetti, «Metrica italiana», 1993" in testo
    assert "pp. 394-424" in testo
    assert "ictus su accento opzionale" in testo


def test_spiega_verso_con_numeri_e_giuntura_cita_serianni_e_giovannetti_lavezzi():
    righe = []
    spiega_verso("Nel 90% dei casi la speranza è viva", LIVELLI, righe.append)
    testo = "\n".join(righe)
    assert "novanta per cento" in testo
    assert "Serianni, «Grammatica italiana», Torino, UTET, 1988" in testo
    assert "Giunture vocaliche fra parole" in testo


def test_spiega_poesia_riepiloga_fonti_e_ipotesi():
    poesia = {
        "id": "t-01",
        "poeta": "GIACOMO LEOPARDI",
        "raccolta": "Canti",
        "titolo": "L'infinito (incipit)",
        "versi": [
            {"n": 1, "strofa": 1, "testo": "Sempre caro mi fu quest'ermo colle,"},
            {"n": 2, "strofa": 1, "testo": "e questa siepe, che da tanta parte"},
            {"n": 3, "strofa": 1, "testo": "dell'ultimo orizzonte il guardo esclude."},
        ],
    }
    righe = []
    spiega_poesia(poesia, LIVELLI, peritesto=None, frequenze=frequenze_di_prova(), scrivi=righe.append)
    testo = "\n".join(righe)
    assert "sha256" not in testo
    assert "Menichetti, «Metrica italiana»" in testo
    assert "misura unica: endecasillabi" in testo


def test_numero_sbagliato_non_rompe():
    assert "da 1 a 6" in _esegui(["9"])
