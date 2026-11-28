"""Resa grafica della scansione sillabica di una lettura e allineamento dei
simboli ˘/´ sotto i nuclei vocalici del verso.

Dispone i dati calcolati in `metrica/reticolo.py` in due forme leggibili:
- la scansione per posizioni metriche separate da «|», con le sillabe fuse
  per sinalefe separate da spazio («mi | ri | tro | vai | per | u | na | sel | va o | scu | ra»);
- la riga dei simboli prosodici allineata sotto la vocale nucleare di
  ciascuna posizione.
"""

from __future__ import annotations

from metrica.reticolo import Lettura
from metrica.scansione import SOSPESO, _parole_con_intervalli
from metrica.sillabazione import VOCALI, VOCALI_ACCENTATE, VOCALI_FORTI

# Il segno della posizione senza simbolo, come nella riga «accenti».
_IGNOTO = "?"


def posizioni_della_lettura(lettura: Lettura) -> list[list[int]]:
    """Le sillabe di ogni posizione: per ciascuna gli indici delle sillabe
    (contate di seguito su tutto il verso) che vi cadono, una sola o più
    di una se c'è la sinalefe. Lo stesso raggruppamento di
    fondi_le_sinalefi in metrica/accento.py."""
    n = sum(len(s) for s in lettura.sillabe)
    sinalefi = set(lettura.sinalefi)
    gruppi: list[list[int]] = []
    i = 0
    while i < n:
        gruppo = [i]
        while i in sinalefi and i + 1 < n:
            i += 1
            gruppo.append(i)
        gruppi.append(gruppo)
        i += 1
    return gruppi


def _lettere_delle_sillabe(testo: str, lettura: Lettura) -> list[list[int]] | None:
    """Per ogni sillaba (contata di seguito su tutto il verso) gli indici,
    in `testo`, delle lettere che la compongono. `testo` è il verso come
    lo legge il programma (_parole_con_intervalli). None se una sillaba
    non si ritrova lettera per lettera nel testo."""
    normalizzato, parole = _parole_con_intervalli(testo)
    if len(parole) != len(lettura.sillabe):
        return None
    risultato: list[list[int]] = []
    for (_, inizio, fine), sillabe in zip(parole, lettura.sillabe):
        j = inizio
        for sillaba in sillabe:
            indici = []
            for c in sillaba:
                if j >= fine or normalizzato[j].lower() != c.lower():
                    return None
                indici.append(j)
                j += 1
            risultato.append(indici)
    return risultato


def _vocale_della_sillaba(testo: str, indici: list[int]) -> int:
    """La vocale sotto cui va il simbolo di una sillaba: quella accentata,
    se c'è; altrimenti la prima fra a, e, o; altrimenti la prima i o u
    che non sia solo un segno grafico (la i di «ciu», «giu», la u di
    «qui», «gui»); se la sillaba ha una y o j con valore vocalico («ly»,
    «pj»), quella lettera."""
    lettere = [testo[j].lower() for j in indici]
    vocali = [k for k, c in enumerate(lettere) if c in VOCALI]
    if not vocali:
        vocali_yj = [k for k, c in enumerate(lettere) if c in "yj"]
        return indici[vocali_yj[0]] if vocali_yj else indici[0]
    for k in vocali:
        if lettere[k] in VOCALI_ACCENTATE:
            return indici[k]
    for k in vocali:
        if lettere[k] in VOCALI_FORTI:
            return indici[k]
    piene = []
    for k in vocali:
        precedente = lettere[k - 1] if k > 0 else ""
        seguita_da_vocale = k + 1 < len(lettere) and lettere[k + 1] in VOCALI
        if seguita_da_vocale and (
            (lettere[k] == "i" and precedente in ("c", "g"))
            or (lettere[k] == "u" and precedente in ("q", "g"))
        ):
            continue
        piene.append(k)
    return indici[(piene or vocali)[0]]


def testo_letto(verso: str) -> str:
    """Il verso come lo legge il programma (cifre in parole, lettere
    isolate col loro nome, apostrofo semplice): metrica/lettura.py."""
    return _parole_con_intervalli(verso)[0]


def scansione_sillabica(verso: str, lettura: Lettura) -> str:
    """La scansione sillabica della lettura: le posizioni separate da
    «|», le sillabe della stessa posizione (sinalefe) da uno spazio, con
    le lettere del testo. Le parti in sospeso, che non hanno sillabe,
    compaiono fra parentesi quadre al loro posto, fuori dal conteggio."""
    normalizzato, parole = _parole_con_intervalli(verso)
    lettere = _lettere_delle_sillabe(verso, lettura)
    piatte = [s for sillabe in lettura.sillabe for s in sillabe]
    if lettere is None:
        testo_della_sillaba = piatte
    else:
        # Le lettere del testo, con l'apostrofo tipografico se c'era.
        originale = verso if len(verso) == len(normalizzato) else normalizzato
        testo_della_sillaba = ["".join(originale[j] for j in indici) for indici in lettere]

    # La parola di ogni sillaba e le parti in sospeso, nell'ordine del verso.
    prima_sillaba = []
    k = 0
    for sillabe in lettura.sillabe:
        prima_sillaba.append(k)
        k += len(sillabe)
    sospese_prima_di: dict[int, list[str]] = {}
    for (parola, _, _), inizio, sillabe in zip(parole, prima_sillaba, lettura.sillabe):
        # Una parola in sospeso con le sue sillabe (le battute senza vocali,
        # «Zz», §D.22) si conta: niente parentesi.
        if parola.startswith(SOSPESO) and not sillabe:
            sospese_prima_di.setdefault(inizio, []).append(f"[{parola.removeprefix(SOSPESO)}]")

    pezzi = []
    for gruppo in posizioni_della_lettura(lettura):
        pezzi.extend(sospese_prima_di.pop(gruppo[0], []))
        pezzi.append(" ".join(testo_della_sillaba[i] for i in gruppo))
    for resto in sospese_prima_di.values():
        pezzi.extend(resto)
    return " | ".join(pezzi)


def riga_dei_simboli(verso: str, lettura: Lettura, forte: str) -> str | None:
    """La riga da stampare sotto il testo letto (testo_letto): ogni
    simbolo della lettura sotto la vocale della sua posizione, «?» dove
    manca. None se le sillabe non si ritrovano nel testo (allora non si
    stampa)."""
    testo = testo_letto(verso)
    lettere = _lettere_delle_sillabe(verso, lettura)
    if lettere is None:
        return None
    gruppi = posizioni_della_lettura(lettura)
    if len(gruppi) != len(lettura.simboli):
        return None
    riga = [" "] * len(testo)
    for gruppo, simbolo in zip(gruppi, lettura.simboli):
        tonica = next((i for i in gruppo if lettura.simboli_sillabe and lettura.simboli_sillabe[i] == forte), gruppo[0])
        riga[_vocale_della_sillaba(testo, lettere[tonica])] = simbolo or _IGNOTO
    return "".join(riga).rstrip()
