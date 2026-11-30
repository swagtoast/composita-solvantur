"""Lettura di un corpus di studio o di riferimento da fogli `.xlsx` o `.csv`.

Il foglio presenta una riga d'intestazione con le colonne obbligatorie
«autore», «raccolta», «componimento», «testo» e le colonne facoltative
«anno» (o «anno prima edizione»), «redazione» (o «anno redazione») e «sezione»
(si vedano i modelli in `corpus/modello_corpus_di_studio.xlsx` e
`corpus/modello_corpus_di_riferimento.xlsx`). Nel campo «testo» ogni riga è un
verso e una riga vuota separa le strofe. La lettura di `.xlsx` usa la sola
libreria standard Python, così da operare identicamente da terminale e nel
browser.
"""

from __future__ import annotations

import csv
import io
import posixpath
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET

COLONNE = ("autore", "raccolta", "componimento", "testo")

# Colonne facoltative per gli studi di corpus: per ognuna i nomi accettati
# nell'intestazione, nell'ordine di preferenza. «anno» è l'anno di
# pubblicazione della raccolta (o, per gli inediti, l'anno di composizione
# del testo); «redazione» indica quale testimone o edizione si usa;
# «sezione» indica una partizione interna della raccolta.
FACOLTATIVE = {
    "anno": ("anno", "anno prima edizione"),
    "redazione": ("anno redazione", "redazione"),
    "sezione": ("sezione",),
}
_BIANCHI = re.compile(r"[ \t  -  ]+")


def _pulisci(riga: str) -> str:
    """Spazi uniformi, apostrofo dritto reso tipografico come nel corpus."""
    riga = _BIANCHI.sub(" ", riga.replace("​", "").replace("﻿", "")).strip()
    return re.sub(r"(?<=\w)'", "’", riga)


def _nome(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _colonna(rif: str) -> int:
    m = re.match(r"[A-Z]+", rif.upper())
    if not m:
        raise ValueError(f"riferimento di cella non valido: {rif!r}")
    n = 0
    for c in m.group(0):
        n = n * 26 + ord(c) - 64
    return n - 1


def righe_xlsx(dati: bytes) -> list[list[str]]:
    """Le righe del foglio «Componimenti» (o, se non c'è, del primo foglio)
    di un .xlsx, come liste di testi. Solo libreria standard."""
    with zipfile.ZipFile(io.BytesIO(dati)) as z:
        nomi = set(z.namelist())
        condivise: list[str] = []
        if "xl/sharedStrings.xml" in nomi:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")):
                if _nome(si.tag) == "si":
                    condivise.append(_testo_si(si))
        cartella = ET.fromstring(z.read("xl/workbook.xml"))
        fogli = [f for f in cartella.iter() if _nome(f.tag) == "sheet"]
        if not fogli:
            raise ValueError("il file .xlsx non ha fogli")
        scelto = next((f for f in fogli if f.get("name", "").lower() == "componimenti"), fogli[0])
        rid = next(v for k, v in scelto.attrib.items() if _nome(k) == "id")
        relazioni = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        bersaglio = next(r.get("Target") for r in relazioni if r.get("Id") == rid)
        percorso = posixpath.normpath(bersaglio.lstrip("/") if bersaglio.startswith("/") else f"xl/{bersaglio}")
        righe: list[list[str]] = []
        for riga in ET.fromstring(z.read(percorso)).iter():
            if _nome(riga.tag) != "row":
                continue
            celle: dict[int, str] = {}
            prossima_colonna = 0
            for c in riga:
                if _nome(c.tag) != "c":
                    continue
                tipo = c.get("t")
                valore = ""
                if tipo == "inlineStr":
                    is_ = next((x for x in c if _nome(x.tag) == "is"), None)
                    valore = _testo_si(is_) if is_ is not None else ""
                else:
                    v = next((x for x in c if _nome(x.tag) == "v"), None)
                    if v is not None and v.text is not None:
                        valore = condivise[int(v.text)] if tipo == "s" else v.text
                rif = c.get("r")
                indice_colonna = _colonna(rif) if rif else prossima_colonna
                celle[indice_colonna] = valore
                prossima_colonna = indice_colonna + 1
            if celle:
                righe.append([celle.get(i, "") for i in range(max(celle) + 1)])
        return righe


def _testo_si(si: ET.Element) -> str:
    """Il testo di un <si>/<is>: <t> diretto o pezzi <r><t>, senza i fonetici."""
    pezzi = []
    for figlio in si:
        nome = _nome(figlio.tag)
        if nome == "t":
            pezzi.append(figlio.text or "")
        elif nome == "r":
            pezzi.extend(t.text or "" for t in figlio if _nome(t.tag) == "t")
    return "".join(pezzi)


def _nome_colonna(testo: str) -> str:
    """Il nome di una colonna per il confronto: minuscole, senza accenti,
    caratteri invisibili (BOM, spazio a larghezza zero) rimossi e spazi
    uniformi («Anno  Prima Edizione» = «anno prima edizione»)."""
    pulito = testo.replace("\ufeff", "").replace("\u200b", "")
    senza = "".join(c for c in unicodedata.normalize("NFD", pulito) if unicodedata.category(c) != "Mn")
    return " ".join(senza.lower().split())


def _anno(valore: str) -> int | None:
    """Un anno di quattro cifre da una cella: «1941», «1941.0» (cella
    numerica di Excel), « 1941 ». None se non si legge."""
    testo = valore.strip()
    m = re.fullmatch(r"(\d{4})(?:[.,]0+)?", testo)
    return int(m.group(1)) if m else None


def righe_csv(dati: bytes) -> list[list[str]]:
    testo = dati.decode("utf-8-sig")
    try:
        dialetto = csv.Sniffer().sniff(testo[:4096], delimiters=",;\t")
    except csv.Error:
        dialetto = csv.excel
    return [r for r in csv.reader(io.StringIO(testo, newline=""), dialetto) if any(c.strip() for c in r)]


def leggi_file(nome: str, dati: bytes) -> tuple[list[dict], list[str]]:
    """Legge un .xlsx o un .csv (dal nome del file) e restituisce (poesie, avvisi)."""
    try:
        if dati[:2] == b"PK" or nome.lower().endswith((".xlsx", ".xlsm")):
            righe = righe_xlsx(dati)
        else:
            righe = righe_csv(dati)
    except (zipfile.BadZipFile, KeyError, ValueError, ET.ParseError, UnicodeDecodeError) as errore:
        return [], [f"Impossibile leggere il file ({errore}). È richiesto un foglio .xlsx o un file .csv in codifica UTF-8."]
    return leggi_righe(righe)


def leggi_righe(righe: list[list[str]]) -> tuple[list[dict], list[str]]:
    """Dalle righe del foglio (la prima è l'intestazione) alle poesie, nel
    formato di corpus/poesie_pilota.jsonl (id, poeta, raccolta, titolo, versi
    con n e strofa). Gli id sono «nuovo-001», «nuovo-002»… nell'ordine del foglio."""
    avvisi: list[str] = []
    if not righe:
        return [], ["Il foglio è vuoto."]
    intestazione = [_nome_colonna(c) for c in righe[0]]
    mancanti = [c for c in COLONNE if c not in intestazione]
    if mancanti:
        return [], [
            "Nella prima riga mancano le colonne: " + ", ".join(mancanti)
            + ". Servono «autore», «raccolta», «componimento», «testo»."
        ]
    posto = {c: intestazione.index(c) for c in COLONNE}
    for chiave, nomi in FACOLTATIVE.items():
        trovato = next((n for n in nomi if n in intestazione), None)
        if trovato is not None:
            posto[chiave] = intestazione.index(trovato)
    poesie: list[dict] = []
    for numero, riga in enumerate(righe[1:], start=2):
        def cella(c: str) -> str:
            if c not in posto:
                return ""
            i = posto[c]
            return riga[i] if i < len(riga) else ""

        if not any(x.strip() for x in riga):
            continue
        autore, raccolta, titolo = (_pulisci(cella(c)) for c in COLONNE[:3])
        versi: list[dict] = []
        strofa, nuova = 1, False
        for grezza in cella("testo").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            testo = _pulisci(grezza)
            if not testo:
                nuova = bool(versi)
                continue
            if nuova:
                strofa, nuova = strofa + 1, False
            versi.append({"n": len(versi) + 1, "strofa": strofa, "testo": testo})
        etichetta = titolo or f"riga {numero}"
        if not versi:
            avvisi.append(f"riga {numero}: «{etichetta}» priva di testo, esclusa dall'analisi.")
            continue
        if not titolo:
            avvisi.append(f"riga {numero}: titolo del componimento assente; assegnata l'etichetta «{etichetta}».")
        if not autore:
            avvisi.append(f"riga {numero}: «{etichetta}» priva di indicazione d'autore.")
        poesia = {
            "id": f"nuovo-{len(poesie) + 1:03d}",
            "poeta": autore or "(autore non indicato)",
            "raccolta": raccolta or "(raccolta non indicata)",
            "titolo": etichetta,
            "n_versi": len(versi),
            "n_strofe": strofa,
            "testo": "\n".join(v["testo"] for v in versi),
            "versi": versi,
        }
        # Le colonne facoltative entrano nella poesia solo se il foglio le ha:
        # senza, la poesia è identica a prima.
        if "anno" in posto:
            grezzo = cella("anno").strip()
            anno = _anno(grezzo) if grezzo else None
            if grezzo and anno is None:
                avvisi.append(f"riga {numero}: «{etichetta}» presenta un valore non interpretabile nella colonna anno («{grezzo}»); registrata senza anno.")
            poesia["anno"] = anno
        if "redazione" in posto:
            grezzo = cella("redazione").strip()
            poesia["redazione"] = str(_anno(grezzo) or _pulisci(grezzo)) if grezzo else ""
        if "sezione" in posto:
            poesia["sezione"] = _pulisci(cella("sezione"))
        poesie.append(poesia)
    if not poesie:
        avvisi.append("Nessun componimento con testo valido individuato nel file.")
    return poesie, avvisi


def ha_anno(poesie: list[dict]) -> bool:
    """Se il foglio aveva la colonna «anno» (o «anno prima edizione»)."""
    return any("anno" in p for p in poesie)


AVVISO_SENZA_ANNO = "il foglio non ha la colonna anno: il raggruppamento per anno non è disponibile"


def macrotesti(poesie: list[dict]) -> tuple[list[tuple[tuple, list[dict]]], list[str]]:
    """Le raccolte d'autore del foglio, ciascuna un macrotesto letto nel suo
    ordine (regola H5): la chiave è (autore, raccolta). Se nella stessa
    coppia lo stesso titolo torna con anni diversi, sono edizioni diverse
    della raccolta e la chiave diventa (autore, raccolta, anno), con un
    avviso; una raccolta di inedite con anni diversi per ogni testo resta
    un macrotesto solo. Dentro ogni raccolta i componimenti sono
    nell'ordine del foglio; le raccolte vanno in ordine di anno (il più
    basso dei loro componimenti; senza anno in fondo) e poi di prima
    comparsa. Restituisce ([(chiave, poesie)], avvisi)."""
    coppie: dict[tuple, list[dict]] = {}
    for p in poesie:
        coppie.setdefault((p["poeta"], p["raccolta"]), []).append(p)
    gruppi: dict[tuple, list[dict]] = {}
    avvisi: list[str] = []
    for (autore, raccolta), elenco in coppie.items():
        anni_per_titolo: dict[str, set] = {}
        for p in elenco:
            anni_per_titolo.setdefault(p["titolo"], set()).add(p.get("anno"))
        edizioni = any(len(anni) > 1 for anni in anni_per_titolo.values())
        if edizioni:
            anni = sorted({p.get("anno") for p in elenco}, key=lambda a: (a is None, a or 0))
            avvisi.append(
                f"«{raccolta}» di {autore}: il medesimo componimento compare con anni diversi; "
                f"trattata come {len(anni)} edizioni separate ("
                + ", ".join(str(a) if a is not None else "senza anno" for a in anni) + ")."
            )
            for p in elenco:
                gruppi.setdefault((autore, raccolta, p.get("anno")), []).append(p)
        else:
            gruppi[(autore, raccolta)] = elenco
    indice = {id(p): i for i, p in enumerate(poesie)}
    primo = {k: min(indice[id(p)] for p in v) for k, v in gruppi.items()}

    def ordine(chiave):
        anni = [p.get("anno") for p in gruppi[chiave] if p.get("anno") is not None]
        return (not anni, min(anni) if anni else 0, primo[chiave])

    return [(k, gruppi[k]) for k in sorted(gruppi, key=ordine)], avvisi


def nome_macrotesto(chiave: tuple) -> str:
    """«Raccolta» o «Raccolta (1916)» per un'edizione separata."""
    if len(chiave) == 3:
        return f"{chiave[1]} ({chiave[2] if chiave[2] is not None else 'senza anno'})"
    return chiave[1]
