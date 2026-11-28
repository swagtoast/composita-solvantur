"""Sillabazione metrica per nuclei vocalici (distinta dalla sillabazione tipografica).

Divide una parola secondo i suoi nuclei vocalici (Menichetti, Metrica italiana,
1993, cap. 3, pp. 185-318), senza ricorrere a dizionari di sillabazione
tipografica. Dove un nesso vocalico è prosodicamente ancipite fra dittongo
(sineresi) e iato (dieresi) e non interviene un segno diacritico d'autore, la
funzione non sceglie in silenzio: registra un `Bivio` esplicito e adotta la
lettura di partenza dichiarata nelle regole.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, replace

# Le vocali italiane si dividono in due famiglie ai fini della sillabazione:
# - "forti" (a, e, o): quando due vocali forti sono vicine restano sempre
#   sillabe separate (es. "po-e-ta").
# - "deboli" (i, u): quando due vocali deboli sono vicine si fondono sempre
#   in un'unica sillaba, cioè un dittongo (es. "più", "lui": una sola
#   sillaba).
# Una vocale forte accanto a una debole (es. "piede", "buono") è il caso
# ambiguo: a seconda della parola può essere dittongo (una sillaba) o iato
# (due sillabe), e non sempre c'è un modo automatico per saperlo — vedi la
# spiegazione di "Bivio" più sotto.
#
# Una vocale con l'accento scritto, grave o acuto (à, á, è, é...), resta
# nella sua famiglia, e in più dice che la sua è la sillaba tonica della
# parola (vedi `_tonica_da_accento_scritto`). Altri segni sopra la vocale
# non dicono nulla sull'accento, e la vocale vale come quella semplice: il
# circonflesso segna una contrazione (augurî = augurii) o, nelle parole
# dialettali e straniere, un timbro (rôco, Châtelet); la lineetta segna la
# lunghezza nelle trascrizioni (vīna).
VOCALI_ACCENTATE = set("àáèéìíòóùú")
VOCALI_FORTI = set("aeo" "àáèéòó" "âêô" "āēō")
VOCALI_DEBOLI = set("iu" "ìíùú" "îû" "īū")
# La dieresi grafica (i due puntini, es. "coï") è un segno che l'autore
# scrive apposta per dire "qui le due vocali vanno lette separate, come
# iato": quando compare, toglie ogni ambiguità. Vale per ogni vocale con i
# due puntini: ë come ï e ü. Nelle parole tedesche ä e ö sono vocali a sé,
# ma stanno fra consonanti («Götter») e la regola non ha effetto.
VOCALI_DIERESI = set("ïüëäö")
VOCALI = VOCALI_FORTI | VOCALI_DEBOLI | VOCALI_DIERESI

# Le fonti dell'accento in ordine di affidabilità, dalla più affidabile
# (vedi RisultatoSillabazione.fonte_accento e il passo 4 di sillaba()).
_RANGO_FONTE = {"verificato": 0, "phonitalia": 1, "desinenza": 2, "stimato": 3}


@dataclass(frozen=True)
class Bivio:
    """Un punto del verso in cui la lettura non è unica e il sistema lo
    dichiara invece di sceglierla di nascosto.

    - tipo: quale fenomeno è in bivio — "sineresi_dieresi" se riguarda due
      vocali dentro la stessa parola, "sinalefe_dialefe" se riguarda il
      confine fra due parole (questo secondo caso è gestito altrove, in
      metrica/scansione.py).
    - posizione: l'indice della sillaba in cui si trova il bivio, contato
      da 0 sulle sillabe di tutte le parole prima delle sinalefi (per un
      bivio fra due parole, l'ultima sillaba della prima). Serve al
      programma (metrica/accento.py), non a chi legge: la posizione del
      verso è `posizione_metrica`. Una sillaba nata da un gruppo di tre
      vocali (es. "miei") può avere due bivi con lo stesso indice, uno
      per ciascuna giuntura.
    - letture: le due interpretazioni possibili, come testo (es.
      ("dittongo", "iato"); per due vocali forti ("iato", "sineresi")).
    - motivo: la ragione dichiarata in regole/scansione.yaml per cui
      l'alternativa è meno rara del solito (per esempio, nelle giunture,
      le indicazioni di Menichetti confermate il 2026-09-23). È
      un'annotazione: non cambia la lettura di partenza. None quando
      nessuna ragione dichiarata si applica.
    - giuntura: per i bivi fra due parole, i dati della giuntura (vedi
      Giuntura); None per i bivi dentro la parola.
    - posizione_metrica: la posizione del verso in cui cade il bivio,
      contata da 1 come le posizioni effettive, nella lettura di partenza
      (con le sinalefi già fatte). Le giunture di una catena («schiena^
      e^ il») cadono nella stessa posizione. La calcola
      metrica/scansione.py: None per i bivi di una parola presa da sola.
    - parole: le parole del verso coinvolte, come sono scritte: una per
      i bivi dentro la parola, due per quelli fra due parole. Vuoto per i
      bivi di una parola presa da sola.
    - lettera: dal 2026-10-12, per i bivi dentro la parola, la lettera j
      della parola (contata da 0) tale che il bivio riguarda la giuntura
      fra la lettera j e la j + 1. Distingue i due bivi di «miei» (mi|ei
      e mie|i) e dice al reticolo (metrica/reticolo.py) dove si divide o
      si unisce la sillaba nella lettura alternativa. None per i bivi fra
      due parole.

    La prima delle due letture è quella di partenza, applicata nel
    conteggio; la seconda è l'alternativa. Di solito l'alternativa aggiunge
    una posizione (dialefe al posto della sinalefe, iato al posto del
    dittongo); dopo «oh», «ah», «eh» davanti a vocale la lettura di
    partenza è la dialefe e l'alternativa ne toglie una (vedi variazione).
    Lo stesso per due vocali forti dentro la parola (dal 2026-10-07): la
    lettura di partenza è lo iato, e la sineresi ne toglie una.
    """

    tipo: str  # "sineresi_dieresi" | "sinalefe_dialefe"
    posizione: int
    letture: tuple[str, str]
    motivo: str | None = None  # ragione dichiarata nelle regole, se c'è
    giuntura: "Giuntura | None" = None  # solo per i bivi fra due parole
    posizione_metrica: int | None = None  # posizione del verso, da 1
    parole: tuple[str, ...] = ()  # parole del verso coinvolte
    lettera: int | None = None  # dentro la parola: giuntura fra la lettera j e la j + 1

    @property
    def variazione(self) -> int:
        """Quante posizioni cambia l'alternativa rispetto alla lettura di
        partenza: +1 se ne aggiunge una, -1 se ne toglie una."""
        return -1 if self.letture[0] in ("dialefe", "iato") else 1


@dataclass(frozen=True)
class Giuntura:
    """Dati fonosintattici del punto d'incontro vocalico fra due parole,
    secondo la griglia di Menichetti (Metrica italiana, 1993, cap. 4,
    pp. 340-358; regole/scansione.yaml, sezioni vocali_in_giuntura e
    costi_di_giuntura).

    - tipo: le vocali che si incontrano, nella notazione di Menichetti:
      v = vocale atona, v́ = vocale con l'accento di frase, vv = due vocali;
      prima il lato della parola che finisce, poi quello della parola che
      comincia («v́ v» in «città antica»). Un «?» segna un lato con
      l'accento opzionale o sconosciuto.
    - pausa: True se fra le due parole c'è un segno di interpunzione.
    - catena: se una parola fatta di sole vocali sta fra due giunture («la
      casa è in fiamme»), le giunture della catena portano lo stesso
      numero, l'indice della prima parola di mezzo (contando le parole da
      0: identifica la catena, non è una posizione del verso); None fuori
      catena.
    - costo: quanto è costosa la dialefe in questa giuntura, nell'ordine
      della griglia: 1 la più naturale (v́ v́), 6 la più costosa (v v).
      None se il tipo non è nella scala o ha un «?».
    - fattori: le ragioni dichiarate che rendono la dialefe un po' più
      naturale (peso -1) o un po' più costosa (+1) dentro il suo grado,
      come coppie (nome, peso).
    """

    tipo: str
    pausa: bool
    catena: int | None
    costo: int | None
    fattori: tuple[tuple[str, int], ...] = ()

    def chiave(self) -> tuple[int, int] | None:
        """Per ordinare le giunture dalla dialefe più naturale alla più
        costosa: prima il grado, poi la somma dei fattori. Un fattore non
        fa mai passare una giuntura in un altro grado. None se il costo
        non è noto."""
        if self.costo is None:
            return None
        return (self.costo, sum(peso for _, peso in self.fattori))


@dataclass(frozen=True)
class RisultatoSillabazione:
    """Ciò che si ottiene sillabando una singola parola.

    - sillabe: le sillabe della parola, in ordine, come testo.
    - accento_lessicale: su quale sillaba cade l'accento tonico della
      parola (contando da 0), oppure None se non è stato possibile
      stabilirlo con nessuna delle fonti disponibili.
    - bivi: i punti ambigui incontrati (vedi Bivio), se ce ne sono.
    - fonte_accento: da dove viene l'informazione sull'accento — "verificato"
      (lessico curato a mano o accento scritto in modo esplicito nel testo),
      "phonitalia" (da un dizionario fonologico aperto, non verificato dal
      progetto), "desinenza" (dedotto dalla terminazione della parola,
      meno affidabile), "stimato" (calcolato automaticamente da un
      programma esterno, il meno affidabile), oppure None se non si sa.
    """

    sillabe: tuple[str, ...]
    accento_lessicale: int | None
    bivi: tuple[Bivio, ...]
    fonte_accento: str | None = None  # "verificato" | "phonitalia" | "desinenza" | "stimato" | None
    # Regola provvisoria del 2026-10-08 (S17, §D.27): vero se nell'ultima parola del
    # verso il nesso con la prima vocale tonica è stato diviso.
    iato_in_fine_di_verso: bool = False


def _classifica_coppia(c1: str, c2: str) -> str:
    """Decide come si comportano due vocali adiacenti: restano due sillabe
    separate ("iato"), si fondono in una sola ("dittongo"), oppure il caso
    è ambiguo e va lasciato in sospeso ("ambiguo").

    Regola: la dieresi grafica impone sempre lo iato; due vocali forti
    (a/e/o) vicine sono sempre iato; due vocali deboli (i/u) vicine sono
    sempre dittongo; una forte e una debole insieme (es. "ia", "uo") sono
    il caso ambiguo, perché in italiano capitano entrambe le letture a
    seconda della parola. Per due vocali forti lo iato resta la lettura
    di partenza anche dal 2026-10-07, quando la sineresi è diventata in
    certi casi un'alternativa (vedi `_sineresi_di_vocali_forti`).
    """
    if c1 in VOCALI_DIERESI or c2 in VOCALI_DIERESI:
        return "iato"
    if c1 in VOCALI_FORTI and c2 in VOCALI_FORTI:
        return "iato"
    if c1 in VOCALI_DEBOLI and c2 in VOCALI_DEBOLI:
        return "dittongo"
    return "ambiguo"


def _u_labiovelare(gruppo_vocalico: str, k: int, precedente: str, consonanti: frozenset[str]) -> bool:
    """Vero se la vocale in posizione k del gruppo è la u di una
    labiovelare, cioè una u che apre il gruppo subito dopo una delle
    consonanti indicate (la "q" di "quei", la "g" di "seguiamo").

    Per Menichetti (Metrica italiana, § 2, 5, p. 187) in questi gruppi
    "l'u è semiconsonantico e quindi sillabicamente inseparabile dalla
    vocale seguente": non è il centro di una sillaba, ma fa parte della
    consonante che la precede.
    """
    return k == 0 and gruppo_vocalico[0] == "u" and precedente in consonanti


# Consonanti dopo cui la u è sempre semiconsonante: solo la q (in
# italiano qu vale sempre kw). Dopo g la u può essere anche una vocale
# piena (ar-gu-i-re), quindi vale solo per il caso della i fra due vocali
# (vedi `_i_fra_vocali`).
_Q = frozenset("q")
_Q_G = frozenset("qg")


def _i_fra_vocali(gruppo_vocalico: str, k: int, precedente: str) -> bool:
    """Vero se la vocale in posizione k è una i semplice (senza accento né
    dieresi) che sta fra due vocali, come in "noia", "buio", "aiuola".

    Menichetti (Metrica italiana, p. 293, e § 2, 5, p. 187): "ogni i
    intervocalico è nella lingua una semiconsonante e segna quindi
    l'inizio di una nuova sillaba" (no-ia, bu-io, a-iuo-la). La u di qu e
    di gu che la precede non conta come vocale: in "quieto" e "seguiamo"
    la i non sta fra due vocali.
    """
    if k == 0 or k == len(gruppo_vocalico) - 1 or gruppo_vocalico[k] != "i":
        return False
    if gruppo_vocalico[k + 1] in ("i", "ì", "ï"):
        return False
    return not _u_labiovelare(gruppo_vocalico, k - 1, precedente, _Q_G)


def _segmenta_a_coppie(gruppo_vocalico: str, forza_iato: bool = False) -> list[tuple[str, tuple[int, ...]]]:
    """Divisione a coppie, da sinistra a destra: il procedimento usato
    per tutti i gruppi fino al 2026-09-28, che non unisce mai più di due
    vocali. Resta solo come ripiego per il caso raro in cui la divisione
    per giunture metterebbe due vocali forti nella stessa sillaba (una u
    fra due vocali forti, quasi solo in parole straniere come "Rouen"):
    lì non c'è una regola dichiarata e la divisione resta quella di prima.

    Restituisce, come `_segmenta_nuclei`, coppie (testo, giunture
    ambigue).
    """
    nuclei: list[tuple[str, int]] = []
    i = 0
    n = len(gruppo_vocalico)
    while i < n:
        if i + 1 < n:
            esito = _classifica_coppia(gruppo_vocalico[i], gruppo_vocalico[i + 1])
            if esito == "iato" or (esito == "ambiguo" and forza_iato):
                nuclei.append((gruppo_vocalico[i], ()))
                i += 1
                continue
            if esito == "dittongo":
                nuclei.append((gruppo_vocalico[i : i + 2], ()))
                i += 2
                continue
            nuclei.append((gruppo_vocalico[i : i + 2], (0,)))
            i += 2
            continue
        nuclei.append((gruppo_vocalico[i], ()))
        i += 1
    return nuclei


def _segmenta_nuclei(
    gruppo_vocalico: str, forza_iato: bool = False, precedente: str = "", separa: frozenset[int] = frozenset()
) -> list[tuple[str, tuple[int, ...]]]:
    """Segmenta un gruppo di vocali adiacenti in uno o più nuclei sillabici.

    Ogni nucleo è una coppia (testo, giunture ambigue): il secondo
    elemento dice quali coppie di vocali, dentro quel nucleo, sono unite
    dal dittongo di default senza che la grafia lo decida, ciascuna con lo
    scarto k della sua prima vocale nel nucleo (giuntura fra la vocale k e
    la k + 1; dal 2026-10-12, prima era solo il loro numero). Ciascuna
    diventa un bivio sineresi/dieresi in `sillaba()`: "grazia" ne ha uno,
    "miei" due.

    In pratica: una parola può contenere più vocali consecutive (es. «aiuola»).
    Menichetti (Metrica italiana, 1993, § 2.5, p. 187) osserva che i gruppi
    plurivocalici non richiedono regole autonome: «per la loro scansione
    basterà decomporli e riferirsi a quanto diremo dei nessi bivocalici».
    - Due vocali deboli (i, u) formano dittongo («più»).
    - Due vocali forti (a, e, o), o una vocale con dieresi grafica,
      appartengono a sillabe distinte («po-e-ta», «po-ï»).
    - Una forte e una debole sono il caso ancipite: di partenza formano
      dittongo, registrando un `Bivio` esplicito («miei», «suoi», «quei»).
    - La u dopo q è sempre semiconsonantica (Menichetti, 1993, p. 187: «quie-to»).
    - La i intervocalica apre sempre una nuova sillaba («no-ia», «a-iuo-la»,
      pp. 187, 293), vedi `_i_fra_vocali`.

    `forza_iato` (Menichetti, Prima lezione di metrica, 2013, p. 41; Metrica
    italiana, 1993, pp. 189-201): se vero, risolve a iato l'ultimo nesso
    dei cultismi greco-latini in `-ia` con i tonica («nostalgìa»).

    `separa`: le giunture vocaliche divise nella lettura di partenza per
    regola prosodica (Menichetti, 1993, pp. 103, 206, 243, 309).
    """
    # Passo 1: per ogni giuntura fra due vocali vicine, "unisce" (stessa
    # sillaba, lettura certa), "ambigua" (stessa sillaba di default, con
    # un bivio) oppure "separa" (sillabe diverse).
    giunture: list[str] = []
    for k in range(len(gruppo_vocalico) - 1):
        seguente = gruppo_vocalico[k + 1]
        if k in separa:
            giunture.append("separa")
        elif _u_labiovelare(gruppo_vocalico, k, precedente, _Q):
            giunture.append("ambigua" if seguente in VOCALI_FORTI else "unisce")
        elif _i_fra_vocali(gruppo_vocalico, k + 1, precedente):
            giunture.append("separa")
        else:
            esito = _classifica_coppia(gruppo_vocalico[k], seguente)
            if esito == "iato" or (esito == "ambiguo" and forza_iato):
                giunture.append("separa")
            elif esito == "dittongo":
                giunture.append("unisce")
            else:
                giunture.append("ambigua")

    # Passo 2: le vocali fra una giuntura "separa" e la successiva formano
    # un nucleo, con il conto delle sue giunture ambigue.
    nuclei: list[tuple[str, tuple[int, ...]]] = []
    inizio = 0
    ambigue: list[int] = []
    for k, giuntura in enumerate(giunture):
        if giuntura == "separa":
            nuclei.append((gruppo_vocalico[inizio : k + 1], tuple(ambigue)))
            inizio, ambigue = k + 1, []
        elif giuntura == "ambigua":
            ambigue.append(k - inizio)
    nuclei.append((gruppo_vocalico[inizio:], tuple(ambigue)))

    # Passo 3: due vocali forti non stanno mai nella stessa sillaba.
    risultato: list[tuple[str, tuple[int, ...]]] = []
    for testo, ambigue in nuclei:
        if sum(1 for c in testo if c in VOCALI_FORTI) > 1:
            risultato.extend(_segmenta_a_coppie(testo, forza_iato))
        else:
            risultato.append((testo, ambigue))
    return risultato


def _sineresi_di_vocali_forti(
    nuclei: list[str],
    confine_stesso_gruppo: list[bool],
    accento: int | None,
    regola: dict,
    in_fine_di_verso: bool,
    gruppi: list[list[int]] | None = None,
) -> tuple[Bivio, ...]:
    """I bivi della sineresi di due vocali forti, che il sillabatore tiene
    in sillabe diverse: uno per ogni coppia di nuclei vicini, senza
    consonanti in mezzo, in cui il primo finisce e il secondo comincia con
    una vocale forte («ve-de-a», «Pa-o-lo»). La lettura di partenza resta
    lo iato; l'alternativa, la sineresi, toglie una posizione.

    Menichetti, Metrica italiana, cap. 3 (sezione nessi_vocalici di
    regole/scansione.yaml, provvisoria dal 2026-10-07): con l'accento sulla
    seconda vocale lo iato «è di rigore» (§ 4, p. 206) e il bivio non c'è;
    negli altri casi (prima vocale tonica, nesso atono prima o dopo
    l'accento, accento non noto) il bivio porta il motivo del suo caso.
    Nell'ultima parola del verso valgono solo i casi che la regola ammette
    anche lì.

    `gruppi` (gli indici delle lettere vocali, da `_dividi`) serve a dire
    in quale lettera cade la giuntura (campo `lettera` del Bivio).
    """
    # Le lettere vocali della parola, in ordine: i nuclei, uno dopo
    # l'altro, le usano tutte, quindi l'ultima vocale del nucleo i è la
    # vocale numero (lunghezza dei nuclei fino a i compreso) - 1.
    vocali = [j for g in (gruppi or []) for j in g]
    fine_nucleo = []
    totale = 0
    for nucleo in nuclei:
        totale += len(nucleo)
        fine_nucleo.append(totale - 1)
    bivi = []
    for i in range(len(nuclei) - 1):
        if not confine_stesso_gruppo[i]:
            continue
        if nuclei[i][-1] not in VOCALI_FORTI or nuclei[i + 1][0] not in VOCALI_FORTI:
            continue
        if accento is None:
            caso = "accento_non_noto"
        elif accento == i:
            caso = "prima_tonica"
        elif accento == i + 1:
            continue
        elif accento > i + 1:
            caso = "atone_prima_dell_accento"
        else:
            caso = "atone_dopo_l_accento"
        voce = regola.get(caso)
        if not voce or (in_fine_di_verso and not voce.get("anche_in_fine_di_verso")):
            continue
        # §D.18 b (2026-10-14): dentro il verso, in alcuni casi la sineresi
        # è la lettura di partenza e lo iato l'alternativa.
        di_partenza = bool(voce.get("di_partenza_dentro_il_verso")) and not in_fine_di_verso
        bivi.append(
            Bivio(
                tipo="sineresi_dieresi",
                posizione=i,
                letture=("sineresi", "iato") if di_partenza else ("iato", "sineresi"),
                motivo=voce.get("motivo"),
                lettera=vocali[fine_nucleo[i]] if fine_nucleo[i] < len(vocali) else None,
            )
        )
    return tuple(bivi)


def _bivi_dei_nuclei(
    nuclei: list[str],
    giunture_ambigue: list[tuple[int, ...]],
    confine_stesso_gruppo: list[bool],
    nessi_vocalici: dict | None,
    h_mute: frozenset[int] = frozenset(),
) -> tuple[Bivio, ...]:
    """Un bivio per ogni giuntura ambigua dentro un nucleo: una sillaba
    come «miei» ne ha due, entrambi con la posizione di quella sillaba.

    Regola provvisoria S19 (2026-10-13): la giuntura davanti a una h muta
    («ahi», «ahimè») porta il motivo della regola h_muta_fra_vocali; la
    sua alternativa è la lettura «a-hi».

    Regola provvisoria del 2026-10-08 (sezione nessi_vocalici,
    i_sillabica_fra_vocali): se il nucleo comincia con la i che segue
    un'altra vocale dello stesso gruppo («no-ia», «gio-ia», «bu-io»), il
    bivio porta il motivo della regola. Menichetti, Metrica italiana, pp.
    194-195: in queste parole popolari la i sillabica («no-i-a») è
    un'infrazione del decalogo. Il bivio e il conteggio non cambiano."""
    regola = (nessi_vocalici or {}).get("i_sillabica_fra_vocali") or {}
    bivi = []
    for indice, ambigue in enumerate(giunture_ambigue):
        motivo = None
        if (
            regola
            and indice > 0
            and confine_stesso_gruppo[indice - 1]
            and nuclei[indice][:1] == "i"
        ):
            motivo = regola.get("motivo")
        motivo_h = ((nessi_vocalici or {}).get("h_muta_fra_vocali") or {}).get("motivo")
        bivi += [
            Bivio(
                tipo="sineresi_dieresi",
                posizione=indice,
                letture=("dittongo", "iato"),
                motivo=motivo_h if j + 1 in h_mute else motivo,
                lettera=j,
            )
            for j in ambigue
        ]
    return tuple(bivi)


def _iato_finale_di_vocali_deboli(
    lettere: str, gruppi: list[list[int]], nuclei: list[str], accento: int | None, regola: dict
) -> tuple[Bivio, ...]:
    """Il bivio dello iato per due vocali deboli che chiudono l'ultima
    parola del verso («colui», «pendii»): di partenza stanno in una
    sillaba, ma in fine di verso per Menichetti il nesso vale due sedi
    («colu-i», «usci-i», Metrica italiana, p. 243; sezione nessi_vocalici
    di regole/scansione.yaml, provvisoria dal 2026-10-07). L'alternativa
    aggiunge una posizione.

    Il bivio c'è solo se l'ultimo nucleo è uno dei finali della regola e
    chiude la parola, se l'accento sta sull'ultima sillaba o non è noto
    (in «stùdii» il nesso è atono), e se prima del nesso non c'è una delle
    consonanti escluse (la u di «qui» è semiconsonante).
    """
    ultimo = nuclei[-1]
    if ultimo not in (regola.get("finali") or []):
        return ()
    fine = gruppi[-1][-1]
    if fine != len(lettere) - 1:
        return ()
    inizio = fine - len(ultimo) + 1
    if inizio > 0 and lettere[inizio - 1] in (regola.get("non_dopo") or []):
        return ()
    if accento is not None and accento != len(nuclei) - 1:
        return ()
    return (
        Bivio(
            tipo="sineresi_dieresi",
            posizione=len(nuclei) - 1,
            letture=("dittongo", "iato"),
            motivo=regola.get("motivo"),
            lettera=inizio,
        ),
    )


def _u_semiconsonante_non_divisibile(
    lettere: str, sillabe: list[str], accento: int | None, bivio: Bivio, regola: dict
) -> bool:
    """Sottosezione `u_semiconsonante` di `nessi_vocalici`: vero se il bivio
    dittongo/iato divide una `u` semiconsonante dalla vocale forte seguente,
    cioè se lo iato è inammissibile (Menichetti, Metrica italiana, 1993,
    pp. 187, 206, 238):
    - nelle labiovelari, dopo q e g («qua-le», «gua-io», «ac-qua»);
    - nel dittongo uo da ŏ latina, riconosciuto dall'accento sulla o
      («cuo-re», «ruo-te», «uo-mo»): se l'accento non è noto il bivio
      resta.
    Eccezioni: le parole della regola (tuo, suo, contiguo...), i suffissi
    con lo iato di tradizione (-uoso, p. 239) e le forme verbali tronche
    in -uò di più sillabe («attuò», p. 239)."""
    j = bivio.lettera
    if bivio.tipo != "sineresi_dieresi" or bivio.letture != ("dittongo", "iato") or j is None:
        return False
    if j + 1 >= len(lettere) or lettere[j] != "u" or lettere[j + 1] not in VOCALI_FORTI:
        return False
    if lettere in (regola.get("eccezioni") or []):
        return False
    if any(lettere[j:].startswith(s) for s in (regola.get("suffissi_con_iato") or [])):
        return False
    precedente = lettere[j - 1] if j > 0 else ""
    if precedente in (regola.get("labiovelari_dopo") or []):
        return True
    if lettere[j + 1] not in "oòó":
        return False
    if len(sillabe) > 1 and j + 1 == len(lettere) - 1 and lettere[j + 1] in VOCALI_ACCENTATE:
        return False  # attuò, arcuò
    if lettere[j + 1] in VOCALI_ACCENTATE:
        return True
    if len(sillabe) == 1:
        return True  # buon, fuor, può: la o è la sola vocale forte
    return accento is not None and _sillaba_della_lettera(sillabe, j + 1) == accento


def _sineresi_di_partenza(
    sillabe: list[str], accento: int | None, bivi: tuple[Bivio, ...]
) -> tuple[list[str], int | None, tuple[Bivio, ...]]:
    """Unisce nella lettura di partenza le sillabe dei bivi che hanno la
    sineresi come esito predefinito («ve-dea», «e-roe», «ro-tea-no»;
    Menichetti, Metrica italiana, 1993, pp. 244-269). Le sillabe, l'accento
    e le posizioni degli altri bivi della parola si spostano di conseguenza."""
    da_unire = sorted({b.posizione for b in bivi if b.letture[0] == "sineresi"}, reverse=True)
    if not da_unire:
        return sillabe, accento, bivi
    sillabe = list(sillabe)
    for i in da_unire:
        sillabe[i : i + 2] = [sillabe[i] + sillabe[i + 1]]
        if accento is not None and accento > i:
            accento -= 1
    nuovi = []
    for b in bivi:
        spostamento = sum(1 for i in da_unire if b.posizione > i)
        nuovi.append(replace(b, posizione=b.posizione - spostamento))
    return sillabe, accento, tuple(nuovi)


def _trittongo(lettere: str, sillabe: list[str], regola: dict, in_fine_di_verso: bool) -> tuple[Bivio, ...]:
    """Nelle parole che finiscono con vocale forte, `i` intervocalica e vocale
    («noia», «gioia», «acciaio», «-aia») la lettura monosilabica,
    «artificialmente sineretica in poesia» (Menichetti, Metrica italiana,
    1993, pp. 187, 293-296), costituisce un bivio interno al verso: di
    partenza «no-ia», in alternativa «noia»."""
    if not regola or in_fine_di_verso or len(lettere) < 3:
        return ()
    j = len(lettere) - 3
    if not (
        lettere[j] in VOCALI_FORTI
        and lettere[j + 1] == "i"
        and lettere[j + 2] in VOCALI
        and lettere[j + 2] not in VOCALI_DIERESI
    ):
        return ()
    if _sillaba_della_lettera(sillabe, j) == _sillaba_della_lettera(sillabe, j + 1):
        return ()
    return (
        Bivio(
            tipo="sineresi_dieresi",
            posizione=_sillaba_della_lettera(sillabe, j),
            letture=("iato", "dittongo"),
            motivo=regola.get("motivo"),
            lettera=j,
        ),
    )


def _confine_numerale_composto(lettere: str, bivio: Bivio, regola: dict) -> bool:
    """Vero se il bivio cade sul confine morfologico interno di un numerale
    cardinale composto («mille-ottocento-quarantatré», «duemila-uno»,
    «cento-uno»; Serianni, Grammatica italiana, 1988, cap. VI, §§ 8-15;
    Menichetti, Metrica italiana, 1993, p. 206)."""
    j = bivio.lettera
    if bivio.tipo != "sineresi_dieresi" or j is None or j + 1 >= len(lettere):
        return False
    prefissi = tuple(regola.get("prefissi") or ())
    seguiti_da = tuple(regola.get("seguiti_da") or ())
    if not prefissi or not seguiti_da:
        return False
    lettere_base = "".join(_base(c) if c in VOCALI else c for c in lettere)
    if j == 1 and lettere_base.startswith("due") and lettere_base[3:].startswith(("mila", "cento")):
        return True
    return lettere_base[: j + 1].endswith(prefissi) and lettere_base[j + 1 :].startswith(seguiti_da)


def _escluso_dal_decalogo(
    lettere: str,
    bivio: Bivio,
    regola: dict,
    *,
    tonica_lettera: int | None = None,
    in_fine_di_verso: bool = False,
) -> bool:
    """Vero se il bivio dittongo/iato divide un nesso che il «decalogo
    dell'inammissibilità della dieresi» e la fonologia/grafematica italiana
    rendono obbligatoriamente monosillabico (Menichetti, Metrica italiana,
    1993, pp. 189-199, 206, 215, 238, 242-243, 342; Prima lezione di metrica,
    2013, pp. 39-41; Serianni, Grammatica italiana, 1988, cap. I, §§ 26-30 e
    75; Canepari, Manuale di pronuncia italiana, 1999, § 3.3; Rohlfs,
    Grammatica storica della lingua italiana. I. Fonetica, 1966, §§ 272-283):
    - gruppi «miei», «tuoi» («mi-ei», «tu-oi» esclusi, «mie-i» ammesso);
    - suffisso galloromanzo -iere, -iera, -ieri (caso 2, MI pp. 191-192);
    - i dopo ch, gh e gl («chiaro», «ghiaccio», «figlio», casi 3a e 4);
    - i non tonica dopo consonante geminata («viag-gio», «fac-cia», «dub-bio»,
      caso 5, PL p. 40, Rohlfs §§ 272-283);
    - i diacritica non tonica dopo palatale c, g, sc davanti ad a, o, u
      («gior-no», «ba-cia», «la-scia», «ra-gio-ne»), salvo i latinismi di
      Tipo B dichiarati («religïone», «regïone», «socïale»);
    - proclitici atoni in dittongo discendente dentro il verso («dei», «ai»,
      «coi», «nei», «sui», «dai», «pei», «quei», «bei», MI pp. 242, 369);
    - dittongo romanzo ie < ĕ tonica in sillaba libera («piede», «viene»,
      «cielo», «insieme», caso 1, PL p. 39, MI pp. 189-191, 206).
    Le parole elencate fra le eccezioni restano con il bivio."""
    j = bivio.lettera
    if bivio.tipo != "sineresi_dieresi" or bivio.letture != ("dittongo", "iato") or j is None:
        return False
    if j + 1 >= len(lettere):
        return False
    if lettere[j] in VOCALI_DIERESI or lettere[j + 1] in VOCALI_DIERESI:
        return False
    lettere_base = "".join(_base(c) if c in VOCALI else c for c in lettere)
    radice_base = lettere_base.replace("’", "'").rsplit("'", 1)[-1]
    eccezioni = set(regola.get("eccezioni") or ())
    if lettere in eccezioni or lettere_base in eccezioni or radice_base in eccezioni:
        return False

    coppia = lettere_base[j : j + 2]
    if regola.get("gruppi_indivisibili"):
        for gruppo in regola["gruppi_indivisibili"]:
            inizio = j
            if lettere_base[inizio : inizio + len(gruppo)] == gruppo and (
                inizio == 0 or lettere_base[inizio - 1] not in VOCALI
            ):
                fine = inizio + len(gruppo)
                if fine == len(lettere_base) or lettere_base[fine] not in VOCALI:
                    return True
    if (
        coppia == "ie"
        and j > 0
        and lettere_base[j - 1] not in VOCALI
        and any(lettere_base.endswith(s) and len(lettere_base) - len(s) == j for s in regola.get("suffissi") or [])
    ):
        return True
    if lettere_base[j] == "i" and lettere_base[j + 1] in VOCALI_FORTI:
        prima = lettere_base[max(0, j - 2) : j]
        if prima in (regola.get("i_non_vocale_dopo") or []):
            return True

    # F3: proclitici atoni indivisibili dentro il verso (MI pp. 242, 369).
    if not in_fine_di_verso and lettere_base in (regola.get("proclitici_indivisibili_dentro_il_verso") or ()):
        return True

    # F4: dittongo romanzo ie < ĕ tonica in sillaba libera (PL p. 39; MI pp. 189-191, 206).
    if (
        coppia == "ie"
        and radice_base in (regola.get("dittongo_ie_da_e_breve") or ())
        and lettere[j] not in VOCALI_ACCENTATE
        and (tonica_lettera is None or tonica_lettera == j + 1)
    ):
        return True

    if lettere_base[j] == "i" and lettere_base[j + 1] in VOCALI:
        i_non_tonica = lettere[j] not in VOCALI_ACCENTATE and (
            (tonica_lettera is not None and tonica_lettera != j)
            or lettere[j + 1] in VOCALI_ACCENTATE
            or (tonica_lettera is None and j + 2 < len(lettere_base))
        )
        if i_non_tonica:
            # F1: consonante geminata + i non tonica + vocale (PL p. 40, caso 5).
            if regola.get("i_atona_dopo_consonante_doppia") and j >= 2:
                c1, c2 = lettere_base[j - 2], lettere_base[j - 1]
                if c1 == c2 and c2.isalpha() and c2 not in VOCALI:
                    return True
            # F2: i diacritica dopo palatale c, g, sc davanti ad a, o, u
            # (Serianni, cap. I, §§ 26-30; Canepari, MaPI, § 3.3; MI pp. 195, 215).
            palatali = set(regola.get("i_diacritica_dopo_palatale") or ())
            vocali_pal = set(regola.get("vocali_dopo_palatale") or ("a", "o", "u"))
            latinismi = set(regola.get("latinismi_con_iato") or ())
            if palatali and lettere_base[j + 1] in vocali_pal and radice_base not in latinismi:
                dopo_sc = "sc" in palatali and j >= 2 and lettere_base[j - 2 : j] == "sc"
                dopo_cg = j >= 1 and lettere_base[j - 1] in (palatali & {"c", "g"})
                if dopo_sc or dopo_cg:
                    return True
    return False


_MUTE_CUM_LIQUIDA = frozenset("pbtdfvcg")
_APOSTROFI_ELISIONE = ("'", "’", "‘")
_I_GRAFICA_PREDEFINITA = ("c", "g", "sc", "gl")


def _dividi_gruppo_consonantico(cluster: str) -> tuple[str, str]:
    """Divide un gruppo di consonanti fra la sillaba precedente e la seguente.

    Non incide sul CONTEGGIO delle posizioni metriche (quello dipende solo
    dai nuclei vocalici): incide solo sulla resa testuale delle sillabe,
    secondo le norme della sillabazione italiana (Serianni, Grammatica
    italiana, 1988, cap. I, §§ 184-192).
    """
    if len(cluster) == 0:
        return "", ""
    if len(cluster) == 1:
        # Una sola consonante intervocalica fa sillaba con la vocale
        # seguente (Serianni, cap. I, § 185: «ca-ne»).
        return "", cluster
    if len(cluster) == 2 and cluster[0] == cluster[1]:
        return cluster[0], cluster[1]  # geminata: sempre divisa (Serianni, § 188: «sab-bia», «os-so»)
    pos_s = cluster.find("s")
    if 0 <= pos_s < len(cluster) - 1 and cluster[pos_s + 1] != "s":
        # «s» complicata (s + consonante/i diverse): inseparabile dalla
        # sillaba seguente anche dopo prefisso o liquida/nasale (Serianni,
        # §§ 187, 190: «ba-sta», «ma-sche-ra», «in-con-scio», «sol-sti-zio»).
        return cluster[:pos_s], cluster[pos_s:]
    if cluster[-1] in "lr" and cluster[-2] in _MUTE_CUM_LIQUIDA:
        # Muta cum liquida: occlusiva o fricativa labiodentale + liquida l/r,
        # escluse le nasali m/n (Serianni, § 186: «a-pri-re», «ab-brac-cio»,
        # ma «en-ri-co», «am-le-to»).
        return cluster[:-2], cluster[-2:]
    if cluster[-2:] in ("ch", "gh", "gn", "sc"):
        # Digrammi per un solo fonema, mai divisi fra due sillabe
        # (Serianni, § 185: «vec-chio», «lun-ghi», «o-gni», «in-con-scio»).
        return cluster[:-2], cluster[-2:]
    return cluster[:-1], cluster[-1]  # altri nessi consonantici (Serianni, § 189)


def _tonica_da_accento_scritto(lettere: str, sillabe: list[str]) -> int | None:
    """Indice della sillaba su cui il testo scrive l'accento, grave o
    acuto («fólgore», «sùbito», «città»), oppure None.

    Vale solo se la parola ha più di una sillaba e un solo accento scritto.
    Più accenti nella stessa parola compaiono solo nelle parole straniere
    («décolleté»), dove nessuno dei due dice da solo quale sillaba è
    tonica. I monosillabi restano fuori, come nel lessico verificato: la
    loro accentazione segue l'accento di frase (Menichetti, Metrica
    italiana, 1993, pp. 342, 391-420). Nelle parole unite da un'elisione
    conta la parola su cui sta l'accento: «è» resta un monosillabo anche
    dentro «com'è» o «com’è». L'accento dice solo quale sillaba è tonica:
    in «oblìo» non decide se «io» conta una sillaba o due, e il bivio resta.
    """
    accenti = [i for i, c in enumerate(lettere) if c in VOCALI_ACCENTATE]
    if len(accenti) != 1:
        return None
    accento = accenti[0]
    # La parola che porta l'accento, dentro un'eventuale elisione: da dopo
    # l'apostrofo (dritto o tipografico) che la precede fino a quello che la segue.
    inizio = max((lettere.rfind(ap, 0, accento) for ap in _APOSTROFI_ELISIONE), default=-1) + 1
    dopo_ap = [lettere.find(ap, accento) for ap in _APOSTROFI_ELISIONE]
    fine = min((pos for pos in dopo_ap if pos != -1), default=len(lettere))
    # Le sillabe, messe una dopo l'altra, ridanno la parola: si cerca la
    # sillaba che contiene la lettera accentata, e si contano le sillabe la
    # cui prima vocale sta dentro la parola accentata.
    tonica = None
    sillabe_della_parola = 0
    posizione = 0
    for indice, testo in enumerate(sillabe):
        prima_vocale = next((posizione + k for k, c in enumerate(testo) if c in VOCALI), None)
        if prima_vocale is not None and inizio <= prima_vocale < fine:
            sillabe_della_parola += 1
        if posizione <= accento < posizione + len(testo):
            tonica = indice
        posizione += len(testo)
    return tonica if sillabe_della_parola >= 2 else None


def _base(c: str) -> str:
    """La lettera senza segni sopra («ù» -> «u»)."""
    return unicodedata.normalize("NFD", c)[0]


def _sillaba_della_lettera(sillabe: list[str] | tuple[str, ...], j: int) -> int:
    """L'indice della sillaba che contiene la lettera j della parola (le
    sillabe, messe una dopo l'altra, ridanno la parola)."""
    fine = 0
    for indice, s in enumerate(sillabe):
        fine += len(s)
        if j < fine:
            return indice
    return len(sillabe) - 1


def _vocali_della_sillaba(
    lettere: str, sillabe: list[str], indice: int, i_grafica_dopo: tuple[str, ...] | list[str] = ()
) -> list[int]:
    """Le posizioni delle lettere vocali della sillaba, senza la u dopo q e
    g davanti a vocale, che non è una vocale («qui», «guai»), e senza la i
    non accentata dopo le lettere di `i_grafica_dopo` davanti a vocale
    («ragia», «sciu»)."""
    inizio = sum(len(s) for s in sillabe[:indice])
    fine = inizio + len(sillabe[indice])

    def davanti_a_vocale(k: int) -> bool:
        return k + 1 < len(lettere) and lettere[k + 1] in VOCALI

    def i_grafica(k: int) -> bool:
        return (
            lettere[k] == "i"
            and davanti_a_vocale(k)
            and any(k >= len(g) and lettere[k - len(g) : k] == g for g in i_grafica_dopo)
        )

    return [
        k
        for k in range(inizio, fine)
        if lettere[k] in VOCALI
        and not (_base(lettere[k]) == "u" and k > 0 and lettere[k - 1] in "qg" and davanti_a_vocale(k))
        and not i_grafica(k)
    ]


def _lettera_tonica(
    lettere: str,
    sillabe: list[str],
    accento: int | None,
    lessico_phonitalia,
    i_grafica_dopo: tuple[str, ...] | list[str] = (),
) -> int | None:
    """Regole provvisorie del 2026-10-08 (S17 e S18, nessi). Quale LETTERA
    porta l'accento della parola: l'indice della sillaba tonica non dice
    quale delle due vocali di un nesso sia tonica («pau-ra»: pa-ù-ra;
    «lai-do»: là-i-do). In ordine:
    1. l'accento scritto, se ce n'è uno solo («più», «paùra»);
    2. la lettera tonica di PhonItalia (lessico_phonitalia.yaml, sezione
       vocale_tonica), se sta nella sillaba tonica;
    3. se la sillaba tonica ha una vocale sola, quella;
    4. se la sillaba tonica è l'ultima e la parola finisce con due o tre
       vocali senza accento scritto, la penultima: in italiano l'accento
       sull'ultima vocale si scrive («città», «più», «ciò»), quindi la
       tonica è un'altra («mài», «colùi», «follìa», «mièi»). Un monosillabo
       ha per sillaba tonica la sua.
    Nei passi 3 e 4 la i solo grafica (dopo le lettere di `i_grafica_dopo`
    e davanti a vocale: «ragia», «sciu») non conta come vocale.
    Nelle forme con elisione («dell'oblio», «l'io») la voce di PhonItalia
    si cerca con la parte dopo l'ultimo apostrofo; le altre regole valgono
    sulla forma intera. None altrimenti."""
    inizio = max(lettere.rfind("'"), lettere.rfind("’")) + 1
    accentate = [k for k, c in enumerate(lettere) if c in VOCALI_ACCENTATE]
    if len(accentate) == 1:
        return accentate[0]
    if accentate:
        return None
    if len(sillabe) == 1:
        accento = 0
    if accento is None:
        return None
    vocali = _vocali_della_sillaba(lettere, sillabe, accento)
    voce = (
        (lessico_phonitalia.dati.get("vocale_tonica") or {}).get(lettere[inizio:])
        if lessico_phonitalia is not None
        else None
    )
    if voce is not None and voce + inizio in vocali:
        return voce + inizio
    vocali = _vocali_della_sillaba(lettere, sillabe, accento, i_grafica_dopo)
    if len(vocali) == 1:
        return vocali[0]
    # I gruppi di più di tre vocali («uuuuu», «iiiii»: onomatopee) restano
    # fuori: la regola ortografica vale per i nessi, non per le grafie
    # espressive.
    if 2 <= len(vocali) <= 3 and accento == len(sillabe) - 1 and vocali[-1] == len(lettere) - 1:
        return vocali[-2]
    return None


def lettera_tonica(
    parola: str,
    risultato: RisultatoSillabazione,
    lessico_phonitalia=None,
    y_e_j: dict | None = None,
    i_grafica_dopo: tuple[str, ...] | list[str] = _I_GRAFICA_PREDEFINITA,
) -> int | None:
    """Indice (da 0 nella parola in minuscolo) della vocale che porta
    l'accento di parola, oppure None.

    Unifica l'individuazione della vocale tonica fra sillabazione, giunture
    interverbali (Menichetti, Metrica italiana, 1993, p. 342) e reticolo
    delle letture alternative:
    1. applica `_lettera_tonica` (accento grafico, PhonItalia se presente,
       vocale unica al netto di qu/gu e i diacritica, regola ortografica
       dei nessi in uscita assoluta di parola come «oblìo», «mài», «colùi»);
    2. nei dittonghi non in uscita vocalica («piè-de», «buò-no», «fiòr»,
       «cièl», «vièn», «uòm», «andài») cade sull'unica vocale forte; nei
       nessi di sole vocali deboli («lùi», «più-ma») cade sulla u (esclusa
       quella semiconsonantica di qu/gu, già filtrata al passo 1).
    Un monosillabo senza accento lessicale vale qui per la sua unica sillaba,
    così da sapere quale vocale porterebbe l'accento se la parola è tonica.
    """
    if not risultato.sillabe:
        return None
    lettere = lettere_lette(parola, y_e_j)
    if sum(len(s) for s in risultato.sillabe) != len(lettere):
        return None
    sillabe = list(_ricuce_sillabe(lettere, risultato.sillabe))
    indice_sillaba = 0 if len(sillabe) == 1 else risultato.accento_lessicale
    tonica = _lettera_tonica(lettere, sillabe, indice_sillaba, lessico_phonitalia, i_grafica_dopo)
    if tonica is not None or indice_sillaba is None:
        return tonica
    vocali = _vocali_della_sillaba(lettere, sillabe, indice_sillaba, i_grafica_dopo)
    if not vocali:
        return None
    forti = [k for k in vocali if lettere[k] in VOCALI_FORTI]
    if len(forti) == 1:
        return forti[0]
    if forti:
        return None
    u = [k for k in vocali if _base(lettere[k]) == "u"]
    return u[0] if u else vocali[0]


def _ricuce_sillabe(testo: str, sillabe: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """Ritaglia `testo` secondo le lunghezze di `sillabe` (così «Molly»
    conserva la «y» e «empj» conserva la «j» nelle sillabe restituite)."""
    pezzi = []
    inizio = 0
    for s in sillabe:
        pezzi.append(testo[inizio : inizio + len(s)])
        inizio += len(s)
    return tuple(pezzi)


def _nessi_da_dividere(
    lettere: str,
    sillabe: list[str],
    accento: int | None,
    lessico_phonitalia,
    nessi: dict,
    in_fine_di_verso: bool,
    h_mute: frozenset[int] = frozenset(),
) -> tuple[int, list[tuple[int, str | None, str]]] | None:
    """Regole provvisorie del 2026-10-08: le giunture fra due vocali della stessa
    sillaba che una regola dei nessi divide nella lettura di partenza,
    come (lettera tonica, [(j, motivo, regola)]), con j la lettera dopo
    cui si divide; None se nessuna. Regole (sezione nessi_vocalici di
    regole/scansione.yaml):
    - nesso_tonico_in_fine_di_verso (S17, §D.27): nell'ultima parola del
      verso, la vocale tonica seguita da un'altra vocale nella stessa
      sillaba («ma-i», «la-i-do»), salvo le eccezioni («aura»);
    - iato_di_forte_e_debole_tonica (S18, §D.25 a): in ogni parola, a, e, o
      seguite dalla i o dalla u tonica nella stessa sillaba («pa-ù-ra»);
    - iato_di_due_deboli_con_la_seconda_tonica (§D.25 b, 2026-10-14): due
      vocali deboli, la seconda tonica («ru-ì-na», «Lu-ì-gi»), salvo la u
      dopo q e g, la i solo grafica e i dittonghi di PhonItalia («più»,
      «fiume»)."""
    i_grafica_dopo = (nessi.get("nesso_tonico_in_fine_di_verso") or {}).get("i_solo_grafica_dopo") or ()
    tonica = _lettera_tonica(lettere, sillabe, accento, lessico_phonitalia, i_grafica_dopo)
    if tonica is None:
        return None
    sillaba_tonica = _sillaba_della_lettera(sillabe, tonica)
    divisioni: list[tuple[int, str | None, str]] = []

    regola = nessi.get("nesso_tonico_in_fine_di_verso")
    if regola and in_fine_di_verso and tonica + 1 < len(lettere):
        dopo = tonica + 1
        if dopo in h_mute:
            # S19: «ahi» in fine di verso si divide come «mai».
            dopo += 1
        coppia = _base(lettere[tonica]) + _base(lettere[dopo])
        if (
            lettere[dopo] in VOCALI
            and _sillaba_della_lettera(sillabe, dopo) == sillaba_tonica
            and coppia not in (regola.get("eccezioni") or [])
        ):
            divisioni.append((tonica, regola.get("motivo"), "nesso_tonico_in_fine_di_verso"))

    prima = tonica - 1
    stessa_sillaba = prima >= 0 and lettere[prima] in VOCALI and _sillaba_della_lettera(sillabe, prima) == sillaba_tonica
    regola = nessi.get("iato_di_forte_e_debole_tonica")
    if (
        regola
        and stessa_sillaba
        and _base(lettere[tonica]) in "iu"
        and lettere[tonica] not in VOCALI_DIERESI
        and lettere[prima] in VOCALI_FORTI
    ):
        divisioni.append((prima, regola.get("motivo"), "iato_di_forte_e_debole_tonica"))

    regola = nessi.get("iato_di_due_deboli_con_la_seconda_tonica")
    if (
        regola
        and stessa_sillaba
        and _base(lettere[tonica]) in "iu"
        and lettere[tonica] not in VOCALI_DIERESI
        and lettere[prima] in VOCALI_DEBOLI
    ):
        davanti = lettere[prima - 1] if prima > 0 else ""
        u_semiconsonante = _base(lettere[prima]) == "u" and davanti in (regola.get("u_non_vocale_dopo") or [])
        i_grafica = _base(lettere[prima]) == "i" and davanti in (regola.get("i_solo_grafica_dopo") or [])
        dati = lessico_phonitalia.dati if lessico_phonitalia is not None else {}
        # Nelle forme con elisione si cerca la parte dopo l'apostrofo.
        voce = lettere[max(lettere.rfind("'"), lettere.rfind("’")) + 1 :]
        dittongo = _con_l_accento_grave(voce) in set(dati.get("dittongo_prima_della_tonica") or [])
        # Con la i prima della u tonica («fiume», «più», «piuma») la lingua
        # ha quasi sempre la semiconsonante: lo iato si dà solo se PhonItalia
        # lo trascrive (la parola ha la lettera tonica in vocale_tonica e non
        # è fra i dittonghi). Con la u prima della i tonica («ruina») basta la
        # regola.
        iato_attestato = voce in (dati.get("vocale_tonica") or {}) and not dittongo
        if _base(lettere[prima]) == "i" and not iato_attestato:
            dittongo = True
        # Le parole che Menichetti dà con lo iato anche dove PhonItalia ha
        # la semiconsonante («diurno», p. 309), e i composti di «chi»
        # («chi-un-que»).
        if voce in (regola.get("iato_comunque") or []):
            dittongo = i_grafica = False
        if not (u_semiconsonante or i_grafica or dittongo):
            divisioni.append((prima, regola.get("motivo"), "iato_di_due_deboli_con_la_seconda_tonica"))

    return (tonica, divisioni) if divisioni else None


_GRAVE = str.maketrans("áéíóú", "àèìòù")


def _con_l_accento_grave(parola: str) -> str:
    """La parola con gli accenti acuti resi gravi («piú» -> «più»), come
    nell'elenco dittongo_prima_della_tonica."""
    return parola.translate(_GRAVE)


def _dividi(
    lettere: str,
    forza_iato_ultimo_gruppo: bool,
    separa: frozenset[int] = frozenset(),
    h_mute: frozenset[int] = frozenset(),
) -> tuple[list[str], list[str], list[tuple[int, ...]], list[bool], list[list[int]]]:
    """I passi 1-3 di `sillaba()`: gruppi vocalici, nuclei, sillabe.

    Restituisce le sillabe, i nuclei, le giunture ambigue di ogni nucleo
    (la lettera della parola da cui comincia ciascuna), per ogni confine fra due nuclei se sta dentro lo stesso
    gruppo vocalico, e i gruppi (indici delle lettere vocali).

    `separa` (regole provvisorie del 2026-10-08): le posizioni j delle lettere per
    cui la giuntura fra la lettera j e la j + 1 è divisa da una regola dei
    nessi (sezione nessi_vocalici, regole S17 e S18).

    `h_mute` (regola provvisoria S19 del 2026-10-13): le posizioni delle h
    solo grafiche fra due vocali («ahi», «ahimè»). Non dividono il gruppo
    vocalico: le due vocali formano un nesso come in «mai», e la h torna
    nella sillaba della vocale che la segue.
    """
    indici_vocali = [i for i, c in enumerate(lettere) if c in VOCALI]

    # Passo 1: si raggruppano gli indici delle vocali che sono consecutivi
    # nella parola (nessuna consonante in mezzo, o solo una h muta), così
    # da isolare i "gruppi vocalici" da scomporre in nuclei al passo
    # successivo.
    gruppi: list[list[int]] = []
    corrente = [indici_vocali[0]]
    for i in indici_vocali[1:]:
        if i == corrente[-1] + 1 or (i == corrente[-1] + 2 and corrente[-1] + 1 in h_mute):
            corrente.append(i)
        else:
            gruppi.append(corrente)
            corrente = [i]
    gruppi.append(corrente)

    # Le eventuali consonanti prima della prima vocale e dopo l'ultima
    # (es. la "s" iniziale di "sto", o la "r" finale di "per") non fanno
    # parte di nessun confine fra sillabe: si attaccano rispettivamente
    # alla prima e all'ultima sillaba così come sono.
    prefisso = lettere[: gruppi[0][0]]
    suffisso = lettere[gruppi[-1][-1] + 1 :]

    # Passo 2: ogni gruppo vocalico viene scomposto nei suoi nuclei
    # sillabici (una parola può avere più di un gruppo, es. "ca-o-s").
    nuclei: list[str] = []
    # Per ogni nucleo, le sue giunture ambigue (un bivio ciascuna), con la
    # lettera j della parola da cui comincia ciascuna (giuntura fra j e j + 1).
    giunture_ambigue: list[tuple[int, ...]] = []
    # Per ogni confine fra un nucleo e il successivo, registriamo se il
    # confine sta dentro lo stesso gruppo vocalico originario (True, nessuna
    # consonante in mezzo, es. fra "a" e "iuo" in "aiuola") oppure fra due
    # gruppi diversi (False, con consonanti da dividere in mezzo).
    confine_stesso_gruppo: list[bool] = []

    for indice_gruppo, gruppo in enumerate(gruppi):
        testo_gruppo = "".join(lettere[i] for i in gruppo)
        forza_iato = forza_iato_ultimo_gruppo and indice_gruppo == len(gruppi) - 1
        # La lettera prima del gruppo serve a riconoscere la u di qu e gu.
        precedente = lettere[gruppo[0] - 1] if gruppo[0] > 0 else ""
        separa_locale = frozenset(k for k in range(len(gruppo) - 1) if gruppo[k] in separa)
        segmenti = _segmenta_nuclei(testo_gruppo, forza_iato=forza_iato, precedente=precedente, separa=separa_locale)
        nel_gruppo = 0
        for j, (testo_nucleo, ambigue) in enumerate(segmenti):
            nuclei.append(testo_nucleo)
            giunture_ambigue.append(tuple(gruppo[nel_gruppo + k] for k in ambigue))
            nel_gruppo += len(testo_nucleo)
            if j > 0:
                confine_stesso_gruppo.append(True)
        if indice_gruppo < len(gruppi) - 1:
            confine_stesso_gruppo.append(False)

    # Le consonanti che stanno fra un gruppo vocalico e il successivo (es.
    # la "n" fra "ca" e "e" in "canoe") vanno divise secondo le regole
    # italiane per essere assegnate correttamente alla sillaba precedente
    # o a quella seguente.
    infissi = []
    for k in range(len(gruppi) - 1):
        inizio = gruppi[k][-1] + 1
        fine = gruppi[k + 1][0]
        infissi.append(lettere[inizio:fine])

    # Passo 3: si ricompongono le sillabe finali, attaccando a ciascun
    # nucleo le consonanti che gli spettano (prefisso/suffisso della
    # parola, e le porzioni di consonanti intermedie decise sopra).
    sillabe = [""] * len(nuclei)
    sillabe[0] = prefisso + nuclei[0]
    indice_infisso = 0
    for i in range(1, len(nuclei)):
        if confine_stesso_gruppo[i - 1]:
            # Nessuna consonante da dividere: i due nuclei erano nello
            # stesso gruppo vocalico.
            sillabe[i] = nuclei[i]
        else:
            coda, onset = _dividi_gruppo_consonantico(infissi[indice_infisso])
            indice_infisso += 1
            sillabe[i - 1] += coda
            sillabe[i] = onset + nuclei[i]
    sillabe[-1] += suffisso
    if h_mute:
        sillabe = _rimetti_h_mute(lettere, sillabe, h_mute)
    return sillabe, nuclei, giunture_ambigue, confine_stesso_gruppo, gruppi


def _rimetti_h_mute(lettere: str, sillabe: list[str], h_mute: frozenset[int]) -> list[str]:
    """Le sillabe con le h mute rimesse al loro posto: ciascuna nella
    sillaba della vocale che la segue («ahi», «a-hi», «ahi-mè»). Le sillabe
    calcolate senza le h, messe una dopo l'altra, danno la parola senza le
    h; quelle che escono di qui ridanno la parola intera."""
    sillaba_di: list[int] = []
    for indice, testo in enumerate(sillabe):
        sillaba_di += [indice] * len(testo)
    nuove = [""] * len(sillabe)
    k = 0
    for i, c in enumerate(lettere):
        # k è l'indice, nella parola senza h, della lettera i o (se la
        # lettera i è una h muta) di quella che la segue.
        nuove[sillaba_di[k]] += c
        if i not in h_mute:
            k += 1
    return nuove


def _h_mute(lettere: str, nessi_vocalici: dict | None) -> frozenset[int]:
    """Regola provvisoria S19 (2026-10-13, §C.13; sezione nessi_vocalici,
    h_muta_fra_vocali): nelle parole dichiarate («ahi», «ohi», «ahimè»,
    «ohimè») le posizioni delle h fra due vocali, che sono solo grafiche.
    Insieme vuoto per tutte le altre parole e senza la sezione."""
    regola = (nessi_vocalici or {}).get("h_muta_fra_vocali") or {}
    if lettere not in (regola.get("parole") or []):
        return frozenset()
    return frozenset(
        i
        for i in range(1, len(lettere) - 1)
        if lettere[i] == "h" and lettere[i - 1] in VOCALI and lettere[i + 1] in VOCALI
    )


def _pronuncia_straniera(parola: str, lettere: str, lessico_accenti) -> RisultatoSillabazione | None:
    """Le parole straniere con la loro pronuncia, dalla sezione
    `pronuncia_straniera` del lessico verificato (regola provvisoria S20,
    2026-10-14): «tutte le parole non italiane dovrebbero in linea di
    principio serbare la sillabazione che hanno nella lingua di
    appartenenza» (Menichetti, Metrica italiana, p. 297); «con vocaboli
    stranieri, dovrebbe esser tenuto conto della loro pronuncia» (p. 318).
    La voce dà le sillabe pronunciate, scritte con tutte le lettere della
    parola («ver», «sailles»), e la tonica; la parola non ha bivi. Senza
    la sezione, o per una parola che non c'è, None."""
    if lessico_accenti is None:
        return None
    voce = (lessico_accenti.dati.get("pronuncia_straniera") or {}).get(lettere)
    if voce is None:
        return None
    sillabe = []
    inizio = 0
    for s in voce["sillabe"]:
        sillabe.append(parola[inizio : inizio + len(s)])
        inizio += len(s)
    return RisultatoSillabazione(
        sillabe=tuple(sillabe), accento_lessicale=voce["tonica"], bivi=(), fonte_accento="verificato"
    )


def lettere_lette(parola: str, regola: dict | None) -> str:
    """Sezione `nessi_vocalici`, `y_e_j`: la parola in minuscolo, con una `i`
    al posto della `y` o della `j` che vale una vocale (Menichetti, Metrica
    italiana, 1993, pp. 185, 297, 318). Davanti a vocale `y` e `j` sono
    semiconsonanti e restano («yacht», «jeri»); dopo una vocale fanno
    dittongo con lei e restano («Bombay», «Royal»); dopo consonante o fra
    consonanti valgono una `i` («Molly» -> «molli», «jntra» -> «intra»,
    «empj» -> «empi»). L'apostrofo dell'elisione non separa («j'ai»). Senza
    la voce la parola resta com'è; gli indici non cambiano."""
    lettere = parola.lower()
    da_leggere = set((regola or {}).get("lettere") or [])
    if not da_leggere or not any(c in da_leggere for c in lettere):
        return lettere
    nuove = []
    for k, c in enumerate(lettere):
        seguente = lettere[k + 1 :].lstrip("'’")[:1]
        precedente = lettere[k - 1] if k > 0 else ""
        if c in da_leggere and seguente not in VOCALI and precedente not in VOCALI:
            nuove.append("i")
        else:
            nuove.append(c)
    return "".join(nuove)


def sillaba(
    parola: str,
    lessico_accenti=None,
    desinenze=None,
    lessico_stimato=None,
    cultismi_forza_iato: list[str] | None = None,
    lessico_phonitalia=None,
    nessi_vocalici: dict | None = None,
    in_fine_di_verso: bool = False,
) -> RisultatoSillabazione:
    """Sillaba una singola parola e, se possibile, indica dove cade
    l'accento tonico.

    `cultismi_forza_iato` (Menichetti, Metrica italiana, 1993, pp. 210-218;
    sezione `sineresi_dieresi_menichetti` di regole/scansione.yaml): elenco
    di desinenze dotte (es. "logia", "crazia") per cui l'ultimo gruppo
    vocalico della parola, quando l'accento cade sulla `i` (non «miseria»),
    è risolto a iato anziché a dittongo.

    `nessi_vocalici` (Menichetti, Metrica italiana, 1993, cap. 3, pp. 185-296):
    la sezione omonima di regole/scansione.yaml, con le letture alternative
    dei nessi di due vocali. `in_fine_di_verso` indica se la parola è
    l'ultima del verso, dove le norme sulla dieresi d'eccezione e sui nessi
    finali mutano. Senza la sezione non si aggiunge nessun bivio.

    Come funziona, in parole semplici:
    1. Si individuano tutte le vocali della parola e si raggruppano quelle
       consecutive (una parola può avere gruppi di vocali separati da
       consonanti, come "ca-sa", oppure gruppi di più vocali di fila, come
       in "aiuola").
    2. Ogni gruppo di vocali viene scomposto in una o più sillabe (nuclei),
       usando le regole viste sopra; per ogni giuntura ambigua fra due
       vocali si registra un Bivio.
    3. Le consonanti fra un nucleo e l'altro vengono divise secondo le
       regole italiane, per ricomporre sillabe leggibili come testo.
    4. Se il poeta ha scritto l'accento dentro la parola («fólgore»), la
       sillaba tonica è quella. Altrimenti, se è disponibile un lessico di
       accenti (parole già verificate a mano, oppure un dizionario aperto
       come PhonItalia, oppure regole di desinenza, oppure una stima
       automatica), si cerca in quell'ordine di priorità dove cade
       l'accento tonico della parola. Il primo livello che trova una
       risposta vince; se nessuno la trova, l'accento resta sconosciuto
       (None), non viene indovinato.
    5. Con la sezione `nessi_vocalici`, si aggiungono i bivi che dipendono
       dall'accento: la sineresi di due vocali forti («vedea») e, in fine
       di verso, lo iato di due vocali deboli («colui»). La lettura di
       partenza, e quindi il conteggio, non cambia.
    """
    lettere_originali = parola.lower()
    straniera = _pronuncia_straniera(parola, lettere_originali, lessico_accenti)
    if straniera is not None:
        return straniera
    lettere = lettere_lette(parola, (nessi_vocalici or {}).get("y_e_j"))
    indici_vocali = [i for i, c in enumerate(lettere) if c in VOCALI]
    if not indici_vocali:
        # Parola senza vocali: non ha sillabe da contare né un accento da
        # cercare, perché ogni sillaba si costruisce attorno a una vocale.
        # Vale per le elisioni («se 'l Cônt», «d' nen») e anche per sigle,
        # lettere e onomatopee («F. T.», «UFFICIO B», «Zz»), di cui il testo
        # non scrive la pronuncia.
        return RisultatoSillabazione(sillabe=(), accento_lessicale=None, bivi=())

    # Regola confermata il 2026-09-23 (da Menichetti): se la
    # parola termina con una desinenza dotta nota, l'ultimo gruppo
    # vocalico va risolto a iato invece che al default dittongo.
    # Dal 2026-10-07 solo se l'accento cade sulla i della desinenza
    # («nostalgìa», non «misèria», «fùria»): si cerca l'accento sulla
    # parola letta col dittongo, dove la i accentata sta nell'ultima
    # sillaba. Se nessuna fonte conosce l'accento vale la desinenza.
    forza_iato_ultimo_gruppo = bool(cultismi_forza_iato) and any(
        lettere.endswith(desinenza) for desinenza in cultismi_forza_iato
    )
    if forza_iato_ultimo_gruppo:
        col_dittongo = sillaba(parola, lessico_accenti, desinenze, lessico_stimato, None, lessico_phonitalia)
        if col_dittongo.accento_lessicale is not None:
            forza_iato_ultimo_gruppo = col_dittongo.accento_lessicale == len(col_dittongo.sillabe) - 1

    # Regola provvisoria S19 (2026-10-13): in «ahi», «ahimè» la h fra due
    # vocali non divide la parola.
    h_mute = _h_mute(lettere, nessi_vocalici)
    sillabe, nuclei, giunture_ambigue, confine_stesso_gruppo, gruppi = _dividi(
        lettere, forza_iato_ultimo_gruppo, h_mute=h_mute
    )

    # Ogni giuntura ambigua diventa un vero e proprio oggetto Bivio, da
    # restituire insieme al risultato: una sillaba come "miei" ne ha due,
    # entrambi con la posizione di quella sillaba.
    bivi = _bivi_dei_nuclei(nuclei, giunture_ambigue, confine_stesso_gruppo, nessi_vocalici, h_mute)

    # Passo 4: si cerca l'accento tonico della parola, provando le fonti
    # disponibili in ordine di affidabilità decrescente. Ci si ferma alla
    # prima che dà una risposta; se nessuna la dà, l'accento resta ignoto.
    n_sillabe = len(sillabe)

    # Fonte più sicura di tutte: l'accento scritto nel testo. Conta come il
    # lessico verificato a mano, e lo precede: «àncora» scritto così è il
    # sostantivo, anche se nel lessico «ancora» è l'avverbio.
    accento_lessicale = _tonica_da_accento_scritto(lettere, sillabe)
    fonte_accento = "verificato" if accento_lessicale is not None else None

    # Fonte più affidabile dopo il testo: un lessico curato a mano (parola
    # per parola, verificata da una persona), se è stato fornito.
    if accento_lessicale is None and lessico_accenti is not None:
        voci = lessico_accenti.dati.get("voci", {})
        voce = voci.get(lettere_originali) or voci.get(lettere)
        if voce is not None:
            accento_lessicale = voce["tonica"]
            fonte_accento = "verificato"

    # Seconda fonte, meno affidabile della prima ma specifica per la
    # parola (non una regola generica): un dizionario fonologico aperto
    # (PhonItalia, Goslin et al. 2014). Viene prima delle desinenze: la
    # parola intera vale più della sua terminazione.
    if accento_lessicale is None and lessico_phonitalia is not None:
        voci = lessico_phonitalia.dati.get("voci", {})
        voce = voci.get(lettere_originali, voci.get(lettere))
        if voce is not None and 0 <= voce < n_sillabe:
            accento_lessicale = voce
            fonte_accento = "phonitalia"

    # Terza fonte, meno affidabile ancora: se la parola termina con una
    # desinenza nota (Canepari, Manuale di pronuncia italiana, 1999²), si
    # deduce a che distanza dalla fine cade l'accento.
    if accento_lessicale is None and desinenze is not None:
        from metrica.desinenze import indice_tonico_da_desinenza, trova_regola

        regola = trova_regola(lettere_originali, desinenze) or trova_regola(lettere, desinenze)
        if regola is not None:
            indice = indice_tonico_da_desinenza(n_sillabe, regola["distanza_da_fine"])
            if indice is not None:
                accento_lessicale = indice
                fonte_accento = "desinenza"

    # Quarta fonte, la meno affidabile: una stima calcolata automaticamente
    # in precedenza da un programma esterno (espeak-ng), usata solo come
    # ultimo ripiego quando non c'è nient'altro.
    if accento_lessicale is None and lessico_stimato is not None:
        voci = lessico_stimato.dati.get("voci", {})
        voce = voci.get(lettere_originali, voci.get(lettere))
        if voce is not None and 0 <= voce < n_sillabe:
            accento_lessicale = voce
            fonte_accento = "stimato"

    # Forme con elisione (2026-10-07): i lessici contengono le parole
    # intere, non «dell'anima» o «quest'anima». Se dopo l'ultimo apostrofo
    # c'è una parola di almeno due sillabe, il suo accento vale per la
    # forma intera, contato dall'inizio della forma, a meno che la forma
    # intera non abbia già un accento da una fonte affidabile almeno
    # quanto. I monosillabi («com'è») restano all'indice delle parole
    # brevi (metrica/accento_frase.py), come gli altri monosillabi.
    dopo = lettere.replace("’", "'").rsplit("'", 1)[-1] if ("'" in lettere or "’" in lettere) else ""
    if dopo:
        r_dopo = sillaba(dopo, lessico_accenti, desinenze, lessico_stimato, cultismi_forza_iato, lessico_phonitalia)
        sillabe_prima = n_sillabe - len(r_dopo.sillabe)
        if (
            r_dopo.accento_lessicale is not None
            and len(r_dopo.sillabe) >= 2
            and sillabe_prima >= 0
            and _RANGO_FONTE[r_dopo.fonte_accento] < _RANGO_FONTE.get(fonte_accento, len(_RANGO_FONTE))
        ):
            accento_lessicale = sillabe_prima + r_dopo.accento_lessicale
            fonte_accento = r_dopo.fonte_accento

    # Passo 5 (2026-10-07, provvisorio): le letture alternative dei nessi
    # di due vocali secondo Menichetti, cap. 3. Vengono dopo l'accento
    # perché ne dipendono. Dal 2026-10-08, in forma provvisoria, due
    # regole dei nessi (S17 e S18) cambiano anche la lettura di partenza: il
    # nesso si divide, e la lettura unita diventa l'alternativa.
    iato_in_fine = False
    if nessi_vocalici:
        da_dividere = _nessi_da_dividere(
            lettere, sillabe, accento_lessicale, lessico_phonitalia, nessi_vocalici, in_fine_di_verso, h_mute
        )
        if da_dividere:
            tonica, divisioni = da_dividere
            separa = frozenset(j for j, _, _ in divisioni)
            sillabe, nuclei, giunture_ambigue, confine_stesso_gruppo, gruppi = _dividi(
                lettere, forza_iato_ultimo_gruppo, separa, h_mute
            )
            accento_lessicale = _sillaba_della_lettera(sillabe, tonica)
            if fonte_accento is None and lettere[tonica] in VOCALI_ACCENTATE:
                fonte_accento = "verificato"  # accento scritto, ora in una parola di più sillabe
            bivi = _bivi_dei_nuclei(nuclei, giunture_ambigue, confine_stesso_gruppo, nessi_vocalici, h_mute) + tuple(
                Bivio(
                    tipo="sineresi_dieresi",
                    posizione=_sillaba_della_lettera(sillabe, j),
                    letture=("iato", "dittongo"),
                    motivo=motivo,
                    lettera=j,
                )
                for j, motivo, _ in sorted(divisioni)
            )
            iato_in_fine = any(regola == "nesso_tonico_in_fine_di_verso" for _, _, regola in divisioni)
        bivi += _sineresi_di_vocali_forti(
            nuclei,
            confine_stesso_gruppo,
            accento_lessicale,
            nessi_vocalici.get("sineresi_di_vocali_forti") or {},
            in_fine_di_verso,
            gruppi,
        )
        if in_fine_di_verso and not iato_in_fine:
            bivi += _iato_finale_di_vocali_deboli(
                lettere, gruppi, nuclei, accento_lessicale, nessi_vocalici.get("dieresi_in_fine_di_verso") or {}
            )
        regola_u = nessi_vocalici.get("u_semiconsonante")
        if regola_u:
            bivi = tuple(
                b for b in bivi if not _u_semiconsonante_non_divisibile(lettere, sillabe, accento_lessicale, b, regola_u)
            )
        regola_numerali = nessi_vocalici.get("numerali_composti")
        if regola_numerali:
            bivi = tuple(b for b in bivi if not _confine_numerale_composto(lettere, b, regola_numerali))
        regola_decalogo = nessi_vocalici.get("decalogo")
        if regola_decalogo:
            tonica_lettera = lettera_tonica(
                parola,
                RisultatoSillabazione(sillabe=tuple(sillabe), accento_lessicale=accento_lessicale, bivi=()),
                lessico_phonitalia,
            )
            bivi = tuple(
                b
                for b in bivi
                if not _escluso_dal_decalogo(
                    lettere,
                    b,
                    regola_decalogo,
                    tonica_lettera=tonica_lettera,
                    in_fine_di_verso=in_fine_di_verso,
                )
            )
        bivi += _trittongo(lettere, sillabe, nessi_vocalici.get("trittongo") or {}, in_fine_di_verso)
        sillabe, accento_lessicale, bivi = _sineresi_di_partenza(sillabe, accento_lessicale, bivi)

    sillabe_finali = _ricuce_sillabe(lettere_originali, sillabe) if lettere != lettere_originali else tuple(sillabe)
    return RisultatoSillabazione(
        sillabe=sillabe_finali,
        accento_lessicale=accento_lessicale,
        bivi=bivi,
        fonte_accento=fonte_accento,
        iato_in_fine_di_verso=iato_in_fine,
    )
