# Questo file verifica il reticolo delle letture di un verso
# (metrica/reticolo.py): per ogni verso il programma tiene in parallelo
# tutte le letture che i bivi permettono, ciascuna con posizioni, clausola,
# nome del verso, notazione ˘/´ e sequenze di piedi.
#
# «il sistema registri in un
# reticolo di ipotesi (per così dire "quantistiche", cioè poste
# provvisoriamente in parallelo) tanto le possibili letture
# metrico-accentuali ... quanto le possibili letture metrico-quantitative».
# Disegno in regole/scansione.yaml (cartella del progetto).
import copy
import json

import pytest

from metrica.accento import accento_e_parole
from metrica.piedi import sequenze_di_piedi
from metrica.regole import (
    RegoleMetriche,
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.reticolo import descrivi_scelte, reticolo_del_verso
from metrica.scansione import posizioni

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
LIVELLI = (
    carica_desinenze_canepari("regole/desinenze_canepari.yaml"),
    carica_lessico_stimato("regole/lessico_accenti_stimato.yaml"),
    carica_lessico_phonitalia("regole/lessico_phonitalia.yaml"),
)


def _reticolo(verso: str, regole=REGOLE):
    return reticolo_del_verso(verso, regole, LESSICO, *LIVELLI)


def _senza_sezione(nome: str) -> RegoleMetriche:
    dati = copy.deepcopy(REGOLE.dati)
    del dati[nome]
    return RegoleMetriche(dati=dati, hash=REGOLE.hash + "-senza-" + nome, percorso=REGOLE.percorso)


def test_la_prima_lettura_e_quella_di_partenza():
    # La lettura di partenza è quella di posizioni() e di accento(): il
    # reticolo non cambia nulla di ciò che il programma già dice.
    verso = "che la diritta via era smarrita"
    r = posizioni(verso, REGOLE, LESSICO, *LIVELLI)
    simboli, parole = accento_e_parole(r, REGOLE, LESSICO, *LIVELLI)
    ret = _reticolo(verso)
    partenza = ret.letture[0]
    assert partenza.scelte == ()
    assert partenza.posizioni == r.posizioni_effettive
    assert partenza.clausola == r.clausola
    assert partenza.denominazione == r.denominazione
    assert partenza.simboli == simboli
    assert partenza.piedi == sequenze_di_piedi(simboli, REGOLE, parole)


def test_tutte_le_combinazioni_dei_bivi():
    # Dante, Inferno I 3: il programma conta 10 (via‿era, e «via» in una
    # sillaba). Fra le letture in parallelo c'è l'endecasillabo, con una
    # sola scelta diversa dalla partenza, e il reticolo le ha tutte: due
    # alla b, con b bivi.
    ret = _reticolo("che la diritta via era smarrita")
    b = len(ret.scansione.bivi)
    assert b >= 2
    assert ret.completo
    assert len(ret.letture) == 2**b
    assert len({l.scelte for l in ret.letture}) == 2**b
    endecasillabi = [l for l in ret.letture if l.denominazione == "endecasillabo"]
    assert endecasillabi
    assert min(len(l.scelte) for l in endecasillabi) == 1
    # Le letture vanno dalla più vicina alla partenza alla più lontana.
    assert [len(l.scelte) for l in ret.letture] == sorted(len(l.scelte) for l in ret.letture)


def test_dialefe_descritta():
    ret = _reticolo("che la diritta via era smarrita")
    descrizioni = {descrivi_scelte(ret, l) for l in ret.letture if len(l.scelte) == 1}
    assert descrizioni == {"dialefe fra «via» ed «era»", "iato: «vi-a»"}


def test_i_due_bivi_di_miei_si_distinguono():
    ret = _reticolo("e i miei pensieri")
    descrizioni = {descrivi_scelte(ret, l) for l in ret.letture if len(l.scelte) == 1}
    # Dal 2026-10-14 «mi-ei» è escluso (decalogo, §C.14): resta «mie-i».
    assert "iato: «mie-i»" in descrizioni
    assert "iato: «mi-ei»" not in descrizioni


def test_iato_in_fine_di_verso_cambia_la_clausola():
    # «mai» in fine di verso: di partenza «ma-i», piano (regola S17,
    # provvisoria); l'alternativa «mai» in una sillaba è un monosillabo in
    # coda, quindi tronco (regola del 2026-09-28). Una posizione in meno, lo
    # stesso nome: il reticolo deve ricalcolare la clausola di ogni lettura.
    ret = _reticolo("e non ritorna mai")
    partenza = ret.letture[0]
    assert (partenza.posizioni, partenza.clausola, partenza.denominazione) == (7, "piana", "settenario")
    unite = [l for l in ret.letture if l.scelte and l.posizioni == 6]
    assert unite
    assert all(l.clausola == "tronca" and l.denominazione == "settenario" for l in unite)
    assert all(l.simboli[-1] == "´" for l in unite)


def test_iato_dentro_la_parola_tiene_l_accento_al_suo_posto():
    # «pietà»: di partenza pie-tà, l'alternativa pi-e-tà aggiunge una
    # sillaba atona prima della tonica, che resta l'ultima.
    ret = _reticolo("o pietà")
    divise = [l for l in ret.letture if any(ret.scansione.bivi[k].tipo == "sineresi_dieresi" for k in l.scelte)]
    assert divise
    for l in divise:
        assert l.simboli[-1] == "´"
        assert l.clausola == "tronca"


def test_interiezione_alternativa_sinalefe():
    # Dopo «oh» la partenza è la dialefe; l'alternativa, la sinalefe,
    # toglie una posizione.
    ret = _reticolo("oh amore")
    partenza = ret.letture[0]
    altre = [l for l in ret.letture if l.scelte]
    assert any(l.posizioni == partenza.posizioni - 1 for l in altre)


def test_variazione_e_simboli_su_tutto_il_pilota():
    # Invarianti su ogni lettura di ogni verso (fino al massimo dei bivi):
    # un simbolo per posizione, e le posizioni sono quelle di partenza più
    # la variazione di ogni scelta.
    from pathlib import Path
    import yaml
    if Path("corpus/poesie_pilota.jsonl").exists():
        with open("corpus/poesie_pilota.jsonl", encoding="utf-8") as f:
            poesie = [json.loads(riga) for riga in f]
        versi = [v["testo"] for p in poesie[:40] for v in p["versi"]]
    else:
        versi = []
        for p in sorted(Path("test/metrica_nota/testi_interi").glob("*.yaml")):
            versi.extend(yaml.safe_load(p.read_text(encoding="utf-8"))["versi"])
    letture = 0
    for verso in versi:
        ret = _reticolo(verso)
        for l in ret.letture:
            letture += 1
            assert len(l.simboli) == l.posizioni
            variazione = sum(ret.scansione.bivi[k].variazione for k in l.scelte)
            assert l.posizioni == ret.letture[0].posizioni + variazione
    assert letture > len(versi)


def test_troppi_bivi_solo_la_partenza():
    massimo = REGOLE.dati["reticolo"]["bivi_massimi"]
    dati = copy.deepcopy(REGOLE.dati)
    dati["reticolo"]["bivi_massimi"] = 1
    regole = RegoleMetriche(dati=dati, hash=REGOLE.hash + "-uno", percorso=REGOLE.percorso)
    ret = _reticolo("che la diritta via era smarrita", regole)
    assert not ret.completo
    assert len(ret.letture) == 1
    assert massimo >= 10


def test_senza_la_sezione_solo_la_partenza():
    # Regola P5: senza la sezione reticolo il programma resta com'era,
    # con la sola lettura di partenza.
    ret = _reticolo("che la diritta via era smarrita", _senza_sezione("reticolo"))
    assert not ret.completo
    assert len(ret.letture) == 1


def test_parola_in_sospeso():
    # Una sigla non si sa sillabare: la lettura non ha un nome e non ha
    # una misura, ma il reticolo c'è comunque.
    ret = _reticolo("presto voto D.C.")
    assert all(l.misura is None for l in ret.letture)
