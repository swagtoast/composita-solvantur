"""Menù interattivo per la lettura ravvicinata (close reading) e la lettura a
distanza / a scala variabile (scalable reading) da terminale e nella pagina HTML.

Consente di:
- scandire un singolo verso ed esplorarne tutte le letture del reticolo, le
  giunture interverbali, i piedi ritmici, i gradi dell'ictus e il dossier
  bibliografico puntuale delle regole applicate;
- caricare un corpus di studio (`.xlsx` o `.csv`, modello in
  `corpus/modello_corpus_di_studio.xlsx`) per leggere i componimenti uno a uno,
  cercarli per autore/titolo o analizzare ogni raccolta nel suo ordine come
  macrotesto;
- utilizzare il corpus di studio stesso come corpus di riferimento oppure
  caricare un corpus di riferimento esterno (`.xlsx`, `.csv` o `.yaml`, modello
  in `corpus/modello_corpus_di_riferimento.xlsx`) per la misura del caso;
- consultare i riferimenti bibliografici e i lessici fonologici impiegati
  (`metrica/impronte_guida.py`);
- eseguire lo studio completo di un corpus con esportazione delle tabelle CSV,
  dei test di permutazione e del pacchetto JSON (`metrica/studio_corpus.py`).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parent
if not (RADICE / "metrica").exists():
    RADICE = RADICE.parent
sys.path.insert(0, str(RADICE))

from metrica.cli import (  # noqa: E402
    _stampa_scansione,
    analizza_poesia,
    analizza_query,
    stampa_graduatoria,
    trova_poesie,
)
from metrica.corpus_di_riferimento import (  # noqa: E402
    CalcoloCorpusDiRiferimento,
    descrizione,
    leggi_corpus_di_riferimento,
    testo_yaml,
)
from metrica.corpus_nuovo import AVVISO_SENZA_ANNO, ha_anno, leggi_file, macrotesti, nome_macrotesto  # noqa: E402
from metrica.impronte_guida import menu_impronte, spiega_poesia, spiega_verso  # noqa: E402
from metrica.ipotesi import carica_frequenze  # noqa: E402
from metrica.peritesto import carica_peritesto, versi_da_scandire  # noqa: E402
from metrica.regole import (  # noqa: E402
    RegoleMetriche,
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.reticolo import reticolo_del_verso  # noqa: E402

CORPORA = {
    "1": ("corpus pilota (senza i dialettali)", "corpus/poesie_pilota.jsonl"),
    "2": ("antologia intera", "corpus/poesie.jsonl"),
}

LEGENDA = (
    "Notazione prosodica: ˘ posizione debole, ´ posizione forte, ? accento non predeterminato\n"
    "(monosillabi ad accento di frase opzionale come «è», «fu», «più», o forme assenti dai lessici).\n"
    "\n"
    "Funzionalità principali:\n"
    "- Reticolo e ipotesi sul testo: per ogni componimento (e per ogni raccolta letta come\n"
    "  macrotesto) il sistema valuta in parallelo misura unica, polimetria canonica,\n"
    "  anisosillabismo, versi doppi e composti, verso a piedi, verso lungo e isotonia,\n"
    "  ordinandoli per regolarità oltre il caso rispetto al corpus di riferimento.\n"
    "- Dettaglio del verso: selezionando il numero di un verso si visualizzano tutte le\n"
    "  letture alternative del reticolo, le giunture vocaliche e i gradi dell'ictus.\n"
    "- Riferimenti bibliografici e lessicali: per ogni componimento e per ogni singolo verso\n"
    "  è possibile consultare le regole esatte (Menichetti, Giovannetti-Lavezzi, Serianni,\n"
    "  Rohlfs) e le fonti d'accentazione (lessico verificato, PhonItalia, Canepari) applicate."
)

NOMI_LIVELLI = ("regole", "lessico_verificato", "desinenze", "lessico_stimato", "lessico_phonitalia")


def _corpora_locali_disponibili() -> dict[str, tuple[str, str]]:
    """Restituisce i soli corpora JSONL effettivamente presenti su disco."""
    return {k: (nome, p) for k, (nome, p) in CORPORA.items() if Path(p).exists() or (RADICE / p).exists()}


def _chiedi(domanda: str) -> str:
    try:
        return input(domanda).strip()
    except EOFError:
        return "q"


def _menu_fonti_verso(verso: str, livelli, etichetta_indietro: str = "ritorno al menù") -> None:
    """Dopo la scansione di un singolo verso: consente di aprire i riferimenti bibliografici puntuali."""
    while True:
        print("\nApprofondimenti sul verso:")
        print("  r  regole e riferimenti bibliografici applicati al verso")
        print("  l  ricerca lessicale e repertorio generale delle fonti")
        print(f"  m  {etichetta_indietro}")
        risposta = _chiedi("> ").lower()
        if not risposta or risposta in ("m", "n", "q", "esci"):
            return
        if risposta == "r":
            spiega_verso(verso, livelli)
        elif risposta == "l":
            menu_impronte(dict(zip(NOMI_LIVELLI, livelli)), _chiedi)


def _dettagli_versi(poesia: dict, livelli, peritesto, frequenze=None) -> None:
    """Dopo la scansione di un componimento: permette di selezionare ogni verso
    o di consultare la nota bibliografica puntuale sul componimento."""
    versi = [dict(v, testo=testo) for v, testo in versi_da_scandire(poesia, peritesto)]
    if not versi:
        return
    while True:
        print("\nAnalisi dei singoli versi e riferimenti bibliografici:")
        if len(versi) <= 500:
            for v in versi:
                anteprima = v["testo"] if len(v["testo"]) <= 68 else v["testo"][:65] + "…"
                print(f"  {v['n']:3d}. {anteprima}")
        print("  r  regole e riferimenti bibliografici applicati al componimento")
        print("  l  ricerca lessicale e repertorio generale delle fonti")
        print("  m  ritorno all'elenco")
        scelta = _chiedi("> ").lower()
        if not scelta or scelta in ("m", "q", "esci"):
            return
        if scelta == "r":
            spiega_poesia(poesia, livelli, peritesto, frequenze)
            continue
        if scelta in ("l", "i"):
            menu_impronte(dict(zip(NOMI_LIVELLI, livelli)), _chiedi)
            continue
        trovati = [v for v in versi if str(v.get("n")) == scelta]
        if not trovati:
            print("Nessun verso corrispondente al numero indicato (oppure riga peritestuale esclusa dalla scansione).")
            continue
        for v in trovati:
            print()
            _stampa_scansione(v["testo"], *livelli)
            _menu_fonti_verso(v["testo"], livelli, etichetta_indietro="ritorno ai versi del componimento")


def _cerca_in_elenco(poesie: list[dict], livelli, peritesto, frequenze) -> None:
    """Ricerca per autore o titolo dentro una lista di poesie già caricate."""
    testo = _chiedi("\nAutore, raccolta o titolo da ricercare (anche parziali; Invio per annullare): ")
    poeta, titolo, libero = analizza_query(testo)
    if not (poeta or titolo or libero):
        return
    risultati = []
    for p in poesie:
        if libero is not None:
            q = libero.lower()
            if q in p["poeta"].lower() or q in p["titolo"].lower() or q in p.get("raccolta", "").lower():
                risultati.append(p)
        else:
            if poeta is not None and poeta.lower() not in p["poeta"].lower():
                continue
            if titolo is not None and titolo.lower() not in p["titolo"].lower():
                continue
            risultati.append(p)
    if not risultati:
        print(f"Nessun componimento individuato per «{testo}».")
        return
    if len(risultati) == 1:
        _mostra_poesia(risultati[0], livelli, peritesto, frequenze)
        return
    print(f"\nComponimenti individuati ({len(risultati)}):\n")
    for i, p in enumerate(risultati, 1):
        print(f"  {i:3d}. {p['poeta']} — {p['titolo']} ({p['raccolta']})")
    print("  m  annullamento")
    scelta = _chiedi("> ").lower()
    if not scelta or scelta == "m":
        return
    try:
        poesia = risultati[int(scelta) - 1]
    except (ValueError, IndexError):
        return
    _mostra_poesia(poesia, livelli, peritesto, frequenze)


def _cerca_poesia(livelli, peritesto, frequenze, corpus: str) -> None:
    percorso = Path(corpus)
    if not percorso.exists() and (RADICE / corpus).exists():
        percorso = RADICE / corpus
    if not percorso.exists():
        print(f"\nIl file «{corpus}» non è disponibile in questa installazione.")
        print("È possibile caricare un file .xlsx o .csv per analizzare un corpus di studio.")
        return
    testo = _chiedi("\nAutore o titolo da ricercare (anche parziali): ")
    poeta, titolo, libero = analizza_query(testo)
    if not (poeta or titolo or libero):
        return
    risultati = trova_poesie(str(percorso), poeta=poeta, titolo=titolo, libero=libero)
    if not risultati:
        print(f"Nessun componimento individuato per «{testo}».")
        return
    if len(risultati) > 1:
        print(f"\nComponimenti individuati ({len(risultati)}):\n")
        for i, p in enumerate(risultati, 1):
            print(f"  {i:3d}. {p['poeta']} — {p['titolo']}")
        print("  m  ritorno al menù")
        scelta = _chiedi("> ").lower()
        if not scelta or scelta == "m":
            return
        try:
            poesia = risultati[int(scelta) - 1]
        except (ValueError, IndexError):
            return
    else:
        poesia = risultati[0]
    _mostra_poesia(poesia, livelli, peritesto, frequenze)


def _mostra_poesia(poesia: dict, livelli, peritesto, frequenze) -> None:
    print()
    analizza_poesia(poesia, *livelli, peritesto, frequenze)
    _dettagli_versi(poesia, livelli, peritesto, frequenze)


def _macrotesto(poesie: list[dict], livelli, peritesto, frequenze) -> None:
    """Analizza ciascuna raccolta d'autore nel suo ordine come macrotesto."""
    gruppi, avvisi = macrotesti(poesie)
    for avviso in avvisi:
        print("  nota: " + avviso)
    for chiave, elenco in gruppi:
        titolo_raccolta = nome_macrotesto(chiave)
        numeri: list[str] = []
        reticoli = []
        for k, poesia in enumerate(elenco, 1):
            for verso, testo in versi_da_scandire(poesia, peritesto):
                numeri.append(f"{k}.{verso['n']}")
                reticoli.append(reticolo_del_verso(testo, *livelli))
        print(f"\nMacrotesto «{titolo_raccolta}» ({chiave[0]}): {len(elenco)} componimenti, {len(reticoli)} versi.")
        print("I versi sono indicati come componimento.verso (es. 3.5 = quinto verso del terzo componimento).")
        stampa_graduatoria(numeri, reticoli, livelli[0], livelli[1:], frequenze)


def _file_del_corpus() -> tuple[str, bytes] | None:
    """Nome e contenuto del foglio del corpus di studio (.xlsx o .csv)."""
    percorso = _chiedi("\nPercorso del file .xlsx o .csv del corpus di studio (Invio per tornare al menù): ")
    percorso = percorso.strip().strip("'\"").replace("\\ ", " ")
    if not percorso:
        return None
    try:
        file = Path(percorso).expanduser()
        global CARTELLA_DEL_FOGLIO
        CARTELLA_DEL_FOGLIO = file.parent
        return file.name, file.read_bytes()
    except OSError as errore:
        print(f"Impossibile leggere il file ({errore}).")
        return None


CARTELLA_DEL_FOGLIO = None


def _versione_del_programma() -> str:
    """Il commit git corrente, se disponibile."""
    import subprocess

    try:
        uscita = subprocess.run(
            ["git", "-C", str(RADICE), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5
        )
        return uscita.stdout.strip() if uscita.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _calcola_riferimento_da_poesie(poesie: list[dict], livelli, peritesto, nome: str) -> tuple[RegoleMetriche | None, dict | None]:
    """Calcola in memoria `(frequenze, profili)` a partire da una lista di poesie."""
    print(f"\nCalcolo delle frequenze di riferimento su «{nome}» ({len(poesie)} componimenti)...")
    calcolo = CalcoloCorpusDiRiferimento(poesie, livelli, peritesto, nome)
    while not calcolo.passo(20):
        print(f"  {calcolo.fatte}/{len(poesie)} componimenti, {calcolo.n} versi", end="\r", flush=True)
    dati = calcolo.risultato()
    print()
    if not dati["n_versi"]:
        print("Nessun verso valutabile per costruire il corpus di riferimento.")
        return None, None
    impronta = "sha256:" + hashlib.sha256(json.dumps(dati, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    freq = RegoleMetriche(dati=dati, hash=impronta, percorso=Path(nome))
    profili = calcolo.profili_per_poesia(impronta_corpus=impronta, fonte=nome)
    return freq, profili


def _studio_del_corpus(
    nome: str,
    dati: bytes,
    poesie: list[dict],
    livelli,
    peritesto,
    frequenze,
    profili_riferimento=None,
) -> None:
    """Analizza tutte le poesie del corpus e salva tabelle CSV, confronti e JSON."""
    import datetime

    from metrica.confronto_corpus import RIMESCOLAMENTI_TERMINALE, SEME, file_dei_confronti
    from metrica.riferimento_senza_autore import (
        autori_del_riferimento,
        corrispondenze,
        scegli_corpus_di_riferimento,
    )
    from metrica.somme_corpus import file_delle_somme
    from metrica.studio_corpus import analizza_corpus, file_dello_studio, frase_dei_cambi

    riferimento_interno = False
    if frequenze is None:
        print("\nPer la valutazione delle ipotesi è necessario uno sfondo statistico (corpus di riferimento):")
        print("  u  impiego del corpus di studio come corpus di riferimento")
        print("  r  caricamento di un corpus di riferimento esterno (.xlsx o .yaml)")
        print("  m  annullamento")
        scelta_rif = _chiedi("> ").lower()
        if scelta_rif == "u":
            frequenze, profili_riferimento = _calcola_riferimento_da_poesie(poesie, livelli, peritesto, nome)
            riferimento_interno = True
        elif scelta_rif == "r":
            frequenze = _scegli_corpus_di_riferimento(livelli, peritesto, frequenze)
        else:
            return
        if frequenze is None:
            return

    if not ha_anno(poesie):
        print("  nota: " + AVVISO_SENZA_ANNO + ".")

    profili = profili_riferimento
    usato, altro = frequenze, None
    if not riferimento_interno and profili is not None and frequenze is not None:
        scelte = {}
        for c in corrispondenze([p["poeta"] for p in poesie], profili):
            if c["nel corpus di riferimento"] is not None:
                continue
            elenco = c["candidati"] or [a for a, _ in autori_del_riferimento(profili)]
            if not elenco:
                continue
            print(f"\n«{c['autore']}» corrisponde a uno di questi autori presenti nel corpus di riferimento?")
            for i, a in enumerate(elenco, 1):
                print(f"  {i:3d}. {a}")
            print("  n  nessuno di questi")
            risposta = _chiedi("> ").lower()
            try:
                scelte[c["autore"]] = elenco[int(risposta) - 1]
            except (ValueError, IndexError):
                scelte[c["autore"]] = None
        ridotto, esclusi, avvisi = scegli_corpus_di_riferimento([p["poeta"] for p in poesie], frequenze, profili, scelte)
        for avviso in avvisi:
            print("  attenzione: " + avviso)
        if esclusi:
            print("\nDal corpus di riferimento verranno esclusi " + ", ".join(esclusi) + " (presenti nel corpus di sfondo):")
            print("  s  conferma dell'esclusione dell'autore studiato (opzione consigliata)")
            print("  c  impiego del corpus di riferimento completo")
            if _chiedi("> ").lower() == "c":
                altro = ridotto
            else:
                usato, altro = ridotto, frequenze
    print()

    def avanza(k, n, titolo):
        print(f"\r  poesia {k} di {n}: {titolo[:40]:<40}", end="", flush=True)

    studio = analizza_corpus(poesie, livelli, peritesto, usato, dati, _versione_del_programma(), avanza, altro, profili)
    print()
    for avviso in studio["avvisi"]:
        print("  attenzione: " + avviso)
    cartella = Path(CARTELLA_DEL_FOGLIO or Path.cwd())
    oggi = datetime.date.today().isoformat()
    file = file_dello_studio(studio, nome, oggi) + file_delle_somme(studio, nome, oggi)
    if len(studio["macrotesti"]) > 1 or any(r.get("anno") is not None for r in studio["versi"]):
        print(
            f"  confronto fra le raccolte contro il caso ({RIMESCOLAMENTI_TERMINALE:,} rimescolamenti, seme {SEME})...".replace(
                ",", "."
            )
        )
        file += file_dei_confronti(studio, nome, oggi)
    for nome_file_out, contenuto in file:
        (cartella / nome_file_out).write_bytes(contenuto)
        print(f"  scritto: {cartella / nome_file_out}")
    print(
        f"\n{len(studio['componimenti'])} componimenti, {len(studio['versi'])} versi. "
        f"{studio['provenienza']['corpus di riferimento']}"
    )
    if frase_dei_cambi(studio):
        print(frase_dei_cambi(studio))


def _corpus_nuovo(livelli, peritesto, frequenze) -> None:
    file = _file_del_corpus()
    if file is None:
        return
    poesie, avvisi = leggi_file(*file)
    for avviso in avvisi:
        print("  attenzione: " + avviso)
    if not poesie:
        return
    n_versi = sum(len(p["versi"]) for p in poesie)
    print(f"\nCaricati {len(poesie)} componimenti ({n_versi} versi).")
    while True:
        print("\nComponimenti e operazioni sul corpus:")
        if len(poesie) <= 600:
            for i, p in enumerate(poesie, 1):
                print(f"  {i:3d}. {p['poeta']} — {p['titolo']} ({p['raccolta']}, {p['n_versi']} vv.)")
        else:
            for i, p in enumerate(poesie[:80], 1):
                print(f"  {i:3d}. {p['poeta']} — {p['titolo']} ({p['raccolta']}, {p['n_versi']} vv.)")
            print(f"  … (altri {len(poesie) - 80} componimenti: selezionare «c» per la ricerca per autore, raccolta o titolo)")
        print("  c  ricerca di un componimento per autore, raccolta o titolo")
        print("  t  analisi delle raccolte nell'ordine testuale (ipotesi sul macrotesto)")
        if frequenze is None:
            print("  u  impiego del corpus di studio anche come corpus di riferimento")
        print("  m  ritorno al menù principale")
        scelta = _chiedi("> ").lower()
        if not scelta or scelta in ("m", "q", "esci"):
            return
        if scelta == "c":
            _cerca_in_elenco(poesie, livelli, peritesto, frequenze)
            continue
        if scelta == "t":
            _macrotesto(poesie, livelli, peritesto, frequenze)
            print("\n  i  ritorno all'elenco dei componimenti")
            _chiedi("> ")
            continue
        if scelta == "u" and frequenze is None:
            nuove, _ = _calcola_riferimento_da_poesie(poesie, livelli, peritesto, file[0])
            if nuove is not None:
                frequenze = nuove
                print("Corpus di riferimento attivo: " + descrizione(frequenze))
            continue
        try:
            poesia = poesie[int(scelta) - 1]
        except (ValueError, IndexError):
            print("Selezione non valida.")
            continue
        _mostra_poesia(poesia, livelli, peritesto, frequenze)


def _file_del_corpus_di_riferimento() -> tuple[str, bytes] | None:
    percorso = _chiedi(
        "\nPercorso del foglio del corpus di riferimento (.xlsx) o del file .yaml precalcolato (Invio per annullare): "
    )
    percorso = percorso.strip().strip("'\"").replace("\\ ", " ")
    if not percorso:
        return None
    try:
        file = Path(percorso).expanduser()
        return str(file), file.read_bytes()
    except OSError as errore:
        print(f"Impossibile leggere il file ({errore}).")
        return None


def _scegli_corpus_di_riferimento(livelli, peritesto, frequenze):
    """Carica o calcola un corpus di riferimento (.xlsx/.csv/.yaml)."""
    print("\nAttualmente in uso: " + (descrizione(frequenze) if frequenze is not None else "nessun corpus di riferimento"))
    file = _file_del_corpus_di_riferimento()
    if file is None:
        return frequenze
    percorso, dati = file
    nome = Path(percorso).name
    if nome.lower().endswith((".yaml", ".yml")):
        try:
            nuove = carica_frequenze(percorso)
        except Exception as errore:
            print(f"File del corpus di riferimento non leggibile ({errore}).")
            return frequenze
        if not isinstance(nuove.dati, dict) or "versi" not in nuove.dati:
            print("File del corpus di riferimento non valido: elenco dei versi assente.")
            return frequenze
        print("Corpus di riferimento attivo: " + descrizione(nuove))
        return nuove
    poesie, avvisi = leggi_corpus_di_riferimento(nome, dati)
    for avviso in avvisi:
        print("  attenzione: " + avviso)
    if not poesie:
        return frequenze
    print(f"\nCalcolo del corpus di riferimento in corso: {len(poesie)} componimenti...")
    calcolo = CalcoloCorpusDiRiferimento(poesie, livelli, peritesto, nome)
    while not calcolo.passo(20):
        print(f"  {calcolo.fatte}/{len(poesie)} componimenti, {calcolo.n} versi", end="\r", flush=True)
    risultato = calcolo.risultato()
    if not risultato["n_versi"]:
        print("Nessun verso valutabile: mantenuto il corpus di riferimento precedente.")
        return frequenze
    uscita = Path(percorso).with_name(Path(nome).stem + "_corpus_di_riferimento.yaml")
    try:
        uscita.write_text(testo_yaml(risultato), encoding="utf-8")
        print(f"\nConteggi salvati in {uscita} (riutilizzabili direttamente nelle sessioni successive).")
    except OSError as errore:
        print(f"\nImpossibile salvare il file del corpus di riferimento ({errore}).")
    nuove = carica_frequenze(str(uscita)) if uscita.exists() else None
    if nuove is None:
        return frequenze
    print("Corpus di riferimento attivo: " + descrizione(nuove))
    return nuove


def _scandisci_verso(livelli) -> None:
    verso = _chiedi("\nVerso da sottoporre a scansione (Invio per tornare al menù): ")
    if verso and verso.lower() not in ("q", "esci"):
        print()
        _stampa_scansione(verso, *livelli)
        _menu_fonti_verso(verso, livelli)


SCELTA_INIZIALE = (
    "Modalità di analisi:\n"
    "  1  lettura ravvicinata (close reading): verso singolo, componimento, raccolta\n"
    "  2  lettura a scala variabile (studio di un corpus .xlsx, tabelle e grafici)\n"
    "  q  uscita"
)


def _lettura_a_distanza(livelli, peritesto, frequenze) -> bool:
    while True:
        print("\n" + "=" * 60)
        print("Lettura a scala variabile: studio di un corpus")
        file = _file_del_corpus()
        if file is not None:
            poesie, avvisi = leggi_file(*file)
            for avviso in avvisi:
                print("  attenzione: " + avviso)
            if poesie:
                n_versi = sum(len(p["versi"]) for p in poesie)
                print(f"\nAcquisiti {len(poesie)} componimenti, {n_versi} versi.")
                _studio_del_corpus(file[0], file[1], poesie, livelli, peritesto, frequenze)
        print("\nOperazione successiva:")
        print("  a  analisi di un altro foglio .xlsx")
        print("  r  passaggio alla lettura ravvicinata")
        print("  q  uscita")
        scelta = _chiedi("> ").lower()
        if scelta in ("q", "esci"):
            return False
        if scelta == "r":
            return True


def _lettura_ravvicinata(livelli, peritesto, frequenze) -> None:
    print()
    print(LEGENDA)
    disponibili = _corpora_locali_disponibili()
    corpus_scelto = next(iter(disponibili), None)
    while True:
        print("\n" + "=" * 60)
        if corpus_scelto is not None:
            nome, percorso = disponibili[corpus_scelto]
            print(f"Corpus locale: {nome}")
            print("  1  ricerca e scansione di un componimento nel corpus locale")
            print("  2  scansione di un singolo verso")
            print("  3  analisi di un corpus di studio (file .xlsx o .csv)")
            if len(disponibili) > 1:
                altro = "2" if corpus_scelto == "1" else "1"
                print(f"  4  passaggio a «{disponibili[altro][0]}»")
            print("  5  consultazione del repertorio di regole, desinenze e lessici")
            print("  6  selezione del corpus di riferimento")
            print("  q  uscita")
            scelta = _chiedi("> ").lower()
            if scelta == "1":
                _cerca_poesia(livelli, peritesto, frequenze, percorso)
            elif scelta == "2":
                _scandisci_verso(livelli)
            elif scelta == "3":
                _corpus_nuovo(livelli, peritesto, frequenze)
            elif scelta == "4" and len(disponibili) > 1:
                corpus_scelto = "2" if corpus_scelto == "1" else "1"
            elif scelta == "5":
                menu_impronte(dict(zip(NOMI_LIVELLI, livelli)), _chiedi)
            elif scelta == "6":
                frequenze = _scegli_corpus_di_riferimento(livelli, peritesto, frequenze)
            elif scelta in ("q", "esci"):
                return
        else:
            print(
                "Corpus di riferimento attivo: "
                + (descrizione(frequenze).removeprefix("corpus di riferimento: ") if frequenze else "nessuno")
            )
            print("  1  analisi di un corpus di studio (file .xlsx o .csv)")
            print("  2  scansione di un singolo verso")
            print("  3  consultazione del repertorio di regole, desinenze e lessici")
            print("  4  selezione del corpus di riferimento (.xlsx o .yaml)")
            print("  q  uscita")
            scelta = _chiedi("> ").lower()
            if scelta == "1":
                _corpus_nuovo(livelli, peritesto, frequenze)
            elif scelta == "2":
                _scandisci_verso(livelli)
            elif scelta == "3":
                menu_impronte(dict(zip(NOMI_LIVELLI, livelli)), _chiedi)
            elif scelta == "4":
                frequenze = _scegli_corpus_di_riferimento(livelli, peritesto, frequenze)
            elif scelta in ("q", "esci"):
                return


def main() -> None:
    import os

    os.chdir(RADICE)
    print("Caricamento di regole e lessici in corso...")
    livelli = (
        carica_regole(),
        carica_lessico_accenti(),
        carica_desinenze_canepari("regole/desinenze_canepari.yaml"),
        carica_lessico_stimato("regole/lessico_accenti_stimato.yaml"),
        carica_lessico_phonitalia("regole/lessico_phonitalia.yaml"),
    )
    peritesto = carica_peritesto("regole/peritesto_corpus.yaml")
    percorso_freq = Path("regole/frequenze_ipotesi.yaml")
    frequenze = carica_frequenze(str(percorso_freq)) if percorso_freq.exists() else None
    print()
    while True:
        print(SCELTA_INIZIALE)
        modo = _chiedi("> ").lower()
        if modo == "1":
            _lettura_ravvicinata(livelli, peritesto, frequenze)
            return
        if modo == "2":
            if _lettura_a_distanza(livelli, peritesto, frequenze):
                _lettura_ravvicinata(livelli, peritesto, frequenze)
            return
        if modo in ("q", "esci"):
            return


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
