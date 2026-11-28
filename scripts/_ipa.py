"""Estrazione della posizione dell'accento tonico da una trascrizione IPA
di espeak-ng, combinata col conteggio sillabico del nostro sillabatore.

Non ci si fida del conteggio sillabico *di espeak*: si contano solo le
sillabe che seguono quella marcata come tonica (il simbolo primario ˈ)
nella trascrizione, e si combina questo numero locale con il conteggio
totale del *nostro* metrica.sillabazione.sillaba(), già validato altrove.
Se il risultato non è un indice valido, la parola va scartata dal
chiamante (nessun valore forzato).

Nota per chi non programma: "espeak-ng" è un programma esterno, gratuito,
che sa leggere ad alta voce un testo in tante lingue e sa anche produrne
una trascrizione fonetica (l'IPA, l'Alfabeto Fonetico Internazionale: un
modo standard di scrivere come si pronuncia davvero una parola, con un
segno apposta — ˈ — per indicare su quale sillaba cade l'accento). Questo
file non usa espeak per contare le sillabe (di quello ci fidiamo solo del
nostro sillabatore, già verificato), ma solo per capire QUANTE sillabe
vengono dopo quella accentata: unendo questa informazione al conteggio
delle nostre sillabe, si ricava su quale sillaba, secondo la nostra
numerazione, cade l'accento.
"""

from __future__ import annotations

import subprocess

# Le vocali IPA corrispondenti alle nostre "forti" (a, e aperta/chiusa, o
# aperta/chiusa) e "deboli" (i, u), scritte coi simboli fonetici standard.
VOCALI_FORTI_IPA = set("aeɛoɔ")
VOCALI_DEBOLI_IPA = set("iɪuʊ")
VOCALI_IPA = VOCALI_FORTI_IPA | VOCALI_DEBOLI_IPA
# Il simbolo IPA che precede sempre la sillaba tonica in una trascrizione.
ACCENTO_PRIMARIO = "ˈ"


def trascrivi_ipa_batch(parole: list[str]) -> list[str]:
    """Una sola invocazione di espeak-ng per l'intera lista di parole.

    Un punto per parola forza una riga di output per riga di input
    (verificato empiricamente: senza il punto, espeak concatena più
    parole in un unico flusso senza una corrispondenza 1:1 affidabile).

    In pratica: invece di chiamare il programma esterno espeak-ng una
    volta per ogni singola parola (lento, se le parole sono migliaia), gli
    si passano tutte insieme, una per riga, e si legge la sua risposta,
    che arriva anch'essa una riga per parola, nello stesso ordine.
    """
    testo = "\n".join(p + "." for p in parole)
    risultato = subprocess.run(
        ["espeak-ng", "-v", "it", "--ipa=3", "-q"],
        input=testo,
        capture_output=True,
        text=True,
        check=True,
    )
    righe = risultato.stdout.splitlines()
    if len(righe) != len(parole):
        # Se il numero di risposte non combacia con quello delle
        # domande, meglio fermarsi con un errore chiaro che proseguire
        # abbinando le parole sbagliate alle trascrizioni sbagliate.
        raise RuntimeError(
            f"disallineamento fra parole ({len(parole)}) e righe IPA ({len(righe)})"
        )
    return righe


def _gruppi_vocalici(testo: str) -> list[str]:
    """Gruppi massimali di caratteri vocalici IPA adiacenti, nell'ordine
    in cui compaiono (i caratteri non vocalici, glide inclusi, spezzano
    l'adiacenza)."""
    gruppi: list[str] = []
    corrente = ""
    for c in testo:
        if c in VOCALI_IPA:
            corrente += c
        elif corrente:
            gruppi.append(corrente)
            corrente = ""
    if corrente:
        gruppi.append(corrente)
    return gruppi


def _segmenta_nuclei(gruppo: str) -> list[str]:
    """Stessa logica di metrica.sillabazione._segmenta_nuclei, adattata ai
    simboli IPA: forte+forte è sempre iato (nuclei separati), debole+debole
    è sempre dittongo (un nucleo), il resto è per default un dittongo
    (stesso comportamento, e lo stesso limite dichiarato altrove, del
    sillabatore principale — non una scelta nuova presa qui)."""
    nuclei: list[str] = []
    i = 0
    n = len(gruppo)
    while i < n:
        if i + 1 < n:
            c1, c2 = gruppo[i], gruppo[i + 1]
            forte1, debole1 = c1 in VOCALI_FORTI_IPA, c1 in VOCALI_DEBOLI_IPA
            forte2, debole2 = c2 in VOCALI_FORTI_IPA, c2 in VOCALI_DEBOLI_IPA
            if forte1 and forte2:
                nuclei.append(c1)
                i += 1
                continue
            if debole1 and debole2:
                nuclei.append(gruppo[i : i + 2])
                i += 2
                continue
            # misto (forte+debole o debole+forte): ambiguo, default dittongo
            nuclei.append(gruppo[i : i + 2])
            i += 2
            continue
        nuclei.append(gruppo[i])
        i += 1
    return nuclei


def sillabe_dopo_accento(ipa: str) -> int | None:
    """Numero di sillabe che seguono la sillaba tonica nella trascrizione
    IPA. None se non c'è un accento primario marcato.

    Passo per passo: si cerca nel testo IPA il simbolo dell'accento
    primario; tutto ciò che viene dopo si scompone in sillabe (con la
    stessa logica forte/debole vista sopra) e se ne conta il numero,
    escludendo la sillaba tonica stessa (che è la prima porzione del
    gruppo di vocali in cui compare l'accento)."""
    indice = ipa.find(ACCENTO_PRIMARIO)
    if indice == -1:
        return None
    dopo = ipa[indice + len(ACCENTO_PRIMARIO) :]
    gruppi = _gruppi_vocalici(dopo)
    if not gruppi:
        return 0
    nuclei_primo_gruppo = _segmenta_nuclei(gruppi[0])
    # il primo nucleo del primo gruppo è la sillaba tonica stessa: va escluso
    n_dopo = (len(nuclei_primo_gruppo) - 1) + sum(
        len(_segmenta_nuclei(g)) for g in gruppi[1:]
    )
    return n_dopo


def indice_tonico(n_sillabe_nostre: int, sillabe_dopo: int) -> int | None:
    """Converte "ci sono N sillabe dopo quella tonica" (contate sulla
    trascrizione IPA di espeak) in "la sillaba tonica è la numero X"
    (contando sulle sillabe del NOSTRO sillabatore, che possono essere in
    numero leggermente diverso). Se il numero risultante non è una
    sillaba valida, restituisce None invece di un valore inventato: sarà
    compito di chi chiama questa funzione decidere di scartare la parola."""
    indice = n_sillabe_nostre - 1 - sillabe_dopo
    if 0 <= indice < n_sillabe_nostre:
        return indice
    return None
