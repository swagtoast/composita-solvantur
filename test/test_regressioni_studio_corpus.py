"""Test di regressione sullo studio del corpus, il corpus di riferimento e i test statistici."""

from __future__ import annotations

from pathlib import Path

from metrica.confronto_corpus import andamento, confronta
from metrica.corpus_di_riferimento import CalcoloCorpusDiRiferimento
from metrica.corpus_nuovo import leggi_righe
from metrica.grafici_corpus import grafico
from metrica.regole import (
    RegoleMetriche,
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.riferimento_senza_autore import scegli_corpus_di_riferimento
from metrica.somme_corpus import somme
from metrica.studio_corpus import COLONNE_COMPONIMENTI, analizza_corpus, da_csv, in_csv, COLONNE_VERSI
from test_somme_corpus import _verso

LIVELLI = (
    carica_regole(),
    carica_lessico_accenti(),
    carica_desinenze_canepari(),
    carica_lessico_stimato(),
    carica_lessico_phonitalia(),
)


def test_calcolo_corpus_di_riferimento_personale_consente_esclusione_autore():
    poesie, avvisi = leggi_righe(
        [
            ["autore", "raccolta", "componimento", "testo"],
            ["Franco Fortini", "Foglio di via", "Varsavia 1944", "Nel mezzo del cammin di nostra vita\nmi ritrovai per una selva oscura"],
            ["Guido Gozzano", "I colloqui", "Invernale", "ché la diritta via era smarrita\ntant'è amara che poco è più morte"],
        ]
    )
    assert not avvisi
    calcolo = CalcoloCorpusDiRiferimento(poesie, LIVELLI, nome="antologia_personale.xlsx")
    dati = calcolo.calcola()
    profili = calcolo.profili_per_poesia()
    completo = RegoleMetriche(dati=dati, hash="sha256:prova", percorso=Path("antologia_personale.xlsx"))

    ridotto, esclusi, avvisi_rif = scegli_corpus_di_riferimento(["Franco Fortini"], completo, profili)
    assert esclusi == ["Franco Fortini"]
    assert not avvisi_rif
    assert ridotto.dati["n_versi"] == 2
    assert "Corpus di riferimento: antologia_personale.xlsx (1 poesie, 2 versi), senza Franco Fortini (1 poesia)." == ridotto.dati["corpus di riferimento"]["frase"]


def test_permutazioni_con_denominatore_vuoto_danno_p_uno_su_differenza_nulla():
    # Solo una poesia per gruppo contiene endecasillabi (tutte canoniche = 100% in entrambi i gruppi);
    # in molti rimescolamenti entrambi gli endecasillabi finiscono nello stesso gruppo (statistica None).
    righe = [
        _verso("Prima", 1946, "P1", 1, 11, "canonico"),
        _verso("Prima", 1946, "P2", 2, 7, ""),
        _verso("Prima", 1946, "P3", 3, 7, ""),
        _verso("Seconda", 1963, "S1", 1, 11, "canonico"),
        _verso("Seconda", 1963, "S2", 2, 7, ""),
        _verso("Seconda", 1963, "S3", 3, 7, ""),
    ]
    for i, r in enumerate(righe, 1):
        r["n"] = i
    tabella = confronta({"versi": righe}, famiglie=("endecasillabi: classe del profilo",), rimescolamenti=400)
    canonico = next(r for r in tabella if r["voce"] == "canonico")
    assert canonico["differenza"] == 0.0
    assert canonico["quota dei rimescolamenti"] == 1.0


def test_andamento_applica_correzione_di_holm():
    righe = []
    for k, anno in enumerate(range(1945, 1955)):
        misura = 11 if k >= 5 else 7
        righe.append(_verso(f"R{anno}", anno, f"P{k}", 1, misura, "canonico" if misura == 11 else ""))
    tabella = andamento({"versi": righe}, famiglie=("misure",), rimescolamenti=200)
    assert tabella
    for r in tabella:
        assert "quota corretta" in r and r["quota corretta"] >= r["quota dei rimescolamenti"]
        assert r["confronti nella famiglia"] == 2


def test_grafico_scarto_ricalcola_misura_di_base_con_solo_sicuri():
    versi = [
        _verso("Raccolta", 1959, "Poesia", 1, 11, "canonico"),
        dict(_verso("Raccolta", 1959, "Poesia", 1, 7, ""), affidabilità="con alternative"),
        dict(_verso("Raccolta", 1959, "Poesia", 1, 7, ""), affidabilità="con alternative"),
    ]
    for i, r in enumerate(versi, 1):
        r["n"] = i
    c = {k: None for k in COLONNE_COMPONIMENTI}
    c.update({"autore": "Autore", "raccolta": "Raccolta", "macrotesto": "Raccolta", "componimento": "Poesia", "posizione del componimento nella raccolta": 1, "misura di base": 7, "scarto medio in sillabe": 1.333})
    studio = {"versi": versi, "componimenti": [c], "provenienza": {}}

    dati_sicuri = grafico(studio, "scarto", "raccolta", solo_sicuri=True)
    punto = dati_sicuri["pannelli"][0]["punti"][0]
    assert punto["x"] == 11 and punto["y"] == 0.0
    assert dati_sicuri["medie"][0]["media dello scarto medio in sillabe"] == 0.0


def test_mappa_ictus_su_versi_lunghi_oltre_quattordici_sillabe():
    v = _verso("Foglio di via", 1946, "Esametro", 1, 11, "", ictus=(2, 5, 8, 11, 14, 16))
    v["misura in numero"] = 17
    v["misura"] = "17-sillabo"
    v["n"] = 1
    tabella = somme({"versi": [v]}, "raccolta")
    sedi = [r["voce"] for r in tabella if r["famiglia"] == "ictus: 17-sillabo"]
    assert "16ª" in sedi and len(sedi) == 16


def test_studio_corpus_esporta_anche_lettura_di_partenza():
    poesie, _ = leggi_righe(
        [
            ["autore", "raccolta", "componimento", "testo"],
            ["Guido Gozzano", "I colloqui", "Prova", "Nel mezzo del cammin di nostra vita\nmi ritrovai per una selva oscura"],
        ]
    )
    from _riferimento_prova import frequenze_di_prova

    studio = analizza_corpus(poesie, LIVELLI, None, frequenze_di_prova(), b"x", "1.0")
    riga = studio["versi"][0]
    assert riga["misura di partenza"] == "endecasillabo"
    assert riga["misura di partenza in numero"] == 11
    assert riga["ictus di partenza"]
    rilette = da_csv(in_csv(studio["versi"], COLONNE_VERSI))
    assert rilette[0]["ictus di partenza"] == riga["ictus di partenza"]
