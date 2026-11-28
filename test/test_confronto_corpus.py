# Verifica il confronto fra gruppi contro il caso (metrica/confronto_corpus.py)
# su corpus finti: deterministico con lo stesso seme, gruppi uguali danno un
# risultato vicino a 1, gruppi molto diversi un risultato piccolo; Holm e
# Spearman su esempi noti; l'andamento nel tempo.
import pytest

from metrica.confronto_corpus import SEME, andamento, confronta, confronta_a_passi, frase, holm, spearman
from test_somme_corpus import _verso


def _corpus(endecasillabi_a: int, endecasillabi_b: int, poesie: int = 8, versi: int = 6, anni=(1941, 1965)):
    """Due raccolte di `poesie` componimenti da `versi` versi: in ognuna i
    primi N versi di ogni poesia sono endecasillabi, gli altri settenari."""
    righe = []
    for raccolta, quanti, anno in (("Prima", endecasillabi_a, anni[0]), ("Seconda", endecasillabi_b, anni[1])):
        for k in range(poesie):
            for v in range(versi):
                misura = 11 if v < quanti else 7
                righe.append(_verso(raccolta, anno, f"{raccolta} {k}", k + 1, misura, "canonico" if misura == 11 else ""))
    for n, r in enumerate(righe, 1):
        r["n"] = n
    return {"versi": righe, "componimenti": [], "provenienza": {}}


def _voce(tabella, voce):
    return next(r for r in tabella if r["famiglia"] == "misure" and r["voce"] == voce)


def test_gruppi_uguali_e_gruppi_diversi():
    uguali = confronta(_corpus(3, 3), rimescolamenti=500)
    assert _voce(uguali, "endecasillabo")["quota dei rimescolamenti"] > 0.9
    diversi = confronta(_corpus(6, 0), rimescolamenti=500)
    riga = _voce(diversi, "endecasillabo")
    assert riga["quota dei rimescolamenti"] < 0.01
    assert riga["differenza"] == 1.0 and riga["valori per gruppo"] == "1, 0"
    assert riga["seme"] == SEME and riga["rimescolamenti"] == 500 and "corretto per" in riga["in parole"]
    assert not riga["avviso"]


def test_deterministico_e_a_passi():
    corpus = _corpus(4, 2)
    assert confronta(corpus, rimescolamenti=300) == confronta(corpus, rimescolamenti=300)
    passi = list(confronta_a_passi(corpus, rimescolamenti=300))
    assert passi[-1] == confronta(corpus, rimescolamenti=300)
    assert all(isinstance(p, tuple) for p in passi[:-1])
    # Un seme diverso può dare numeri diversi, ma è dichiarato.
    assert confronta(corpus, rimescolamenti=300, seme=1)[0]["seme"] == 1


def test_avviso_con_pochi_componimenti():
    riga = _voce(confronta(_corpus(6, 0, poesie=3), rimescolamenti=200), "endecasillabo")
    assert "poco informativo" in riga["avviso"]


def test_famiglia_intera():
    tabella = confronta(_corpus(6, 0), rimescolamenti=300)
    intera = next(r for r in tabella if r["famiglia"] == "misure" and r["voce"] == "tutta la famiglia")
    assert intera["quota dei rimescolamenti"] < 0.01


def test_peso_per_componimento():
    tabella = confronta(_corpus(6, 0), peso="componimenti", rimescolamenti=200)
    assert _voce(tabella, "endecasillabo")["peso"] == "componimenti"


def test_holm_e_spearman():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert holm([0.5]) == [0.5]
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert spearman([1, 1, 1], [1, 2, 3]) is None
    assert frase(0.003) == "una differenza così grande esce mescolando a caso in 3 casi su 1.000"
    assert frase(0.5) == "una differenza così grande esce mescolando a caso in 500 casi su 1.000"


def test_andamento_nel_tempo():
    righe = []
    for k, anno in enumerate(range(1910, 1930)):
        for v in range(5):
            # Più endecasillabi col passare degli anni.
            misura = 11 if v < k // 4 else 7
            righe.append(_verso(f"R{anno}", anno, f"P{k}", 1, misura, "canonico" if misura == 11 else ""))
    tabella = andamento({"versi": righe}, rimescolamenti=500)
    riga = next(r for r in tabella if r["voce"] == "endecasillabo")
    assert riga["correlazione per ranghi con l'anno"] > 0.9 and riga["quota dei rimescolamenti"] < 0.01
    assert andamento({"versi": [dict(r, anno=None) for r in righe]}) == []
