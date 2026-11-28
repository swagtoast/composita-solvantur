# Questo file verifica, con esempi concreti di parole italiane, che il
# sillabatore (metrica/sillabazione.py) divida le parole nel modo giusto e
# trovi l'accento tonico nell'ordine di priorità previsto (prima il
# lessico verificato a mano, poi le desinenze, infine la stima automatica).
from dataclasses import dataclass

import pytest

from metrica.sillabazione import sillaba


@dataclass(frozen=True)
class _RegoleFinte:
    """Un sostituto "finto" di un file di regole caricato da disco, usato
    solo nei test: permette di simulare desinenze o un lessico stimato
    senza dover creare un vero file YAML apposta."""

    dati: dict


def _desinenze_finte(regole: dict) -> _RegoleFinte:
    """Costruisce un finto elenco di desinenze, nello stesso formato che
    userebbe metrica/desinenze.py se leggesse un vero file."""
    return _RegoleFinte(dati={"regole": regole})


def _lessico_stimato_finto(voci: dict) -> _RegoleFinte:
    """Costruisce un finto lessico "stimato" (parola -> indice della
    sillaba tonica), nello stesso formato di un vero file generato da
    scripts/genera_lessico_stimato.py."""
    return _RegoleFinte(dati={"voci": voci})


def test_parola_piana_semplice():
    # Caso base: una parola semplice, senza alcuna ambiguità, deve essere
    # divisa esattamente nelle sue due sillabe.
    r = sillaba("vita")
    assert r.sillabe == ("vi", "ta")
    assert not r.bivi


def test_parola_con_gruppo_s_impura():
    # "nostra": la "s impura" (s + consonante) è inseparabile e va tutta
    # alla sillaba seguente, come in "minestra" -> mi-ne-stra.
    r = sillaba("nostra")
    assert r.sillabe == ("no", "stra")


def test_parola_con_consonante_doppia_si_spezza():
    # Le consonanti doppie (geminate) si dividono sempre una da una parte
    # e una dall'altra: "gat-to", non "ga-tto" né "gatt-o".
    r = sillaba("gatto")
    assert r.sillabe == ("gat", "to")


def test_dittongo_vocali_deboli_conta_una_sillaba():
    # "iu"/"ui" formano sempre dittongo (nessuna ambiguità).
    r = sillaba("più")
    assert len(r.sillabe) == 1
    assert not r.bivi


def test_iato_vocali_forti_conta_due_sillabe():
    # due vocali forti adiacenti (a/e/o) sono sempre iato, non ambiguo.
    r = sillaba("paese")
    assert len(r.sillabe) == 3
    assert not r.bivi


def test_gruppo_vocale_debole_piu_forte_e_ambiguo():
    # "ia" in "grazia" non è marcato graficamente: sineresi/dieresi
    # restano un bivio, non una scelta del sistema.
    r = sillaba("grazia")
    assert len(r.bivi) == 1
    assert r.bivi[0].tipo == "sineresi_dieresi"
    assert set(r.bivi[0].letture) == {"dittongo", "iato"}


def test_dieresi_segnata_forza_iato_senza_bivio():
    # La dieresi grafica (i due puntini) toglie ogni ambiguità: qui non
    # deve comparire alcun bivio, la parola ha certamente due sillabe.
    r = sillaba("poï")
    assert not r.bivi
    assert len(r.sillabe) == 2


def test_accento_lessicale_da_lessico():
    # Se la parola è presente nel lessico verificato a mano, il suo
    # accento va preso da lì.
    from metrica.regole import carica_lessico_accenti

    lessico = carica_lessico_accenti("regole/lessico_accenti.yaml")
    r = sillaba("voglio", lessico_accenti=lessico)
    assert r.accento_lessicale == 0


def test_accento_lessicale_none_se_non_in_lessico():
    # Parola inventata, sicuramente assente da qualunque lessico: senza
    # altre fonti fornite, l'accento deve restare sconosciuto (None), mai
    # indovinato.
    r = sillaba("sdilinquimento")
    assert r.accento_lessicale is None


def test_fonte_accento_verificato():
    # Non basta trovare l'accento giusto: bisogna anche etichettare
    # correttamente da quale fonte viene (qui, "verificato").
    from metrica.regole import carica_lessico_accenti

    lessico = carica_lessico_accenti("regole/lessico_accenti.yaml")
    r = sillaba("voglio", lessico_accenti=lessico)
    assert r.fonte_accento == "verificato"


def test_fonte_accento_desinenza_se_non_verificato():
    # Senza lessico verificato, ma con una desinenza nota, l'accento va
    # dedotto da quest'ultima.
    desinenze = _desinenze_finte({"zione": {"distanza_da_fine": 1, "esempio": "istruzione"}})
    r = sillaba("attenzione", desinenze=desinenze)
    assert r.fonte_accento == "desinenza"
    assert r.accento_lessicale == len(r.sillabe) - 1 - 1


def test_fonte_accento_stimato_come_ultimo_ripiego():
    # Senza lessico verificato né desinenza nota, resta solo la stima
    # automatica: deve essere usata, ma etichettata come meno affidabile.
    stimato = _lessico_stimato_finto({"nuvola": 0})
    r = sillaba("nuvola", lessico_stimato=stimato)
    assert r.fonte_accento == "stimato"
    assert r.accento_lessicale == 0


def test_verificato_vince_su_desinenza_e_stimato():
    # Quando tutte e tre le fonti sono disponibili e in disaccordo fra
    # loro, deve vincere sempre quella più affidabile: il lessico
    # verificato a mano.
    from metrica.regole import carica_lessico_accenti

    lessico = carica_lessico_accenti("regole/lessico_accenti.yaml")
    desinenze = _desinenze_finte({"glio": {"distanza_da_fine": 0, "esempio": "fallace"}})
    stimato = _lessico_stimato_finto({"voglio": 1})
    r = sillaba("voglio", lessico_accenti=lessico, desinenze=desinenze, lessico_stimato=stimato)
    assert r.fonte_accento == "verificato"
    assert r.accento_lessicale == 0


def test_desinenza_vince_su_stimato():
    # Fra desinenza e stima, senza lessico verificato, deve vincere la
    # desinenza (più affidabile della stima automatica).
    desinenze = _desinenze_finte({"zione": {"distanza_da_fine": 1, "esempio": "istruzione"}})
    stimato = _lessico_stimato_finto({"attenzione": 0})
    r = sillaba("attenzione", desinenze=desinenze, lessico_stimato=stimato)
    assert r.fonte_accento == "desinenza"


# --- Regola confermata il 2026-09-23, da Menichetti ---
# vedi regole/scansione.yaml


def test_senza_cultismi_forza_iato_comportamento_invariato():
    # Senza l'elenco delle desinenze dotte, il comportamento deve restare
    # esattamente quello di sempre: bivio "ambiguo", nessuna scelta.
    r = sillaba("biologia")
    assert len(r.bivi) == 2
    assert all(b.tipo == "sineresi_dieresi" for b in r.bivi)


def test_cultismo_in_ia_forza_iato_sulla_desinenza():
    # Con la desinenza dotta "logia" dichiarata, l'ultimo gruppo vocalico
    # ("ia") va risolto a iato: una sillaba in più (rispetto alle 3 del
    # default "bio-lo-gia"), un bivio in meno per quella posizione — resta
    # invece il bivio della "io" di "bio-", non toccato dalla proposta,
    # perché non è l'ultimo gruppo vocalico della parola.
    default = sillaba("biologia")
    assert len(default.sillabe) == 3  # bio-lo-gia, entrambi i gruppi ambigui a dittongo
    assert len(default.bivi) == 2

    r = sillaba("biologia", cultismi_forza_iato=["logia"])
    assert len(r.sillabe) == 4  # bio-lo-gi-a
    assert r.sillabe[-2:] == ("gi", "a")
    assert len(r.bivi) == 1  # resta solo il bivio di "bio-"


def test_cultismo_solo_con_l_accento_sulla_i():
    # Dal 2026-10-07 (correzione «Tutte insieme»):
    # la desinenza dotta conta solo se l'accento cade sulla i («miserìa»
    # non esiste). Con l'accento altrove la parola resta al dittongo di
    # default, col suo bivio: mi-se-ria, tre sillabe, accento su «se».
    lessico = _lessico_stimato_finto({"miseria": 1, "nostalgia": 2})
    r = sillaba("miseria", cultismi_forza_iato=["eria"], lessico_stimato=lessico)
    assert r.sillabe == ("mi", "se", "ria")
    assert r.accento_lessicale == 1
    assert len(r.bivi) == 1
    # Con l'accento sulla i lo iato resta: no-stal-gì-a.
    r = sillaba("nostalgia", cultismi_forza_iato=["algia"], lessico_stimato=lessico)
    assert r.sillabe == ("no", "stal", "gi", "a")
    assert r.accento_lessicale == 2


def test_cultismo_con_accento_ignoto_resta_a_iato():
    # Senza nessuna fonte per l'accento vale la desinenza, come prima.
    r = sillaba("biologia", cultismi_forza_iato=["logia"])
    assert r.sillabe[-2:] == ("gi", "a")


def test_cultismo_non_pertinente_non_ha_effetto():
    # Una parola che non termina con nessuna delle desinenze dichiarate
    # non deve essere toccata.
    r = sillaba("nostra", cultismi_forza_iato=["logia", "crazia"])
    assert r.sillabe == ("no", "stra")
    assert not r.bivi


# --- Livello "phonitalia" (2026-09-23) ---
# vedi scripts/genera_lessico_phonitalia.py e regole/lessico_phonitalia.yaml


def test_phonitalia_usato_quando_non_verificato():
    # Senza lessico verificato né desinenza, il livello PhonItalia deve
    # fornire l'accento ed essere dichiarato come sua fonte.
    phonitalia = _lessico_stimato_finto({"tavolo": 0})
    r = sillaba("tavolo", lessico_phonitalia=phonitalia)
    assert r.accento_lessicale == 0
    assert r.fonte_accento == "phonitalia"


def test_verificato_vince_su_phonitalia():
    # Il lessico verificato a mano resta la fonte più affidabile, anche
    # se PhonItalia propone un accento diverso.
    from metrica.regole import carica_lessico_accenti

    lessico = carica_lessico_accenti("regole/lessico_accenti.yaml")
    phonitalia = _lessico_stimato_finto({"voglio": 1})
    r = sillaba("voglio", lessico_accenti=lessico, lessico_phonitalia=phonitalia)
    assert r.fonte_accento == "verificato"
    assert r.accento_lessicale == 0


def test_phonitalia_vince_su_desinenza():
    # Una voce specifica di PhonItalia è più affidabile di una regola di
    # desinenza generica applicata alla stessa parola.
    desinenze = _desinenze_finte({"olo": {"distanza_da_fine": 0, "esempio": "fagiolo"}})
    phonitalia = _lessico_stimato_finto({"tavolo": 0})
    r = sillaba("tavolo", desinenze=desinenze, lessico_phonitalia=phonitalia)
    assert r.fonte_accento == "phonitalia"
    assert r.accento_lessicale == 0


def test_phonitalia_indice_fuori_intervallo_ignorato():
    # Se l'indice proposto da PhonItalia non corrisponde a una sillaba
    # reale della parola (disallineamento di sillabazione), va ignorato,
    # non forzato.
    phonitalia = _lessico_stimato_finto({"tavolo": 9})
    r = sillaba("tavolo", lessico_phonitalia=phonitalia)
    assert r.accento_lessicale is None
    assert r.fonte_accento is None


# --- Digrammi ch, gh, gn (2026-09-28) ---
# "ch", "gh" e "gn" scrivono un solo suono: non si spezzano mai fra due
# sillabe. La correzione riguarda solo la resa testuale delle sillabe,
# non il loro numero (che dipende dai soli nuclei vocalici).


def test_digramma_ch_non_si_spezza():
    assert sillaba("vecchio").sillabe == ("vec", "chio")
    assert sillaba("qualche").sillabe == ("qual", "che")
    assert sillaba("anche").sillabe == ("an", "che")
    assert sillaba("specchio").sillabe == ("spec", "chio")


def test_digramma_gh_non_si_spezza():
    assert sillaba("lunghi").sillabe == ("lun", "ghi")
    assert sillaba("agghiaccia").sillabe[0] == "ag"


def test_digramma_gn_non_si_spezza():
    assert sillaba("ogni").sillabe == ("o", "gni")
    assert sillaba("sogno").sillabe == ("so", "gno")


def test_digrammi_non_cambiano_il_numero_di_sillabe():
    for parola, n in [("vecchio", 2), ("qualche", 2), ("ogni", 2), ("lunghi", 2)]:
        assert len(sillaba(parola).sillabe) == n


# --- Gruppi di tre o più vocali (2026-09-28) ---
# Menichetti, Metrica italiana, § 2, 5, p. 187: i gruppi di tre o più
# vocali non chiedono regole proprie, "per la loro scansione basterà
# decomporli e riferirsi a quanto diremo dei nessi bivocalici". Ogni
# giuntura fra due vocali segue quindi la regola già in uso (dittongo di
# default, con un bivio per lo iato), senza fermarsi a due vocali per
# volta. 
# regole/scansione.yaml


@pytest.mark.parametrize("parola", ["miei", "diei", "suoi", "tuoi", "vuoi", "puoi", "buoi"])
def test_tipo_miei_vale_una_sillaba(parola):
    # "Il tipo miei diei suoi vuoi" (p. 187): con il dittongo di default
    # su entrambe le giunture la parola ha una sola sillaba.
    r = sillaba(parola)
    assert r.sillabe == (parola,)


def test_tipo_miei_ha_un_bivio_per_giuntura():
    # Le letture con dieresi (mi-ei, mie-i, mi-e-i) non spariscono:
    # ciascuna delle due giunture resta un bivio, sulla stessa sillaba.
    r = sillaba("miei")
    assert len(r.bivi) == 2
    assert all(b.tipo == "sineresi_dieresi" for b in r.bivi)
    assert all(b.posizione == 0 for b in r.bivi)
    assert all(set(b.letture) == {"dittongo", "iato"} for b in r.bivi)


@pytest.mark.parametrize("parola", ["cuoi", "guai", "quei", "quai"])
def test_labiovelari_una_sillaba(parola):
    # Dopo q e g "l'u è semiconsonantico e quindi sillabicamente
    # inseparabile dalla vocale seguente" (p. 187): cuoi, guai, quei.
    assert len(sillaba(parola).sillabe) == 1


def test_qu_piu_i_piu_vocale_dittongo_con_bivio():
    # La u dopo q non è mai il nucleo di una sillaba. In quieto la i
    # seguita da vocale forma il dittongo di default (quie-to), e la
    # lettura con dieresi, frequente nei latinismi (qui-e-to), resta
    # un bivio. Prima il sillabatore divideva qui-e-to senza alternativa.
    r = sillaba("quieto")
    assert r.sillabe == ("quie", "to")
    assert len(r.bivi) == 1
    assert sillaba("requie").sillabe == ("re", "quie")
    assert sillaba("colloquio").sillabe == ("col", "lo", "quio")
    assert sillaba("reliquie").sillabe == ("re", "li", "quie")


def test_qu_con_dieresi_scritta_dal_poeta():
    # La dieresi su ï separa la i dalla vocale che segue, non dalla u di
    # qu: quï-e-te, tre sillabe (non qu-ï-e-te, quattro).
    r = sillaba("quïete")
    assert r.sillabe == ("quï", "e", "te")
    assert not r.bivi
    assert sillaba("inquïete").sillabe == ("in", "quï", "e", "te")


def test_qu_piu_vocale_forte_resta_com_era():
    # Il bivio su qu + vocale forte (acqua, questo) resta, finché
    # resta nel reticolo.
    r = sillaba("acqua")
    assert r.sillabe == ("ac", "qua")
    assert len(r.bivi) == 1
    assert sillaba("questo").sillabe == ("que", "sto")


@pytest.mark.parametrize(
    "parola, sillabe",
    [
        ("naiade", ("na", "ia", "de")),
        ("ghiaia", ("ghia", "ia")),
        ("troiano", ("tro", "ia", "no")),
        ("sequoia", ("se", "quo", "ia")),
        ("stuoia", ("stuo", "ia")),
        ("maiestade", ("ma", "ie", "sta", "de")),
        ("maieutica", ("ma", "ieu", "ti", "ca")),
        ("paiono", ("pa", "io", "no")),
        ("staio", ("sta", "io")),
        ("noioso", ("no", "io", "so")),
        ("croio", ("cro", "io")),
        ("muoiono", ("muo", "io", "no")),
        ("legnaiuolo", ("le", "gna", "iuo", "lo")),
    ],
)
def test_i_fra_due_vocali_apre_una_nuova_sillaba(parola, sillabe):
    # Gli esempi di p. 187: "ogni i intervocalico è nella lingua una
    # semiconsonante e segna quindi l'inizio di una nuova sillaba"
    # (p. 293). Prima il sillabatore divideva nai-a-de, le-gnai-uo-lo.
    assert sillaba(parola).sillabe == sillabe


def test_i_fra_due_vocali_non_cambia_il_conteggio():
    # Il gruppo vale due sillabe come prima: no-ia, bu-io, gio-ia,
    # ac-cia-io. La licenza del trittongo, che ne toglierebbe una, non si
    # applica per impostazione predefinita.15).
    assert sillaba("noia").sillabe == ("no", "ia")
    assert sillaba("buio").sillabe == ("bu", "io")
    assert sillaba("gioia").sillabe == ("gio", "ia")
    assert sillaba("acciaio").sillabe == ("ac", "cia", "io")


def test_i_fra_due_vocali_conserva_la_lettura_con_i_sillabica():
    # La lettura con una sillaba in più (no-i-a, la i sillabica del § 7,
    # p. 293) resta un bivio sulla giuntura fra la i e la vocale seguente.
    r = sillaba("noia")
    assert len(r.bivi) == 1
    assert r.bivi[0].posizione == 1


def test_giuoco_e_figliuolo():
    # Dopo g e gl la i è solo grafica (caso 7 del decalogo) e uo è un
    # nesso di due vocali: giuo-co, fi-gliuo-lo, come legna-iuo-lo a
    # p. 187. Prima il sillabatore contava una sillaba in più.
    r = sillaba("giuoco")
    assert r.sillabe == ("giuo", "co")
    assert len(r.bivi) == 1
    assert sillaba("figliuolo").sillabe == ("fi", "gliuo", "lo")


def test_passato_remoto_in_ai_dopo_i_grafica():
    # lasciai, acciai: la i dopo sc e cc è grafica e -ai finale forma il
    # dittongo di default, come in pensai. Prima: la-scia-i.
    assert sillaba("lasciai").sillabe == ("la", "sciai")
    assert sillaba("acciai").sillabe == ("ac", "ciai")


def test_due_vocali_forti_mai_nella_stessa_sillaba():
    # Una u fra due vocali forti (parole straniere come Rouen) non unisce
    # le due forti in una sillaba: la divisione resta quella di prima.
    assert sillaba("rouen").sillabe == ("rou", "en")


# --- Lettere accentate e accento scritto dal poeta (2026-09-28) ---
# Prima della correzione ó, le vocali con il circonflesso (ô, î...), quelle
# con i due puntini diverse da ï e ü, e ñ non erano riconosciute: «fólgore»
# si spezzava in «f» e «lgore». E l'accento scritto dentro la parola
# («fólgore», «sùbito») non veniva usato. .


@pytest.mark.parametrize(
    "parola, sillabe",
    [
        # Montale, [Perché tardi?...], v. 7.
        ("fólgore", ("fól", "go", "re")),
        # Gozzano, La Signorina Felicita, v. 224.
        ("rôco", ("rô", "co")),
        # Pavese, I mari del Sud, v. 31: î vale una i sola (augurii).
        ("augurî", ("au", "gu", "rî")),
        # Montale, Falsetto, v. 40.
        ("fortilizî", ("for", "ti", "li", "zî")),
        # Luzi: la lineetta sopra la vocale ne segna solo la lunghezza.
        ("vīna", ("vī", "na")),
        # Montale, [La rana, prima a ritentar la corda...]: ñ è una consonante.
        ("compañeros", ("com", "pa", "ñe", "ros")),
    ],
)
def test_lettere_accentate_sono_vocali(parola, sillabe):
    assert sillaba(parola).sillabe == sillabe


def test_due_puntini_su_e_forzano_lo_iato():
    # Come ï e ü: i due puntini sono la dieresi scritta.
    r = sillaba("poëta")
    assert r.sillabe == ("po", "ë", "ta")
    assert not r.bivi


@pytest.mark.parametrize(
    "parola, tonica",
    [
        ("fólgore", 0),  # Montale
        ("vergógnati", 1),  # Betocchi
        ("sbirbónano", 1),  # Rebora
        ("ippocàstano", 2),
        ("sùbito", 0),
        ("virtù", 1),
    ],
)
def test_accento_scritto_indica_la_sillaba_tonica(parola, tonica):
    r = sillaba(parola)
    assert r.accento_lessicale == tonica
    # L'accento scritto nel testo è la fonte più sicura, come il lessico
    # curato a mano (vedi RisultatoSillabazione).
    assert r.fonte_accento == "verificato"


def test_accento_scritto_vince_sul_lessico():
    # Nel lessico verificato «ancora» è l'avverbio (ancóra); scritto
    # «àncora» è il sostantivo, e vale l'accento del poeta.
    from metrica.regole import carica_lessico_accenti

    lessico = carica_lessico_accenti("regole/lessico_accenti.yaml")
    assert sillaba("ancora", lessico_accenti=lessico).accento_lessicale == 1
    assert sillaba("àncora", lessico_accenti=lessico).accento_lessicale == 0


def test_accento_scritto_non_decide_fra_dittongo_e_iato():
    # «oblìo»: l'accento dice quale sillaba è tonica, non se «io» conta
    # una sillaba o due. Il bivio resta, con il dittongo di default.
    r = sillaba("oblìo")
    assert r.sillabe == ("o", "blìo")
    assert len(r.bivi) == 1
    assert r.accento_lessicale == 1


@pytest.mark.parametrize("parola", ["è", "più", "già", "sé"])
def test_monosillabi_con_accento_scritto_restano_senza_accento(parola):
    # L'accento dei monosillabi è una decisione ancora aperta
    # : l'accento scritto non la anticipa.
    assert sillaba(parola).accento_lessicale is None


@pytest.mark.parametrize("parola", ["augurî", "rôco", "poëta"])
def test_circonflesso_e_dieresi_non_segnano_l_accento(parola):
    # Il circonflesso segna una contrazione (augurî = augurii), i due
    # puntini lo iato: nessuno dei due dice dove cade l'accento.
    assert sillaba(parola).accento_lessicale is None


def test_parola_con_piu_accenti_scritti_non_decide():
    # Solo nelle parole straniere (qui francese) compare più di un
    # accento scritto: nessuno dei due dice da solo dove cade l'accento.
    assert sillaba("décolleté").accento_lessicale is None


def test_accento_scritto_dentro_un_elisione():
    # Nelle parole unite da un'elisione conta la parola su cui sta
    # l'accento: «è» resta un monosillabo anche dentro «com'è».
    assert sillaba("com'è").accento_lessicale is None
    assert sillaba("dov'è").accento_lessicale is None
    r = sillaba("d'oblìo")
    assert r.sillabe == ("d'o", "blìo")
    assert r.accento_lessicale == 1
    r = sillaba("dell'opéra")
    assert r.sillabe == ("dell", "'o", "pé", "ra")
    assert r.accento_lessicale == 2


# --- Parole senza vocali (2026-09-28) ---
# Prima una parola senza vocali contava una sillaba, contro quello che
# diceva già il commento nel codice («non ha sillabe da contare»):
# l'articolo eliso «'l» di «se 'l Cônt» (Gozzano) allungava il verso di
# una posizione. .


@pytest.mark.parametrize("parola", ["l", "d", "frrrrrr", "GN"])
def test_parola_senza_vocali_non_ha_sillabe(parola):
    r = sillaba(parola)
    assert r.sillabe == ()
    assert r.accento_lessicale is None
    assert not r.bivi


# --- Forme con elisione (2026-10-07) ---
# Le forme con elisione («dell'anima», «quest'anima») non sono nei
# lessici, che contengono le parole intere: l'accento si cerca sulla parola
# dopo l'ultimo apostrofo e si conta dall'inizio della forma. Vedi
# regole/scansione.yaml


def _lessico_verificato_finto(voci: dict) -> _RegoleFinte:
    """Un finto lessico verificato (parola -> indice della sillaba
    tonica), nello stesso formato di regole/lessico_accenti.yaml."""
    return _RegoleFinte(dati={"voci": {parola: {"tonica": tonica} for parola, tonica in voci.items()}})


@pytest.mark.parametrize(
    "forma, sillabe, tonica",
    [
        ("dell'anima", ("dell", "'a", "ni", "ma"), 1),
        ("dell’anima", ("dell", "’a", "ni", "ma"), 1),
        ("quest'anima", ("que", "st'a", "ni", "ma"), 1),
        ("d'un'anima", ("d'un", "'a", "ni", "ma"), 1),
        ("l'anima", ("l'a", "ni", "ma"), 0),
    ],
)
def test_elisione_accento_dalla_parola_dopo_l_apostrofo(forma, sillabe, tonica):
    lessico = _lessico_verificato_finto({"anima": 0})
    r = sillaba(forma, lessico_accenti=lessico)
    assert r.sillabe == sillabe
    assert r.accento_lessicale == tonica
    assert r.fonte_accento == "verificato"


def test_elisione_vince_la_fonte_piu_affidabile():
    # La forma intera ha solo una stima; la parola dopo l'apostrofo è nel
    # lessico verificato, che è più affidabile e vince.
    stimato = _lessico_stimato_finto({"dell'anima": 0})
    lessico = _lessico_verificato_finto({"anima": 0})
    r = sillaba("dell'anima", lessico_accenti=lessico, lessico_stimato=stimato)
    assert (r.accento_lessicale, r.fonte_accento) == (1, "verificato")


def test_elisione_con_fonte_uguale_resta_la_forma_intera():
    # L'accento scritto vale per la forma intera e per la parola dopo
    # l'apostrofo: a parità di fonte non cambia niente.
    r = sillaba("dell'opéra", lessico_accenti=_lessico_verificato_finto({"opera": 0}))
    assert (r.accento_lessicale, r.fonte_accento) == (2, "verificato")


def test_elisione_con_monosillabo_dopo_l_apostrofo_non_cambia():
    # «com'è»: l'accento dei monosillabi segue l'indice delle parole brevi,
    # non i lessici (decisione del 2026-09-02).
    stimato = _lessico_stimato_finto({"è": 0})
    assert sillaba("com'è", lessico_stimato=stimato).accento_lessicale is None


def test_apostrofo_in_fondo_non_e_un_elisione_da_cercare():
    # «po'» (troncamento): dopo l'apostrofo non c'è nessuna parola.
    stimato = _lessico_stimato_finto({"": 0})
    assert sillaba("po'", lessico_stimato=stimato).accento_lessicale is None


# --- Nessi di due vocali forti: la sineresi come alternativa (2026-10-07) ---
# Menichetti, Metrica italiana, cap. 3: con l'accento sulla prima vocale il
# nesso dentro il verso occupa «di norma una sola sede» (§ 5, pp. 244 e
# 256: «vedea», «Eolo», «aere»); i nessi atoni sopportano «sia la
# consillabazione sia lo iato» (§ 6, p. 267: «Mediterraneo»); con l'accento
# sulla seconda vocale «lo iato è di rigore» (§ 4, p. 206: «poeta»).
# Provvisorio, la lettura di partenza
# resta lo iato, e la sineresi è un'alternativa che toglie una posizione
# (sezione nessi_vocalici di regole/scansione.yaml).


def _nessi():
    from metrica.regole import carica_regole

    return carica_regole("regole/scansione.yaml").dati["nessi_vocalici"]


def _sineresi(r):
    """I bivi della sineresi di due vocali forti: (posizione, variazione)."""
    return [(b.posizione, b.variazione) for b in r.bivi if b.letture == ("iato", "sineresi")]


@pytest.mark.parametrize(
    "parola, posizione",
    [
        ("beatrìce", 0),  # nesso atono prima dell'accento
    ],
)
def test_sineresi_di_due_vocali_forti_come_alternativa(parola, posizione):
    r = sillaba(parola, nessi_vocalici=_nessi())
    assert _sineresi(r) == [(posizione, -1)]
    # La lettura di partenza non cambia: lo iato.
    assert r.sillabe == sillaba(parola).sillabe


@pytest.mark.parametrize(
    "parola, sillabe, posizione",
    [
        ("vedèa", ("ve", "dèa"), 1),  # prima vocale tonica, nesso in fine di parola
        ("àere", ("àe", "re"), 0),  # prima vocale tonica, nesso dentro la parola
        ("pàolo", ("pào", "lo"), 0),
        ("mediterràneo", ("me", "di", "ter", "rà", "neo"), 4),  # nesso atono dopo l'accento
    ],
)
def test_sineresi_di_partenza_dentro_il_verso(parola, sillabe, posizione):
    # §D.18 b (regola di Menichetti, 2026-10-14): dentro il verso, con la
    # prima vocale tonica e nei nessi atoni dopo l'accento, la sineresi è la
    # lettura di partenza (MI pp. 244, 249, 256, 281, 287); lo iato è
    # l'alternativa, che aggiunge una posizione.
    r = sillaba(parola, nessi_vocalici=_nessi())
    assert r.sillabe == sillabe
    assert [(b.posizione, b.variazione) for b in r.bivi if b.letture == ("sineresi", "iato")] == [(posizione, 1)]
    # In fine di verso la lettura resta lo iato, senza bivio (p. 243, 256, 287).
    in_fine = sillaba(parola, nessi_vocalici=_nessi(), in_fine_di_verso=True)
    assert in_fine.sillabe == sillaba(parola).sillabe


def test_sineresi_porta_il_motivo_di_menichetti():
    motivo = {p: sillaba(p, nessi_vocalici=_nessi()).bivi[-1].motivo for p in ("vedèa", "mediterràneo", "beatrìce")}
    # (dal 2026-10-14 i primi due hanno la sineresi di partenza: il motivo è lo stesso)
    assert "p. 244" in motivo["vedèa"]
    assert "p. 267" in motivo["mediterràneo"]
    assert "p. 267" in motivo["beatrìce"]


@pytest.mark.parametrize("parola", ["poèta", "paèse", "teàtro", "soàve"])
def test_con_l_accento_sulla_seconda_vocale_nessuna_sineresi(parola):
    # «Lo iato è di rigore, nella lingua come nel verso» (MI p. 206).
    assert _sineresi(sillaba(parola, nessi_vocalici=_nessi())) == []


def test_accento_non_noto_lascia_la_sineresi_fra_le_alternative():
    # Senza lessici l'accento di «aereo» non si sa: non si può escludere
    # che la seconda vocale sia atona, e l'alternativa resta.
    r = sillaba("aereo", nessi_vocalici=_nessi())
    assert r.accento_lessicale is None
    assert _sineresi(r) == [(0, -1), (2, -1)]
    assert all("non noto" in b.motivo for b in r.bivi if b.letture == ("iato", "sineresi"))


def test_dieresi_scritta_esclude_la_sineresi():
    assert _sineresi(sillaba("poëta", nessi_vocalici=_nessi())) == []


def test_vocali_forti_in_sillabe_lontane_non_sono_un_nesso():
    # «ca-sa»: nessuna sequenza di vocali, nessun bivio.
    assert sillaba("casa", nessi_vocalici=_nessi()).bivi == ()


@pytest.mark.parametrize("parola", ["vedèa", "àere", "pàolo"])
def test_prima_vocale_tonica_in_fine_di_verso_nessuna_sineresi(parola):
    # In fine di verso il nesso con la prima vocale tonica vale due sedi
    # (MI pp. 243 e 256: «vede-a», «a-e-re» sdrucciolo).
    assert _sineresi(sillaba(parola, nessi_vocalici=_nessi(), in_fine_di_verso=True)) == []


def test_in_fine_di_verso_resta_solo_la_sineresi_prima_dell_accento():
    nessi = _nessi()
    # Prima dell'accento il nesso non sta nella clausola: l'alternativa resta.
    assert _sineresi(sillaba("beatrìce", nessi_vocalici=nessi, in_fine_di_verso=True)) == [(0, -1)]
    # Dopo l'accento e con l'accento non noto no.
    assert _sineresi(sillaba("mediterràneo", nessi_vocalici=nessi, in_fine_di_verso=True)) == []
    assert _sineresi(sillaba("aereo", nessi_vocalici=nessi, in_fine_di_verso=True)) == []


def test_senza_la_sezione_nessuna_alternativa_nuova():
    for parola in ("vedèa", "mediterràneo", "aereo"):
        assert _sineresi(sillaba(parola)) == []


# --- Due vocali deboli in fine di verso: lo iato come alternativa ---
# Menichetti, Metrica italiana, p. 243: in fine di verso il nesso con la
# prima vocale tonica vale due sedi («colu-i», «usci-i»). Le due vocali
# deboli restano unite di partenza (S3); nell'ultima parola del verso lo
# iato diventa un'alternativa che aggiunge una posizione.


def _dieresi_finale(r):
    return [(b.posizione, b.letture, b.variazione) for b in r.bivi if b.motivo and "p. 243" in b.motivo]


def _nessi_senza_s17():
    # Dal 2026-10-08 la regola S17 (§D.27) divide questi nessi già nella
    # lettura di partenza quando sa quale vocale è tonica; il bivio di S16
    # resta per i casi in cui non lo sa. Qui S16 si prova da solo.
    return {k: v for k, v in _nessi().items() if k != "nesso_tonico_in_fine_di_verso"}


@pytest.mark.parametrize(
    "parola, posizione",
    [("lui", 0), ("fui", 0), ("colui", 1), ("altrùi", 1), ("pendìi", 1), ("zii", 0)],
)
def test_iato_in_fine_di_verso_per_due_vocali_deboli(parola, posizione):
    r = sillaba(parola, nessi_vocalici=_nessi_senza_s17(), in_fine_di_verso=True)
    assert _dieresi_finale(r) == [(posizione, ("dittongo", "iato"), 1)]
    assert r.sillabe == sillaba(parola).sillabe


@pytest.mark.parametrize("parola", ["qui", "segui", "fluì", "stùdii"])
def test_iato_in_fine_di_verso_non_offerto(parola):
    # Dopo q e g la u è semiconsonante («qui», MI p. 187); in «fluì»
    # l'accento è sulla seconda vocale; in «stùdii» il nesso è atono.
    assert _dieresi_finale(sillaba(parola, nessi_vocalici=_nessi(), in_fine_di_verso=True)) == []


def test_iato_delle_vocali_deboli_solo_in_fine_di_verso():
    assert _dieresi_finale(sillaba("lui", nessi_vocalici=_nessi())) == []


# --- La i sillabica fra due vocali (2026-10-08, MI pp. 194-195) ---
# Nelle parole popolari (gioia, noia, Troia, -aio, -aia) dividere la i
# dalla vocale seguente (no-i-a) è un'infrazione del decalogo: il bivio
# resta, con il motivo che lo dice.


@pytest.mark.parametrize("parola", ["noia", "gioia", "buio", "Troia", "operaio", "callaia"])
def test_bivio_della_i_fra_vocali_porta_il_motivo(parola):
    from metrica.regole import carica_regole

    nessi = carica_regole("regole/scansione.yaml").dati["nessi_vocalici"]
    r = sillaba(parola, nessi_vocalici=nessi)
    motivi = [b.motivo for b in r.bivi if b.letture == ("dittongo", "iato")]
    assert any(m and "194-195" in m for m in motivi), r.bivi


def test_la_i_non_fra_vocali_non_porta_quel_motivo():
    from metrica.regole import carica_regole

    nessi = carica_regole("regole/scansione.yaml").dati["nessi_vocalici"]
    r = sillaba("piano", nessi_vocalici=nessi)
    assert all(not b.motivo or "194-195" not in b.motivo for b in r.bivi)


def test_decalogo_esclude_i_bivi_spuri():
    # §C.9 e §C.14 (regole di Menichetti, 2026-10-14): «mi-ei» è escluso,
    # «mie-i» resta; -iere, chi-, ghi-, gli- più vocale non si dividono.
    miei = sillaba("miei", nessi_vocalici=_nessi())
    assert [b.lettera for b in miei.bivi] == [2]
    for parola in ("cavalière", "chiàro", "ghiànda", "fìglio"):
        assert sillaba(parola, nessi_vocalici=_nessi()).bivi == (), parola
    # Le parole dotte restano col bivio: «scïenza» (MI p. 196).
    assert sillaba("sciènza", nessi_vocalici=_nessi()).bivi


def test_trittongo_noia_dentro_il_verso():
    # §C.15 (MI pp. 187, 293-296): «noia» in una sillaba è un bivio dentro il
    # verso; di partenza «no-ia».
    r = sillaba("nòia", nessi_vocalici=_nessi())
    assert r.sillabe == ("nò", "ia")
    trittongo = [b for b in r.bivi if b.letture == ("iato", "dittongo")]
    assert [(b.lettera, b.variazione) for b in trittongo] == [(1, -1)]
    assert "artificialmente sineretica" in trittongo[0].motivo
    assert not [b for b in sillaba("nòia", nessi_vocalici=_nessi(), in_fine_di_verso=True).bivi if b.letture == ("iato", "dittongo")]
