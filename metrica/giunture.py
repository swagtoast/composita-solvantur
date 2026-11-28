"""Giunture fra parole: le vocali che si incontrano, e il loro accento.

Serve ai bivi di sinalefe e dialefe di metrica/scansione.py, secondo
Menichetti, Metrica italiana, cap. 4 («Sillabazione interverbale»,
pp. 327-359):
- quali lettere alla fine di una parola e all'inizio della seguente sono
  davvero vocali nella giuntura (p. 342: la i solo grafica di «ciò», «già»,
  «figlio» e le i, u semiconsonanti di «dubbio», «più», «lingua», «ieri»,
  «uomo» non contano);
- quali di quelle vocali portano l'accento di frase, con l'indice delle
  parole di metrica/accento_frase.py per le parole brevi e l'accento dei
  lessici per le altre;
- da qui il «tipo» della giuntura nella notazione della griglia di
  Menichetti (pp. 343-347): v = vocale atona, v́ = vocale tonica, vv = due
  vocali; un «?» segna l'accento opzionale o sconosciuto;
- le indicazioni dichiarate che rendono la dialefe meno rara (il «motivo»
  dei bivi), l'interpunzione, le catene e il costo della dialefe
  nell'ordine della griglia (pp. 347-358).
"""

from __future__ import annotations

from dataclasses import dataclass

import unicodedata

from metrica.accento_frase import ATONA, OPZIONALE, TONICA, classe_accento_frase, parola_dopo_elisione
from metrica.sillabazione import (
    VOCALI,
    VOCALI_ACCENTATE,
    Giuntura,
    RisultatoSillabazione,
    _tonica_da_accento_scritto,
    lettera_tonica,
    lettere_lette,
)

_DEBOLI_SEMPLICI = set("iu")
_SIMBOLO = {True: "v́", False: "v"}


@dataclass(frozen=True)
class LatoGiuntura:
    """Le vocali di una parola che toccano la giuntura.

    - vocali: le lettere che sono vocali nella giuntura, in ordine (per
      esempio «a» per «faccia», «oi» per «voi»);
    - toniche: per ciascuna, True se porta l'accento di frase, False se è
      atona, None se l'accento è opzionale o sconosciuto.
    """

    vocali: str
    toniche: tuple[bool | None, ...]

    def etichetta(self) -> str:
        """Il lato nella notazione di Menichetti: «v», «v́», «vv», «v́v»,
        «vv́», con «?» in fondo se l'accento è opzionale o sconosciuto."""
        if any(t is None for t in self.toniche):
            return "v" * len(self.vocali) + "?"
        return "".join(_SIMBOLO[bool(t)] for t in self.toniche)


def _regole_vocali(regole) -> dict:
    return regole.dati.get("vocali_in_giuntura", {}) or {}


def interiezioni_in_h(regole) -> set[str]:
    """Le interiezioni che finiscono con la h («oh», «ah», «eh»): davanti a
    vocale fanno un bivio con la dialefe come lettura di partenza
    (sezione sinalefe, interiezioni_in_h)."""
    sezione = regole.dati.get("sinalefe", {}).get("interiezioni_in_h", {}) or {}
    return {p.lower() for p in sezione.get("parole", [])}


def _semiconsonante_fra_vocali(corsa: list[tuple[int, str]], k: int, tonica: int | None) -> bool:
    """La i o la u in posizione k della corsa sta fra due vocali e non è
    tonica: è una semiconsonante (gio-ia, a-iu-to; Menichetti, Metrica
    italiana, 1993, pp. 187, 342)."""
    pos, c = corsa[k]
    return 0 < k < len(corsa) - 1 and c in _DEBOLI_SEMPLICI and pos != tonica


def _y_e_j(regole) -> dict | None:
    return (regole.dati.get("nessi_vocalici") or {}).get("y_e_j")


def vocali_finali(parola: str, risultato: RisultatoSillabazione, regole) -> LatoGiuntura:
    """Le vocali della fine della parola che entrano nella giuntura, come le
    conta Menichetti (Metrica italiana, 1993, p. 342), con il loro accento.
    La h finale di «oh», «ah», «eh» non conta (p. 354)."""
    y_e_j = _y_e_j(regole)
    lettere = lettere_lette(parola, y_e_j)
    if lettere.endswith("h") and lettere in interiezioni_in_h(regole):
        lettere = lettere[:-1]
    j = len(lettere)
    while j > 0 and lettere[j - 1] in VOCALI:
        j -= 1
    corsa = [(k, lettere[k]) for k in range(j, len(lettere))]
    prima = lettere[:j]
    tonica = lettera_tonica(parola, risultato, y_e_j=y_e_j)
    rv = _regole_vocali(regole)

    if rv.get("i_u_fra_vocali"):
        # Una semiconsonante fra due vocali separa la giuntura da ciò che
        # la precede: in «gioia» la giuntura vede solo la a finale.
        for k in range(len(corsa) - 2, 0, -1):
            if _semiconsonante_fra_vocali(corsa, k, tonica):
                corsa = corsa[k + 1 :]
                break
    if len(corsa) >= 2:
        pos, c = corsa[0]
        atona = pos != tonica
        # Le regole sulle consonanti che precedono valgono solo se la
        # vocale viene subito dopo di loro (non dopo una semiconsonante).
        dopo_consonanti = pos == j
        dopo_digramma = dopo_consonanti and prima.endswith(tuple(rv.get("i_atona_non_vocale_dopo", [])))
        dopo_qu_gu = dopo_consonanti and prima.endswith(tuple(rv.get("u_non_vocale_dopo", [])))
        dopo_doppia = (
            dopo_consonanti
            and rv.get("i_atona_dopo_consonante_doppia")
            and len(prima) >= 2
            and prima[-1] == prima[-2]
            and prima[-1] not in VOCALI
        )
        davanti_a_tonica = rv.get("semiconsonante_davanti_a_vocale_tonica") and tonica == corsa[1][0]
        if c == "i" and atona and (dopo_digramma or dopo_doppia):
            corsa = corsa[1:]  # faccia, già, figlio, specchio; dubbio, nebbia
        elif c == "u" and dopo_qu_gu:
            corsa = corsa[1:]  # acqua, lingua, qui
        elif c in _DEBOLI_SEMPLICI and atona and davanti_a_tonica:
            corsa = corsa[1:]  # più, può, miei, tuoi
    return _con_accento(parola, risultato, corsa, tonica, regole)


def vocali_iniziali(parola: str, risultato: RisultatoSillabazione, regole) -> LatoGiuntura:
    """Le vocali dell'inizio della parola che entrano nella giuntura, come
    le conta Menichetti (Metrica italiana, 1993, p. 342: «ieri», «uomo»
    cominciano con una vocale sola), con il loro accento. La h di ho, ha,
    hanno non conta."""
    y_e_j = _y_e_j(regole)
    lettere = lettere_lette(parola, y_e_j)
    h_muta = {p.lower() for p in regole.dati.get("sinalefe", {}).get("h_muta_iniziale", [])}
    inizio = 1 if lettere in h_muta and lettere.startswith("h") else 0
    k = inizio
    while k < len(lettere) and lettere[k] in VOCALI:
        k += 1
    corsa = [(i, lettere[i]) for i in range(inizio, k)]
    tonica = lettera_tonica(parola, risultato, y_e_j=y_e_j)
    rv = _regole_vocali(regole)

    if rv.get("i_u_fra_vocali"):
        # In «aiuto» la giuntura vede solo la a iniziale.
        for i in range(1, len(corsa) - 1):
            if _semiconsonante_fra_vocali(corsa, i, tonica):
                corsa = corsa[:i]
                break
    if (
        len(corsa) >= 2
        and corsa[0][1] in _DEBOLI_SEMPLICI
        and corsa[0][0] != tonica
        and tonica == corsa[1][0]
        and rv.get("semiconsonante_davanti_a_vocale_tonica")
    ):
        corsa = corsa[1:]  # ieri, uomo
    return _con_accento(parola, risultato, corsa, tonica, regole)


def _con_accento(
    parola: str, risultato: RisultatoSillabazione, corsa: list[tuple[int, str]], tonica: int | None, regole
) -> LatoGiuntura:
    """Aggiunge a ogni vocale della giuntura il suo accento di frase.

    Le parole dell'indice seguono il loro gruppo: atone senza accento,
    toniche con l'accento sulla vocale tonica, opzionali con «?». Le altre
    parole di una sillaba hanno accento sconosciuto («?»); quelle di più
    sillabe prendono l'accento dei lessici, se c'è."""
    vocali = "".join(c for _, c in corsa)
    classe = classe_accento_frase(parola, regole)
    if classe == ATONA:
        return LatoGiuntura(vocali, tuple(False for _ in corsa))
    if classe == OPZIONALE:
        return LatoGiuntura(vocali, tuple(None for _ in corsa))
    monosillabo = len(risultato.sillabe) == 1
    if classe != TONICA and (tonica is None or monosillabo):
        return LatoGiuntura(vocali, tuple(None for _ in corsa))
    return LatoGiuntura(vocali, tuple(pos == tonica for pos, _ in corsa))



def parola_tronca(parola: str, risultato: RisultatoSillabazione) -> bool:
    """Parola tronca nel senso dei trattati (Menichetti, Metrica italiana,
    pp. 327-328): di più sillabe, con l'accento scritto sull'ultima
    (città, perché). I monosillabi con l'accento scritto (né, già, c'è)
    non lo sono: l'accento grafico è un «tranello» (p. 342)."""
    lettere = parola.lower()
    if not lettere or lettere[-1] not in VOCALI_ACCENTATE:
        return False
    return _tonica_da_accento_scritto(lettere, list(risultato.sillabe)) is not None


def indicazioni_di_dialefe(
    parola_precedente: str,
    risultato_precedente: RisultatoSillabazione,
    parola_seguente: str,
    risultato_seguente: RisultatoSillabazione,
    regole,
) -> list[dict]:
    """Le indicazioni dichiarate (sinalefe, eccezioni_dichiarate) per cui
    in questa giuntura la dialefe è meno rara del solito, nell'ordine del
    file delle regole. Sono annotazioni: non cambiano mai la lettura di
    partenza.

    Le prime tre sono di Menichetti, Prima lezione di metrica, confermate
    il 2026-09-23; le altre due vengono dal cap. 4 di
    Metrica italiana (provvisorie, 2026-10-06). Dal 2026-10-06 le parole
    si riconoscono come in Metrica italiana, cap. 4: le vocali della
    giuntura sono quelle pronunciate (p. 342), i monosillabi con
    l'accento scritto non sono parole tronche, articoli e preposizioni
    non hanno vocale iniziale tonica, e una forma con elisione vale come
    la parola dopo l'apostrofo."""
    eccezioni = regole.dati.get("sinalefe", {}).get("eccezioni_dichiarate", [])
    sinistra = parola_dopo_elisione(parola_precedente)
    destra = parola_dopo_elisione(parola_seguente)
    finali = vocali_finali(parola_precedente, risultato_precedente, regole)
    iniziali = vocali_iniziali(parola_seguente, risultato_seguente, regole)
    trovate = []
    for eccezione in eccezioni:
        tipo = eccezione.get("tipo")
        if tipo == "monosillabo_favorisce_dialefe":
            candidati = {p.lower() for p in eccezione.get("parole", [])}
            vale = sinistra in candidati or destra in candidati
        elif tipo == "dopo_parola_tronca_o_doppia_vocale_finale":
            vale = parola_tronca(parola_precedente, risultato_precedente) or len(finali.vocali) >= 2
        elif tipo == "davanti_a_vocale_iniziale_tonica":
            vale = bool(iniziali.toniche) and iniziali.toniche[0] is True
        elif tipo == "iato_nella_lingua":
            vale = any(
                sinistra == caso.get("parola")
                and (not caso.get("davanti_a") or iniziali.vocali.startswith(tuple(caso["davanti_a"])))
                for caso in eccezione.get("casi", [])
            )
        elif tipo == "davanti_ad_articolo_indeterminativo":
            vale = destra in {p.lower() for p in eccezione.get("parole", [])}
        else:
            vale = False
        if vale:
            trovate.append(eccezione)
    return trovate


def pausa_fra(testo_in_mezzo: str, regole) -> bool:
    """True se fra due parole c'è un segno di interpunzione (sezione
    sinalefe, segni_di_pausa). La pausa sintattica non impedisce la sinalefe
    in italiano (Menichetti, Metrica italiana, 1993, pp. 349, 352)."""
    segni = regole.dati.get("sinalefe", {}).get("segni_di_pausa", []) or []
    return any(segno in testo_in_mezzo for segno in segni)


def _fatta_di_vocali(parola: str, risultato: RisultatoSillabazione, y_e_j: dict | None = None) -> bool:
    """Una parola di una sillaba fatta solo di vocali (e, è, a, o, io), o
    di vocali e h (ha, ho, oh): fra due giunture forma una catena."""
    lettere = lettere_lette(parola, y_e_j)
    return (
        len(risultato.sillabe) == 1
        and any(c in VOCALI for c in lettere)
        and all(c in VOCALI or c == "h" for c in lettere)
    )


def catene(parole: list[str], risultati: list[RisultatoSillabazione], giunture: list[int], regole=None) -> dict[int, int]:
    """Le giunture che fanno parte di una catena, con il numero della
    catena. Una giuntura è indicata con l'indice della parola che la
    precede (i = giuntura fra la parola i e la i + 1). Due giunture di
    seguito sono nella stessa catena se la parola che le separa è una
    sillaba di sole vocali; il numero della catena è l'indice della prima
    di queste parole. Menichetti, Metrica italiana, 1993, p. 358: in una
    catena «quel che conta è che si occupano due sedi anziché una»."""
    y_e_j = _y_e_j(regole) if regole is not None else None
    presenti = set(giunture)
    numeri: dict[int, int] = {}
    for i in sorted(presenti):
        mezzo = i + 1
        if i + 1 in presenti and _fatta_di_vocali(parole[mezzo], risultati[mezzo], y_e_j):
            numero = numeri.get(i, mezzo)
            numeri[i] = numero
            numeri[i + 1] = numero
    return numeri


# Tipo della giuntura dopo «gli» e «ci» davanti a vocale, che non è una
# vera giuntura (Metrica italiana, pp. 316-317; vocali_in_giuntura).
TIPO_I_GRAFICA = "i grafica"


def _base(vocale: str) -> str:
    return unicodedata.normalize("NFD", vocale)[0]


def giuntura(
    parola_precedente: str,
    risultato_precedente: RisultatoSillabazione,
    parola_seguente: str,
    risultato_seguente: RisultatoSillabazione,
    testo_in_mezzo: str,
    catena: int | None,
    indicazioni: list[dict],
    regole,
) -> Giuntura:
    """I dati della giuntura fra due parole: tipo, pausa, catena, costo
    della dialefe e fattori (proposte B1 e C1 del quadro su Menichetti,
    cap. 4). Il costo segue la scala della sezione costi_di_giuntura;
    senza quella sezione nel file delle regole costo e fattori restano
    vuoti: il programma non li inventa."""
    pausa = pausa_fra(testo_in_mezzo, regole)
    i_grafica = _regole_vocali(regole).get("i_solo_grafica_davanti_a_vocale") or []
    if parola_precedente.lower() in {p.lower() for p in i_grafica}:
        # «gli occhi», «ci allegrammo»: non è una vera giuntura (pp.
        # 316-317), quindi non ha un tipo della griglia né un costo.
        return Giuntura(tipo=TIPO_I_GRAFICA, pausa=pausa, catena=catena, costo=None, fattori=())
    finali = vocali_finali(parola_precedente, risultato_precedente, regole)
    iniziali = vocali_iniziali(parola_seguente, risultato_seguente, regole)
    tipo = f"{finali.etichetta()} {iniziali.etichetta()}"
    costi = regole.dati.get("costi_di_giuntura") or {}
    gradi = {unicodedata.normalize("NFC", k): v for k, v in (costi.get("gradi") or {}).items()}
    costo = gradi.get(unicodedata.normalize("NFC", tipo))
    if not costi:
        return Giuntura(tipo=tipo, pausa=pausa, catena=catena, costo=None, fattori=())

    tipi_indicazioni = {i.get("tipo") for i in indicazioni}
    sinistra = parola_dopo_elisione(parola_precedente)
    fattori = []
    for fattore in costi.get("fattori", []) or []:
        nome = fattore.get("tipo")
        if nome == "pausa_dopo_vocale_tonica":
            vale = pausa and any(t is True for t in finali.toniche)
        elif nome in ("iato_nella_lingua", "davanti_ad_articolo_indeterminativo"):
            # Le stesse parole delle indicazioni omonime.
            vale = nome in tipi_indicazioni
        elif nome == "elisione_possibile":
            vale = sinistra in {p.lower() for p in fattore.get("parole", [])} and finali.toniche[-1:] != (True,)
        elif nome == "aferesi_possibile":
            # Una i atona iniziale seguita da consonante: «imposto», «il».
            lettere = parola_seguente.lower()
            vale = (
                iniziali.vocali[:1] == "i"
                and iniziali.toniche[:1] == (False,)
                and lettere.startswith("i")
                and len(lettere) > 1
                and lettere[1] not in VOCALI
            )
        elif nome == "vocali_uguali_atone":
            vale = (
                not pausa
                and bool(finali.vocali)
                and bool(iniziali.vocali)
                and _base(finali.vocali[-1]) == _base(iniziali.vocali[0])
                and finali.toniche[-1] is False
                and iniziali.toniche[0] is False
            )
        else:
            vale = False
        if vale:
            fattori.append((nome, int(fattore.get("peso", 0))))
    return Giuntura(tipo=tipo, pausa=pausa, catena=catena, costo=costo, fattori=tuple(fattori))
