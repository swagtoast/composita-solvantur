"""Accento di frase delle parole brevi, dall'indice di regole/scansione.yaml.

Menichetti (Metrica italiana, 1993, cap. 4, pp. 330-336, e cap. 5,
pp. 369-372) osserva che nella catena fonosintattica conta l'accento del
gruppo ritmico e non quello della parola isolata: un monosillabo può
appoggiarsi procliticamente alla parola seguente restando atono («che fu
distrutto», p. 332), oppure mantenere rilievo tonico autonomo.

L'indice di `regole/scansione.yaml` distingue tre classi:
- atone: particelle proclitiche (articoli, preposizioni semplici e
  articolate, pronomi clitici, congiunzioni, «non»: pp. 334, 349, 352);
- toniche: pronomi personali tonici e interiezioni (pp. 350, 354);
- opzionali: forme verbali brevi, avverbi, pronomi soggetto, possessivi e
  aggettivi apocopati (pp. 331-335, 369, 405-410), lasciati privi di simbolo
  predeterminato salvo posposizione tonica (pp. 403, 409, 419).
"""

from __future__ import annotations

from metrica.sillabazione import VOCALI

ATONA = "atona"
TONICA = "tonica"
OPZIONALE = "opzionale"

# Le sezioni di parole_senza_accento_strutturale che valgono come atone.
_SEZIONI_SENZA_ACCENTO = ("articoli", "preposizioni_semplici", "preposizioni_articolate")
# I tre gruppi dell'indice, nella sezione accento_di_frase.
_GRUPPI = ((ATONA, "atone"), (TONICA, "toniche"), (OPZIONALE, "opzionali"))


def parola_dopo_elisione(parola: str) -> str:
    """La parola su cui cade l'accento in una forma con elisione: quella
    dopo l'ultimo apostrofo («c'è» -> «è», «d'un» -> «un»), in minuscolo.
    È lo stesso criterio dell'accento scritto in metrica/sillabazione.py:
    «è» resta un monosillabo anche dentro «com'è»."""
    return parola.lower().replace("’", "'").rsplit("'", 1)[-1]


def classe_accento_frase(parola: str, regole) -> str | None:
    """A quale gruppo dell'indice appartiene la parola: ATONA, TONICA,
    OPZIONALE, oppure None se l'indice non la contiene.

    Articoli e preposizioni (sezione parole_senza_accento_strutturale)
    sono atoni, come prima. Le altre parole si cercano nella sezione
    accento_di_frase; senza quella sezione nelle regole, l'indice è vuoto
    e la funzione dice None per tutte le altre parole."""
    p = parola_dopo_elisione(parola)
    senza_accento = regole.dati.get("parole_senza_accento_strutturale", {}) or {}
    if any(p in (senza_accento.get(sezione) or []) for sezione in _SEZIONI_SENZA_ACCENTO):
        return ATONA
    indice = regole.dati.get("accento_di_frase", {}) or {}
    for classe, chiave in _GRUPPI:
        gruppi = indice.get(chiave) or {}
        if any(p in (elenco or []) for elenco in gruppi.values()):
            return classe
    return None


def sillabe_prima_dell_apostrofo(parola: str, sillabe) -> int:
    """Quante sillabe di una forma con elisione appartengono alla parte
    prima dell'ultimo apostrofo: quelle la cui prima vocale sta prima
    dell'apostrofo («dell» in dell-'a-ni-ma; nessuna in l'a-ni-ma, perché
    «l'» non ha vocali). Zero se la parola non ha un apostrofo seguito da
    altre lettere («po'»). Le sillabe, messe una dopo l'altra, ridanno la
    parola, come in metrica/sillabazione.py."""
    p = parola.lower().replace("’", "'")
    apostrofo = p.rfind("'")
    if apostrofo in (-1, len(p) - 1):
        return 0
    quante, posizione = 0, 0
    for testo in sillabe:
        prima_vocale = next((posizione + k for k, c in enumerate(testo) if c in VOCALI), None)
        if prima_vocale is not None and prima_vocale < apostrofo:
            quante += 1
        posizione += len(testo)
    return quante


def parte_prima_dell_elisione_atona(parola: str, regole) -> bool:
    """Nelle forme con elisione («dell'anima», «d'un'altra»), dice se la
    parte prima dell'ultimo apostrofo è atona.

    Ogni pezzo con una vocale («dell'», «un'») deve stare nella sezione
    forme_con_elisione di regole/scansione.yaml, e le parole piene che può
    rappresentare («della», «dello») devono essere tutte atone per questo
    indice. I pezzi senza vocali («d'», «l'») non formano una sillaba e
    non contano. Una parola piena come «quest'» o «anch'» non è nella
    sezione, e la funzione dice False: la sua sillaba resta senza simbolo.
    Senza la sezione, False per ogni parte che ha una vocale."""
    prima = parola.lower().replace("’", "'").rsplit("'", 1)[0]
    parti_atone = (regole.dati.get("forme_con_elisione", {}) or {}).get("parti_atone", {}) or {}
    for pezzo in prima.split("'"):
        if not any(c in VOCALI for c in pezzo):
            continue
        piene = parti_atone.get(pezzo + "'")
        if not piene or any(classe_accento_frase(piena, regole) != ATONA for piena in piene):
            return False
    return True


def posposta_tonica(parole, indice: int, regole) -> bool:
    """Il possessivo o il pronome soggetto posposto è tonico (§A.1 a, MI
    pp. 403, 409, 419): la parola è nell'elenco posposti_tonici della
    sezione accento_di_frase, la parola prima c'è e non è atona, e dopo non
    c'è nulla o c'è una parola atona («madre mia», «dissi io»; non «la mia
    casa», «e tu»). Senza l'elenco, False (regola P5)."""
    indice_frase = regole.dati.get("accento_di_frase", {}) or {}
    elenco = (indice_frase.get("posposti_tonici") or {}).get("parole") or []
    if indice == 0 or parola_dopo_elisione(parole[indice]) not in elenco:
        return False
    if "'" in parole[indice].replace("’", "'"):
        return False
    if classe_accento_frase(parole[indice - 1], regole) == ATONA:
        return False
    return indice + 1 == len(parole) or classe_accento_frase(parole[indice + 1], regole) == ATONA
