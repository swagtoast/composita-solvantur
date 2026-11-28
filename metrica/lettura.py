"""Normalizzazione di lettura per cifre cardinali, percentuali e lettere isolate.

Le cifre cardinali isolate si espandono nella corrispondente forma in lettere
(es. «93» -> «novantatré», Serianni, Grammatica italiana, 1988, cap. VI,
§§ 8-22), le percentuali intere in «... per cento» («90%» -> «novanta per
cento», Serianni, cap. VI, § 29) e le singole lettere alfabetiche isolate col
loro nome italiano («UFFICIO B» -> «bi», Serianni, cap. I, § 9). Il testo
originale del verso resta invariato in uscita.

Restano marcati come elementi «in sospeso» («? sillabe», fuori dal computo
deterministico delle posizioni): sigle puntate («D.C.», «S.S.»), abbreviazioni
prive di vocali («n.», «cm.»), numeri decimali («3,75», «3,75%»), voci in
alfabeti non latini e onomatopee graficamente frammentate da puntini di
sospensione («cri...i...i...i...icch»). I richiami numerici di nota incollati
a parola («Boemia1») sono ignorati in quanto peritesto editoriale.
"""

from __future__ import annotations

import re

_UNITA = (
    "zero uno due tre quattro cinque sei sette otto nove dieci undici dodici tredici "
    "quattordici quindici sedici diciassette diciotto diciannove"
).split()
_DECINE = "_ _ venti trenta quaranta cinquanta sessanta settanta ottanta novanta".split()


def _fino_a_cento(n: int) -> str:
    """1-99. Le decine perdono la vocale finale davanti a «uno» e «otto»
    (ventuno, trentotto)."""
    if n < 20:
        return _UNITA[n]
    decina, unita = divmod(n, 10)
    parola = _DECINE[decina]
    if unita == 0:
        return parola
    if unita in (1, 8):
        parola = parola[:-1]
    return parola + _UNITA[unita]


def _fino_a_mille(n: int) -> str:
    """1-999. «Cento» perde la vocale davanti a «otto» e «ottanta»
    (centotto, centottanta), come nell'uso più comune."""
    centinaia, resto = divmod(n, 100)
    if centinaia == 0:
        return _fino_a_cento(resto)
    parola = "cento" if centinaia == 1 else _UNITA[centinaia] + "cento"
    if resto == 0:
        return parola
    coda = _fino_a_cento(resto)
    if coda.startswith("ott"):
        parola = parola[:-1]
    return parola + coda


def _accenta_tre(parola: str) -> str:
    """«Tre» in fine di numero composto si scrive «tré» (ventitré):
    l'accento scritto dice al sillabatore che la parola è tronca."""
    return parola[:-3] + "tré" if parola.endswith("tre") and parola != "tre" else parola


def numero_in_parole(n: int) -> str:
    """Un numero intero non negativo scritto in parole, come si legge un
    cardinale («1843» = «milleottocentoquarantatré»). Le date e gli anni
    si leggono come i cardinali; i milioni sono una parola a sé («due
    milioni tre»)."""
    if n < 0:
        raise ValueError("numero negativo")
    if n == 0:
        return "zero"
    parti = []
    milioni, resto = divmod(n, 1_000_000)
    if milioni:
        parti.append("un milione" if milioni == 1 else numero_in_parole(milioni) + " milioni")
    migliaia, unita = divmod(resto, 1000)
    parola = ""
    if migliaia:
        parola = "mille" if migliaia == 1 else _accenta_tre(_fino_a_mille(migliaia)) + "mila"
    if unita:
        parola += _fino_a_mille(unita)
    if parola:
        parti.append(_accenta_tre(parola))
    return " ".join(parti)


# Il nome delle lettere dell'alfabeto, con le cinque straniere (j, k, w,
# x, y). Le vocali si leggono già da sole. W resta fuori: in «W Spezia»
# vale «evviva», non «doppia vu» (caso dubbio).
_NOMI_DELLE_LETTERE = {
    "b": "bi",
    "c": "ci",
    "d": "di",
    "f": "effe",
    "g": "gi",
    "h": "acca",
    "j": "i lunga",
    "k": "cappa",
    "l": "elle",
    "m": "emme",
    "n": "enne",
    "p": "pi",
    "q": "qu",
    "r": "erre",
    "s": "esse",
    "t": "ti",
    "v": "vu",
    "x": "ics",
    "y": "ipsilon",
    "z": "zeta",
}

# Apostrofi e virgolette semplici: una lettera vicina a uno di questi
# segni è un'elisione («'l», «d'»), non una lettera da nominare.
_APOSTROFI = "'’‘"

# Percentuale intera isolata («90%» -> «novanta per cento»; Serianni,
# Grammatica italiana, 1988, cap. VI, § 29). Le percentuali decimali
# («3,75%») restano fra gli elementi in sospeso.
_PERCENTUALE = re.compile(r"(?<![\w,.])(\d+)%(?!\w)")

# Un numero intero isolato: non attaccato a lettere o ad altre cifre, non
# parte di un numero con la virgola o il punto («3,75») e non seguito da
# «%». Un apostrofo prima va bene: «'43».
_NUMERO = re.compile(r"(?<![\w,.])\d+(?![\w%]|[,.]\d)")

# Una lettera isolata (una sola lettera fra due non-lettere).
_LETTERA = re.compile(r"(?<![^\W\d_])[^\W\d_](?![^\W\d_])")


def _lettera_da_nominare(testo: str, m: re.Match) -> bool:
    """Dice se la lettera isolata trovata in `m` si legge col suo nome."""
    lettera = m.group()
    if lettera.lower() not in _NOMI_DELLE_LETTERE:
        return False
    prima = testo[m.start() - 1] if m.start() > 0 else ""
    dopo = testo[m.end()] if m.end() < len(testo) else ""
    if (prima and prima in _APOSTROFI) or (dopo and dopo in _APOSTROFI):
        return False  # elisione
    if dopo == "/":
        return False  # abbreviazione («c/»)
    if dopo == "." and lettera.islower():
        return False  # abbreviazione («n.»)
    if dopo == "." or prima == ".":
        # Una lettera puntata vicina a un'altra lettera puntata è una sigla
        # («D.C.», «S.S.», «R. L. L.»): caso dubbio, resta com'è.
        sigla = re.compile(r"[^\W\d_]\.")
        intorno_prima = testo[max(0, m.start() - 3) : m.start()]
        intorno_dopo = testo[m.end() + 1 : m.end() + 4]
        if sigla.search(intorno_prima) or sigla.match(intorno_dopo.lstrip()) or prima == ".":
            return False
    return True


def testo_da_leggere(verso: str) -> str:
    """Il verso con le percentuali intere, le cifre in parole e le lettere
    isolate col loro nome: il testo che il programma divide in parole e conta."""
    testo = _PERCENTUALE.sub(lambda m: numero_in_parole(int(m.group(1))) + " per cento", verso)
    testo = _NUMERO.sub(lambda m: numero_in_parole(int(m.group())), testo)
    pezzi = []
    fine = 0
    for m in _LETTERA.finditer(testo):
        if _lettera_da_nominare(testo, m):
            pezzi.append(testo[fine : m.start()])
            pezzi.append(_NOMI_DELLE_LETTERE[m.group().lower()])
            fine = m.end()
    pezzi.append(testo[fine:])
    return "".join(pezzi)


# --- Parti del verso in sospeso -------------------------------------------
#
# Elementi testuali privi di sillabazione deterministica: restano «? sillabe»
# in attesa di contestualizzazione sul componimento o sulla raccolta.

# Una sigla: due o più lettere, ciascuna col suo punto, con o senza spazio
# («D.C.», «S.S.», «R. L. L.», «H.A.»).
_SIGLA = re.compile(r"(?<![^\W\d_])[^\W\d_]\.(?:\s?[^\W\d_]\.)+")

# Un numero rimasto in cifre dopo la lettura: una percentuale («90%») o un
# numero con la virgola o il punto («3,75»). Non i richiami di nota,
# attaccati a una parola o a un segno («Boemia1», «amare.4»).
_NUMERO_NON_LETTO = re.compile(r"(?<![\w.,;:!?])\d+(?:[.,]\d+)*%?")

# Onomatopee con suono prolungato frammentato da puntini («cri...i...i...i...icch»):
# parola divisa dai puntini in almeno tre segmenti, di cui almeno due
# costituiti da una sola lettera. Le normali tmesi/sospensioni grafiche
# («ten...ga», «dis...corsi») restano parole scandibili.
_PUNTINI = r"(?:\.\.\.|…)"
_ONOMATOPEA = re.compile(
    rf"(?<![^\W\d_])[^\W\d_]+(?:{_PUNTINI}[^\W\d_]+){{2,}}(?![^\W\d_])"
)


def _onomatopea_a_pezzi(m: re.Match) -> bool:
    pezzi = re.split(_PUNTINI, m.group())
    return sum(len(p) == 1 for p in pezzi) >= 2


def parti_in_sospeso(testo: str) -> list[tuple[int, int]]:
    """Dove sono, nel testo già letto (testo_da_leggere), le sigle, i
    numeri rimasti in cifre e le onomatopee a pezzi: un intervallo (inizio,
    fine) per ciascuna, nell'ordine del verso, senza sovrapposizioni."""
    trovate = []
    for schema in (_ONOMATOPEA, _SIGLA, _NUMERO_NON_LETTO):
        for m in schema.finditer(testo):
            if schema is _ONOMATOPEA and not _onomatopea_a_pezzi(m):
                continue
            if not any(a < m.end() and m.start() < b for a, b in trovate):
                trovate.append((m.start(), m.end()))
    return sorted(trovate)
