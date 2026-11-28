#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Genera regole/lessico_phonitalia.yaml a partire da PhonItalia.

Fonte: Goslin, J., Galluzzi, C., Romani, C. (2014), "PhonItalia: a
phonological lexicon for Italian", Behavior Research Methods, 46(3),
872-886. Lessico
fonologico open access, 120.000 forme di parola, licenza CC BY 4.0. Il
sito originale (phonitalia.org) non è più raggiungibile: i dati si
scaricano dal mirror su GitHub (stefanocoretta/phonItaliaR, stesso
progetto, stessa licenza), file
"phonItalia-1.10-wordforms.tsv" (dati grezzi, formato testo semplice,
nessun bisogno di R).

Perché un nuovo livello: fra il lessico verificato a mano e le desinenze
di Canepari, per una parola specifica intera (non solo la sua
terminazione) è spesso disponibile qui un dato più autorevole di una
stima automatica (espeak-ng).

Quali righe si usano, dal 2026-10-07. La colonna "checked" NON dice quali
voci gli autori hanno controllato, come si credeva fino al 2026-10-06:
secondo la documentazione di phonItaliaR (R/data.R) segna le modifiche
fra la versione 1.01 e la 1.10 di PhonItalia («1,2» nessuna modifica,
«11,12,111,112» sillaba tonica cambiata, «101,102,111,112» trascrizione
cambiata). Tutte le righe sono quindi dati della versione 1.10, quella
corrente. Si tengono le righe con uno dei codici documentati (CODICI,
sotto) e si scartano solo le 5 con un codice che la documentazione non
spiega (3 e 13). Tenere solo «1», come prima, lasciava fuori 26.952
parole su 94.505, fra cui tutte quelle con /g/ (guerra, sangue, grande).

Quali parole, dal 2026-10-07: tutte quelle di PhonItalia, non solo il
vocabolario del corpus pilota, perché il programma deve poter leggere
anche altri testi; e anche quelle che una desinenza di Canepari copre,
perché un dato sulla parola intera vale più di una regola sulla sua
terminazione (antico, amico, piacere erano lette sdrucciole dalla
desinenza). Restano fuori i monosillabi, le parole con l'apostrofo e
quelle che il lessico verificato o l'accento scritto già coprono.

Metodo per l'indice della sillaba tonica (nel nostro sistema di
conteggio, non in quello di PhonItalia), dal 2026-10-06: si prende la
vocale tonica della trascrizione sillabata di PhonItalia (colonne
PhoneSyll e StressedSyllable) e la si ritrova fra le lettere della
parola, abbinando in ordine le vocali della trascrizione alle lettere
vocali (le semiconsonanti j e w di PhonItalia alle lettere i e u). Una
lettera può restare senza abbinamento solo se è una i seguita da una
vocale: la i solo grafica di «acciai» (ac.ca.i in PhonItalia), «figlio»
(fiL.Lo), «cielo». La sillaba tonica è la NOSTRA sillaba che
contiene quella lettera, con la sillabazione usata davvero nella
scansione (cultismi compresi). Se gli abbinamenti possibili non sono
d'accordo, o se una sillaba di PhonItalia non ha una vocale sola, la
parola si scarta.

Il conteggio dalla fine (sillabe dopo la tonica secondo PhonItalia applicate
al nostro conteggio) sarebbe errato quando PhonItalia separa un nesso che
il sillabatore unisce nel dittongo predefinito (fol.li.a vs fol-lia),
anticipando l'accento di una sillaba in parole come andai, colei,
malinconia, addio, follia, poesia.

Omografi accentuali: se per la stessa forma grafica esistono più voci con
posizioni toniche diverse (es. "ancora"/"àncora", avverbio vs sostantivo),
la parola viene scartata anziché scegliere una lettura arbitraria.

Uno script una tantum: non fa parte di metrica/ (nessun codice a runtime
lo richiama, nessuna chiamata di rete a runtime — il download avviene
solo quando si esegue volontariamente questo script).
"""

from __future__ import annotations

import csv
import io
import sys
import unicodedata
import urllib.request
from collections import defaultdict
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RADICE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from metrica.regole import (  # noqa: E402
    carica_lessico_accenti,
    carica_regole,
)
from metrica.sillabazione import VOCALI, sillaba  # noqa: E402

URL_PHONITALIA = (
    "https://raw.githubusercontent.com/stefanocoretta/phonItaliaR/main/"
    "data-raw/phonItalia-1.10/phonItalia-1.10-wordforms.tsv"
)
CACHE_LOCALE = RADICE / "scripts" / "_cache_phonitalia_wordforms.tsv"


def scarica_o_leggi_cache() -> str:
    """Scarica il TSV di PhonItalia una sola volta e lo tiene in una
    cache locale (non versionata, vedi .gitignore) per le esecuzioni
    successive dello script, senza richiedere la rete ogni volta."""
    if CACHE_LOCALE.exists():
        print(f"Uso la cache locale: {CACHE_LOCALE}")
        return CACHE_LOCALE.read_text(encoding="utf-8")
    print(f"Scarico {URL_PHONITALIA} ...")
    with urllib.request.urlopen(URL_PHONITALIA) as risposta:
        testo = risposta.read().decode("utf-8")
    CACHE_LOCALE.write_text(testo, encoding="utf-8")
    print(f"Salvato in cache: {CACHE_LOCALE}")
    return testo


# I codici della colonna "checked" documentati in phonItaliaR (R/data.R):
# segnano le modifiche fra le versioni 1.01 e 1.10, non un controllo.
CODICI = frozenset({"1", "2", "11", "12", "101", "102", "111", "112"})


def estrai_voci(testo_tsv: str, codici: frozenset[str] = CODICI) -> dict[str, list[tuple[str, int]]]:
    """Legge il TSV e restituisce, per ogni parola scritta, le letture
    delle sue righe con un codice "checked" fra `codici`: la trascrizione
    sillabata (PhoneSyll) e la sillaba tonica (StressedSyllable, contata
    da 1). Letture che danno sillabe toniche diverse segnalano un omografo
    accentuale, da scartare più avanti."""
    lettore = csv.DictReader(io.StringIO(testo_tsv), delimiter="\t")
    letture: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for riga in lettore:
        if riga.get("checked") not in codici:
            continue
        parola = riga.get("word", "").strip().lower()
        if not parola or not parola.isalpha():
            continue
        try:
            n_sillabe_pi = int(riga["SumSylls"])
            indice_pi = int(riga["StressedSyllable"])
        except (KeyError, ValueError):
            continue
        if n_sillabe_pi <= 0 or not (1 <= indice_pi <= n_sillabe_pi):
            continue
        letture[parola].append((riga.get("PhoneSyll", ""), indice_pi))
    return letture


# Le vocali delle trascrizioni di PhonItalia (E e O sono la e e la o
# aperte) e le semiconsonanti, con la lettera che le scrive.
_VOCALI_PHONITALIA = set("aeEioOu")
_SEMICONSONANTI_PHONITALIA = {"j": "i", "w": "u"}
# Oltre questo numero di abbinamenti possibili la parola si scarta: non
# succede con le parole italiane, è solo un limite di sicurezza.
_MAX_ABBINAMENTI = 200


def _segmenti(sillabe_pi: str, sillaba_tonica_pi: int) -> tuple[list[str], int] | None:
    """Le vocali e le semiconsonanti della trascrizione di PhonItalia, in
    ordine, scritte con la lettera che corrisponde (j = i, w = u), e quale
    di esse è la vocale tonica. None se una sillaba non ha esattamente una
    vocale o se la sillaba tonica non esiste."""
    sillabe = sillabe_pi.split(".")
    if not 1 <= sillaba_tonica_pi <= len(sillabe):
        return None
    segmenti: list[str] = []
    tonico = -1
    for indice, s in enumerate(sillabe):
        vocali = 0
        for c in s:
            if c in _VOCALI_PHONITALIA:
                vocali += 1
                if indice == sillaba_tonica_pi - 1:
                    tonico = len(segmenti)
                segmenti.append(c.lower())
            elif c in _SEMICONSONANTI_PHONITALIA:
                segmenti.append(_SEMICONSONANTI_PHONITALIA[c])
        if vocali != 1:
            return None
    return segmenti, tonico


def _lettera_tonica(parola: str, segmenti: list[str], tonico: int) -> int | None:
    """Abbina in ordine i segmenti di PhonItalia alle lettere vocali della
    parola (una lettera accentata vale la sua vocale di base). Una lettera
    può restare senza segmento solo se è una i seguita da una vocale: la i
    solo grafica di «acciai» (ac.ca.i), «figlio» (fiL.Lo), «cielo».
    Restituisce la posizione della lettera abbinata alla vocale tonica, se
    tutti gli abbinamenti possibili sono d'accordo; altrimenti None."""
    lettere = [(k, unicodedata.normalize("NFD", c)[0]) for k, c in enumerate(parola) if c in VOCALI]
    trovate: set[int] = set()
    abbinamenti = 0

    def solo_grafica(k: int, c: str) -> bool:
        return c == "i" and k + 1 < len(parola) and parola[k + 1] in VOCALI

    def abbina(n: int, m: int, scelte: list[int]) -> None:
        nonlocal abbinamenti
        if abbinamenti > _MAX_ABBINAMENTI:
            return
        if n == len(segmenti):
            if all(solo_grafica(k, c) for k, c in lettere[m:]):
                abbinamenti += 1
                trovate.add(scelte[tonico])
            return
        if m == len(lettere):
            return
        k, c = lettere[m]
        if c == segmenti[n]:
            abbina(n + 1, m + 1, scelte + [k])
        if solo_grafica(k, c):
            abbina(n, m + 1, scelte)

    abbina(0, 0, [])
    if abbinamenti > _MAX_ABBINAMENTI or len(trovate) != 1:
        return None
    return next(iter(trovate))


def indice_tonico_allineato(
    parola: str, sillabe: tuple[str, ...] | list[str], sillabe_pi: str, sillaba_tonica_pi: int
) -> int | None:
    """L'indice della sillaba tonica nelle NOSTRE sillabe (da 0), dati la
    trascrizione sillabata di PhonItalia (colonna PhoneSyll, per esempio
    «fol.li.a») e la sua sillaba tonica (colonna StressedSyllable, da 1).
    None se la vocale tonica non si ritrova con certezza fra le lettere."""
    parola = parola.lower()
    if "".join(sillabe) != parola:
        return None
    trascrizione = _segmenti(sillabe_pi, sillaba_tonica_pi)
    if trascrizione is None:
        return None
    lettera = _lettera_tonica(parola, *trascrizione)
    if lettera is None:
        return None
    fine = 0
    for indice, s in enumerate(sillabe):
        fine += len(s)
        if lettera < fine:
            return indice
    return None


def _segmenti_con_tipo(sillabe_pi: str, sillaba_tonica_pi: int) -> tuple[list[tuple[str, bool]], int] | None:
    """Come `_segmenti`, ma per ogni segmento dice anche se è una
    semiconsonante (j, w) di PhonItalia: (lettera, semiconsonante)."""
    sillabe = sillabe_pi.split(".")
    if not 1 <= sillaba_tonica_pi <= len(sillabe):
        return None
    segmenti: list[tuple[str, bool]] = []
    tonico = -1
    for indice, s in enumerate(sillabe):
        vocali = 0
        for c in s:
            if c in _VOCALI_PHONITALIA:
                vocali += 1
                if indice == sillaba_tonica_pi - 1:
                    tonico = len(segmenti)
                segmenti.append((c.lower(), False))
            elif c in _SEMICONSONANTI_PHONITALIA:
                segmenti.append((_SEMICONSONANTI_PHONITALIA[c], True))
        if vocali != 1:
            return None
    return segmenti, tonico


def lettura_delle_vocali(parola: str, sillabe_pi: str, sillaba_tonica_pi: int) -> tuple[int, bool | None] | None:
    """Dal 2026-10-08, per le regole provvisorie S17 e S18 di Menichetti.

    La lettera tonica della parola (posizione da 0 fra le lettere, non fra
    le sillabe) e che cosa è, per PhonItalia, la vocale scritta subito
    prima: True se è una semiconsonante (j, w: «fiume», «più»), False se è
    una vocale piena, cioè uno iato («Luigi», «paura»), None se la lettera
    prima non è una vocale o resta senza abbinamento (i solo grafica).
    Stesso abbinamento in ordine di `_lettera_tonica`; None se gli
    abbinamenti possibili non sono d'accordo."""
    parola = parola.lower()
    trascrizione = _segmenti_con_tipo(sillabe_pi, sillaba_tonica_pi)
    if trascrizione is None:
        return None
    segmenti, tonico = trascrizione
    lettere = [(k, unicodedata.normalize("NFD", c)[0]) for k, c in enumerate(parola) if c in VOCALI]
    trovate: set[tuple[int, bool | None]] = set()
    abbinamenti = 0

    def solo_grafica(k: int, c: str) -> bool:
        return c == "i" and k + 1 < len(parola) and parola[k + 1] in VOCALI

    def abbina(n: int, m: int, scelte: list[tuple[int, bool]]) -> None:
        nonlocal abbinamenti
        if abbinamenti > _MAX_ABBINAMENTI:
            return
        if n == len(segmenti):
            if all(solo_grafica(k, c) for k, c in lettere[m:]):
                abbinamenti += 1
                t = scelte[tonico][0]
                prima = next((semi for k, semi in scelte if k == t - 1), None)
                trovate.add((t, prima))
            return
        if m == len(lettere):
            return
        k, c = lettere[m]
        if c == segmenti[n][0]:
            abbina(n + 1, m + 1, scelte + [(k, segmenti[n][1])])
        if solo_grafica(k, c):
            abbina(n, m + 1, scelte)

    abbina(0, 0, [])
    if abbinamenti > _MAX_ABBINAMENTI or len(trovate) != 1:
        return None
    return next(iter(trovate))


_GRAVE = {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù"}


def letture_tronche_con_apostrofo(testo_tsv: str, codici: frozenset[str] = CODICI) -> dict[str, list[tuple[str, int]]]:
    """PhonItalia scrive le parole tronche con l'apostrofo al posto
    dell'accento («piu'», «citta'»), e `estrai_voci` le lascia fuori.
    Qui tornano con l'accento grave sull'ultima vocale («più»), solo per
    l'elenco dittongo_prima_della_tonica (2026-10-08)."""
    lettore = csv.DictReader(io.StringIO(testo_tsv), delimiter="\t")
    letture: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for riga in lettore:
        if riga.get("checked") not in codici:
            continue
        parola = riga.get("word", "").strip().lower()
        if len(parola) < 2 or parola[-1] != "'" or parola[-2] not in _GRAVE or not parola[:-1].isalpha():
            continue
        try:
            indice_pi = int(riga["StressedSyllable"])
        except (KeyError, ValueError):
            continue
        letture[parola[:-2] + _GRAVE[parola[-2]]].append((riga.get("PhoneSyll", ""), indice_pi))
    return letture


def _e_vocale(c: str) -> bool:
    return c in VOCALI


def genera_vocali_toniche(
    letture_per_parola: dict[str, list[tuple[str, int]]], lessico_verificato, cultismi
) -> tuple[dict[str, int], list[str]]:
    """Dal 2026-10-08. Due elenchi per le regole dei nessi
    (sezione nessi_vocalici di regole/scansione.yaml):

    - vocale_tonica: parola -> posizione della lettera tonica (da 0), solo
      per le parole di almeno due sillabe (nella nostra sillabazione) in
      cui la lettera tonica è seguita da una vocale («laido», «siano»),
      oppure è una i o una u preceduta da una vocale («paura», «Luigi»).
      Serve a sapere QUALE vocale del nesso porta l'accento, che l'indice
      della sillaba tonica non dice;
    - dittongo_prima_della_tonica: le parole, anche monosillabe, in cui la
      lettera tonica è una i o una u preceduta da una i o una u che
      PhonItalia trascrive come semiconsonante («più», «fiume», «piuma»):
      servirà alla regola di «ruina» (§D.25 b), non ancora applicata.

    Una parola con letture in disaccordo si scarta."""
    vocale_tonica: dict[str, int] = {}
    dittongo: list[str] = []
    for parola in sorted(letture_per_parola):
        if "'" in parola:
            continue
        esiti = {lettura_delle_vocali(parola, s, t) for s, t in letture_per_parola[parola]}
        if None in esiti or len(esiti) != 1:
            continue
        t, prima_semiconsonante = next(iter(esiti))
        base = unicodedata.normalize("NFD", parola[t])[0]
        debole = base in "iu"
        dopo_vocale = t + 1 < len(parola) and _e_vocale(parola[t + 1])
        prima_vocale = t > 0 and _e_vocale(parola[t - 1])
        prima_debole = prima_vocale and unicodedata.normalize("NFD", parola[t - 1])[0] in "iu"
        if debole and prima_debole and prima_semiconsonante:
            dittongo.append(parola)
        if not (dopo_vocale or (debole and prima_vocale)):
            continue
        if len(sillaba(parola, lessico_verificato, None, None, cultismi).sillabe) <= 1:
            continue
        vocale_tonica[parola] = t
    return vocale_tonica, dittongo


def genera_voci(
    letture_per_parola: dict[str, list[tuple[str, int]]], lessico_verificato, cultismi
) -> tuple[dict[str, int], dict[str, int]]:
    """Le voci del lessico (parola -> indice della sillaba tonica, da 0) e
    il conto delle parole lasciate fuori, per motivo."""
    voci: dict[str, int] = {}
    scarti = {"monosillabi": 0, "già nel lessico verificato": 0, "omografi": 0, "non allineate": 0}
    for parola in sorted(letture_per_parola):
        if "'" in parola:
            continue
        # La sillabazione deve essere quella della scansione, cultismi
        # compresi, perché l'indice si applica a quelle sillabe. Le
        # desinenze non si consultano: PhonItalia viene prima.
        r = sillaba(parola, lessico_verificato, None, None, cultismi)
        if len(r.sillabe) <= 1:
            scarti["monosillabi"] += 1  # regolati da metrica/accento_frase.py
            continue
        if r.fonte_accento is not None:
            scarti["già nel lessico verificato"] += 1  # o accento scritto
            continue
        letture = letture_per_parola[parola]
        indici = {indice_tonico_allineato(parola, r.sillabe, sillabe_pi, tonica_pi) for sillabe_pi, tonica_pi in letture}
        if None in indici:
            scarti["non allineate"] += 1
            continue
        if len(indici) > 1:
            scarti["omografi"] += 1
            continue
        voci[parola] = next(iter(indici))
    return voci, scarti


def main() -> None:
    lessico_verificato = carica_lessico_accenti()
    cultismi = carica_regole().dati.get("sineresi_dieresi_menichetti", {}).get("desinenze_dotte_forza_iato")

    testo_tsv = scarica_o_leggi_cache()
    letture_per_parola = estrai_voci(testo_tsv)
    print(f"Parole distinte in PhonItalia con un codice documentato: {len(letture_per_parola)}")

    voci, scarti = genera_voci(letture_per_parola, lessico_verificato, cultismi)
    print(f"Voci del lessico: {len(voci)}")
    for motivo, n in scarti.items():
        print(f"Lasciate fuori, {motivo}: {n}")
    percorso = RADICE / "regole" / "lessico_phonitalia.yaml"

    righe = [
        "# Livello \"phonitalia\": lessico di accenti da un dizionario aperto,",
        "# usato dopo il lessico verificato a mano e prima delle desinenze",
        "# di Canepari e del livello \"stimato\".",
        "#",
        "# Fonte: Goslin, J., Galluzzi, C., Romani, C. (2014), \"PhonItalia:",
        "# a phonological lexicon for Italian\", Behavior Research Methods,",
        "# 46(3), 872-886. Dati (CC BY 4.0) via",
        "# https://github.com/stefanocoretta/phonItaliaR",
        "# (mirror: il sito originale phonitalia.org non è più raggiungibile).",
        "#",
        "# Tutte le parole di PhonItalia di almeno due sillabe, con tutti i",
        "# codici documentati della colonna \"checked\". Scartate le parole con",
        "# più letture accentuali discordanti (omografi accentuali, es. tipo",
        "# ancora/àncora) invece di sceglierne una arbitrariamente.",
        "# L'indice è nel sistema di conteggio del sillabatore (la sillaba che",
        "# contiene la vocale tonica di PhonItalia, ritrovata fra le lettere",
        "# della parola).",
        "#",
        '# "voci" è una mappa piatta parola -> indice della sillaba tonica.',
        'versione: "2026-10-07"',
        'fonte: "PhonItalia 1.10 (Goslin, Galluzzi, Romani 2014), CC BY 4.0, via github.com/stefanocoretta/phonItaliaR"',
        "voci:",
    ]
    for parola in sorted(voci):
        righe.append(f'  "{parola}": {voci[parola]}')

    vocale_tonica, dittongo = genera_vocali_toniche(
        letture_per_parola | letture_tronche_con_apostrofo(testo_tsv), lessico_verificato, cultismi
    )
    print(f"Parole con la lettera tonica in un nesso: {len(vocale_tonica)}; con il dittongo prima della tonica: {len(dittongo)}")
    righe += [
        "",
        "# Dal 2026-10-08 (regole provvisorie S17 e S18 dei nessi di Menichetti,",
        "# sezione nessi_vocalici di regole/scansione.yaml):",
        "# \"vocale_tonica\" dà la posizione della LETTERA tonica (da 0, fra le",
        "# lettere), solo per le parole in cui quella lettera sta in un nesso",
        "# di vocali (laido, siano, paura, Luigi): l'indice della sillaba non",
        "# dice quale delle due vocali del nesso è tonica.",
        "# \"dittongo_prima_della_tonica\": le parole in cui la tonica è una i o",
        "# una u preceduta da una i o una u che PhonItalia trascrive come",
        "# semiconsonante (più, fiume, piuma, chiuso); servirà alla regola di",
        "# ruina (§D.25 b), non ancora applicata.",
        "vocale_tonica:",
    ]
    for parola in sorted(vocale_tonica):
        righe.append(f'  "{parola}": {vocale_tonica[parola]}')
    righe.append("dittongo_prima_della_tonica:")
    for parola in sorted(dittongo):
        righe.append(f'  - "{parola}"')
    righe.append("")

    percorso.write_text("\n".join(righe), encoding="utf-8")
    print(f"\nScritte {len(voci)} voci in {percorso}")


if __name__ == "__main__":
    main()
