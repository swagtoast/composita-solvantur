"""Il reticolo delle letture di un verso: tutte le realizzazioni prosodiche in parallelo.

Riferimento bibliografico: Aldo Menichetti, Metrica italiana, Padova, Antenore,
1993, cap. 2, pp. 89-172.

A partire dai bivi prosodici individuati da `metrica/scansione.py` (sinalefe o
dialefe, dittongo o iato, sineresi o iato), il modulo enumera tutte le
combinazioni ammissibili e ricalcola per ciascuna la divisione sillabica, la
notazione ritmica ˘/´, la clausola, la denominazione tradizionale e le sequenze
podiche. Nessuna lettura viene privilegiata sul verso isolato: la selezione
avviene solo a livello del componimento o del macrotesto (`metrica/ipotesi.py`).

Oltre la soglia computazionale `bivi_massimi` dichiarata in `regole/scansione.yaml`
il verso conserva la sola lettura di partenza e dichiara `completo = False`.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations

from metrica.accento import fondi_le_sinalefi, simboli_delle_sillabe
from metrica.piedi import SequenzaDiPiedi, sequenze_di_piedi
from metrica.scansione import (
    DA_STABILIRE,
    RisultatoScansione,
    clausola_del_verso,
    denominazione_tradizionale,
    indici_giunture,
    posizioni,
    sillaba_parole,
    tokenizza,
)
from metrica.sillabazione import Bivio, RisultatoSillabazione, lettera_tonica

# Rispecchia _CORREZIONE_CLAUSOLA di metrica/scansione.py: il numero del
# nome del verso è quello delle posizioni più questa correzione.
_CORREZIONE_CLAUSOLA = {"tronca": 1, "piana": 0, "sdrucciola": -1, "bisdrucciola": -2, "trisdrucciola": -3}


@dataclass(frozen=True)
class Lettura:
    """Una lettura del verso.

    - scelte: gli indici (in `scansione.bivi`) dei bivi letti con la
      lettura alternativa; vuoto per la lettura di partenza;
    - posizioni, clausola, denominazione: come in RisultatoScansione;
    - misura: il numero del nome del verso (11 per l'endecasillabo, anche
      tronco o sdrucciolo; 15 per il «verso di 15»), None se il nome è da
      stabilire;
    - simboli: la notazione ˘/´ (None dove manca il simbolo), un simbolo
      per posizione;
    - parole: per ogni posizione la prima e l'ultima parola che vi cadono;
    - piedi: le sequenze di piedi della notazione (metrica/piedi.py);
    - sillabe: le sillabe di ogni parola in questa lettura (con la grafia
      in minuscolo del sillabatore);
    - sinalefi: gli indici delle sillabe (contate di seguito su tutto il
      verso, prima delle sinalefi) dopo cui c'è una sinalefe;
    - simboli_sillabe: il simbolo di ogni sillaba prima delle sinalefi
      (servono, dal 2026-10-13, a mettere i simboli sotto le vocali del
      verso: metrica/scansione_sillabica.py).
    """

    scelte: tuple[int, ...]
    posizioni: int
    clausola: str
    denominazione: str
    misura: int | None
    simboli: tuple[str | None, ...]
    parole: tuple[tuple[int, int], ...]
    piedi: tuple[SequenzaDiPiedi, ...]
    sillabe: tuple[tuple[str, ...], ...] = ()
    sinalefi: tuple[int, ...] = ()
    simboli_sillabe: tuple[str | None, ...] = ()
    clausola_verificata: bool = True
    clausola_fonte: str | None = "verificato"


@dataclass(frozen=True)
class ReticoloDelVerso:
    """Tutte le letture di un verso.

    - verso: il testo scandito;
    - scansione: il risultato di posizioni(), con i bivi;
    - letture: la prima è quella di partenza;
    - completo: falso se il programma non ha enumerato tutte le letture
      (troppi bivi, o la sezione reticolo assente), e allora c'è solo la
      lettura di partenza;
    - parola_del_bivio: per ogni bivio di `scansione.bivi`, l'indice della
      sua parola (tokenizza) se è dentro una parola, None se è fra due.
    """

    verso: str
    scansione: RisultatoScansione
    letture: tuple[Lettura, ...]
    completo: bool
    parola_del_bivio: tuple[int | None, ...] = ()
    # Dal 2026-10-14: le divisioni del verso in due membri, versi doppi e
    # composti (metrica/versi_doppi.py); vuoto senza la sezione versi_doppi.
    divisioni: tuple = ()


def _confini(sillabe: tuple[str, ...]) -> set[int]:
    """Le lettere della parola da cui comincia una sillaba, tranne la prima."""
    confini = set()
    inizio = 0
    for s in sillabe[:-1]:
        inizio += len(s)
        confini.add(inizio)
    return confini


def _sillabe_da_confini(parola: str, confini: set[int]) -> tuple[str, ...]:
    tagli = [0, *sorted(confini), len(parola)]
    return tuple(parola[a:b] for a, b in zip(tagli, tagli[1:]))


def _lettera_della_sillaba(sillabe: tuple[str, ...], j: int) -> int:
    fine = 0
    for indice, s in enumerate(sillabe):
        fine += len(s)
        if j < fine:
            return indice
    return len(sillabe) - 1


def _parola_alternativa(
    parola: str,
    r: RisultatoSillabazione,
    bivi: list[Bivio],
    lessico_phonitalia=None,
    y_e_j: dict | None = None,
) -> RisultatoSillabazione:
    """La sillabazione della parola con i bivi dati letti con
    l'alternativa: si aggiunge o si toglie il confine di sillaba nella
    giuntura del bivio (campo `lettera`), e si ritrova la sillaba tonica
    dalla sua lettera.

    Se l'accento della parola è noto ma non si sa su quale lettera cada,
    resta noto solo se la divisione o l'unione non tocca la sillaba
    tonica; altrimenti diventa ignoto (None): meglio non saperlo che
    indovinarlo."""
    lettere = "".join(r.sillabe)
    confini = _confini(r.sillabe)
    tonica = lettera_tonica(parola, r, lessico_phonitalia=lessico_phonitalia, y_e_j=y_e_j)
    accento = r.accento_lessicale
    iato_in_fine = r.iato_in_fine_di_verso
    for b in bivi:
        confine = b.lettera + 1
        if b.letture[0] in ("dittongo", "sineresi"):
            confini.add(confine)
        else:
            confini.discard(confine)
            if iato_in_fine and tonica is not None and b.lettera == tonica:
                # Si riunisce il nesso tonico che la regola S17 divideva
                # in fine di verso («ma-i» -> «mai»).
                iato_in_fine = False
    sillabe = _sillabe_da_confini(lettere, confini)
    if tonica is not None:
        accento = _lettera_della_sillaba(sillabe, tonica)
    elif accento is not None:
        # La sillaba tonica di partenza, in lettere: se un confine nuovo
        # o tolto vi cade dentro o al suo bordo, non si sa più dove sia
        # l'accento.
        inizio = sum(len(s) for s in r.sillabe[:accento])
        fine = inizio + len(r.sillabe[accento])
        toccata = any(inizio <= b.lettera < fine or b.lettera + 1 == inizio for b in bivi)
        if toccata:
            accento = None
        else:
            prima = sum(1 for c in confini if c <= inizio)
            accento = prima
    return replace(r, sillabe=sillabe, accento_lessicale=accento, iato_in_fine_di_verso=iato_in_fine)


def _lettura(
    scelte: tuple[int, ...],
    parole: list[str],
    risultati_parole: list[RisultatoSillabazione],
    bivi_interni: list[tuple[int, Bivio]],
    giunture: list[tuple[int, Bivio]],
    n_bivi_interni: int,
    in_sospeso: bool,
    regole,
    lessico_phonitalia=None,
) -> Lettura:
    """Una lettura del verso, con le scelte date (indici nei bivi del
    verso: prima quelli dentro le parole, poi quelli fra le parole, come
    in posizioni())."""
    scelte_set = set(scelte)
    per_parola: dict[int, list[Bivio]] = {}
    for indice, (k, b) in enumerate(bivi_interni):
        if indice in scelte_set:
            per_parola.setdefault(k, []).append(b)
    y_e_j = (regole.dati.get("nessi_vocalici") or {}).get("y_e_j")
    risultati = [
        _parola_alternativa(p, r, per_parola[k], lessico_phonitalia=lessico_phonitalia, y_e_j=y_e_j)
        if k in per_parola
        else r
        for k, (p, r) in enumerate(zip(parole, risultati_parole))
    ]
    simboli_meccanici, parola_della_sillaba = simboli_delle_sillabe(parole, risultati, regole)

    fine_sillabe = []
    totale = 0
    for r in risultati:
        totale += len(r.sillabe)
        fine_sillabe.append(totale)
    indici_sinalefe = set()
    for indice, (i, b) in enumerate(giunture):
        alternativa = n_bivi_interni + indice in scelte_set
        lettura = b.letture[1] if alternativa else b.letture[0]
        if lettura == "sinalefe":
            indici_sinalefe.add(fine_sillabe[i] - 1)
    simboli, parole_fuse = fondi_le_sinalefi(simboli_meccanici, parola_della_sillaba, indici_sinalefe, regole)

    nome_clausola, verificata, fonte_clausola = clausola_del_verso(parole, risultati, regole)
    n = len(simboli)
    if in_sospeso or nome_clausola == DA_STABILIRE:
        denominazione, misura = DA_STABILIRE, None
    else:
        denominazione = denominazione_tradizionale(n, nome_clausola)
        misura = n + _CORREZIONE_CLAUSOLA[nome_clausola]
    return Lettura(
        scelte=scelte,
        posizioni=n,
        clausola=nome_clausola,
        denominazione=denominazione,
        misura=misura,
        simboli=simboli,
        parole=parole_fuse,
        piedi=sequenze_di_piedi(simboli, regole, parole_fuse),
        sillabe=tuple(r.sillabe for r in risultati),
        sinalefi=tuple(sorted(indici_sinalefe)),
        simboli_sillabe=tuple(simboli_meccanici),
        clausola_verificata=verificata,
        clausola_fonte=fonte_clausola,
    )


def reticolo_del_verso(
    verso: str,
    regole,
    lessico_accenti,
    desinenze=None,
    lessico_stimato=None,
    lessico_phonitalia=None,
    divisioni: bool = True,
) -> ReticoloDelVerso:
    """Tutte le letture del verso, dalla partenza alla più lontana: prima
    quella senza scelte alternative, poi quelle con una, con due, e così
    via; a parità, nell'ordine dei bivi nel verso. Con `divisioni` (e la
    sezione versi_doppi delle regole) anche le divisioni del verso in due
    membri (metrica/versi_doppi.py)."""
    scansione = posizioni(verso, regole, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia)
    cultismi_forza_iato = regole.dati.get("sineresi_dieresi_menichetti", {}).get("desinenze_dotte_forza_iato")
    parole = tokenizza(verso)
    risultati_parole = sillaba_parole(
        parole,
        lessico_accenti,
        desinenze,
        lessico_stimato,
        cultismi_forza_iato,
        lessico_phonitalia,
        regole.dati.get("nessi_vocalici"),
    )
    # I bivi di posizioni(), nello stesso ordine: prima quelli dentro le
    # parole, parola per parola, poi quelli delle giunture.
    bivi_interni = [(k, b) for k, r in enumerate(risultati_parole) for b in r.bivi]
    indici = indici_giunture(parole, regole)
    giunture = list(zip(indici, scansione.bivi[len(bivi_interni) :]))
    assert len(bivi_interni) + len(giunture) == len(scansione.bivi)
    assert all(b.tipo == "sinalefe_dialefe" for _, b in giunture)

    parametri = regole.dati.get("reticolo")
    b = len(scansione.bivi)
    completo = parametri is not None and b <= parametri["bivi_massimi"]
    if completo:
        insiemi = [s for k in range(b + 1) for s in combinations(range(b), k)]
    else:
        insiemi = [()]
    in_sospeso = bool(scansione.in_sospeso)
    letture = tuple(
        _lettura(
            s,
            parole,
            risultati_parole,
            bivi_interni,
            giunture,
            len(bivi_interni),
            in_sospeso,
            regole,
            lessico_phonitalia=lessico_phonitalia,
        )
        for s in insiemi
    )
    parola_del_bivio = tuple(k for k, _ in bivi_interni) + tuple(None for _ in giunture)
    trovate = ()
    if divisioni:
        from metrica.versi_doppi import divisioni_del_verso

        trovate = divisioni_del_verso(
            verso, letture[0], regole, (lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia)
        )
    return ReticoloDelVerso(
        verso=verso,
        scansione=scansione,
        letture=letture,
        completo=completo,
        parola_del_bivio=parola_del_bivio,
        divisioni=trovate,
    )


def _articolata(parola: str) -> str:
    return f"«{parola}»"


def descrivi_scelte(reticolo: ReticoloDelVerso, lettura: Lettura) -> str:
    """Le scelte della lettura in parole: «dialefe fra «via» ed «era»»,
    «iato: «pi-e-tà»» (la parola con le sillabe di quella lettura, che
    distingue i due bivi di «miei»: «mi-ei», «mie-i»); «lettura di
    partenza» se non ce ne sono."""
    if not lettura.scelte:
        return "lettura di partenza"
    bivi = reticolo.scansione.bivi
    parti = []
    per_parola: dict[int, list[Bivio]] = {}
    for k in lettura.scelte:
        parola = reticolo.parola_del_bivio[k]
        if parola is not None:
            per_parola.setdefault(parola, []).append(bivi[k])
    for parola, scelti in sorted(per_parola.items()):
        nomi = sorted({b.letture[1] for b in scelti})
        parti.append(f"{' e '.join(nomi)}: «{'-'.join(lettura.sillabe[parola])}»")
    for k in lettura.scelte:
        b = bivi[k]
        if b.tipo == "sinalefe_dialefe":
            prima, dopo = b.parole
            congiunzione = "ed" if dopo[:1].lower() == "e" else "e"
            parti.append(f"{b.letture[1]} fra {_articolata(prima)} {congiunzione} {_articolata(dopo)}")
    return "; ".join(parti)
