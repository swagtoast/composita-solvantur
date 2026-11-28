# Questo file verifica le ipotesi sul testo intero e la loro graduatoria
# (metrica/ipotesi.py).
#
# «A fronte della lettura
# comprensiva dell'intero testo ... il sistema determina quali ipotesi sono
# più fondate delle altre, per mezzo dell'individuazione di una certa
# regolarità dei pattern». Criterio scelto lo stesso giorno (provvisorio):
# la regolarità oltre il caso, con le frequenze dell'antologia come misura
# del caso. L'antologia è un banco di prova, mai un macrotesto.
import copy
import json
import math

import pytest
import yaml

from metrica.ipotesi import (
    Ipotesi,
    candidate,
    fondatezza,
    graduatoria,
    letture_per_le_misure,
    misura_del_caso,
    valuta,
)
from _riferimento_prova import frequenze_di_prova
from metrica.regole import (
    RegoleMetriche,
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.reticolo import reticolo_del_verso

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
LIVELLI = (
    carica_desinenze_canepari("regole/desinenze_canepari.yaml"),
    carica_lessico_stimato("regole/lessico_accenti_stimato.yaml"),
    carica_lessico_phonitalia("regole/lessico_phonitalia.yaml"),
)
FREQUENZE = frequenze_di_prova()


def _reticoli(versi):
    return [reticolo_del_verso(v, REGOLE, LESSICO, *LIVELLI) for v in versi]


def _fissi(nome):
    with open(f"test/metrica_nota/testi_interi/{nome}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["versi"]


def _poesia(id_poesia):
    from pathlib import Path
    if not Path("corpus/poesie_pilota.jsonl").exists():
        pytest.skip("Corpus di Mengaldo non distribuito per diritto d'autore")
    with open("corpus/poesie_pilota.jsonl", encoding="utf-8") as f:
        for riga in f:
            p = json.loads(riga)
            if p["id"] == id_poesia:
                return [v["testo"] for v in p["versi"]]
    raise KeyError(id_poesia)


def _coda_binomiale(k, n, p):
    return sum(math.comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k, n + 1))


def test_fondatezza():
    # Tutti i versi al valore più alto: il limite è esatto, n volte meno il
    # logaritmo della frequenza.
    q = 0.29
    w = -math.log10(q)
    distribuzione = ((0.0, 1 - q), (w, q))
    assert fondatezza(14 * w, 14, distribuzione) == pytest.approx(-14 * math.log10(q))
    # Altrimenti è una stima prudente: mai più alta del valore esatto (qui
    # la coda della binomiale).
    for k in range(5, 14):
        esatta = -math.log10(_coda_binomiale(k, 14, q))
        assert 0 < fondatezza(k * w, 14, distribuzione) <= esatta + 1e-9
    # Non oltre il caso: zero.
    assert fondatezza(4 * w, 14, distribuzione) == 0
    # Cresce con il valore.
    assert fondatezza(9 * w, 14, distribuzione) < fondatezza(10 * w, 14, distribuzione)
    # Con migliaia di versi non va a zero per arrotondamento.
    assert fondatezza(2000 * w, 2000, distribuzione) == pytest.approx(-2000 * math.log10(q))


def test_ipotesi_e_versi():
    ret = _reticoli(["che la diritta via era smarrita"])[0]
    # Una lettura fa 11 con una dialefe: il verso sostiene l'ipotesi degli
    # endecasillabi, con una scelta diversa dalla partenza.
    endecasillabi = Ipotesi("misura_unica", (11,))
    assert endecasillabi.nome() == "misura unica: endecasillabi"
    v = valuta(endecasillabi, [ret], FREQUENZE)
    assert v.n_versi == 1
    assert len(v.sostegni) == 1
    assert v.sostegni[0].scelte == 1
    assert v.resistenze == ()
    assert (v.in_partenza, v.ricondotti) == (0, 1)
    # Il verso ricondotto vale meno di uno in partenza: i decasillabi si
    # lasciano spesso ricondurre a endecasillabi.
    caso = misura_del_caso(endecasillabi, FREQUENZE)
    assert 0 < caso.peso_ricondotto(10) < caso.peso_in_partenza()
    assert caso.riconducibili[10] > 0.45
    # La lettura di partenza (10) è un decasillabo: lo sostiene senza scelte.
    decasillabi = valuta(Ipotesi("misura_unica", (10,)), [ret], FREQUENZE)
    assert decasillabi.sostegni[0].scelte == 0
    assert Ipotesi("anisosillabismo", (9, 10, 11)).nome() == "anisosillabismo sul decasillabo (9-11)"
    assert Ipotesi("polimetria", (7, 11)).nome() == "polimetria canonica: settenari ed endecasillabi"
    assert Ipotesi("piedi", (), "anfibraco").nome() == "verso a piedi: anfibrachi"


def test_candidate_dalle_letture():
    rets = _reticoli(_fissi("petrarca_rvf_1"))
    tipi = {(i.tipo, i.misure, i.piede) for i in candidate(rets, REGOLE)}
    assert ("misura_unica", (11,), None) in tipi
    assert ("anisosillabismo", (10, 11, 12), None) in tipi
    # Nessun'altra misura dispari fra le letture: nessuna polimetria.
    assert not any(t == "polimetria" for t, _, _ in tipi)
    # Con un settenario (Petrarca, RVF 126, 2) la polimetria canonica c'è,
    # come coppia e come insieme degli imparisillabi.
    rets = _reticoli(["Nel mezzo del cammin di nostra vita", "ove le belle membra"])
    tipi = {(i.tipo, i.misure) for i in candidate(rets, REGOLE)}
    assert ("polimetria", (7, 11)) in tipi
    assert ("polimetria", (3, 5, 7, 9, 11)) in tipi
    intera = next(i for i in candidate(rets, REGOLE) if i.misure == (3, 5, 7, 9, 11))
    assert intera.nome() == "polimetria canonica: imparisillabi (3, 5, 7, 9, 11)"
    assert Ipotesi("anisosillabismo", (10, 11, 12)).nome() == "anisosillabismo sull'endecasillabo (10-12)"


def test_un_verso_solo_non_fa_una_serie():
    # Menichetti, p. 144: si osserva la serie dei versi, non il verso isolato.
    rets = _reticoli(["Nel mezzo del cammin di nostra vita"])
    assert candidate(rets, REGOLE) == []


@pytest.mark.parametrize("nome", ["petrarca_rvf_1", "leopardi_infinito"])
def test_endecasillabi_in_testa(nome):
    # Un sonetto e l'Infinito: tutti endecasillabi. L'ipotesi più fondata
    # è la misura unica 11, sostenuta da ogni verso. Nell'Infinito due
    # versi contano 10 senza la dieresi («quïete»): sono ricondotti, e
    # l'anisosillabismo non vince per questo.
    versi = _fissi(nome)
    rets = _reticoli(versi)
    g = graduatoria(rets, REGOLE, FREQUENZE)
    prima = g[0]
    assert prima.ipotesi == Ipotesi("misura_unica", (11,))
    assert len(prima.sostegni) == len(versi)
    # Una dialefe dà una posizione in più quasi a ogni verso: i
    # dodecasillabi sono ricondotti, e valgono meno.
    dodecasillabi = valuta(Ipotesi("misura_unica", (12,)), rets, FREQUENZE)
    assert dodecasillabi.in_partenza == 0
    assert dodecasillabi.fondatezza < prima.fondatezza
    # L'anisosillabismo sull'endecasillabo ha gli stessi versi, nello
    # stesso modo: non aggiunge nulla e resta fuori dalla graduatoria.
    aniso = valuta(Ipotesi("anisosillabismo", (10, 11, 12)), rets, FREQUENZE)
    assert len(aniso.sostegni) == len(versi)
    assert all(v.ipotesi.tipo != "anisosillabismo" or v.fondatezza < prima.fondatezza for v in g)
    assert Ipotesi("anisosillabismo", (10, 11, 12)) not in [v.ipotesi for v in g]


@pytest.mark.parametrize("titolo", ["La vecchia del sonno", "Comare Coletta"])
def test_palazzeschi_anfibrachi(titolo):
    # Palazzeschi, La vecchia del sonno e Comare Coletta: Menichetti legge
    # Palazzeschi in anfibrachi (Metrica italiana, pp. 31-32, 133).
    from pathlib import Path
    if Path("corpus/poesie_pilota.jsonl").exists():
        with open("corpus/poesie_pilota.jsonl", encoding="utf-8") as f:
            poesia = next(
                p for p in map(json.loads, f) if "PALAZZESCHI" in p["poeta"] and p["titolo"] == titolo
            )
        versi = [v["testo"] for v in poesia["versi"]]
    else:
        versi = [
            "La notte è profonda,",
            "la vecchia sonnecchia seduta,",
            "la fiamma sfavilla nel buio vicino.",
            "Il vento sussurra tra i rami.",
        ]
    g = graduatoria(_reticoli(versi), REGOLE, FREQUENZE)
    assert g[0].ipotesi == Ipotesi("piedi", (), "anfibraco")


def test_govoni_tredecasillabi():
    # Govoni, Oro appassito e lilla smontata: tredecasillabi «eccetto un
    # paio di dubbi ipometri e due ipermetri» (Menichetti, Metrica italiana, p. 132).
    from pathlib import Path
    if not Path("corpus/poesie_pilota.jsonl").exists():
        pytest.skip("Corpus di Mengaldo non distribuito per diritto d'autore")
    with open("corpus/poesie_pilota.jsonl", encoding="utf-8") as f:
        poesia = next(p for p in map(json.loads, f) if p["titolo"] == "Oro appassito e lilla smontata")
    g = graduatoria(_reticoli([v["testo"] for v in poesia["versi"]]), REGOLE, FREQUENZE)
    assert g[0].ipotesi == Ipotesi("misura_unica", (13,))
    assert len(g[0].resistenze) <= 4


def test_ordine_deterministico():
    rets = _reticoli(_fissi("petrarca_rvf_1"))
    a = [(v.ipotesi, v.fondatezza) for v in graduatoria(rets, REGOLE, FREQUENZE)]
    b = [(v.ipotesi, v.fondatezza) for v in graduatoria(rets, REGOLE, FREQUENZE)]
    assert a == b


def test_senza_la_sezione_nessuna_ipotesi():
    dati = copy.deepcopy(REGOLE.dati)
    del dati["reticolo"]
    regole = RegoleMetriche(dati=dati, hash="senza", percorso=REGOLE.percorso)
    rets = [reticolo_del_verso(v, regole, LESSICO, *LIVELLI) for v in _fissi("petrarca_rvf_1")]
    assert graduatoria(rets, regole, FREQUENZE) == []


def test_frequenze_dichiarano_la_loro_origine():
    dati = FREQUENZE.dati
    assert dati["corpus"] == "corpus_classici_pubblico_dominio"
    assert dati["n_versi"] >= 50
    assert "macrotesto" in dati["uso"]
    assert sum(dati["versi"].values()) == dati["n_versi"]
    assert all(len([c for c in k.split("|") if not c.startswith(("d:", "D:", "i:", "I:"))]) == 6 for k in dati["versi"])


def test_comandi(tmp_path, capsys):
    from metrica.cli import main
    from metrica.corpus_di_riferimento import testo_yaml

    main(["mostra-verso", "che la diritta via era smarrita"])
    uscita = capsys.readouterr().out
    assert "letture in parallelo: 4" in uscita
    assert "dialefe fra «via» ed «era»: 11 posizioni, endecasillabo" in uscita
    assert "sha256:" not in uscita

    freq_tmp = tmp_path / "riferimento.yaml"
    freq_tmp.write_text(testo_yaml(FREQUENZE.dati), encoding="utf-8")
    file_tmp = tmp_path / "anfibrachi.jsonl"
    file_tmp.write_text(
        json.dumps({
            "id": "0001", "poeta": "ALDO PALAZZESCHI", "raccolta": "Poesie", "titolo": "Prova anfibrachi",
            "versi": [
                {"n": 1, "strofa": 1, "testo": "La notte è profonda,"},
                {"n": 2, "strofa": 1, "testo": "la vecchia sonnecchia seduta,"},
                {"n": 3, "strofa": 1, "testo": "la fiamma sfavilla nel buio vicino."},
                {"n": 4, "strofa": 1, "testo": "Il vento sussurra tra i rami."},
            ],
        }) + "\n",
        encoding="utf-8",
    )
    main(["mostra-poesia", str(file_tmp), "--id", "0001", "--frequenze", str(freq_tmp)])
    uscita = capsys.readouterr().out
    assert "Ipotesi sul testo intero" in uscita
    assert " 1. verso a piedi: anfibrachi — fondatezza " in uscita
    assert "sha256:" not in uscita
    assert "attenzione: le frequenze" not in uscita


def _graduatoria_di(id_poesia):
    return graduatoria(_reticoli(_poesia(id_poesia)), REGOLE, FREQUENZE)


def test_quasimodo_notizia_di_cronaca_polimetria_di_imparisillabi():
    # «palesemente non è una poesia costituita da
    # soli endecasillabi»; endecasillabi, novenari e settenari, cioè la
    # polimetria canonica di imparisillabi. Regola H7: la misura unica
    # degli endecasillabi, e le coppie, cedono il passo all'insieme che
    # accoglie i versi che resistono loro.
    # Dal 2026-10-16 (H18) «della caverna, antichissimi» resta un ottonario
    # sdrucciolo: «caverna˅antichissimi» è una dialefe fra due atone, dove
    # per Menichetti la sinalefe passa inavvertita anche con la pausa (p.
    # 352). Prima la polimetria di settenari ed endecasillabi, con quel
    # verso e il novenario «la cella di Landru˅o Weidmann» che resistono;
    # subito dopo l'insieme degli imparisillabi.
    g = _graduatoria_di("0332")
    prima = g[0]
    assert prima.ipotesi == Ipotesi("polimetria", (7, 11))
    assert len(prima.resistenze) == 2
    assert g[1].ipotesi == Ipotesi("polimetria", (3, 5, 7, 9, 11), classe="imparisillabi")
    endecasillabi = next(v for v in g if v.ipotesi == Ipotesi("misura_unica", (11,)))
    assert any(larga == prima.ipotesi for larga, _ in endecasillabi.cede_a)
    assert g.index(endecasillabi) > 0


def test_moretti_a_cesena_resta_in_endecasillabi():
    # Se a sfuggire è un verso solo (regola H7: uno ogni venti versi,
    # almeno uno) la misura unica resta in testa.
    assert _graduatoria_di("0076")[0].ipotesi == Ipotesi("misura_unica", (11,))


def test_resistenze_tollerate():
    from metrica.ipotesi import resistenze_tollerate

    assert resistenze_tollerate(14, REGOLE) == 1
    assert resistenze_tollerate(25, REGOLE) == 1
    assert resistenze_tollerate(72, REGOLE) == 3
    dati = copy.deepcopy(REGOLE.dati)
    del dati["reticolo"]["ipotesi"]["resistenze_tollerate"]
    assert resistenze_tollerate(25, RegoleMetriche(dati=dati, hash="senza", percorso=REGOLE.percorso)) is None


def test_verso_lungo_con_i_piedi():
    # Pavese, Lo steddazzu: versi lunghi, con gli anapesti che Menichetti
    # vede in Pavese (MI pp. 132-134). Regola H8.
    prima = _graduatoria_di("0400")[0]
    assert prima.ipotesi == Ipotesi("verso_lungo", oltre=11)
    assert prima.piedi_ricorrenti == ("anapesto",)
    assert prima.nome() == "verso lungo (oltre l'endecasillabo), ricorrono: anapesti"
    assert prima.ricondotti == 0


def test_verso_lungo_atonale():
    # Bertolucci, I gabbiani: tutti i versi oltre l'endecasillabo, nessun
    # piede che ricorra sistematicamente.
    prima = _graduatoria_di("0323")[0]
    assert prima.ipotesi.tipo == "verso_lungo"
    assert prima.piedi_ricorrenti == ()
    assert prima.nome() == "verso lungo atonale (oltre l'endecasillabo)"


def test_verso_lungo_non_riconduce():
    # Una dialefe che allunga un endecasillabo non ne fa un verso lungo.
    rets = _reticoli(_fissi("petrarca_rvf_1"))
    v = valuta(Ipotesi("verso_lungo", oltre=11), rets, FREQUENZE, REGOLE)
    assert v.sostegni == ()


def _misure_ammesse(verso):
    r = reticolo_del_verso(verso, REGOLE, LESSICO, *LIVELLI)
    return {r.letture[k].misura for k in letture_per_le_misure(r, REGOLE)}


def test_dialefe_fra_due_atone_non_riconduce():
    # H18 : Giovannetti e Lavezzi lasciano a dieci
    # «del fiume verso i moli ed i mari» (p. 229): «moli˅ed» è fra due atone.
    assert 11 not in _misure_ammesse("del fiume verso i moli ed i mari")


def test_dialefe_con_una_vocale_tonica_riconduce():
    # G-L p. 229 «carri˅alti», p. 225 «giorno˅io»; MI p. 358 «Forse˅è».
    assert 11 in _misure_ammesse("O ruote e carri alti come luna")
    assert 11 in _misure_ammesse("se mi leggi. Ma il giorno io lo seppi")
    assert 11 in _misure_ammesse("Forse è un segno vero della vita")


def test_senza_la_regola_ogni_dialefe_riconduce():
    dati = copy.deepcopy(REGOLE.dati)
    del dati["reticolo"]["ipotesi"]["dialefe_solo_con_vocale_tonica"]
    regole = RegoleMetriche(dati=dati, hash="senza_h18", percorso=REGOLE.percorso)
    r = reticolo_del_verso("del fiume verso i moli ed i mari", regole, LESSICO, *LIVELLI)
    assert 11 in {r.letture[k].misura for k in letture_per_le_misure(r, regole)}
