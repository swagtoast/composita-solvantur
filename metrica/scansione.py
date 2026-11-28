"""Conteggio delle posizioni metriche di un verso.

Applica sillaba() parola per parola, poi la sinalefe fra parole (di default
sempre, se fonicamente possibile — con Bivio associato, mai scelta senza
lasciare traccia dell'alternativa). Le elisioni ortografiche già segnate
(apostrofo) sono interne alla parola tokenizzata: non generano un bivio di
sinalefe.

Nota per chi non programma: qui si prende un verso intero (una riga di
poesia) e si calcola quante "posizioni metriche" contiene davvero — cioè
quante sillabe si contano ai fini del metro, tenendo conto che due vocali a
cavallo tra una parola e la successiva si fondono spesso in una sola
posizione (la sinalefe). Da questo numero si ricava anche il nome
tradizionale del verso (es. "endecasillabo").
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from metrica.giunture import catene, giuntura, indicazioni_di_dialefe, interiezioni_in_h
from metrica.lettura import parti_in_sospeso, testo_da_leggere
from metrica.sillabazione import (
    VOCALI,
    VOCALI_ACCENTATE,
    Bivio,
    RisultatoSillabazione,
    _tonica_da_accento_scritto,
    lettere_lette,
    sillaba,
)

# Espressione che riconosce una "parola" del verso: lettere (comprese tutte
# le vocali accentate o segnate che il sillabatore conosce, e le consonanti
# ñ e ç delle parole straniere) eventualmente unite da un apostrofo
# interno, come in "dell'anima" (l'apostrofo qui segna un'elisione già
# scritta dall'autore, non viene toccato da questo modulo). Le vocali
# vengono dallo stesso elenco del sillabatore: una lettera che il
# sillabatore conta come vocale non può spezzare la parola («fólgore»).
_VOCALI_SEGNATE = "".join(sorted(c for c in VOCALI if c not in "aeiou"))
_LETTERE = "A-Za-z" + _VOCALI_SEGNATE + _VOCALI_SEGNATE.upper() + "ñÑçÇ"
_PATTERN_PAROLA = re.compile(rf"[{_LETTERE}]+(?:'[{_LETTERE}]+)*")
# Lettere di altri alfabeti (greco, cirillico, ebraico...), che il
# sillabatore non conosce: dal 2026-10-28 la parola che le contiene è in
# sospeso, invece di sparire dal verso senza avviso (limite L5).
_PAROLA_DI_ALTRO_ALFABETO = re.compile(rf"(?:(?![{_LETTERE}])[^\W\d_])+")

# Le vocali finali con l'accento scritto (es. "città", "perché", o "cosí"
# nelle edizioni che usano l'acuto) segnalano in modo inequivocabile un
# verso tronco: l'ultima sillaba della parola è anche quella tonica.
_ACCENTI_GRAFICI_TRONCHI = VOCALI_ACCENTATE

# Nome tradizionale del verso in base al numero di sillabe "tradizionali"
# (cioè già corretto per tronco/sdrucciolo, vedi denominazione_tradizionale
# più sotto). Il numero 11 dà "endecasillabo", 7 "settenario", eccetera.
_TABELLA_DENOMINAZIONI = {
    1: "monosillabo",
    2: "bisillabo",
    3: "trisillabo",
    4: "quaternario",
    5: "quinario",
    6: "senario",
    7: "settenario",
    8: "ottonario",
    9: "novenario",
    10: "decasillabo",
    11: "endecasillabo",
    12: "dodecasillabo",
    13: "tredecasillabo",
    14: "quattordecasillabo",
}

# Rispecchia regole/scansione.yaml, denominazione_tradizionale: la
# correzione fra posizioni effettive e nome tradizionale non dipende dal
# testo del verso, quindi è riportata qui in forma fissa (terminologia,
# non una scelta metricologica).
#
# In parole semplici: un verso "tronco" (che finisce con una parola
# accentata sull'ultima sillaba, es. "città") si conta come se avesse una
# sillaba in più di quelle effettivamente pronunciate, per tradizione
# metrica; uno "sdrucciolo" (accentato sulla terzultima, es. "ràpido") si
# conta come se ne avesse una in meno; uno "piano" (il caso più comune,
# accento sulla penultima) non si corregge affatto; il "bisdrucciolo"
# (quartultima, «àbitano») si conta con due sillabe in meno e il
# "trisdrucciolo" (quintultima, «fàbbricamelo») con tre in meno
# (Menichetti, Metrica italiana, 1993, pp. 93-105).
_CORREZIONE_CLAUSOLA = {
    "tronca": 1,
    "sdrucciola": -1,
    "piana": 0,
    "bisdrucciola": -2,
    "trisdrucciola": -3,
}

# Nome della clausola secondo quante sillabe seguono la tonica nell'ultima
# parola: nessuna, una, due, tre, quattro. Parole con l'accento ancora più
# indietro l'italiano non ne ha.
_CLAUSOLA_PER_DISTANZA = ("tronca", "piana", "sdrucciola", "bisdrucciola", "trisdrucciola")


@dataclass(frozen=True)
class RisultatoScansione:
    """Il risultato completo dell'analisi di un verso.

    - verso: il testo originale, invariato.
    - posizioni_effettive: quante posizioni metriche si contano davvero
      (dopo aver applicato la sinalefe fra le parole).
    - clausola: come finisce il verso quanto ad accento — "piana",
      "tronca", "sdrucciola", "bisdrucciola" o "trisdrucciola" (vedi
      sopra).
    - clausola_verificata: True solo se questa informazione è certa
      (accento scritto esplicitamente, o parola nota da un lessico curato
      a mano); False se è stata solo assunta per mancanza di meglio.
    - denominazione: il nome tradizionale del verso (es. "endecasillabo").
    - bivi: i punti in cui la lettura non era univoca (vedi Bivio in
      metrica/sillabazione.py), sia dentro le parole sia fra una parola e
      l'altra, ciascuno con la posizione del verso in cui cade e le
      parole coinvolte.
    - regole_hash / lessico_hash: un codice che identifica esattamente la
      versione dei file di regole e di lessico usati per produrre questo
      risultato, così il risultato resta sempre riproducibile e
      controllabile (vedi metrica/regole.py).
    - clausola_fonte: dal 2026-10-08, da dove viene l'accento dell'ultima
      parola: "grafico" (accento scritto), "monosillabo_in_coda" (regola
      del 2026-09-28), oppure il livello di lessico che l'ha dato
      ("verificato", "phonitalia", "desinenza", "stimato"); None se non
      si sa e la clausola piana è solo presunta. Vedi avviso_clausola.
    - impronte: l'impronta SHA-256 di ogni file di regole e lessico usato
      nell'analisi, nell'ordine `(nome, codice)`.
    - in_sospeso: le parti del verso prive di sillabazione deterministica
      verso che non si sanno sillabare (sigle, abbreviazioni, simboli,
      numeri che non si leggono, onomatopee), nell'ordine del verso. Non
      contano zero sillabe ma «? sillabe»: posizioni_effettive conta solo
      le altre parole, il totale è «N + ?» (posizioni_in_testo) e la
      denominazione è «da stabilire». Il conteggio lo proporrà il
      reticolo, guardando il resto della poesia o della raccolta.
    """

    verso: str
    posizioni_effettive: int
    clausola: str
    clausola_verificata: bool
    denominazione: str
    bivi: tuple[Bivio, ...]
    regole_hash: str
    lessico_hash: str
    impronte: tuple[tuple[str, str], ...] = ()
    clausola_fonte: str | None = None
    in_sospeso: tuple[str, ...] = ()


# Segno davanti a una parola in sospeso nell'elenco di tokenizza(): «?D.C.»
# è la sigla «D.C.», priva di sillabazione certa finché non viene sciolta.
# Nessuna parola vera comincia con «?».
SOSPESO = "?"

# Nome del verso, e della clausola, quando non si possono stabilire.
DA_STABILIRE = "da stabilire"

# Apostrofi: una parola senza vocali vicina a uno di questi è un'elisione
# («'l», «d'», «‘n»), che non forma sillaba, e non una parola in sospeso.
_APOSTROFI = "'‘’"


def in_sospeso(parola: str) -> bool:
    """Dice se una parola di tokenizza() è in sospeso (vedi SOSPESO)."""
    return parola.startswith(SOSPESO)


def posizioni_in_testo(risultato: RisultatoScansione) -> str:
    """Le posizioni del verso come si scrivono a schermo: «11», oppure
    «5 + ?» se ci sono parole in sospeso."""
    n = str(risultato.posizioni_effettive)
    return n + " + ?" if risultato.in_sospeso else n


def _parole_con_intervalli(verso: str) -> tuple[str, list[tuple[str, int, int]]]:
    """Il testo letto e le sue parole, ciascuna con inizio e fine nel
    testo. Le parti in sospeso (metrica/lettura.py) e le parole senza
    vocali che non sono elisioni portano il segno SOSPESO davanti."""
    normalizzato = testo_da_leggere(verso).replace("’", "'")
    sospese = parti_in_sospeso(normalizzato)
    parole = [(SOSPESO + normalizzato[a:b], a, b) for a, b in sospese]
    for m in _PAROLA_DI_ALTRO_ALFABETO.finditer(normalizzato):
        if not any(a <= m.start() < b for a, b in sospese):
            sospese.append((m.start(), m.end()))
            parole.append((SOSPESO + m.group(), m.start(), m.end()))
    for m in _PATTERN_PAROLA.finditer(normalizzato):
        if any(a <= m.start() < b for a, b in sospese):
            continue
        parola = m.group()
        if not any(c.lower() in VOCALI for c in parola):
            prima = normalizzato[m.start() - 1] if m.start() > 0 else ""
            dopo = normalizzato[m.end()] if m.end() < len(normalizzato) else ""
            elisione = any(c in _APOSTROFI for c in prima + parola + dopo)
            if not elisione:
                # Abbreviazione, sigla, simbolo o onomatopea: in sospeso.
                parola = SOSPESO + parola
        parole.append((parola, m.start(), m.end()))
    return normalizzato, sorted(parole, key=lambda p: p[1])


def tokenizza(verso: str) -> list[str]:
    """Spezza il testo di un verso nell'elenco delle sue singole parole,
    normalizzando l'apostrofo tipografico (’) in quello semplice ('). Dal
    2026-10-07 le cifre si leggono in parole e le lettere isolate col loro
    nome (metrica/lettura.py): «93» è la parola «novantatré». Dal
    2026-10-09 le parti che non si sanno sillabare sono nell'elenco col
    segno SOSPESO davanti («?D.C.», «?90%»): vedi in_sospeso()."""
    return [p for p, _, _ in _parole_con_intervalli(verso)[1]]


def testi_fra_parole(verso: str) -> list[str]:
    """Il testo che separa ogni parola dalla seguente (spazi e
    interpunzione), uno per ogni coppia di parole di tokenizza()."""
    normalizzato, trovate = _parole_con_intervalli(verso)
    return [normalizzato[a[2] : b[1]] for a, b in zip(trovate, trovate[1:])]


def monosillabi_in_coda_tonici(regole) -> bool:
    """Dice se le regole caricate contengono la regola del 2026-09-28 sui
    monosillabi in coda di verso (sezione monosillabi_in_coda_di_verso di
    regole/scansione.yaml). Senza la sezione il comportamento resta quello
    di prima del 2026-10-05."""
    return bool(regole.dati.get("monosillabi_in_coda_di_verso", {}).get("tonici"))


def denominazione_tradizionale(n_posizioni_effettive: int, clausola: str) -> str:
    """Dato il numero di posizioni effettive e il tipo di clausola
    (piana/tronca/sdrucciola/bisdrucciola/trisdrucciola), restituisce il
    nome tradizionale del verso (es. "endecasillabo"), applicando la
    correzione di +1/0/-1/-2/-3 spiegata sopra prima di cercare il nome
    nella tabella."""
    correzione = _CORREZIONE_CLAUSOLA.get(clausola, 0)
    n_tradizionale = n_posizioni_effettive + correzione
    return _TABELLA_DENOMINAZIONI.get(n_tradizionale, f"{n_tradizionale}-sillabo")


def _determina_clausola(parola: str, risultato: "RisultatoSillabazione | None") -> tuple[str, bool]:
    """Stabilisce come finisce il verso quanto ad accento, guardando solo
    l'ultima parola, e se questa informazione è certa oppure solo assunta.

    Ordine di ricerca, dal più al meno affidabile:
    1. Se l'ultima lettera della parola porta un accento scritto (es.
       "città", "perché"), il verso è tronco, ed è un fatto certo.
    2. Altrimenti, se si conosce (da un lessico o da una regola) su quale
       sillaba cade l'accento della parola, si calcola la distanza di
       quella sillaba dalla fine: zero significa tronco, uno piano, due
       sdrucciolo, tre bisdrucciolo, quattro trisdrucciolo. È "certo"
       (verificata=True) solo se la fonte era il livello più affidabile
       (lessico verificato a mano), non se veniva da una desinenza o da una
       stima automatica.
    3. Se non si sa proprio nulla, si assume "piana" (il caso più comune in
       italiano) ma segnalando esplicitamente che non è verificato.
    """
    if not parola or risultato is None:
        return "piana", False

    parola_lower = parola.lower()
    if parola_lower[-1] in _ACCENTI_GRAFICI_TRONCHI:
        return "tronca", True

    if risultato.accento_lessicale is not None:
        n_sillabe = len(risultato.sillabe)
        distanza_da_fine = n_sillabe - 1 - risultato.accento_lessicale
        # "clausola verificata" resta vera solo per il livello più alto di
        # affidabilità (grafico o lessico curato a mano): una desinenza o una
        # stima non bastano a certificare la denominazione tradizionale.
        verificata = risultato.fonte_accento == "verificato"
        if distanza_da_fine >= 0:
            indice = min(distanza_da_fine, len(_CLAUSOLA_PER_DISTANZA) - 1)
            return _CLAUSOLA_PER_DISTANZA[indice], verificata

    # Nessuna marcatura grafica né accento noto ad alcun livello: si assume
    # la lettura statisticamente dominante in italiano (piana), senza
    # certificarla.
    return "piana", False


def _fonte_della_clausola(parola: str, risultato: "RisultatoSillabazione | None") -> str | None:
    """Da dove viene la clausola trovata da _determina_clausola, con lo
    stesso ordine di ricerca: None se la clausola piana è presunta."""
    if not parola or risultato is None:
        return None
    parola_lower = parola.lower()
    if parola_lower[-1] in _ACCENTI_GRAFICI_TRONCHI:
        return "grafico"
    if _tonica_da_accento_scritto(parola_lower, list(risultato.sillabe)) is not None:
        return "grafico"
    if risultato.accento_lessicale is not None and risultato.accento_lessicale < len(risultato.sillabe):
        return risultato.fonte_accento
    return None


# Le fonti della clausola che meritano un avviso esplicito: l'avviso compare
# solo quando l'accento finale è stimato automaticamente da espeak-ng o
# ignoto («clausola presunta»). I lessici (verificato, PhonItalia) e le
# desinenze di Canepari non producono avviso.
_AVVISI_CLAUSOLA = {"stimato": "clausola stimata da espeak-ng", None: "clausola presunta"}


def avviso_clausola(risultato: RisultatoScansione) -> str | None:
    """L'avviso da mostrare accanto al nome del verso, o None se non
    serve: «clausola stimata da espeak-ng» o «clausola presunta» (accento
    finale ignoto, verso piano per difetto). Nessun avviso se la clausola
    è da stabilire perché il verso finisce con una parola in sospeso: lì
    manca il conteggio intero, non solo l'accento."""
    if risultato.clausola == DA_STABILIRE:
        return None
    return _AVVISI_CLAUSOLA.get(risultato.clausola_fonte)


def clausola(
    ultima_parola: str, lessico_accenti, desinenze=None, lessico_stimato=None, lessico_phonitalia=None
) -> tuple[str, bool]:
    """Come _determina_clausola, ma parte direttamente dal testo
    dell'ultima parola del verso invece che da un risultato di
    sillabazione già calcolato: la sillaba internamente e poi applica la
    stessa logica."""
    risultato = (
        sillaba(ultima_parola, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia=lessico_phonitalia)
        if ultima_parola
        else None
    )
    return _determina_clausola(ultima_parola, risultato)


def indici_giunture(parole: list[str], regole) -> list[int]:
    """Le giunture fra le parole di un verso, ciascuna indicata con
    l'indice della parola che la precede (i = giuntura fra la parola i e
    la i + 1), nell'ordine del verso: la parola precedente finisce con una
    vocale e la seguente comincia con una vocale.

    - Le forme di "avere" con la "h" iniziale solo grafica (ho, ha,
      hanno...), dichiarate in regole/scansione.yaml, contano come parole
      che iniziano per vocale, perché la "h" non si pronuncia.
    - Le interiezioni come «oh», «ah», «eh» finiscono con la h scritta, ma
      davanti a vocale fanno giuntura, con la dialefe come lettura di
      partenza (sezione sinalefe, interiezioni_in_h; Menichetti, p. 354).
    """
    h_muta = {p.lower() for p in regole.dati.get("sinalefe", {}).get("h_muta_iniziale", [])}
    interiezioni = interiezioni_in_h(regole)
    y_e_j = (regole.dati.get("nessi_vocalici") or {}).get("y_e_j")
    giunture = []
    for i in range(len(parole) - 1):
        if in_sospeso(parole[i]) or in_sospeso(parole[i + 1]):
            # Accanto a una parola che non si sa leggere non si sa se le
            # vocali si toccano: nessuna giuntura (2026-10-09).
            continue
        # §D.23: la y e la j che valgono una i contano come vocali.
        prima = lettere_lette(parole[i], y_e_j)
        dopo = lettere_lette(parole[i + 1], y_e_j)
        fine_vocale = prima[-1] in VOCALI or prima in interiezioni
        inizio_vocale = dopo[0] in VOCALI or dopo in h_muta
        if fine_vocale and inizio_vocale:
            giunture.append(i)
    return giunture


def _con_posizione_metrica(bivi: list[Bivio]) -> list[Bivio]:
    """Aggiunge a ogni bivio la posizione metrica del verso in cui cade,
    contata da 1 nella lettura di partenza.

    L'indice interno di un bivio (`posizione`) conta da 0 le sillabe di
    tutte le parole, prima delle sinalefi. Ogni sinalefe di partenza che
    lo precede fonde due sillabe in una posizione, e lo fa quindi
    arretrare di uno: la posizione del verso è l'indice, più uno, meno le
    sinalefi di partenza che vengono prima. Una sinalefe in i unisce la
    sillaba i con la i + 1, che prende la stessa posizione: così le
    giunture di una catena («schiena^ e^ il») cadono nella stessa
    posizione. Dopo «oh», «ah», «eh» la lettura di partenza è la dialefe,
    che non fonde nulla.
    """
    sinalefi = [b.posizione for b in bivi if b.tipo == "sinalefe_dialefe" and b.letture[0] == "sinalefe"]
    return [
        replace(b, posizione_metrica=b.posizione + 1 - sum(1 for s in sinalefi if s < b.posizione))
        for b in bivi
    ]


def posizioni(
    verso: str, regole, lessico_accenti, desinenze=None, lessico_stimato=None, lessico_phonitalia=None
) -> RisultatoScansione:
    """Analizza un verso intero e restituisce il risultato completo della
    scansione (vedi RisultatoScansione).

    Procedimento, passo per passo:
    1. Il verso viene spezzato in parole, e ciascuna parola viene sillabata
       separatamente (usando sillaba(), che sa anche recuperare l'accento
       tonico dai vari livelli di lessico disponibili).
    2. Si somma il numero di sillabe di tutte le parole: è un conteggio
       "meccanico", prima di applicare la sinalefe fra le parole.
    3. Si scorre ogni confine fra una parola e la successiva: se la parola
       precedente finisce per vocale e quella successiva inizia per
       vocale, si applica la sinalefe (le due vocali si contano come
       un'unica posizione) e si registra comunque un Bivio, perché in
       teoria potrebbe non essere la lettura giusta in quel punto preciso
       (dialefe) — per ora però il sistema applica sempre la sinalefe di
       default, come richiesto dal protocollo del progetto. Unica
       eccezione dichiarata: dopo «oh», «ah», «eh» la lettura di partenza
       è la dialefe e la sinalefe è l'alternativa (sezione sinalefe,
       interiezioni_in_h, dal 2026-10-06). Ogni bivio fra due parole porta
       anche i dati della giuntura (tipo, pausa, catena, costo: vedi
       metrica/giunture.py).
    4. Si sottrae al conteggio meccanico il numero di sinalefe applicate:
       il risultato sono le "posizioni effettive" del verso. Ogni bivio
       riceve la posizione del verso in cui cade, contata da 1 come le
       posizioni effettive (vedi _con_posizione_metrica).
    5. Si guarda l'ultima parola per stabilire la clausola (piana, tronca,
       sdrucciola, bisdrucciola o trisdrucciola) e da lì il nome
       tradizionale del verso. Se l'ultima
       parola è un monosillabo, il verso è tronco (regola del 2026-09-28,
       sezione monosillabi_in_coda_di_verso di regole/scansione.yaml).
    """
    # Regola confermata il 2026-09-23, da Menichetti: se le
    # regole caricate contengono la sezione delle desinenze dotte, la si
    # applica; altrimenti il comportamento resta quello originale (nessuna
    # lista -> nessun effetto, utile anche nei test con regole minime).
    cultismi_forza_iato = regole.dati.get("sineresi_dieresi_menichetti", {}).get(
        "desinenze_dotte_forza_iato"
    )

    # Letture alternative dei nessi di due vocali (Menichetti, cap. 3;
    # provvisorie dal 2026-10-07): alcune cambiano nell'ultima parola.
    nessi_vocalici = regole.dati.get("nessi_vocalici")

    normalizzato, intervalli_parole = _parole_con_intervalli(verso)
    parole = [p for p, _, _ in intervalli_parole]
    risultati_parole = sillaba_parole(
        parole, lessico_accenti, desinenze, lessico_stimato, cultismi_forza_iato, lessico_phonitalia, nessi_vocalici
    )
    battute = _battute_senza_vocali(nessi_vocalici)
    sospese = tuple(
        p.removeprefix(SOSPESO) for p in parole if in_sospeso(p) and p.removeprefix(SOSPESO).lower() not in battute
    )

    # Numero di sillabe se si contassero tutte le parole per conto proprio,
    # senza ancora considerare le fusioni fra una parola e l'altra.
    conteggio_meccanico = sum(len(r.sillabe) for r in risultati_parole)

    # Si raccolgono anche i bivi già trovati dentro le singole parole
    # (sineresi/dieresi), spostando il loro indice in modo che sia
    # relativo all'intero verso e non alla singola parola.
    bivi: list[Bivio] = []
    offset = 0
    for parola, r in zip(parole, risultati_parole):
        for b in r.bivi:
            bivi.append(replace(b, posizione=offset + b.posizione, parole=(parola,)))
        offset += len(r.sillabe)

    # Si cercano i confini fra parole in cui si può applicare la sinalefe.
    # Ogni volta che la sinalefe è la lettura di partenza, due sillabe
    # diventano una sola posizione metrica, quindi si conta una "riduzione".
    # Prima si trovano le giunture (vedi indici_giunture), poi per
    # ciascuna si annota il bivio.
    interiezioni = interiezioni_in_h(regole)
    fine_sillabe = []
    totale = 0
    for r in risultati_parole:
        totale += len(r.sillabe)
        fine_sillabe.append(totale)
    giunture_del_verso = indici_giunture(parole, regole)
    numeri_catena = catene(parole, risultati_parole, giunture_del_verso, regole)
    testi_in_mezzo = testi_fra_parole(verso)

    riduzioni = 0
    for i in giunture_del_verso:
        indicazioni = indicazioni_di_dialefe(
            parole[i], risultati_parole[i], parole[i + 1], risultati_parole[i + 1], regole
        )
        dati_giuntura = giuntura(
            parole[i],
            risultati_parole[i],
            parole[i + 1],
            risultati_parole[i + 1],
            testi_in_mezzo[i],
            numeri_catena.get(i),
            indicazioni,
            regole,
        )
        fine_seconda = intervalli_parole[i + 1][2]
        regola_lettera_puntata = (regole.dati.get("sinalefe") or {}).get("lettera_maiuscola_puntata")
        seconda_lettera_puntata = (
            bool(regola_lettera_puntata)
            and len(parole[i + 1]) == 1
            and parole[i + 1].isupper()
            and normalizzato[fine_seconda : fine_seconda + 1] == "."
        )
        if parole[i].lower() in interiezioni:
            # Dialefe di partenza: nessuna riduzione. La sinalefe è
            # l'alternativa, che toglierebbe una posizione.
            letture = ("dialefe", "sinalefe")
            motivo = regole.dati["sinalefe"]["interiezioni_in_h"].get("motivo")
        elif seconda_lettera_puntata:
            # Lettera alfabetica maiuscola puntata isolata (es. «26 A.» in
            # Palazzeschi, La passeggiata, v. 36): vale come nome autonomo e
            # tonico della lettera (Serianni, Grammatica italiana, 1988, cap. I,
            # § 9; Menichetti, Metrica italiana, 1993, p. 353), con dialefe di
            # partenza e sinalefe come alternativa nel reticolo.
            letture = ("dialefe", "sinalefe")
            motivo = (
                regola_lettera_puntata.get("motivo")
                if isinstance(regola_lettera_puntata, dict)
                else None
            )
        else:
            # La sinalefe resta applicata di default: il "motivo" è
            # un'annotazione prosodica e non altera il conteggio di partenza.
            letture = ("sinalefe", "dialefe")
            motivo = indicazioni[0].get("motivo") if indicazioni else None
            riduzioni += 1
        bivi.append(
            Bivio(
                tipo="sinalefe_dialefe",
                posizione=fine_sillabe[i] - 1,
                letture=letture,
                motivo=motivo,
                giuntura=dati_giuntura,
                parole=(parole[i], parole[i + 1]),
            )
        )

    posizioni_effettive = conteggio_meccanico - riduzioni
    bivi = _con_posizione_metrica(bivi)

    nome_clausola, verificata, fonte_clausola = clausola_del_verso(parole, risultati_parole, regole)

    # Con una parola in sospeso il numero delle posizioni non è completo,
    # e quindi nemmeno il nome del verso.
    denominazione = DA_STABILIRE if sospese else denominazione_tradizionale(posizioni_effettive, nome_clausola)

    return RisultatoScansione(
        verso=verso,
        posizioni_effettive=posizioni_effettive,
        clausola=nome_clausola,
        clausola_verificata=verificata,
        clausola_fonte=fonte_clausola,
        denominazione=denominazione,
        bivi=tuple(bivi),
        regole_hash=regole.hash,
        lessico_hash=lessico_accenti.hash,
        impronte=impronte(regole, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia),
        in_sospeso=sospese,
    )


def clausola_del_verso(parole, risultati_parole, regole) -> tuple[str, bool, str | None]:
    """La clausola del verso dalla sua ultima parola: (nome, verificata,
    fonte), come in RisultatoScansione. Viene riusata anche dal reticolo
    (metrica/reticolo.py) per ricalcolare la clausola nelle letture
    alternative."""
    if parole and in_sospeso(parole[-1]):
        # Il verso finisce con una parola in sospeso: non si sa come finisce.
        nome_clausola, verificata, fonte_clausola = DA_STABILIRE, False, None
    elif risultati_parole:
        nome_clausola, verificata = _determina_clausola(parole[-1], risultati_parole[-1])
        fonte_clausola = _fonte_della_clausola(parole[-1], risultati_parole[-1])
        if monosillabi_in_coda_tonici(regole) and len(risultati_parole[-1].sillabe) == 1:
            # Menichetti, Metrica italiana, 1993, pp. 102-104: il monosillabo
            # in coda di verso, tonico o atono, porta l'accento, quindi il
            # verso è tronco.
            nome_clausola, verificata = "tronca", True
            fonte_clausola = "monosillabo_in_coda"
        elif risultati_parole[-1].iato_in_fine_di_verso and risultati_parole[-1].fonte_accento is None:
            # Menichetti, Metrica italiana, 1993, pp. 270-296: un monosillabo
            # di due vocali diviso in fine di verso («ma-i», «vi-a») è piano.
            verificata = True
            fonte_clausola = "nesso_in_fine_di_verso"
    else:
        # Verso vuoto (nessuna parola riconosciuta): caso limite, si
        # restituisce comunque un risultato coerente invece di un errore.
        nome_clausola, verificata = "piana", False
        fonte_clausola = None

    return nome_clausola, verificata, fonte_clausola


def _battute_senza_vocali(nessi_vocalici) -> frozenset[str]:
    """Onomatopee senza vocali che valgono una battuta ciascuna («Zz... Zz...»
    vale due battute; Menichetti, Metrica italiana, 1993, p. 151; sezione
    nessi_vocalici, battute_senza_vocali). Escono dal sospeso e contano una
    posizione."""
    return frozenset(p.lower() for p in ((nessi_vocalici or {}).get("battute_senza_vocali") or {}).get("parole", []))


def sillaba_parole(
    parole,
    lessico_accenti,
    desinenze=None,
    lessico_stimato=None,
    cultismi_forza_iato=None,
    lessico_phonitalia=None,
    nessi_vocalici=None,
) -> list[RisultatoSillabazione]:
    """Sillaba le parole di un verso (tokenizza), con le stesse regole in
    posizioni() e in metrica/accento.py, così che i due contino le stesse
    sillabe. Una parola in sospeso non ha sillabe: non le si contano, e
    il segno «+ ?» ricorda che mancano (2026-10-09)."""
    battute = _battute_senza_vocali(nessi_vocalici)
    return [
        RisultatoSillabazione(sillabe=(p.removeprefix(SOSPESO),), accento_lessicale=0, bivi=())
        if in_sospeso(p) and p.removeprefix(SOSPESO).lower() in battute
        else RisultatoSillabazione(sillabe=(), accento_lessicale=None, bivi=())
        if in_sospeso(p)
        else sillaba(
            p,
            lessico_accenti,
            desinenze,
            lessico_stimato,
            cultismi_forza_iato,
            lessico_phonitalia,
            nessi_vocalici=nessi_vocalici,
            in_fine_di_verso=k == len(parole) - 1,
        )
        for k, p in enumerate(parole)
    ]


def impronte(regole, lessico_accenti, desinenze=None, lessico_stimato=None, lessico_phonitalia=None):
    """Il codice di ogni file di regole e di lessico usato, con il suo
    nome; un livello non usato non c'è. Un livello costruito in memoria
    (nei test) non ha un file, e quindi nemmeno un codice."""
    file = (
        ("regole", regole),
        ("lessico_verificato", lessico_accenti),
        ("desinenze", desinenze),
        ("lessico_stimato", lessico_stimato),
        ("lessico_phonitalia", lessico_phonitalia),
    )
    return tuple((nome, getattr(f, "hash", "senza file")) for nome, f in file if f is not None)
