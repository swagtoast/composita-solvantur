# Verifica i dati dei grafici dello studio del corpus
# (metrica/grafici_corpus.py) su un corpus finto: ogni grafico si costruisce
# per ogni raggruppamento, i numeri sono quelli delle somme, il CSV si
# rilegge, il confronto contro il caso è deterministico.
import pytest

from metrica.grafici_corpus import (
    DESCRITTIVO,
    FINESTRA,
    GRAFICI,
    MODULI_PREDEFINITI,
    MODULI_STUDIO,
    VALORI_DELL_ANDAMENTO,
    confronto_del_grafico,
    csv_del_grafico,
    famiglie_confronto_per_moduli,
    famiglie_somme_per_moduli,
    grafico,
    misura_principale,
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
                versi.append(
                    _verso(
                        raccolta,
                        anno,
                        nome,
                        posto,
                        misura,
                        classe,
                        ictus=(2, 6, 10) if misura == 11 else (2, 6),
                        piedi="giambo" if misura == 7 and v == 1 else "",
                        **{"membri del verso doppio": "7 + 7" if misura == 11 and v == 3 else ""},
                    )
                )
    for n, r in enumerate(versi, 1):
        r["n"] = n
    componimenti = []
    for nome in "ABCDEF":
        c = {k: None for k in COLONNE_COMPONIMENTI}
        vv = [r for r in versi if r["componimento"] == nome]
        primo = vv[0]
        c.update({k: primo[k] for k in ("autore", "raccolta", "anno", "componimento", "macrotesto", "sezione")})
        c["posizione del componimento nella raccolta"] = primo["posizione del componimento nella raccolta"]
        c["categoria dell'ipotesi"] = "misura unica" if primo["raccolta"] == "Prima" else "polimetria"
        misure_c = [r["misura in numero"] for r in vv]
        c["misura minima"] = min(misure_c)
        c["misura massima"] = max(misure_c)
        c["misura media"] = round(sum(misure_c) / len(misure_c), 3)
        componimenti.append(c)
    return {
        "versi": versi,
        "componimenti": componimenti,
        "provenienza": {"corpus di riferimento": "Corpus di riferimento: prova.", "versione del programma": "prova"},
    }


def test_catalogo_moduli_e_rimozioni():
    chiavi = [k for k, _, _, _ in MODULI_STUDIO]
    assert "scarto" not in chiavi
    assert "tendenza" not in chiavi
    assert "quota di endecasillabi a profilo anomalo" not in VALORI_DELL_ANDAMENTO
    assert MODULI_PREDEFINITI == ("misure", "ipotesi", "ictus_per_verso", "figure", "uscite")
    opzionali = tuple(k for k, _, _, predef in MODULI_STUDIO if not predef)
    assert opzionali == ("endecasillabi", "ictus", "piedi_e_doppi", "andamento", "confronti")
    # Senza il modulo «endecasillabi» le famiglie dei confronti non includono gli endecasillabi.
    fam_default = famiglie_confronto_per_moduli(MODULI_PREDEFINITI)
    assert not any(f.startswith("endecasillabi:") or f.startswith("ictus:") for f in fam_default)
    fam_con_end = famiglie_confronto_per_moduli((*MODULI_PREDEFINITI, "endecasillabi"))
    assert "endecasillabi: tipo" in fam_con_end and "endecasillabi: classe del profilo" in fam_con_end
    assert "affidabilità" in famiglie_somme_per_moduli(MODULI_PREDEFINITI)


@pytest.mark.parametrize("quale", [q for q, _ in GRAFICI])
@pytest.mark.parametrize("per", ["raccolta", "componimento", "anno", "intervallo di anni", "tutto il corpus"])
def test_ogni_grafico_si_costruisce(studio, quale, per):
    dati = grafico(studio, quale, per)
    assert dati["quale"] == quale and dati["tipo"] in ("barre", "impilate", "mappa", "linea")
    assert dati["pannelli"] and dati["colonne"] and dati["righe"] is not None
    assert all(len(r) == len(dati["colonne"]) for r in dati["righe"])
    assert dati["versione"] == "prova"


def test_le_barre_sono_le_somme(studio):
    dati = grafico(studio, "misure", "raccolta")
    tabella = somme(studio, "raccolta")
    assert len(dati["pannelli"]) == 2
    pannello = dati["pannelli"][0]
    for s in pannello["serie"]:
        for categoria, punto in zip(pannello["categorie"], s["punti"]):
            riga = next((r for r in tabella if r["famiglia"] == "misure" and r["gruppo"] == s["nome"] and r["voce"] == categoria), None)
            if riga is None:
                assert punto is None or punto["valore"] == 0
            else:
                assert punto["valore"] == riga["valore"]
    # Secondo pannello: ripartizione per fasce metriche.
    fasce = dati["pannelli"][1]
    assert len(fasce["categorie"]) == 5
    for s in fasce["serie"]:
        assert abs(sum(p["valore"] for p in s["punti"] if p) - 1.0) < 1e-9
    assert dati["riferimento"] == DESCRITTIVO


def test_figure_separa_incontri_vocalici_e_figure_marcate(studio):
    dati = grafico(studio, "figure", "raccolta")
    assert len(dati["pannelli"]) == 2
    assert dati["pannelli"][0]["tipo"] == "impilate"
    assert dati["pannelli"][0]["categorie"] == ["sinalefe", "dialefe tonica", "dialefe atona"]
    assert dati["pannelli"][1]["tipo"] == "barre"
    assert "sinalefi" not in dati["pannelli"][1]["categorie"]
    assert set(dati["pannelli"][1]["categorie"]) == {"dialefi toniche", "dialefi atone", "dieresi", "sineresi"}
    # Nella tabella esportata restano comunque anche le sinalefi ogni 100 versi.
    assert any(r[2] == "sinalefi" for r in dati["righe"])


def test_piedi_e_versi_doppi(studio):
    dati = grafico(studio, "piedi_e_doppi", "raccolta")
    assert len(dati["pannelli"]) == 3
    assert dati["pannelli"][0]["categorie"] == ["versi a piedi", "versi doppi o composti"]
    assert dati["pannelli"][1]["categorie"] == ["giambo"]
    assert dati["pannelli"][2]["categorie"] == ["7 + 7"]


def test_ipotesi_porta_il_corpus_di_riferimento(studio):
    dati = grafico(studio, "ipotesi", "raccolta")
    assert dati["riferimento"] == "Corpus di riferimento: prova."
    barre = {b["nome"]: {p["categoria"]: p["conta"] for p in b["pezzi"]} for b in dati["pannelli"][0]["barre"]}
    assert barre["Prima"]["misura unica"] == 3 and barre["Seconda"]["polimetria"] == 3


def test_mappa_degli_ictus_e_misura_predefinita(studio):
    assert misure_per_la_mappa(studio) == [(7, "settenario", 9), (11, "endecasillabo", 15)]
    assert misura_principale(studio) == 11
    dati = grafico(studio, "ictus", "raccolta", misura=11)
    assert dati["titolo"].endswith("endecasillabo")
    pannello = dati["pannelli"][0]
    assert pannello["denominatori"] == [12, 3]
    sesta = pannello["righe"].index(next(p for p in pannello["righe"] if p.startswith("6")))
    assert pannello["celle"][sesta] == [1.0, 1.0]
    # Su un corpus di soli settenari la misura principale è automaticamente 7, non 11.
    solo_settenari = {"versi": [r for r in studio["versi"] if r["misura in numero"] == 7], "componimenti": [], "provenienza": {}}
    assert misura_principale(solo_settenari) == 7
    assert grafico(solo_settenari, "ictus", "raccolta")["titolo"].endswith("settenario")


def test_andamento_e_media_mobile_unificati(studio):
    dati = grafico(studio, "andamento", "raccolta", valore="misura media")
    pannello = dati["pannelli"][0]
    assert pannello["y"] == pannello["y_poesia"] and pannello["y"][:4] == [11, 11, 11, 8]
    assert [i["nome"] for i in pannello["inizi"]] == ["Prima", "Seconda"]
    assert dati["colonne"] == ["posto", "macrotesto", "componimento", "misura media"]

    # Escursione sillabica interna: 0 nelle poesie isometriche di «Prima», 4 (11 - 7) in «Seconda».
    escursione = grafico(studio, "andamento", "raccolta", valore="escursione sillabica interna")
    assert escursione["pannelli"][0]["y"] == [0.0, 0.0, 0.0, 4.0, 4.0, 4.0]

    # Indicatore percentuale: intestazione con (%) e flag percento=True.
    perc = grafico(studio, "andamento", "raccolta", valore="quota di versi di misura tradizionale")
    assert perc["pannelli"][0]["percento"] is True
    assert perc["colonne"][-1] == "quota di versi di misura tradizionale (%)"
    assert perc["righe"][0][-1] == 100.0

    # Media mobile integrata nella medesima scheda: ricomincia a ogni raccolta.
    mobile = grafico(studio, "andamento", "raccolta", valore="misura media", finestra=2, media_mobile=True)
    assert mobile["titolo"].endswith("(media mobile su 2 componimenti)")
    assert mobile["pannelli"][0]["y"][2] == 11 and mobile["pannelli"][0]["y"][3] == 8
    assert FINESTRA == 5 and any("ciascuna raccolta" in a for a in mobile["avvisi"])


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
    assert "non è previsto" in next(confronto_del_grafico(studio, grafico(studio, "andamento", "raccolta")))["frasi"][0]


def test_solo_versi_sicuri(studio):
    studio["versi"][0]["affidabilità"] = "con alternative"
    tutti = grafico(studio, "misure", "raccolta")
    sicuri = grafico(studio, "misure", "raccolta", solo_sicuri=True)
    assert "23" in sicuri["conteggi"] and "24" in tutti["conteggi"]


def test_i_grafici_per_poesia_rimandano_al_componimento(studio):
    from metrica.grafici_corpus import numeri_dei_componimenti

    numeri = set(numeri_dei_componimenti(studio).values())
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
