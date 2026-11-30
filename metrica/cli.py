"""Interfaccia a riga di comando di Composita solvantur.

Nota per chi non programma: questo è il file che permette di usare
l'analizzatore da riga di comando (digitando istruzioni al posto di usare
un programma con finestre e pulsanti). Ogni "sottocomando" (mostra-verso,
mostra-poesia, ecc.) è un'operazione diversa che si può chiedere al
programma; qui sotto è spiegato cosa fa ciascuno.
"""

from __future__ import annotations

import argparse
import json

from metrica.accento import accento_e_parole
from metrica.corpus_di_riferimento import descrizione as descrizione_corpus_di_riferimento
from metrica.ipotesi import TIPI_DOPPI, carica_frequenze, graduatoria, resistenze_tollerate
from metrica.profilo import descrivi_gradi, descrivi_profilo
from metrica.piedi import descrivi, in_dati, in_piedi, sequenze_di_piedi
from metrica.versi_doppi import descrivi as descrivi_divisione
from metrica.versi_doppi import divisione_che_sostiene, metro_barbaro
from metrica.memorie import subversali, trans_versali
from metrica.copertura import conta_parole_non_coperte, misura_copertura
from metrica.peritesto import carica_peritesto, versi_da_scandire, versi_in_prosa
from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.reticolo import descrivi_scelte, reticolo_del_verso
from metrica.scansione_sillabica import riga_dei_simboli, scansione_sillabica, testo_letto
from metrica.scansione import avviso_clausola, tokenizza, impronte, posizioni, posizioni_in_testo

# Percorsi di default dei livelli "opzionali" di lessico: possono non
# esistere ancora (vengono generati da script separati), nel qual caso il
# programma funziona comunque, semplicemente con meno informazione a
# disposizione.
_DEFAULT_DESINENZE = "regole/desinenze_canepari.yaml"
_DEFAULT_LESSICO_STIMATO = "regole/lessico_accenti_stimato.yaml"
_DEFAULT_LESSICO_PHONITALIA = "regole/lessico_phonitalia.yaml"
# Il peritesto del corpus pilota (date in calce, numeri di sezione), fuori
# dalla scansione dal 2026-10-07: vedi metrica/peritesto.py.
_DEFAULT_PERITESTO = "regole/peritesto_corpus.yaml"
# Le frequenze di riferimento per la graduatoria delle ipotesi (dal
# 2026-10-12): generate da scripts/genera_frequenze_ipotesi.py.
_DEFAULT_FREQUENZE = "regole/frequenze_ipotesi.yaml"


def _carica_peritesto(args: argparse.Namespace):
    return _carica_livello_opzionale(args.peritesto, _DEFAULT_PERITESTO, carica_peritesto)


def _carica_frequenze(args: argparse.Namespace):
    return _carica_livello_opzionale(args.frequenze, _DEFAULT_FREQUENZE, carica_frequenze)


def _carica_livello_opzionale(percorso: str, percorso_default: str, carica):
    """Carica un livello di lessico facoltativo (desinenze o stimato).

    Se il percorso è quello di default e il file non esiste, il comando
    funziona comunque senza quel livello (nessun errore): questi livelli
    vengono generati da script separati (scripts/genera_*.py), non sempre
    presenti. Un percorso esplicito diverso dal default che non esiste
    resta invece un errore, come per gli altri file di regole.
    """
    if percorso == percorso_default:
        try:
            return carica(percorso)
        except FileNotFoundError:
            return None
    return carica(percorso)


def _carica_tutti_i_livelli(args: argparse.Namespace):
    """Carica in un colpo solo tutti i file di regole e di lessico
    necessari per una scansione, leggendo i percorsi dagli argomenti
    passati da riga di comando (o dai valori di default)."""
    regole = carica_regole(args.regole)
    lessico = carica_lessico_accenti(args.lessico)
    desinenze = _carica_livello_opzionale(args.desinenze, _DEFAULT_DESINENZE, carica_desinenze_canepari)
    stimato = _carica_livello_opzionale(
        args.lessico_stimato, _DEFAULT_LESSICO_STIMATO, carica_lessico_stimato
    )
    phonitalia = _carica_livello_opzionale(
        args.lessico_phonitalia, _DEFAULT_LESSICO_PHONITALIA, carica_lessico_phonitalia
    )
    return regole, lessico, desinenze, stimato, phonitalia


def _stampa_scansione(verso: str, regole, lessico, desinenze, stimato, phonitalia) -> None:
    """Analizza un singolo verso e ne stampa a schermo il risultato
    completo: numero di posizioni, tipo di clausola, nome tradizionale,
    notazione ritmica (con "?" dove l'accento non è noto) e l'elenco dei
    punti ambigui incontrati, se ce ne sono."""
    reticolo = reticolo_del_verso(verso, regole, lessico, desinenze, stimato, phonitalia)
    r = reticolo.scansione
    partenza = reticolo.letture[0]
    simboli = partenza.simboli
    forte = regole.dati["notazione"]["forte"]
    print(f"verso: {r.verso}")
    # I simboli sotto le vocali del verso e la scansione sillabica
    # (metrica/scansione_sillabica.py). Se il programma legge il verso
    # diversamente da come è scritto (cifre, lettere col loro nome), i
    # simboli vanno sotto il testo letto.
    letto = testo_letto(verso)
    if letto != r.verso.replace("’", "'"):
        print(f"letto come: {letto}")
    sotto = riga_dei_simboli(verso, partenza, forte)
    if sotto is not None:
        rientro = len("letto come: ") if letto != r.verso.replace("’", "'") else len("verso: ")
        print(" " * rientro + sotto)
    print(f"scansione sillabica: {scansione_sillabica(verso, partenza)}")
    print(f"posizioni effettive: {posizioni_in_testo(r)}")
    avviso = avviso_clausola(r)
    print(f"clausola: {r.clausola}" + (f" ({avviso.removeprefix('clausola ')})" if avviso else ""))
    print(f"denominazione tradizionale: {r.denominazione}")
    profilo = descrivi_profilo(partenza, regole)
    if profilo:
        print(f"profilo: {profilo}")
    gradi = descrivi_gradi(partenza, regole, tokenizza(r.verso))
    if gradi:
        print(f"ictus: {gradi}")
    print("accenti: " + "".join(s if s else "?" for s in simboli))
    sequenze = partenza.piedi
    if not sequenze:
        print("piedi: nessuna sequenza")
    for k, seq in enumerate(sequenze):
        print(("piedi: " if k == 0 else "       ") + f"{descrivi(seq)}  ({in_piedi(simboli, seq)})")
    # Dal 2026-10-14: le divisioni in due membri, versi doppi e composti
    # (metrica/versi_doppi.py), tutte, senza sceglierne una.
    for k, d in enumerate(reticolo.divisioni):
        print(("versi doppi o composti: " if k == 0 else " " * len("versi doppi o composti: ")) + descrivi_divisione(d))
    if r.in_sospeso:
        # Forme prive di sillabazione automatica certa, escluse dal conteggio.
        print("in sospeso: " + ", ".join(f"«{p}» (? sillabe)" for p in r.in_sospeso))
    # Dal 2026-10-12: le letture in parallelo del reticolo (metrica/reticolo.py).
    if len(reticolo.letture) > 1:
        print(f"letture in parallelo: {len(reticolo.letture)}")
        for lettura in reticolo.letture[1:]:
            notazione = "".join(s if s else "?" for s in lettura.simboli)
            profilo = descrivi_profilo(lettura, regole)
            profilo = f", profilo {profilo}" if profilo else ""
            print(f"  - {descrivi_scelte(reticolo, lettura)}: {lettura.posizioni} posizioni, "
                  f"{lettura.denominazione}, {notazione}{profilo}")
            print(f"    scansione sillabica: {scansione_sillabica(verso, lettura)}")
    elif not reticolo.completo and r.bivi:
        print("letture in parallelo: troppi bivi, solo la lettura di partenza")
    if r.bivi:
        print("bivi:")
        # In ordine di verso, ciascuno con la posizione del verso contata
        # da 1 (non l'indice interno della sillaba) e le parole coinvolte;
        # nella stessa sillaba, prima il bivio dentro la parola, poi quello
        # con la parola seguente.
        for b in sorted(r.bivi, key=lambda b: (b.posizione, b.tipo != "sineresi_dieresi")):
            riga = f"  - {b.tipo} in posizione {b.posizione_metrica}"
            if b.parole:
                riga += ", " + _dove(b.parole)
            riga += f": {' / '.join(b.letture)}"
            if b.motivo:
                # Regola confermata il 2026-09-23 (Menichetti):
                # annotazione, non cambia la lettura di default applicata.
                riga += f"  [{b.motivo}]"
            print(riga)
            if b.giuntura is not None:
                print("      giuntura: " + _descrivi_giuntura(b.giuntura, _parole_di_mezzo(r.bivi, b.giuntura.catena)))


def _dove(parole: tuple[str, ...]) -> str:
    """Le parole di un bivio: «in «voi»» dentro la parola, «fra «voi» e
    «e»» fra due parole."""
    if len(parole) == 1:
        return f"in «{parole[0]}»"
    return f"fra «{parole[0]}» e «{parole[1]}»"


def _parole_di_mezzo(bivi, catena: int | None) -> list[str]:
    """Le parole che stanno in mezzo a una catena di giunture («e» in
    «schiena^ e^ il»): la seconda parola di ogni giuntura della catena,
    tranne l'ultima."""
    if catena is None:
        return []
    giunture = sorted(
        (b for b in bivi if b.giuntura is not None and b.giuntura.catena == catena), key=lambda b: b.posizione
    )
    return [b.parole[1] for b in giunture[:-1] if len(b.parole) == 2]


def _descrivi_giuntura(g, di_mezzo: list[str] | None = None) -> str:
    """La giuntura in una riga: tipo della griglia di Menichetti, pausa,
    catena (con le parole che ci stanno in mezzo, se date), costo della
    dialefe e fattori (provvisori, 2026-10-06)."""
    parti = [f"tipo {g.tipo}"]
    if g.pausa:
        parti.append("con pausa")
    if g.catena is not None:
        if di_mezzo:
            elenco = [f"«{p}»" for p in di_mezzo]
            testo = elenco[0] if len(elenco) == 1 else ", ".join(elenco[:-1]) + " e " + elenco[-1]
            parti.append(f"in catena con {testo}")
        else:
            parti.append("in catena")
    if g.costo is None:
        parti.append("costo della dialefe non noto")
    else:
        parti.append(f"costo della dialefe {g.costo} su 6")
    for nome, peso in g.fattori:
        parti.append(f"{nome.replace('_', ' ')} {peso:+d}")
    return ", ".join(parti)


def _giuntura_in_dati(g) -> dict | None:
    """La giuntura per il file di dati di scandisci. «catena» identifica
    la catena (le giunture della stessa catena hanno lo stesso numero, il
    numero interno della prima parola di mezzo, contato da 0)."""
    if g is None:
        return None
    return {
        "tipo": g.tipo,
        "pausa": g.pausa,
        "catena": g.catena,
        "costo": g.costo,
        "fattori": {nome: peso for nome, peso in g.fattori},
    }


def trova_poesie(
    percorso_jsonl: str,
    id_poesia: str | None = None,
    poeta: str | None = None,
    titolo: str | None = None,
    libero: str | None = None,
) -> list[dict]:
    """Cerca poesie per id esatto, per poeta/titolo (sottostringa, senza
    distinguere maiuscole/minuscole, combinabili), o per testo libero
    (`libero`: corrisponde se compare nel poeta O nel titolo — comodo
    quando non si sa a quale campo appartiene ciò che si digita).
    Restituisce tutte le corrispondenze: chi chiama decide come gestire
    zero o più risultati."""
    risultati = []
    with open(percorso_jsonl, encoding="utf-8") as f:
        for riga in f:
            poesia = json.loads(riga)
            if id_poesia is not None:
                if poesia["id"] == id_poesia:
                    return [poesia]
                continue
            if libero is not None:
                libero_lower = libero.lower()
                if libero_lower in poesia["poeta"].lower() or libero_lower in poesia["titolo"].lower():
                    risultati.append(poesia)
                continue
            if poeta is not None and poeta.lower() not in poesia["poeta"].lower():
                continue
            if titolo is not None and titolo.lower() not in poesia["titolo"].lower():
                continue
            if poeta is not None or titolo is not None:
                risultati.append(poesia)
    return risultati


def analizza_query(testo: str) -> tuple[str | None, str | None, str | None]:
    """Interpreta una query libera 'poeta, titolo' (la virgola separa i due
    campi; senza virgola, il testo intero va cercato in entrambi i campi
    — vedi `libero` in trova_poesie). Restituisce (poeta, titolo, libero)."""
    testo = testo.strip()
    if not testo:
        return None, None, None
    if "," in testo:
        poeta, _, titolo = testo.partition(",")
        poeta = poeta.strip() or None
        titolo = titolo.strip() or None
        return poeta, titolo, None
    return None, None, testo


def _numero(n: int) -> str:
    """Un numero con la virgola decimale, all'italiana: «4,4»."""
    return f"{n:.1f}".replace(".", ",")


def stampa_graduatoria(numeri, reticoli, regole, lessici, frequenze, quante: int = 5) -> None:
    """Stampa le ipotesi sul testo intero, dalla più fondata (dal
    2026-10-12, metrica/ipotesi.py). `numeri` sono i numeri dei versi,
    nell'ordine dei reticoli; `lessici` sono i file di lessico usati, per
    controllare che le frequenze siano state generate con gli stessi."""
    print()
    print("Ipotesi sul testo intero (regolarità oltre il caso)")
    if frequenze is None:
        print(
            "  (Nessun corpus di riferimento selezionato: per la graduatoria delle ipotesi è necessario "
            "caricare un corpus di riferimento oppure attivare «Utilizza il corpus di studio anche come corpus di riferimento».)"
        )
        return
    print("  " + descrizione_corpus_di_riferimento(frequenze))
    attuali = dict(impronte(regole, *lessici))
    if frequenze.dati.get("generato_con") and frequenze.dati.get("generato_con") != attuali:
        print(
            "  nota: i conteggi del corpus di riferimento provengono da una versione precedente delle regole; "
            "è possibile aggiornarli ricalcolando il foglio .xlsx del corpus di riferimento."
        )
    valutazioni = graduatoria(reticoli, regole, frequenze)
    if not valutazioni:
        print("  nessuna ipotesi (servono almeno due versi valutabili)")
        return
    for posto, v in enumerate(valutazioni[:quante], start=1):
        print(f"{posto:>2}. {v.nome()} — fondatezza {_numero(v.fondatezza)}")
        if v.ipotesi.tipo in TIPI_DOPPI:
            # Metrica barbara (§C.7, 2026-10-14): il metro che i composti imitano.
            barbaro = metro_barbaro(v.ipotesi, reticoli, v.sostegni, regole)
            if barbaro:
                print(f"    come nel {barbaro} barbaro (Menichetti, pp. 139-140)")
        uno = v.ricondotti == 1
        if v.ipotesi.tipo == "anisosillabismo":
            altri = "di misura vicina o ricondotto" if uno else "di misura vicina o ricondotti"
        else:
            altri = "ricondotto" if uno else "ricondotti"
        print(
            f"    sostenuta da {len(v.sostegni)} {'verso' if len(v.sostegni) == 1 else 'versi'} su {v.n_versi}: "
            f"{v.in_partenza} nella lettura di partenza, {v.ricondotti} {altri}"
        )
        # Regola R5 (2026-10-14): quanti versi hanno un profilo canonico,
        # distorto, anomalo (metrica/profilo.py).
        classi = [s.classe for s in v.sostegni if s.classe]
        if classi:
            parti = [
                f"{classi.count(c)} {plurale}"
                for c, plurale in (("canonico", "canonici"), ("distorto", "distorti"), ("anomalo", "anomali"))
                if classi.count(c)
            ]
            print("    profili: " + ", ".join(parti))
        ricondotti = [s for s in v.sostegni if not s.in_partenza]
        if ricondotti:
            parti = []
            for s in ricondotti[:8]:
                reticolo = reticoli[s.verso]
                lettura = reticolo.letture[s.letture[0]]
                sostegno_doppio = divisione_che_sostiene(reticolo, v.ipotesi) if v.ipotesi.tipo in TIPI_DOPPI else None
                if sostegno_doppio is not None:
                    _, (a, b), _ = sostegno_doppio
                    parti.append(f"v. {numeri[s.verso]} ({a} + {b} con una lettura alternativa dei membri)")
                    continue
                if lettura.scelte:
                    come = descrivi_scelte(reticolo, lettura)
                elif v.ipotesi.tipo == "piedi":
                    come = "accento fuori dai piedi"
                else:
                    come = f"misura vicina, {lettura.misura}"
                profilo = descrivi_profilo(lettura, regole)
                if profilo:
                    come += f"; profilo {profilo}"
                parti.append(f"v. {numeri[s.verso]} ({come})")
            altri_ancora = len(ricondotti) - len(parti)
            etichetta = "di misura vicina o ricondotti" if v.ipotesi.tipo == "anisosillabismo" else "ricondotti"
            print("    " + etichetta + ": " + "; ".join(parti) + (f"; e altri {altri_ancora}" if altri_ancora else ""))
        if v.resistenze:
            elenco = ", ".join(str(numeri[k]) for k in v.resistenze[:20])
            altri_ancora = len(v.resistenze) - min(len(v.resistenze), 20)
            sigla = "v." if len(v.resistenze) == 1 else "vv."
            print(f"    resistono: {sigla} {elenco}" + (f" e altri {altri_ancora}" if altri_ancora else ""))
        else:
            print("    resistono: nessuno")
        for larga, accolti in v.cede_a:
            if v.ipotesi.tipo == "isotonia":
                print(f"    cede il passo a «{larga.nome()}», sostenuta da almeno altrettanti versi (MI p. 96)")
                continue
            print(
                f"    cede il passo a «{larga.nome()}», che spiega {accolti} versi in più"
                f" (tollerati: {resistenze_tollerate(v.n_versi, regole)})"
            )
    if len(valutazioni) > quante:
        print(f"    (altre {len(valutazioni) - quante} ipotesi meno fondate)")


def analizza_poesia(
    poesia: dict, regole, lessico, desinenze, stimato, phonitalia=None, peritesto=None, frequenze=None
) -> None:
    """Stampa la scansione completa di una poesia già trovata (verso per
    verso, con il riepilogo di copertura in coda). Il peritesto dichiarato
    (una data in calce) si mostra, ma fuori dalla scansione."""
    print(f"{poesia['poeta']} — {poesia['titolo']}")
    print(f"({poesia['raccolta']})")
    print()

    n_posizioni_totali = 0
    n_posizioni_risolte = 0
    numeri: list[int] = []
    reticoli = []
    testi: list[str] = []
    da_scandire = {id(v): testo for v, testo in versi_da_scandire(poesia, peritesto)}
    prosa = versi_in_prosa(poesia, peritesto)
    for verso in poesia.get("versi", []):
        if id(verso) not in da_scandire:
            print(f"{verso['n']:>2}  {verso['testo']}")
            # §C.12 (2026-10-14): la prosa non è materia metrica.
            if verso["n"] in prosa:
                print("    prosa, fuori dalla scansione")
            elif not verso["testo"].strip():
                print("    verso vuoto, fuori dalla scansione")
            else:
                print("    peritesto, fuori dalla scansione")
            continue
        reticolo = reticolo_del_verso(da_scandire[id(verso)], regole, lessico, desinenze, stimato, phonitalia)
        r = reticolo.scansione
        partenza = reticolo.letture[0]
        simboli = partenza.simboli
        n_posizioni_totali += len(simboli)
        n_posizioni_risolte += sum(1 for s in simboli if s is not None)
        notazione = "".join(s if s else "?" for s in simboli)
        avviso = avviso_clausola(r)
        avviso = f", {avviso}" if avviso else ""
        etichetta_posizioni = "posizione" if r.posizioni_effettive == 1 and not r.in_sospeso else "posizioni"
        print(f"{verso['n']:>2}  {verso['testo']}")
        if r.verso != verso["testo"]:
            print(f"    scandito senza il peritesto: {r.verso}")
        profilo = descrivi_profilo(partenza, regole)
        profilo = f", profilo {profilo}" if profilo else ""
        print(
            f"    {notazione}  —  {posizioni_in_testo(r)} {etichetta_posizioni}, "
            f"{r.denominazione}{avviso}{profilo}"
        )
        sequenze = partenza.piedi
        if sequenze:
            print("    piedi: " + "; ".join(descrivi(seq) for seq in sequenze))
        # Dal 2026-10-14: i versi doppi e composti, solo le divisioni con
        # tutti e due i membri misurati nella lettura di partenza.
        in_partenza = [d for d in reticolo.divisioni if d.coppie(in_partenza=True)]
        if in_partenza:
            altre = len(in_partenza) - 2
            print(
                "    doppio o composto: "
                + "; ".join(descrivi_divisione(d) for d in in_partenza[:2])
                + (f"; e altre {altre}" if altre > 0 else "")
            )
        # §D.21 (2026-10-14): le memorie metriche dentro un verso lungo.
        for membro, come in subversali(reticolo, regole):
            print(f"    memoria metrica, subversale: «{membro}» ({come})")
        numeri.append(verso["n"])
        reticoli.append(reticolo)
        testi.append(da_scandire[id(verso)])

    # §D.21 (2026-10-14): le memorie metriche a cavallo di versi brevi.
    memorie = trans_versali(testi, reticoli, regole, (lessico, desinenze, stimato, phonitalia))
    if memorie:
        print()
        print("Memorie metriche trans-versali (versi brevi letti di seguito, profilo canonico)")
        for m in memorie:
            versi = f"vv. {numeri[m.versi[0]]}-{numeri[m.versi[-1]]}"
            print(f"  {versi}: «{m.testo}» — {m.nome}, profilo {m.profilo}")

    # Dal 2026-10-12: le ipotesi sul testo intero (metrica/ipotesi.py),
    # se le regole hanno la sezione reticolo (regola P5).
    if regole.dati.get("reticolo") is not None:
        stampa_graduatoria(numeri, reticoli, regole, (lessico, desinenze, stimato, phonitalia), frequenze)

    # Riepilogo finale: quanti accenti sono stati risolti su quanti totali
    # ("?" nella notazione sopra indica un accento non determinato), più
    # il "codice identificativo" (hash) di ogni file di regole/lessico
    # usato, per sapere sempre con quale versione esatta è stata prodotta
    # questa analisi.
    print()
    if n_posizioni_totali:
        percentuale = n_posizioni_risolte / n_posizioni_totali
        print(f"accenti risolti: {n_posizioni_risolte}/{n_posizioni_totali} ({percentuale:.0%}); '?' = accento non predeterminato")


def cmd_mostra_poesia(args: argparse.Namespace) -> None:
    """Sottocomando "mostra-poesia": cerca una poesia nel corpus (per id,
    o per poeta/titolo) e ne stampa la scansione completa. Se la ricerca
    trova più di una poesia, elenca i risultati invece di sceglierne una
    a caso, così chi usa il programma può restringere la ricerca."""
    regole, lessico, desinenze, stimato, phonitalia = _carica_tutti_i_livelli(args)
    risultati = trova_poesie(args.jsonl, id_poesia=args.id, poeta=args.poeta, titolo=args.titolo)

    if not risultati:
        raise SystemExit(f"nessuna poesia trovata (poeta={args.poeta!r}, titolo={args.titolo!r})")

    if len(risultati) > 1:
        print(f"Trovate {len(risultati)} poesie; specificare ulteriormente la ricerca (oppure impiegare --id):\n")
        for p in risultati:
            print(f"  {p['id']}  {p['poeta']} — {p['titolo']}")
        return

    analizza_poesia(
        risultati[0], regole, lessico, desinenze, stimato, phonitalia, _carica_peritesto(args), _carica_frequenze(args)
    )


def cmd_mostra_verso(args: argparse.Namespace) -> None:
    """Sottocomando "mostra-verso": analizza un singolo verso passato come
    testo, senza bisogno di un corpus."""
    regole, lessico, desinenze, stimato, phonitalia = _carica_tutti_i_livelli(args)
    _stampa_scansione(args.testo, regole, lessico, desinenze, stimato, phonitalia)


def cmd_regole_info(args: argparse.Namespace) -> None:
    """Sottocomando "regole-info": stampa un riepilogo di quali file di
    regole e lessico sono caricati, il loro codice identificativo (hash) e
    qualche numero riassuntivo (quante voci contengono), utile per
    controllare in fretta con quale versione delle regole si sta
    lavorando."""
    regole, lessico, desinenze, stimato, phonitalia = _carica_tutti_i_livelli(args)
    print(f"regole: {regole.percorso} ({regole.hash})")
    print(f"lessico verificato: {lessico.percorso} ({lessico.hash})")
    n_eccezioni = len(regole.dati["sinalefe"]["eccezioni_dichiarate"])
    print(f"eccezioni sinalefe dichiarate: {n_eccezioni}")
    print(f"voci nel lessico verificato: {len(lessico.dati.get('voci', {}))}")
    if desinenze:
        print(f"desinenze: {desinenze.percorso} ({desinenze.hash}), {len(desinenze.dati.get('regole', {}))} regole")
    else:
        print("desinenze: non disponibili")
    if stimato:
        print(f"lessico stimato: {stimato.percorso} ({stimato.hash}), {len(stimato.dati.get('voci', {}))} voci")
    else:
        print("lessico stimato: non disponibile")
    if phonitalia:
        print(
            f"lessico PhonItalia: {phonitalia.percorso} ({phonitalia.hash}), "
            f"{len(phonitalia.dati.get('voci', {}))} voci"
        )
    else:
        print("lessico PhonItalia: non disponibile")
    peritesto = _carica_peritesto(args)
    if peritesto:
        print(f"peritesto: {peritesto.percorso} ({peritesto.hash}), {len(peritesto.dati.get('voci') or [])} voci")
    else:
        print("peritesto: non disponibile")


def cmd_scandisci(args: argparse.Namespace) -> None:
    """Sottocomando "scandisci": legge un intero corpus (un file con una
    poesia per riga) e scrive un nuovo file in cui ogni verso è arricchito
    col risultato della sua scansione (posizioni, clausola, denominazione,
    notazione ritmica, bivi), pronto per essere riutilizzato da altri
    strumenti senza dover rifare l'analisi da capo."""
    regole, lessico, desinenze, stimato, phonitalia = _carica_tutti_i_livelli(args)
    peritesto = _carica_peritesto(args)
    scritte = 0
    with open(args.jsonl, encoding="utf-8") as f_in, open(args.out, "w", encoding="utf-8") as f_out:
        for riga in f_in:
            poesia = json.loads(riga)
            # Il peritesto (date in calce, numeri di sezione) non è verso:
            # i versi che sono solo peritesto non ci sono, agli altri si
            # toglie la parte di peritesto (metrica/peritesto.py).
            for verso, testo in versi_da_scandire(poesia, peritesto):
                r = posizioni(testo, regole, lessico, desinenze, stimato, phonitalia)
                simboli, parole = accento_e_parole(r, regole, lessico, desinenze, stimato, phonitalia)
                record = {
                    "poesia_id": poesia["id"],
                    "verso_n": verso["n"],
                    "testo": r.verso,
                    "posizioni_effettive": r.posizioni_effettive,
                    "clausola": r.clausola,
                    "clausola_verificata": r.clausola_verificata,
                    "clausola_fonte": r.clausola_fonte,
                    "denominazione": r.denominazione,
                    # Dal 2026-10-09: le parti che non si sanno sillabare.
                    # Se ce ne sono, posizioni_effettive conta solo le
                    # altre parole e la denominazione è «da stabilire».
                    "in_sospeso": list(r.in_sospeso),
                    "accenti": list(simboli),
                    # Dal 2026-10-12: le sequenze di piedi uguali nella
                    # notazione, tutte, in ordine (metrica/piedi.py).
                    "piedi": [in_dati(simboli, seq) for seq in sequenze_di_piedi(simboli, regole, parole)],
                    "bivi": [
                        {
                            "tipo": b.tipo,
                            # Posizione del verso, da 1, nella lettura di
                            # partenza; l'indice interno della sillaba (da
                            # 0, prima delle sinalefi) ha il suo nome.
                            "posizione": b.posizione_metrica,
                            "indice_sillaba": b.posizione,
                            "parole": list(b.parole),
                            "letture": list(b.letture),
                            "motivo": b.motivo,
                            "giuntura": _giuntura_in_dati(b.giuntura),
                        }
                        for b in r.bivi
                    ],
                    "regole_hash": r.regole_hash,
                    "lessico_hash": r.lessico_hash,
                    "impronte": dict(r.impronte) | ({"peritesto": peritesto.hash} if peritesto else {}),
                }
                f_out.write(json.dumps(record, ensure_ascii=False) + "\n")
                scritte += 1
    print(f"Scritti {scritte} versi in {args.out}")


def cmd_diagnostica(args: argparse.Namespace) -> None:
    """Sottocomando "diagnostica": stampa i numeri riassuntivi di
    copertura su un intero corpus (percentuale di clausole certe,
    percentuale di accenti risolti), separando sempre il livello ad alta
    affidabilità da quello totale — vedi metrica/copertura.py."""
    regole, lessico, desinenze, stimato, phonitalia = _carica_tutti_i_livelli(args)
    m = misura_copertura(args.jsonl, regole, lessico, desinenze, stimato, phonitalia, _carica_peritesto(args))

    print(f"versi analizzati: {m['n_versi']}")
    if m["n_versi"]:
        percentuale_clausole = m["n_clausole_verificate"] / m["n_versi"]
        print(
            f"clausole verificate (grafico o lessico curato): "
            f"{m['n_clausole_verificate']}/{m['n_versi']} ({percentuale_clausole:.1%})"
        )
        print(
            f"clausole con un avviso: stimate da espeak-ng {m['n_clausole_stimate']}, "
            f"presunte {m['n_clausole_presunte']}"
        )
        # Dal 2026-10-09: versi con parti che non si sanno sillabare, il
        # cui numero di posizioni resta incompleto («N + ?»).
        print(f"versi con parole in sospeso (? sillabe): {m['n_versi_in_sospeso']}")
        print(f"bivi medi per verso: {m['n_bivi_totali'] / m['n_versi']:.2f}")
    if m["n_posizioni_totali"]:
        n_tot = m["n_posizioni_totali"]
        percentuale_alta = m["n_posizioni_alta_affidabilita"] / n_tot
        percentuale_media = m["n_posizioni_media_affidabilita"] / n_tot
        percentuale_totale = m["n_posizioni_totale_affidabilita"] / n_tot
        print(
            f"posizioni con l'accento risolto, alta affidabilità (grafico/verificato): "
            f"{m['n_posizioni_alta_affidabilita']}/{n_tot} ({percentuale_alta:.1%})"
        )
        print(
            f"posizioni con l'accento risolto, media affidabilità (+ PhonItalia): "
            f"{m['n_posizioni_media_affidabilita']}/{n_tot} ({percentuale_media:.1%})"
        )
        print(
            f"posizioni con l'accento risolto, totale (+ desinenze + stima espeak-ng): "
            f"{m['n_posizioni_totale_affidabilita']}/{n_tot} ({percentuale_totale:.1%})"
        )


def cmd_parole_non_coperte(args: argparse.Namespace) -> None:
    """Sottocomando "parole-non-coperte": elenca, dalla più frequente alla
    meno frequente, le parole del corpus il cui accento non è noto da
    nessuna fonte — utile per decidere quali parole curare per prime nel
    lessico verificato a mano."""
    regole, lessico, desinenze, stimato, phonitalia = _carica_tutti_i_livelli(args)
    conta = conta_parole_non_coperte(
        args.jsonl,
        regole,
        lessico,
        solo_clausola=args.solo_clausola,
        desinenze=desinenze,
        lessico_stimato=stimato,
        lessico_phonitalia=phonitalia,
        peritesto=_carica_peritesto(args),
    )
    ambito = "in clausola" if args.solo_clausola else "in tutte le posizioni"
    print(f"parole non coperte da alcun livello, {ambito} (top {args.top}):")
    for parola, n in conta.most_common(args.top):
        print(f"{n:5d}  {parola}")
    print(f"\nparole distinte non coperte: {len(conta)}")
    print(f"occorrenze totali non coperte: {sum(conta.values())}")


def _aggiungi_opzioni_regole(sottoparser: argparse.ArgumentParser) -> None:
    """Aggiunge a un sottocomando le opzioni comuni per indicare percorsi
    di file diversi da quelli di default (regole, lessico, desinenze,
    lessico stimato), così ogni sottocomando non deve ridefinirle da solo."""
    sottoparser.add_argument("--regole", default="regole/scansione.yaml")
    sottoparser.add_argument("--lessico", default="regole/lessico_accenti.yaml")
    sottoparser.add_argument("--desinenze", default=_DEFAULT_DESINENZE)
    sottoparser.add_argument("--lessico-stimato", default=_DEFAULT_LESSICO_STIMATO)
    sottoparser.add_argument("--lessico-phonitalia", default=_DEFAULT_LESSICO_PHONITALIA)
    sottoparser.add_argument("--peritesto", default=_DEFAULT_PERITESTO)
    sottoparser.add_argument("--frequenze", "--corpus-di-riferimento", dest="frequenze", default=_DEFAULT_FREQUENZE)


def costruisci_parser() -> argparse.ArgumentParser:
    """Definisce l'elenco dei sottocomandi disponibili da riga di comando
    e come si usano (quali argomenti richiedono, quali sono facoltativi).
    Questa è la "mappa" di tutto ciò che il programma sa fare quando viene
    invocato da terminale."""
    parser = argparse.ArgumentParser(prog="metrica")
    sotto = parser.add_subparsers(dest="comando", required=True)

    sp = sotto.add_parser("mostra-verso", help="scansione di un singolo verso")
    sp.add_argument("testo")
    _aggiungi_opzioni_regole(sp)
    sp.set_defaults(func=cmd_mostra_verso)

    sp = sotto.add_parser("regole-info", help="hash e riepilogo delle regole caricate")
    _aggiungi_opzioni_regole(sp)
    sp.set_defaults(func=cmd_regole_info)

    sp = sotto.add_parser("mostra-poesia", help="scansione di tutti i versi di una poesia del corpus")
    sp.add_argument("jsonl")
    sp.add_argument("--id")
    sp.add_argument("--poeta")
    sp.add_argument("--titolo")
    _aggiungi_opzioni_regole(sp)
    sp.set_defaults(func=cmd_mostra_poesia)

    sp = sotto.add_parser("scandisci", help="scansiona un corpus jsonl, scrive un jsonl arricchito")
    sp.add_argument("jsonl")
    sp.add_argument("-o", "--out", required=True)
    _aggiungi_opzioni_regole(sp)
    sp.set_defaults(func=cmd_scandisci)

    sp = sotto.add_parser("diagnostica", help="numeri di copertura su un corpus jsonl")
    sp.add_argument("jsonl")
    _aggiungi_opzioni_regole(sp)
    sp.set_defaults(func=cmd_diagnostica)

    sp = sotto.add_parser(
        "parole-non-coperte", help="parole più frequenti non coperte da alcun livello, per priorità di cura"
    )
    sp.add_argument("jsonl")
    sp.add_argument("--top", type=int, default=40)
    sp.add_argument("--solo-clausola", action="store_true")
    _aggiungi_opzioni_regole(sp)
    sp.set_defaults(func=cmd_parole_non_coperte)

    return parser


def main(argv: list[str] | None = None) -> None:
    """Punto di ingresso del programma da riga di comando: legge gli
    argomenti digitati e lancia il sottocomando corrispondente."""
    parser = costruisci_parser()
    args = parser.parse_args(argv)
    args.func(args)
