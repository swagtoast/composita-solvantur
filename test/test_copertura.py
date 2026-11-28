# Questo file verifica le misure di copertura del lessico
# (metrica/copertura.py): quali parole risultano "non coperte" (nessuna
# fonte ne conosce l'accento) in vari scenari, e che i numeri riassuntivi
# di copertura distinguano sempre l'alta affidabilità dal totale.
import json

from metrica.copertura import conta_parole_non_coperte, misura_copertura
from metrica.regole import carica_desinenze_canepari, carica_lessico_accenti, carica_lessico_stimato, carica_regole

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
DESINENZE = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
STIMATO = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")


def _scrivi_jsonl(tmp_path, versi_testo):
    """Crea, in una cartella temporanea usata solo per il test, un piccolo
    file "corpus" con una sola poesia fatta dei versi indicati: serve per
    testare le funzioni di copertura senza dover usare il corpus vero e
    proprio."""
    percorso = tmp_path / "corpus.jsonl"
    poesia = {
        "id": "0001",
        "versi": [{"n": i + 1, "testo": t} for i, t in enumerate(versi_testo)],
    }
    percorso.write_text(json.dumps(poesia, ensure_ascii=False) + "\n", encoding="utf-8")
    return percorso


def test_articoli_e_preposizioni_non_contano_come_non_coperte(tmp_path):
    # Anche se non hanno un vero e proprio accento nel lessico, articoli e
    # preposizioni non vanno mai segnalati come "parole da coprire": non
    # ne hanno bisogno per convenzione.
    percorso = _scrivi_jsonl(tmp_path, ["il mare di sera"])
    conta = conta_parole_non_coperte(str(percorso), REGOLE, LESSICO)
    assert "il" not in conta
    assert "di" not in conta


def test_parola_in_lessico_non_conta_come_non_coperta(tmp_path):
    percorso = _scrivi_jsonl(tmp_path, ["il mare di sera"])
    conta = conta_parole_non_coperte(str(percorso), REGOLE, LESSICO)
    assert "mare" not in conta
    assert "sera" not in conta


def test_parola_sconosciuta_viene_contata(tmp_path):
    # Parole inventate, assenti da ogni lessico: devono comparire
    # nell'elenco delle "non coperte", ciascuna con il proprio conteggio.
    percorso = _scrivi_jsonl(tmp_path, ["sdilinquimento vasto e strano"])
    conta = conta_parole_non_coperte(str(percorso), REGOLE, LESSICO)
    assert conta["sdilinquimento"] == 1
    assert conta["vasto"] == 1
    assert conta["strano"] == 1


def test_solo_clausola_conta_solo_ultima_parola_del_verso(tmp_path):
    # Chiedendo di guardare solo la clausola (l'ultima parola del verso),
    # le altre parole non coperte del verso non devono comparire.
    percorso = _scrivi_jsonl(tmp_path, ["sdilinquimento vasto e strano"])
    conta = conta_parole_non_coperte(str(percorso), REGOLE, LESSICO, solo_clausola=True)
    assert conta == {"strano": 1}


def test_parola_coperta_da_desinenza_non_conta_come_non_coperta(tmp_path):
    percorso = _scrivi_jsonl(tmp_path, ["una grande istituzione"])
    conta = conta_parole_non_coperte(str(percorso), REGOLE, LESSICO, desinenze=DESINENZE)
    assert "istituzione" not in conta


def test_parola_coperta_da_stimato_non_conta_come_non_coperta(tmp_path):
    percorso = _scrivi_jsonl(tmp_path, ["sdilinquimento vasto"])
    conta = conta_parole_non_coperte(
        str(percorso), REGOLE, LESSICO, desinenze=DESINENZE, lessico_stimato=STIMATO
    )
    # "sdilinquimento" non è una parola italiana reale: non è nel corpus
    # pilota, quindi non è nello stimato -> resta scoperta.
    assert "sdilinquimento" in conta
    # "vasto" è comune nel corpus pilota: dovrebbe essere nello stimato.
    assert "vasto" not in conta


def test_misura_copertura_distingue_alta_affidabilita_da_totale(tmp_path):
    # Il numero di posizioni risolte "in totale" (con tutte le fonti) non
    # può mai essere minore di quello risolto con la sola fonte più
    # affidabile.
    percorso = _scrivi_jsonl(tmp_path, ["una grande istituzione", "Nel mezzo del cammin di nostra vita"])
    m = misura_copertura(str(percorso), REGOLE, LESSICO, desinenze=DESINENZE, lessico_stimato=STIMATO)
    assert m["n_versi"] == 2
    assert m["n_posizioni_totale_affidabilita"] >= m["n_posizioni_alta_affidabilita"]
    assert m["n_posizioni_totali"] > 0


def test_misura_copertura_senza_livelli_opzionali_coincide_con_alta_affidabilita(tmp_path):
    # Se non si forniscono desinenze né lessico stimato, il numero
    # "totale" deve coincidere esattamente con quello ad alta affidabilità:
    # non c'è nient'altro che possa fare la differenza.
    percorso = _scrivi_jsonl(tmp_path, ["Nel mezzo del cammin di nostra vita"])
    m = misura_copertura(str(percorso), REGOLE, LESSICO)
    assert m["n_posizioni_totale_affidabilita"] == m["n_posizioni_alta_affidabilita"]


def test_misura_copertura_livello_media_affidabilita_con_phonitalia(tmp_path):
    # Il livello "media affidabilità" (verificato + PhonItalia) deve stare
    # sempre fra l'alta affidabilità e il totale, e deve effettivamente
    # aumentare se PhonItalia copre una parola che gli altri due livelli
    # (verificato, desinenza) non coprono.
    from test_sillabazione import _lessico_stimato_finto

    phonitalia = _lessico_stimato_finto({"nuvola": 0})
    percorso = _scrivi_jsonl(tmp_path, ["una grande nuvola"])
    m = misura_copertura(str(percorso), REGOLE, LESSICO, lessico_phonitalia=phonitalia)
    assert m["n_posizioni_alta_affidabilita"] < m["n_posizioni_media_affidabilita"]
    assert m["n_posizioni_media_affidabilita"] <= m["n_posizioni_totale_affidabilita"]
