# Questo file verifica le regole del dossier sugli accenti dei metri
# tradizionali (, provvisorie):
# - R1 (S21): la u semiconsonante non si divide (uo da ŏ, labiovelari);
# - R2-R3 (H9-H10): la classe del profilo accentuale delle letture e
#   l'ordine di scelta fra le letture che riconducono un verso;
# - R4 (H11): il peso del verso ricondotto secondo la classe;
# - R5 (H12): il profilo nel risultato.
# Dossier: analisi/accenti_metri_tradizionali/ nella cartella del progetto.
import copy
import json
import subprocess
import sys

from metrica.ipotesi import Ipotesi, misura_del_caso, valuta
from _riferimento_prova import frequenze_di_prova
from metrica.profilo import classe_del_profilo, descrivi_profilo, migliori
from metrica.regole import (
    RegoleMetriche,
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.reticolo import descrivi_scelte, reticolo_del_verso
from metrica.sillabazione import sillaba

REGOLE = carica_regole("regole/scansione.yaml")
LESSICO = carica_lessico_accenti("regole/lessico_accenti.yaml")
DESINENZE = carica_desinenze_canepari("regole/desinenze_canepari.yaml")
STIMATO = carica_lessico_stimato("regole/lessico_accenti_stimato.yaml")
PHONITALIA = carica_lessico_phonitalia("regole/lessico_phonitalia.yaml")
LIVELLI = (DESINENZE, STIMATO, PHONITALIA)
FREQUENZE = frequenze_di_prova()


def _senza(*chiavi) -> RegoleMetriche:
    dati = copy.deepcopy(REGOLE.dati)
    sezione = dati
    for c in chiavi[:-1]:
        sezione = sezione[c]
    del sezione[chiavi[-1]]
    return RegoleMetriche(dati=dati, hash="senza", percorso=REGOLE.percorso)


def _bivi(parola: str, regole=REGOLE):
    r = sillaba(parola, LESSICO, DESINENZE, STIMATO, None, PHONITALIA, regole.dati.get("nessi_vocalici"))
    return [b.letture for b in r.bivi]


def _reticolo(verso: str, regole=REGOLE):
    return reticolo_del_verso(verso, regole, LESSICO, *LIVELLI)


def _prima_lettura(verso: str, misura: int, regole=REGOLE) -> str:
    r = _reticolo(verso, regole)
    indici = [k for k, l in enumerate(r.letture) if k and l.misura == misura]
    return descrivi_scelte(r, r.letture[migliori(r, indici, regole)[0]])


# --- R1: la u semiconsonante non si divide (MI pp. 187, 206, 238) ---


def test_niente_iato_nel_dittongo_uo_da_o_breve():
    for parola in ("cuore", "fuoco", "uomo", "buon", "può"):
        assert ("dittongo", "iato") not in _bivi(parola), parola


def test_niente_iato_nelle_labiovelari():
    for parola in ("quale", "acqua", "uguale", "liquore", "lingua"):
        assert ("dittongo", "iato") not in _bivi(parola), parola


def test_eccezioni_della_u_semiconsonante():
    # tuo, suo (p. 243), ambiguo (p. 198), -uoso e attuò (p. 239), duello
    # (iato normale nella lingua): il bivio resta.
    for parola in ("tuo", "suo", "ambiguo", "impetuoso", "virtuoso", "attuò", "duello"):
        assert ("dittongo", "iato") in _bivi(parola), parola


def test_senza_la_regola_il_bivio_di_cuore_resta():
    assert ("dittongo", "iato") in _bivi("cuore", _senza("nessi_vocalici", "u_semiconsonante"))


# --- R2: la classe del profilo (MI pp. 394-440) ---


def test_classi_dell_endecasillabo():
    dante = _reticolo("nel mezzo del cammin di nostra vita").letture[0]
    assert classe_del_profilo(dante, REGOLE).classe == "canonico"
    assert descrivi_profilo(dante, REGOLE) == "canonico, a maiore (6ª)"
    # Montale, «qualche disturbata Divinità»: di 5ª, distorto (p. 412).
    montale = _reticolo("qualche disturbata Divinità").letture[0]
    assert descrivi_profilo(montale, REGOLE) == "distorto, di 5ª"
    # Sbarbaro, «non di rimpianto per la miserabile»: di 4ª (p. 395).
    sbarbaro = _reticolo("non di rimpianto per la miserabile").letture[0]
    assert descrivi_profilo(sbarbaro, REGOLE) == "canonico, a minore (4ª)"


def test_settenario_anapestico_e_misura_senza_modelli():
    settenario = _reticolo("sul calar della sera").letture[0]
    assert descrivi_profilo(settenario, REGOLE) == "canonico, di 3ª"
    lungo = _reticolo("e la memoria dei pastori e ovunque tace").letture[0]
    assert lungo.misura not in (3, 4, 5, 6, 7, 8, 9, 10, 11)
    assert classe_del_profilo(lungo, REGOLE) is None


def test_senza_la_sezione_nessuna_classe():
    regole = _senza("profilo_accentuale")
    assert classe_del_profilo(_reticolo("nel mezzo del cammin di nostra vita").letture[0], regole) is None


# --- R3: l'ordine di scelta fra le letture ---


def test_quasimodo_v22_dialefe_prima_del_monosillabo():
    # Il caso del dossier: niente «cu-o-re» (R1); fra le due dialefi, quella
    # davanti a «ha» (caso 27 della griglia, p. 345).
    verso = "La speranza ha il cuore sempre stretto"
    assert _prima_lettura(verso, 11) == "dialefe fra «speranza» e «ha»"


def test_quasimodo_v20_senza_contraccento_di_9_e_10():
    verso = "latini. Invidia dell’amore, odio"
    assert _prima_lettura(verso, 11) == "dialefe fra «dell'amore» e «odio»"


def test_versi_scanditi_da_giovannetti_e_lavezzi():
    # pp. 226-229: le dialefi che danno un profilo canonico.
    assert _prima_lettura("O ruote e carri alti come luna", 11) == "dialefe fra «carri» e «alti»"
    assert _prima_lettura("un ponticello offre il suo corroso", 11) == "dialefe fra «ponticello» e «offre»"
    assert (
        _prima_lettura("Nel fumo ora odo grilli e rane", 11)
        == "dialefe fra «fumo» e «ora»; dialefe fra «ora» e «odo»"
    )


def test_distorto_prima_dell_anomalo():
    # Bertolucci, «si direbbe una capanna indïana» (Giovannetti e Lavezzi,
    # p. 229: la dieresi «suona comunque un po' forzata in un endecasillabo
    # aritmico»): nessuna lettura canonica; la dialefe dà 3ª e 8ª
    # (distorto), la dieresi 3ª e 7ª (anomalo).
    r = _reticolo("si direbbe una capanna indiana")
    indici = [k for k, l in enumerate(r.letture) if k and l.misura == 11]
    scelta = r.letture[migliori(r, indici, REGOLE)[0]]
    assert descrivi_scelte(r, scelta) == "dialefe fra «direbbe» e «una»"
    assert descrivi_profilo(scelta, REGOLE) == "distorto, di 3ª e 8ª"


def test_senza_la_sezione_si_sceglie_come_prima():
    regole = _senza("profilo_accentuale")
    r = _reticolo("O ruote e carri alti come luna", regole)
    indici = [k for k, l in enumerate(r.letture) if k and l.misura == 11]
    assert migliori(r, indici, regole) == [k for k in indici if len(r.letture[k].scelte) == 1]


# --- R4: il peso del verso ricondotto ---


def test_ricondotto_canonico_vale_di_piu():
    caso = misura_del_caso(Ipotesi("misura_unica", (11,)), FREQUENZE)
    canonico = caso.peso_ricondotto(10, "canonico")
    distorto = caso.peso_ricondotto(10, "distorto")
    qualunque = caso.peso_ricondotto(10, "anomalo")
    assert canonico >= distorto >= qualunque
    assert canonico > qualunque


def test_classe_nei_sostegni():
    rets = [_reticolo(v) for v in ("La speranza ha il cuore sempre stretto", "nel mezzo del cammin di nostra vita")]
    v = valuta(Ipotesi("misura_unica", (11,)), rets, FREQUENZE, REGOLE)
    assert [s.classe for s in v.sostegni] == ["canonico", "canonico"]
    assert not v.sostegni[0].in_partenza


def test_frequenze_hanno_le_classi():
    chiave = next(iter(FREQUENZE.dati["versi"]))
    assert len([c for c in chiave.split("|") if not c.startswith(("d:", "D:", "i:", "I:"))]) == 6


# --- R5: il profilo nel risultato ---


def test_profilo_nei_comandi(tmp_path):
    uscita = subprocess.run(
        [sys.executable, "-m", "metrica", "mostra-verso", "La speranza ha il cuore sempre stretto"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "profilo canonico, a maiore (6ª)" in uscita
    assert "cu-o-re" not in uscita
    import json
    from pathlib import Path
    if Path("corpus/poesie.jsonl").exists():
        bersaglio = "corpus/poesie.jsonl"
        id_poesia = "0332"
        atteso_verso = "v. 22 (dialefe fra «speranza» e «ha»; profilo canonico, a maiore (6ª))"
    else:
        file_tmp = tmp_path / "prova.jsonl"
        file_tmp.write_text(
            json.dumps({
                "id": "0001", "poeta": "AUTORE", "raccolta": "Raccolta", "titolo": "Titolo",
                "versi": [
                    {"n": 1, "strofa": 1, "testo": "Nel mezzo del cammin di nostra vita"},
                    {"n": 2, "strofa": 1, "testo": "mi ritrovai per una selva oscura"},
                    {"n": 3, "strofa": 1, "testo": "La speranza ha il cuore sempre stretto"},
                ],
            }) + "\n",
            encoding="utf-8",
        )
        bersaglio = str(file_tmp)
        id_poesia = "0001"
        atteso_verso = "v. 3 (dialefe fra «speranza» e «ha»; profilo canonico, a maiore (6ª))"
    from metrica.corpus_di_riferimento import testo_yaml

    file_freq = tmp_path / "frequenze_prova.yaml"
    file_freq.write_text(testo_yaml(FREQUENZE.dati), encoding="utf-8")
    poesia = subprocess.run(
        [sys.executable, "-m", "metrica", "mostra-poesia", "--frequenze", str(file_freq), "--id", id_poesia, bersaglio],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "profili: " in poesia
    assert atteso_verso in poesia


# §A.1 b, §B.5 (2026-10-14): gradi dell'ictus; «fu» in 6ª nell'Infinito
# prende l'ictus portante senza essere un accento di parola.
def test_gradi_dell_ictus_infinito():
    from metrica.profilo import PORTANTE, gradi_dell_ictus

    lettura = reticolo_del_verso("Sempre caro mi fu quest'ermo colle", REGOLE, LESSICO, *LIVELLI).letture[0]
    gradi = gradi_dell_ictus(lettura, REGOLE)
    assert gradi[5] == PORTANTE and lettura.simboli[5] is None
    assert gradi[9] == PORTANTE
    assert gradi_dell_ictus(lettura, _senza("gradi_dell_ictus")) is None


# §C.8 (2026-10-14): la dieresi del latinismo vince sulla dialefe
# (MI p. 304, Muzio «le stelle da^ orïente»).
def test_dieresi_del_latinismo_prima_della_dialefe():
    reticolo = reticolo_del_verso("le stelle da oriente", REGOLE, LESSICO, *LIVELLI)
    sette = [k for k, l in enumerate(reticolo.letture) if l.misura == 7]
    assert len(sette) == 2
    primo = migliori(reticolo, sette, REGOLE)[0]
    assert all(reticolo.scansione.bivi[b].giuntura is None for b in reticolo.letture[primo].scelte)
    from metrica.profilo import _dieresi_latine

    conti = sorted(_dieresi_latine(reticolo, reticolo.letture[k], REGOLE) for k in sette)
    assert conti == [0, 1]
    senza = _senza("nessi_vocalici", "latinismi_dieresi_prima_della_dialefe")
    assert all(_dieresi_latine(reticolo, reticolo.letture[k], senza) == 0 for k in sette)
