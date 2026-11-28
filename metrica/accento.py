"""Notazione ritmica ˘/´, parziale per costruzione.

Un simbolo per posizione, mai indovinato: `None` dove le regole non danno
una risposta deterministica (parole con accento di frase opzionale
nell'indice di regole/scansione.yaml, accento non risolvibile dai lessici).
La lunghezza della sequenza è sempre pari a `posizioni_effettive`,
indipendentemente dal contenuto.

Riferimenti bibliografici:
- Aldo Menichetti, Metrica italiana. Fondamenti metrici, prosodia, rima,
  Padova, Antenore, 1993, cap. 4, pp. 330-358 (accento di frase e fusione
  sinalefica), e cap. 5, pp. 369-420 (accento di parola vs ictus metrico,
  parole promovibili e derealizzabili).
"""

from __future__ import annotations

from metrica.accento_frase import (
    ATONA,
    OPZIONALE,
    TONICA,
    classe_accento_frase,
    parte_prima_dell_elisione_atona,
    posposta_tonica,
    sillabe_prima_dell_apostrofo,
)
from metrica.scansione import RisultatoScansione, monosillabi_in_coda_tonici, sillaba_parole, tokenizza


def accento(
    risultato: RisultatoScansione,
    regole,
    lessico_accenti,
    desinenze=None,
    lessico_stimato=None,
    lessico_phonitalia=None,
) -> tuple[str | None, ...]:
    """La notazione ritmica del verso: vedi accento_e_parole."""
    return accento_e_parole(risultato, regole, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia)[0]


def accento_e_parole(
    risultato: RisultatoScansione,
    regole,
    lessico_accenti,
    desinenze=None,
    lessico_stimato=None,
    lessico_phonitalia=None,
) -> tuple[tuple[str | None, ...], tuple[tuple[int, int], ...]]:
    """Costruisce la sequenza di simboli ritmici (˘/´/None) per un verso
    già scansionato.

    Procedimento, passo per passo:
    1. Si sillaba di nuovo ogni parola del verso (serve per sapere quante
       sillabe ha e dove cade il suo accento lessicale).
    2. Si assegna un simbolo a ciascuna sillaba di ciascuna parola:
       - gli articoli e le preposizioni non portano mai un accento
         strutturale (per convenzione dichiarata in regole/scansione.yaml):
         ricevono tutti il simbolo debole. Lo stesso vale per le altre
         parole atone dell'indice delle parole (pronomi atoni,
         congiunzioni, «non»; sezione accento_di_frase, 2026-10-06).
       - un monosillabo tonico dell'indice (pronomi tonici, interiezioni)
         riceve il simbolo forte.
       - una parola con accento opzionale nell'indice («è», «fu», «più»)
         resta senza simbolo: il programma non sceglie.
       - per ogni altra parola, se si conosce l'accento lessicale, la
         sillaba tonica riceve il simbolo forte e tutte le altre il
         simbolo debole. Nelle forme con elisione l'accento è quello della
         parola dopo l'apostrofo («dell'anima» come «anima»); le sillabe
         della parte prima sono deboli se quella parte è atona («dell'»),
         senza simbolo se è una parola piena («quest'»).
       - se non si sa nulla sulla parola, tutte le sue sillabe restano
         senza simbolo (None): meglio non saperlo che indovinarlo.
    3. Dove nel verso è stata applicata una sinalefe (due sillabe di parole
       diverse fuse in un'unica posizione, vedi metrica/scansione.py), i
       due simboli vanno fusi in uno solo per quella posizione: se almeno
       uno dei due era forte, la posizione fusa è forte; altrimenti, se
       almeno uno era debole, la posizione fusa è debole; se erano
       entrambi sconosciuti, resta sconosciuta. Con più sinalefi di
       seguito («la casa è in fiamme»: sa‿è‿in) la posizione unisce tre
       o più sillabe, e la stessa regola vale per tutta la catena.

    Restituisce, accanto ai simboli, le parole di ogni posizione: per
    ciascuna la prima e l'ultima parola (indici di tokenizza) che vi
    cadono; con la sinalefe sono parole diverse. Servono a dire se un
    confine fra due piedi cade dentro una parola (metrica/piedi.py).
    """
    # Regola confermata il 2026-09-23, da Menichetti: deve
    # usare la stessa lista di regole/scansione.py, altrimenti il
    # conteggio delle sillabe qui e in posizioni() potrebbe disallinearsi.
    cultismi_forza_iato = regole.dati.get("sineresi_dieresi_menichetti", {}).get(
        "desinenze_dotte_forza_iato"
    )

    # Le stesse letture dei nessi di posizioni() (sezione nessi_vocalici),
    # che dal 2026-10-08 (regole S17 e S18) possono cambiare le sillabe di
    # partenza: senza, il numero dei simboli non tornerebbe.
    nessi_vocalici = regole.dati.get("nessi_vocalici")
    # Stessa sillabazione di posizioni(), parole in sospeso comprese, che
    # non hanno sillabe e quindi nemmeno simboli (2026-10-09).
    parole = tokenizza(risultato.verso)
    risultati_parole = sillaba_parole(
        parole, lessico_accenti, desinenze, lessico_stimato, cultismi_forza_iato, lessico_phonitalia, nessi_vocalici
    )
    simboli_meccanici, parola_della_sillaba = simboli_delle_sillabe(parole, risultati_parole, regole)

    # Passo 3: si individuano le posizioni in cui è stata applicata una
    # sinalefe (registrate come Bivio in metrica/scansione.py), per poi
    # fondere lì i due simboli in uno solo. Dopo «oh», «ah», «eh» la
    # lettura di partenza è la dialefe (2026-10-06): lì non si fonde.
    indici_sinalefe = {
        b.posizione for b in risultato.bivi if b.tipo == "sinalefe_dialefe" and b.letture[0] == "sinalefe"
    }
    return fondi_le_sinalefi(simboli_meccanici, parola_della_sillaba, indici_sinalefe, regole)


def simboli_delle_sillabe(parole, risultati_parole, regole) -> tuple[list[str | None], list[int]]:
    """Il passo 2 di accento_e_parole: un simbolo per ogni sillaba, parola
    per parola, prima delle sinalefi, e la parola di ogni sillaba (indice
    di tokenizza). Separato dal 2026-10-12 perché il reticolo
    (metrica/reticolo.py) lo applica anche alle letture alternative, con
    le sillabe di quella lettura."""
    debole = regole.dati["notazione"]["debole"]
    forte = regole.dati["notazione"]["forte"]

    # Passo 2: un simbolo per ogni sillaba, parola per parola, prima di
    # considerare le fusioni date dalla sinalefe.
    simboli_meccanici: list[str | None] = []
    # La parola di ogni sillaba, nello stesso ordine dei simboli.
    parola_della_sillaba: list[int] = []
    for indice_parola, (parola, r) in enumerate(zip(parole, risultati_parole)):
        n = len(r.sillabe)
        parola_della_sillaba.extend([indice_parola] * n)
        classe = classe_accento_frase(parola, regole)
        if classe == ATONA:
            # Convenzione dichiarata: articoli, preposizioni e le altre
            # parole atone dell'indice non portano accento strutturale,
            # qualunque sia la loro pronuncia isolata.
            simboli_meccanici.extend([debole] * n)
            continue
        if classe == TONICA and n == 1:
            simboli_meccanici.append(forte)
            continue
        if classe == OPZIONALE and (n == 1 or r.accento_lessicale is not None) and posposta_tonica(parole, indice_parola, regole):
            # Possessivo o pronome soggetto posposto (Menichetti, Metrica
            # italiana, 1993, pp. 403, 409, 419): tonico, altre sillabe deboli.
            simboli_meccanici.extend(forte if n == 1 or i == r.accento_lessicale else debole for i in range(n))
            continue
        if classe == OPZIONALE:
            # Accento di frase opzionale (Menichetti, 1993, pp. 331-335, 369):
            # nessun simbolo predeterminato.
            simboli_meccanici.extend([None] * n)
            continue
        if r.accento_lessicale is not None:
            # Forme con elisione: le sillabe prima dell'apostrofo sono deboli
            # se proclitiche atone («dell'», «un'»), altrimenti prive di simbolo
            # («quest'», «anch'»: Menichetti, 1993, pp. 327, 336-339).
            prima = sillabe_prima_dell_apostrofo(parola, r.sillabe)
            if prima and parte_prima_dell_elisione_atona(parola, regole):
                prima = 0
            simboli_meccanici.extend(
                forte if i == r.accento_lessicale else None if i < prima else debole for i in range(n)
            )
            continue
        simboli_meccanici.extend([None] * n)

    # Monosillabo in uscita di verso: sempre tonico in sede di clausola
    # (Menichetti, Metrica italiana, 1993, pp. 101-103, 391).
    if risultati_parole and len(risultati_parole[-1].sillabe) == 1 and monosillabi_in_coda_tonici(regole):
        simboli_meccanici[-1] = forte
    # Nesso discendente tonico diviso in fine di verso («ma-i», «colu-i»):
    # prima vocale forte, sillaba finale atona (Menichetti, 1993, pp. 103, 243).
    if risultati_parole and risultati_parole[-1].iato_in_fine_di_verso:
        ultima = risultati_parole[-1]
        n = len(ultima.sillabe)
        simboli_meccanici[-n:] = [forte if i == ultima.accento_lessicale else debole for i in range(n)]

    return simboli_meccanici, parola_della_sillaba


def fondi_le_sinalefi(
    simboli_meccanici, parola_della_sillaba, indici_sinalefe, regole
) -> tuple[tuple[str | None, ...], tuple[tuple[int, int], ...]]:
    """Il passo 3 di accento_e_parole: fonde in una posizione le sillabe
    unite dalla sinalefe. `indici_sinalefe` sono gli indici delle sillabe
    (prima delle sinalefi) dopo cui c'è una sinalefe."""
    debole = regole.dati["notazione"]["debole"]
    forte = regole.dati["notazione"]["forte"]
    simboli_fusi: list[str | None] = []
    parole_fuse: list[tuple[int, int]] = []
    i = 0
    n = len(simboli_meccanici)
    while i < n:
        # Si raccolgono tutte le sillabe che finiscono nella stessa
        # posizione: una sola se lì non c'è sinalefe, due o più se ci sono
        # una o più sinalefi di seguito (una sinalefe in i unisce la
        # sillaba i con la i + 1, che a sua volta può unirsi alla i + 2).
        gruppo = [simboli_meccanici[i]]
        prima_parola = parola_della_sillaba[i]
        while i in indici_sinalefe and i + 1 < n:
            i += 1
            gruppo.append(simboli_meccanici[i])
        parole_fuse.append((prima_parola, parola_della_sillaba[i]))
        # Regola di fusione: il forte prevale sempre; in mancanza di un
        # forte, prevale il debole; se non si sa nulla su nessuna delle
        # sillabe, il risultato resta ignoto.
        if forte in gruppo:
            simboli_fusi.append(forte)
        elif debole in gruppo:
            simboli_fusi.append(debole)
        else:
            simboli_fusi.append(None)
        i += 1

    return tuple(simboli_fusi), tuple(parole_fuse)
