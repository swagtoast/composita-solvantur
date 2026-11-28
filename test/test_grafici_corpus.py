# Verifica i dati dei grafici dello studio del corpus
# (metrica/grafici_corpus.py) su un corpus finto: ogni grafico si costruisce
# per ogni raggruppamento, i numeri sono quelli delle somme, il CSV si
# rilegge, il confronto contro il caso è deterministico.
import pytest

from metrica.grafici_corpus import (
    DESCRITTIVO,
    FINESTRA,
    GRAFICI,
    confronto_del_grafico,
    csv_del_grafico,
    grafico,
    misure_per_la_mappa,
)
from metrica.somme_corpus import somme
from metrica.studio_corpus import COLONNE_COMPONIMENTI, da_csv
from test_somme_corpus import _verso


@pytest.fixture
def studio():
    versi = []
    for raccolta, anno, poesie in (("Prima", 1941, ("A", "B", "C")), ("Seconda", 1965, ("D", "E", "F"))):
        for posto, nome in enumerate(poesie, 1):
            for v in range(4):
                misura = 11 if (raccolta == "Prima" or v == 0) else 7
                classe = "canonico" if misura == 11 and v % 2 == 0 else ("anomalo" if misura == 11 else "")
                versi.append(_verso(raccolta, anno, nome, posto, misura, classe, ictus=(2, 6, 10) if misura == 11 else (2, 6)))
    for n, r in enumerate(versi, 1):
        r["n"] = n
    componimenti = []
    for nome in "ABCDEF":
        c = {k: None for k in COLONNE_COMPONIMENTI}
        primo = next(r for r in versi if r["componimento"] == nome)
        c.update({k: primo[k] for k in ("autore", "raccolta", "anno", "componimento", "macrotesto", "sezione")})
        c["posizione del componimento nella raccolta"] = primo["posizione del componimento nella raccolta"]
        c["categoria dell'ipotesi"] = "misura unica" if primo["raccolta"] == "Prima" else "polimetria"
        c["misura di base"] = 11 if primo["raccolta"] == "Prima" else 7
        c["quota entro la misura di base ±1"] = 1.0 if primo["raccolta"] == "Prima" else 0.75
        componimenti.append(c)
    return {"versi": versi, "componimenti": componimenti,
            "provenienza": {"corpus di riferimento": "Corpus di riferimento: prova.", "versione del programma": "prova"}}


@pytest.mark.parametrize("quale", [q for q, _ in GRAFICI])
@pytest.mark.parametrize("per", ["raccolta", "componimento", "anno", "intervallo di anni", "tutto il corpus"])
def test_ogni_grafico_si_costruisce(studio, quale, per):
    dati = grafico(studio, quale, per)
    assert dati["quale"] == quale and dati["tipo"] in ("barre", "impilate", "punti", "mappa", "linea")
    assert dati["pannelli"] and dati["colonne"] and dati["righe"] is not None
    assert all(len(r) == len(dati["colonne"]) for r in dati["righe"])
    assert dati["versione"] == "prova"


def test_le_barre_sono_le_somme(studio):
    dati = grafico(studio, "misure", "raccolta")
    tabella = somme(studio, "raccolta")
    pannello = dati["pannelli"][0]
    for s in pannello["serie"]:
        for categoria, punto in zip(pannello["categorie"], s["punti"]):
            riga = next((r for r in tabella if r["famiglia"] == "misure" and r["gruppo"] == s["nome"] and r["voce"] == categoria), None)
            if riga is None:
                assert punto is None or punto["valore"] == 0
            else:
                assert punto["valore"] == riga["valore"]
    assert dati["riferimento"] == DESCRITTIVO


def test_ipotesi_porta_il_corpus_di_riferimento(studio):
    dati = grafico(studio, "ipotesi", "raccolta")
    assert dati["riferimento"] == "Corpus di riferimento: prova."
    barre = {b["nome"]: {p["categoria"]: p["conta"] for p in b["pezzi"]} for b in dati["pannelli"][0]["barre"]}
    assert barre["Prima"]["misura unica"] == 3 and barre["Seconda"]["polimetria"] == 3


def test_mappa_degli_ictus(studio):
    assert misure_per_la_mappa(studio) == [(7, "settenario", 9), (11, "endecasillabo", 15)]
    dati = grafico(studio, "ictus", "raccolta", misura=11)
    assert dati["titolo"].endswith("endecasillabo")
    pannello = dati["pannelli"][0]
    assert pannello["denominatori"] == [12, 3]
    sesta = pannello["righe"].index(next(p for p in pannello["righe"] if p.startswith("6")))
    assert pannello["celle"][sesta] == [1.0, 1.0]


def test_andamento_senza_media(studio):
    dati = grafico(studio, "andamento", "raccolta", valore="misura media")
    pannello = dati["pannelli"][0]
    assert pannello["y"] == pannello["y_poesia"] and pannello["y"][:4] == [11, 11, 11, 8]
    assert [i["nome"] for i in pannello["inizi"]] == ["Prima", "Seconda"]
    assert dati["colonne"] == ["posto", "macrotesto", "componimento", "misura media"]


def test_tendenza_e_finestra(studio):
    dati = grafico(studio, "tendenza", "raccolta", valore="misura media", finestra=2)
    assert dati["titolo"] == "Andamento nel macrotesto (tendenza - media delle ultime 2 poesie)"
    pannello = dati["pannelli"][0]
    # La media ricomincia a ogni raccolta: la prima poesia di «Seconda» non
    # si media con l'ultima di «Prima» (sarebbe 9,5).
    assert pannello["y"][2] == 11 and pannello["y"][3] == 8
    assert FINESTRA == 5 and any("dentro ogni raccolta" in a for a in dati["avvisi"])
    assert grafico(studio, "tendenza", "raccolta")["titolo"].endswith("(tendenza - media delle ultime 5 poesie)")


def test_csv_si_rilegge(studio):
    dati = grafico(studio, "uscite", "raccolta")
    righe = da_csv(csv_del_grafico(dati))
    assert len(righe) == len(dati["righe"])
    assert righe[0]["grafico"] == dati["titolo"] and righe[0]["versione del programma"] == "prova"


def test_confronto_del_grafico(studio):
    dati = grafico(studio, "misure", "raccolta")
    passi = list(confronto_del_grafico(studio, dati, rimescolamenti=200))
    fine = passi[-1]
    assert isinstance(fine, dict) and fine["righe"]
    assert any("seme 20261201" in f for f in fine["frasi"])
    assert fine == list(confronto_del_grafico(studio, dati, rimescolamenti=200))[-1]
    solo = grafico(studio, "misure", "tutto il corpus")
    assert next(confronto_del_grafico(studio, solo))["frasi"] == ["Un solo gruppo: nessun confronto."]
    for quale in ("andamento", "tendenza"):
        assert "non è previsto" in next(confronto_del_grafico(studio, grafico(studio, quale, "raccolta")))["frasi"][0]


def test_solo_versi_sicuri(studio):
    studio["versi"][0]["affidabilità"] = "con alternative"
    tutti = grafico(studio, "misure", "raccolta")
    sicuri = grafico(studio, "misure", "raccolta", solo_sicuri=True)
    assert "23" in sicuri["conteggi"] and "24" in tutti["conteggi"]


def test_i_grafici_per_poesia_rimandano_al_componimento(studio):
    from metrica.grafici_corpus import numeri_dei_componimenti

    numeri = set(numeri_dei_componimenti(studio).values())
    punti = grafico(studio, "scarto", "raccolta")["pannelli"][0]["punti"]
    assert punti and all(p["poesia"] in numeri for p in punti)
    linea = grafico(studio, "andamento", "raccolta")["pannelli"][0]
    assert len(linea["poesie"]) == len(linea["x"]) and set(linea["poesie"]) <= numeri
    per_poesia = grafico(studio, "misure", "componimento")
    assert set(per_poesia["poesie_dei_gruppi"].values()) <= numeri


def test_ictus_per_verso_somma_a_uno(studio):
    dati = grafico(studio, "ictus_per_verso", "raccolta")
    for pannello in dati["pannelli"]:
        for serie in pannello["serie"]:
            valori = [p["valore"] for p in serie["punti"] if p]
            assert not valori or abs(sum(valori) - 1) < 1e-9
