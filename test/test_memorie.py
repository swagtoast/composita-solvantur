"""Memorie metriche trans-versali e subversali (§D.21, 2026-10-14):
metrica/memorie.py."""

import copy

from metrica.memorie import subversali, trans_versali
from metrica.regole import RegoleMetriche
from test_versi_doppi import LESSICO, LIVELLI, REGOLE, _reticolo


def test_endecasillabo_trans_versale_di_palazzeschi():
    # MI p. 150: «Saldo / fine stagione, / prezzo fisso» è «un ideale,
    # "trans-versale" endecasillabo».
    testi = ["Saldo", "fine stagione,", "prezzo fisso."]
    reticoli = [_reticolo(t) for t in testi]
    memorie = trans_versali(testi, reticoli, REGOLE, (LESSICO, *LIVELLI))
    assert [(m.versi, m.misura) for m in memorie] == [((0, 1, 2), 11)]


def test_settenario_subversale():
    # Un verso lungo con un settenario canonico dentro (Montale, MI p. 151).
    reticolo = _reticolo("ma le vermene, il sangue dei cimiteri")
    assert any("settenario" in come for _, come in subversali(reticolo, REGOLE))


def test_senza_la_sezione_nessuna_memoria():
    dati = copy.deepcopy(REGOLE.dati)
    del dati["memorie_metriche"]
    senza = RegoleMetriche(dati=dati, hash="test", percorso=REGOLE.percorso)
    testi = ["Saldo", "fine stagione,", "prezzo fisso."]
    assert trans_versali(testi, [_reticolo(t) for t in testi], senza, (LESSICO, *LIVELLI)) == []
