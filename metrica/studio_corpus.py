"""Studio sistematico di un corpus poetico: tabella verso per verso e tabella
per componimento, base unica di tutte le aggregazioni e visualizzazioni.

Per ciascun componimento (e poi per ciascuna raccolta d'autore intesa come
macrotesto) si valuta la graduatoria delle ipotesi metriche (`metrica/ipotesi.py`).
Nella tabella verso per verso si registrano fianco a fianco sia la lettura
scelta dall'ipotesi vincente del componimento sia la lettura di partenza non
ricondotta, oltre all'intero ventaglio delle letture ammissibili da cui si
ricava la forbice d'incertezza (`metrica/somme_corpus.py`).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import unicodedata

from metrica.corpus_nuovo import macrotesti, nome_macrotesto
from metrica.ipotesi import graduatoria, letture_per_le_misure
from metrica.peritesto import versi_da_scandire
from metrica.profilo import _contraccenti, classe_del_profilo, descrivi_profilo
from metrica.reticolo import reticolo_del_verso
from metrica.scansione import avviso_clausola
from metrica.versi_doppi import divisione_che_sostiene

FORMATO = "composita-solvantur/studio-corpus/1"
FORMATI_PRECEDENTI_2 = ("metrica-novecento/studio-corpus/2",)
FORMATO_1 = "metrica-novecento/studio-corpus/1"
NOMI_DEL_FORMATO_1 = {
    "sfondo del caso": "corpus di riferimento",
    "altro sfondo": "altro corpus di riferimento",
    "cambi con l'altro sfondo": "cambi con l'altro corpus di riferimento",
    "ipotesi vincente con l'altro sfondo": "ipotesi vincente con l'altro corpus di riferimento",
}

# Le categorie dell'ipotesi vincente, per le somme (la fondatezza non si
# somma fra testi diversi: dossier del 2026-10-29, §3.4 via 1).
CATEGORIE = {
    "misura_unica": "misura unica",
    "polimetria": "polimetria",
    "anisosillabismo": "anisosillabismo",
    "piedi": "verso a piedi",
    "verso_lungo": "verso lungo",
    "verso_doppio": "versi doppi e composti",
    "verso_composto": "versi doppi e composti",
    "isotonia": "isotonia",
}
NESSUNA_IPOTESI = "nessuna ipotesi"

SICURO = "sicuro"
CON_ALTERNATIVE = "con alternative"
CLAUSOLA_STIMATA = "clausola stimata"
IN_SOSPESO = "parole in sospeso"

# Colonne della tabella verso per verso, nell'ordine del CSV.
COLONNE_VERSI = (
    "n",
    "autore",
    "raccolta",
    "sezione",
    "anno",
    "redazione",
    "componimento",
    "posizione del componimento nella raccolta",
    "strofa",
    "verso",
    "testo del verso",
    "posizioni effettive",
    "misura",
    "misura in numero",
    "clausola",
    "clausola stimata",
    "notazione",
    "ictus",
    "tipo di endecasillabo",
    "classe del profilo",
    "contraccenti",
    "piedi",
    "anacrusi",
    "catalessi",
    "sinalefi",
    "dialefi toniche",
    "dialefi atone",
    "dieresi",
    "sineresi",
    "membri del verso doppio",
    "numero di letture",
    "misure possibili",
    "letture possibili",
    "forbice",
    "parole in sospeso",
    "affidabilità",
    "ipotesi vincente del componimento",
    "categoria dell'ipotesi del componimento",
    "ruolo del verso nell'ipotesi",
    "posizioni di partenza",
    "misura di partenza",
    "misura di partenza in numero",
    "notazione di partenza",
    "ictus di partenza",
    "ipotesi vincente della raccolta",
    "macrotesto",
    "versione del programma",
    "impronta delle regole",
    "impronta del foglio",
    "corpus di riferimento",
)

COLONNE_COMPONIMENTI = (
    "n",
    "autore",
    "raccolta",
    "sezione",
    "anno",
    "redazione",
    "componimento",
    "posizione del componimento nella raccolta",
    "macrotesto",
    "versi",
    "versi valutabili",
    "versi sicuri",
    "ipotesi vincente",
    "categoria dell'ipotesi",
    "fondatezza",
    "ipotesi vincente con l'altro corpus di riferimento",
    "versi che la sostengono in partenza",
    "versi ricondotti",
    "versi che resistono",
    "misura di base",
    "quota entro la misura di base ±1",
    "quota entro la misura di base ±2",
    "quota fuori dalla misura di base ±2",
    "scarto medio in sillabe",
    "versione del programma",
    "impronta delle regole",
    "impronta del foglio",
    "corpus di riferimento",
)


def frase_del_riferimento(frequenze, profili=None) -> str:
    """La frase che dice su che cosa è misurato il caso (via 5 del dossier
    del 2026-10-29), dai dati del file delle frequenze (metrica/riferimento_senza_autore.py)."""
    from metrica.riferimento_senza_autore import frase_completo

    return frase_completo(frequenze, profili)


def impronta_del_foglio(dati: bytes) -> str:
    return "sha256:" + hashlib.sha256(dati).hexdigest()


def _categoria(valutazione) -> str:
    if valutazione is None:
        return NESSUNA_IPOTESI
    tipo = valutazione.ipotesi.tipo
    if tipo == "verso_lungo" and not valutazione.piedi_ricorrenti:
        return "verso lungo atonale"
    return CATEGORIE.get(tipo, tipo)


def _giunture_e_nessi(reticolo, lettura) -> dict:
    """Sinalefi, dialefi (toniche e atone), dieresi e sineresi della
    lettura. Ogni incontro di vocali fra due parole è un bivio di giuntura
    (metrica/reticolo.py), quindi le dialefi sono i bivi di giuntura letti
    con la dialefe; tonica se la giuntura ha una vocale tonica o un accento
    opzionale («?»), come in metrica/ipotesi._dialefe_fra_atone. Dentro la
    parola: dieresi = un dittongo letto come iato; sineresi = due vocali
    lette in una sillaba con la sineresi (non il dittongo normale)."""
    scelte = set(lettura.scelte)
    conti = {"dialefi toniche": 0, "dialefi atone": 0, "dieresi": 0, "sineresi": 0}
    for k, bivio in enumerate(reticolo.scansione.bivi):
        letta = bivio.letture[1] if k in scelte else bivio.letture[0]
        if bivio.tipo == "sinalefe_dialefe":
            if letta != "dialefe":
                continue
            tipo = unicodedata.normalize("NFD", bivio.giuntura.tipo) if bivio.giuntura is not None else ""
            tonica = "́" in tipo or "?" in tipo
            conti["dialefi toniche" if tonica else "dialefi atone"] += 1
        elif letta == "sineresi":
            conti["sineresi"] += 1
        elif letta == "iato" and "dittongo" in bivio.letture:
            conti["dieresi"] += 1
    conti["sinalefi"] = len(lettura.sinalefi)
    return conti


def _tipo_endecasillabo(lettura, regole) -> str:
    """Il tipo dell'endecasillabo come lo descrive la regola R5
    (metrica/profilo.descrivi_profilo, senza la classe): «a maiore (6ª)»,
    «di 4ª e 6ª», «di 5ª»…; vuoto per le altre misure e per l'anomalo."""
    if lettura.misura != 11:
        return ""
    descrizione = descrivi_profilo(lettura, regole) or ""
    return descrizione.split(", ", 1)[1] if ", " in descrizione else ""


def _piedi(lettura) -> tuple[str, str, str]:
    """Piedi, anacrusi e catalessi della lettura: le sequenze di piedi che
    coprono tutto il verso (metrica/piedi.py), con le posizioni prima della
    prima e dopo l'ultima."""
    tutte = [s for s in lettura.piedi if s.tutto_il_verso]
    if not tutte:
        return "", "", ""
    return (
        ", ".join(s.piede for s in tutte),
        ", ".join(str(s.anacrusi) for s in tutte),
        ", ".join(str(s.clausola) for s in tutte),
    )


def _lettura_scelta(reticolo, indice: int, vincente, regole):
    """(lettura, ruolo, membri) del verso nell'ipotesi vincente del suo
    componimento."""
    partenza = reticolo.letture[0]
    if vincente is None:
        return partenza, "", ""
    for s in vincente.sostegni:
        if s.verso == indice:
            membri = ""
            if vincente.ipotesi.tipo in ("verso_doppio", "verso_composto"):
                trovata = divisione_che_sostiene(reticolo, vincente.ipotesi)
                if trovata is not None:
                    _, (a, b), _ = trovata
                    membri = f"{a} + {b}"
            ruolo = "sostiene" if s.in_partenza else "ricondotto"
            return reticolo.letture[s.letture[0]], ruolo, membri
    if indice in vincente.resistenze:
        return partenza, "resiste", ""
    return partenza, "fuori (non valutabile)", ""


def _riga_del_verso(reticolo, lettura, regole) -> dict:
    forte = regole.dati["notazione"]["forte"]
    r = reticolo.scansione
    partenza = reticolo.letture[0]
    sorgente_clausola = lettura if hasattr(lettura, "clausola_fonte") else r
    avviso = "" if lettura.clausola == "da stabilire" else (avviso_clausola(sorgente_clausola) or "")
    ammesse = letture_per_le_misure(reticolo, regole)
    possibili = []
    for k in ammesse:
        l = reticolo.letture[k]
        if l.misura is None:
            continue
        classe = classe_del_profilo(l, regole)
        voce = str(l.misura) + (f" {classe.classe}" if classe else "")
        if voce not in possibili:
            possibili.append(voce)
    misure = sorted({reticolo.letture[k].misura for k in ammesse if reticolo.letture[k].misura is not None})
    classe = classe_del_profilo(lettura, regole)
    piedi, anacrusi, catalessi = _piedi(lettura)
    sospese = list(r.in_sospeso)
    if sospese:
        affidabilita = IN_SOSPESO
    elif avviso:
        affidabilita = CLAUSOLA_STIMATA
    elif len(possibili) > 1:
        affidabilita = CON_ALTERNATIVE
    else:
        affidabilita = SICURO
    riga = {
        "posizioni effettive": lettura.posizioni,
        "misura": lettura.denominazione,
        "misura in numero": lettura.misura,
        "clausola": lettura.clausola,
        "clausola stimata": avviso,
        "notazione": "".join(s if s else "?" for s in lettura.simboli),
        "ictus": [i + 1 for i, s in enumerate(lettura.simboli) if s == forte],
        "posizioni di partenza": partenza.posizioni,
        "misura di partenza": partenza.denominazione,
        "misura di partenza in numero": partenza.misura,
        "notazione di partenza": "".join(s if s else "?" for s in partenza.simboli),
        "ictus di partenza": [i + 1 for i, s in enumerate(partenza.simboli) if s == forte],
        "tipo di endecasillabo": _tipo_endecasillabo(lettura, regole),
        "classe del profilo": classe.classe if classe else "",
        "contraccenti": _contraccenti(lettura, regole) if classe else "",
        "piedi": piedi,
        "anacrusi": anacrusi,
        "catalessi": catalessi,
        "numero di letture": len(reticolo.letture),
        "misure possibili": misure,
        "letture possibili": possibili,
        "forbice": len(possibili) > 1,
        "parole in sospeso": sospese,
        "affidabilità": affidabilita,
    }
    riga.update(_giunture_e_nessi(reticolo, lettura))
    return riga


def _misura_di_base(misure: list[int]) -> int | None:
    """La misura più frequente fra i versi del componimento (a parità, la
    più breve)."""
    if not misure:
        return None
    conti: dict[int, int] = {}
    for m in misure:
        conti[m] = conti.get(m, 0) + 1
    return min(conti, key=lambda m: (-conti[m], m))


def _riga_del_componimento(poesia, righe, vincente) -> dict:
    misure = [r["misura in numero"] for r in righe if r["misura in numero"] is not None]
    base = _misura_di_base(misure)
    riga = {
        "versi": len(righe),
        "versi valutabili": len(misure),
        "versi sicuri": sum(1 for r in righe if r["affidabilità"] == SICURO),
        "ipotesi vincente": vincente.nome() if vincente else NESSUNA_IPOTESI,
        "categoria dell'ipotesi": _categoria(vincente),
        "fondatezza": round(vincente.fondatezza, 3) if vincente else None,
        "versi che la sostengono in partenza": vincente.in_partenza if vincente else None,
        "versi ricondotti": vincente.ricondotti if vincente else None,
        "versi che resistono": len(vincente.resistenze) if vincente else None,
        "misura di base": base,
    }
    if base is not None:
        scarti = [abs(m - base) for m in misure]
        n = len(scarti)
        riga["quota entro la misura di base ±1"] = round(sum(1 for s in scarti if s <= 1) / n, 4)
        riga["quota entro la misura di base ±2"] = round(sum(1 for s in scarti if s <= 2) / n, 4)
        riga["quota fuori dalla misura di base ±2"] = round(sum(1 for s in scarti if s > 2) / n, 4)
        riga["scarto medio in sillabe"] = round(sum(scarti) / n, 3)
    return riga


class StudioInCorso:
    """L'analisi del corpus un componimento alla volta, così la pagina HTML
    può mostrare l'avanzamento («poesia 37 di 164») fra un passo e l'altro.
    `livelli` sono regole e lessici come in reticolo_del_verso. Il
    peritesto non entra (regola T7): si scandiscono solo i versi di
    versi_da_scandire."""

    def __init__(
        self,
        poesie,
        livelli,
        peritesto=None,
        frequenze=None,
        dati_del_foglio: bytes = b"",
        versione: str = "",
        altro_riferimento=None,
        profili=None,
    ):
        """`altro_riferimento`, se c'è, sono le frequenze dell'altro corpus di riferimento
        (il corpus di riferimento completo quando si studia senza l'autore, o viceversa):
        per ogni componimento si guarda anche quale ipotesi vincerebbe con
        quelle, e si contano i cambi. `profili` servono solo alla frase
        del corpus di riferimento completo (il numero delle poesie)."""
        self.altro_riferimento = altro_riferimento
        self.cambi = 0
        self.livelli = livelli
        self.regole = livelli[0]
        self.peritesto = peritesto
        self.frequenze = frequenze
        gruppi, self.avvisi = macrotesti(poesie)
        self.provenienza = {
            "versione del programma": versione,
            "impronta delle regole": self.regole.hash,
            "impronta del foglio": impronta_del_foglio(dati_del_foglio) if dati_del_foglio else "",
            "corpus di riferimento": frase_del_riferimento(frequenze, profili),
        }
        if altro_riferimento is not None:
            self.provenienza["altro corpus di riferimento"] = frase_del_riferimento(altro_riferimento, profili)
        self.con_reticolo = self.regole.dati.get("reticolo") is not None and frequenze is not None
        # La coda: (chiave del macrotesto, posto nella raccolta, poesia, ultima della raccolta).
        self.coda = [
            (chiave, posto, poesia, posto == len(gruppo))
            for chiave, gruppo in gruppi
            for posto, poesia in enumerate(gruppo, 1)
        ]
        self.totale = len(self.coda)
        self.fatte = 0
        self.versi: list[dict] = []
        self.componimenti: list[dict] = []
        self.macrotesti: list[dict] = []
        self._reticoli_raccolta: list = []
        self._righe_raccolta: list[dict] = []
        self._componimenti_raccolta = 0

    @property
    def finito(self) -> bool:
        return self.fatte >= self.totale

    def prossimo_titolo(self) -> str:
        return "" if self.finito else self.coda[self.fatte][2]["titolo"]

    def passo(self) -> None:
        """Analizza il prossimo componimento (e, se è l'ultimo della sua
        raccolta, fa la graduatoria della raccolta)."""
        chiave, posto, poesia, ultima = self.coda[self.fatte]
        regole = self.regole
        nome = nome_macrotesto(chiave)
        da_scandire = list(versi_da_scandire(poesia, self.peritesto))
        reticoli = [reticolo_del_verso(testo, *self.livelli) for _, testo in da_scandire]
        classifica = graduatoria(reticoli, regole, self.frequenze) if self.con_reticolo else []
        vincente = classifica[0] if classifica else None
        con_l_altro = None
        if self.altro_riferimento is not None and self.con_reticolo:
            altra = graduatoria(reticoli, regole, self.altro_riferimento)
            con_l_altro = altra[0].nome() if altra else NESSUNA_IPOTESI
            if con_l_altro != (vincente.nome() if vincente else NESSUNA_IPOTESI):
                self.cambi += 1
        identita = {
            "autore": poesia["poeta"],
            "raccolta": poesia["raccolta"],
            "sezione": poesia.get("sezione", ""),
            "anno": poesia.get("anno"),
            "redazione": poesia.get("redazione", ""),
            "componimento": poesia["titolo"],
            "posizione del componimento nella raccolta": posto,
        }
        righe = []
        for indice, ((verso, testo), reticolo) in enumerate(zip(da_scandire, reticoli)):
            lettura, ruolo, membri = _lettura_scelta(reticolo, indice, vincente, regole)
            riga = dict(identita)
            riga.update({"strofa": verso.get("strofa"), "verso": verso.get("n"), "testo del verso": testo})
            riga.update(_riga_del_verso(reticolo, lettura, regole))
            riga.update(
                {
                    "membri del verso doppio": membri,
                    "ipotesi vincente del componimento": vincente.nome() if vincente else NESSUNA_IPOTESI,
                    "categoria dell'ipotesi del componimento": _categoria(vincente),
                    "ruolo del verso nell'ipotesi": ruolo,
                    "macrotesto": nome,
                }
            )
            righe.append(riga)
        componimento = dict(identita)
        componimento["macrotesto"] = nome
        componimento.update(_riga_del_componimento(poesia, righe, vincente))
        componimento["ipotesi vincente con l'altro corpus di riferimento"] = con_l_altro
        componimento.update(self.provenienza)
        componimento["n"] = len(self.componimenti) + 1
        self.componimenti.append({c: componimento.get(c) for c in COLONNE_COMPONIMENTI})
        self._righe_raccolta.extend(righe)
        self._reticoli_raccolta.extend(reticoli)
        self._componimenti_raccolta += 1
        self.fatte += 1
        if ultima:
            # Il macrotesto: la raccolta nel suo ordine (regola H5).
            classifica = graduatoria(self._reticoli_raccolta, regole, self.frequenze) if self.con_reticolo else []
            della_raccolta = classifica[0].nome() if classifica else NESSUNA_IPOTESI
            for riga in self._righe_raccolta:
                riga["ipotesi vincente della raccolta"] = della_raccolta
                riga.update(self.provenienza)
                riga["n"] = len(self.versi) + 1
                self.versi.append({c: riga.get(c) for c in COLONNE_VERSI})
            self.macrotesti.append(
                {
                    "macrotesto": nome,
                    "autore": chiave[0],
                    "raccolta": chiave[1],
                    "componimenti": self._componimenti_raccolta,
                    "versi": len(self._righe_raccolta),
                    "ipotesi vincente della raccolta": della_raccolta,
                }
            )
            self._reticoli_raccolta, self._righe_raccolta, self._componimenti_raccolta = [], [], 0

    def risultato(self) -> dict:
        return {
            "formato": FORMATO,
            "versi": self.versi,
            "componimenti": self.componimenti,
            "macrotesti": self.macrotesti,
            "avvisi": self.avvisi,
            "provenienza": self.provenienza,
            "cambi con l'altro corpus di riferimento": self.cambi if self.altro_riferimento is not None else None,
        }


def analizza_corpus(
    poesie, livelli, peritesto=None, frequenze=None, dati_del_foglio: bytes = b"", versione: str = "", avanzamento=None,
    altro_riferimento=None, profili=None,
) -> dict:
    """Analizza il corpus e restituisce lo studio: {"formato", "versi",
    "componimenti", "macrotesti", "avvisi", "provenienza"}. `avanzamento`,
    se c'è, si chiama con (k, n, titolo) prima di ogni componimento."""
    studio = StudioInCorso(poesie, livelli, peritesto, frequenze, dati_del_foglio, versione, altro_riferimento, profili)
    while not studio.finito:
        if avanzamento is not None:
            avanzamento(studio.fatte + 1, studio.totale, studio.prossimo_titolo())
        studio.passo()
    return studio.risultato()


# --- Scrittura e lettura -------------------------------------------------


def _cella(valore) -> str:
    """Una cella del CSV per Excel in italiano: virgola decimale, liste
    separate da «, », sì/no per i valori veri e falsi, vuoto per None."""
    if valore is None:
        return ""
    if isinstance(valore, bool):
        return "sì" if valore else "no"
    if isinstance(valore, float):
        return repr(valore).replace(".", ",")
    if isinstance(valore, (list, tuple)):
        return ", ".join(_cella(v) for v in valore)
    return str(valore)


def in_csv(righe: list[dict], colonne) -> bytes:
    """Le righe come CSV da aprire con un doppio clic in Excel in italiano:
    separatore «;», virgola decimale, UTF-8 con BOM."""
    buffer = io.StringIO(newline="")
    scrittore = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    scrittore.writerow(colonne)
    for riga in righe:
        scrittore.writerow([_cella(riga.get(c)) for c in colonne])
    return "﻿".encode() + buffer.getvalue().encode("utf-8")


def nome_file(nome_del_foglio: str, tabella: str, data: str, estensione: str = "csv") -> str:
    """«studio_<nome-del-foglio>_<tabella>_<AAAA-MM-GG>.csv»."""
    base = nome_del_foglio.rsplit(".", 1)[0] if "." in nome_del_foglio else nome_del_foglio
    base = "-".join(base.split())
    return f"studio_{base}_{tabella}_{data}.{estensione}"


def file_dello_studio(studio: dict, nome_del_foglio: str, data: str) -> list[tuple[str, bytes]]:
    """I file da scaricare: tabella verso per verso, tabella per
    componimento (CSV) e i risultati dell'analisi (JSON, da ricaricare
    senza rianalizzare)."""
    return [
        (nome_file(nome_del_foglio, "versi", data), in_csv(studio["versi"], COLONNE_VERSI)),
        (nome_file(nome_del_foglio, "componimenti", data), in_csv(studio["componimenti"], COLONNE_COMPONIMENTI)),
        (nome_file(nome_del_foglio, "analisi", data, "json"), in_json(studio)),
    ]


def frase_dei_cambi(studio: dict) -> str | None:
    """«Con il corpus di riferimento completo cambierebbe l'ipotesi di 3 componimenti su 164.»"""
    cambi = studio.get("cambi con l'altro corpus di riferimento")
    if cambi is None:
        return None
    altro = studio["provenienza"].get("altro corpus di riferimento", "")
    quale = "completo" if "senza" not in altro else "senza l'autore"
    n = len(studio["componimenti"])
    return f"Con il corpus di riferimento {quale} cambierebbe l'ipotesi di {cambi} {'componimento' if cambi == 1 else 'componimenti'} su {n}."


def in_json(studio: dict) -> bytes:
    return json.dumps(studio, ensure_ascii=False, indent=1).encode("utf-8")


def da_json(dati: bytes) -> dict:
    """Rilegge i risultati salvati con in_json (inclusi i formati precedenti)."""
    studio = json.loads(dati.decode("utf-8-sig"))
    if studio.get("formato") == FORMATO_1:
        studio = _dal_formato_1(studio)
    elif studio.get("formato") in FORMATI_PRECEDENTI_2:
        studio = dict(studio, formato=FORMATO)
    if studio.get("formato") != FORMATO:
        raise ValueError("il file non è un'analisi dello studio di corpus di questo programma")
    return studio


def _dal_formato_1(studio: dict) -> dict:
    def rinomina(d: dict) -> dict:
        return {NOMI_DEL_FORMATO_1.get(k, k): (v.replace("Caso misurato su: ", "Corpus di riferimento: ") if isinstance(v, str) else v) for k, v in d.items()}

    studio = rinomina(studio)
    for chiave in ("versi", "componimenti"):
        studio[chiave] = [rinomina(r) for r in studio.get(chiave, [])]
    studio["provenienza"] = rinomina(studio.get("provenienza") or {})
    studio["formato"] = FORMATO
    return studio


def _valore_da_csv(colonna: str, testo: str):
    if testo == "":
        return None
    if colonna in ("ictus", "ictus di partenza", "misure possibili"):
        return [int(x) for x in testo.split(", ")]
    if colonna in ("letture possibili", "parole in sospeso"):
        return testo.split(", ")
    if testo in ("sì", "no") and colonna == "forbice":
        return testo == "sì"
    return testo


def da_csv(dati: bytes) -> list[dict]:
    """Rilegge un CSV scritto da in_csv (le celle restano testi, salvo le
    liste e la forbice)."""
    testo = dati.decode("utf-8-sig")
    lettore = csv.DictReader(io.StringIO(testo, newline=""), delimiter=";")
    return [{c: _valore_da_csv(c, v) for c, v in riga.items()} for riga in lettore]
