"""Guida bibliografica e lessicale alle regole prosodiche, metriche e fonologiche
applicate dal programma.

Consente sia di ottenere il dossier puntuale delle regole e delle fonti lessicali
effettivamente usate per scandire uno specifico verso (`spiega_verso`) o un intero
componimento (`spiega_poesia`), sia di consultare il repertorio generale delle
regole metriche e dei quattro livelli lessicali (`menu_impronte`, `dove_sta_la_parola`).
Non espone codici crittografici (SHA-256) né strutture tecniche interne."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Callable

from metrica.accento_frase import ATONA, OPZIONALE, TONICA, classe_accento_frase, parola_dopo_elisione, posposta_tonica
from metrica.lettura import testo_da_leggere
from metrica.peritesto import versi_da_scandire, versi_in_prosa
from metrica.profilo import (
    costo_del_bivio,
    descrivi_gradi,
    descrivi_profilo,
)
from metrica.reticolo import descrivi_scelte, reticolo_del_verso
from metrica.scansione import (
    SOSPESO,
    in_sospeso,
    monosillabi_in_coda_tonici,
    sillaba_parole,
    tokenizza,
)
from metrica.sillabazione import VOCALI, _tonica_da_accento_scritto, sillaba

# Chiavi interne dei cinque livelli (mantenute per compatibilità con i moduli chiamanti).
NOMI = ("regole", "lessico_verificato", "desinenze", "lessico_stimato", "lessico_phonitalia")

TITOLI_LIVELLI = {
    "regole": "Regole prosodiche e metriche",
    "lessico_verificato": "Lessico prosodico verificato manualmente",
    "lessico_phonitalia": "Lessico fonologico PhonItalia 1.10",
    "desinenze": "Regole d'accentazione per terminazione (Canepari)",
    "lessico_stimato": "Lessico fonetico stimato di ripiego (espeak-ng)",
}

FONTI_LIVELLI = {
    "regole": (
        "Aldo Menichetti, «Metrica italiana. Fondamenti metrici, prosodia, rima», Padova, Antenore, 1993; "
        "Id., «Prima lezione di metrica», Roma-Bari, Laterza, 2013; "
        "Paolo Giovannetti e Gianfranca Lavezzi, «La metrica italiana contemporanea», Roma, Carocci, 2010; "
        "Luca Serianni, «Grammatica italiana», Torino, UTET, 1988; "
        "Gerhard Rohlfs, «Grammatica storica della lingua italiana e dei suoi dialetti. I. Fonetica», Torino, Einaudi, 1966."
    ),
    "lessico_verificato": (
        "Repertorio prosodico curato e controllato manualmente voce per voce (divisione sillabica e sede tonica certe)."
    ),
    "lessico_phonitalia": (
        "Jeremy Goslin, Carlo Galluzzi e Cristina Romani, «PhonItalia: a phonological lexicon for Italian», "
        "«Behavior Research Methods», 46 (2014), pp. 872-886 (circa 90.000 forme lemmatizzate e flesse)."
    ),
    "desinenze": (
        "Luciano Canepari, «Manuale di pronuncia italiana» (DiPI), Bologna, Zanichelli, 1999², § 1.12 "
        "(regole morfofonologiche sulla distanza dell'accento dalla fine di parola in base al suffisso)."
    ),
    "lessico_stimato": (
        " Trascrizione fonetica automatica tramite sintetizzatore «espeak-ng» (usata esclusivamente come ultimo "
        "ripiego quando la parola è assente dagli altri repertori e priva di accento grafico; sempre segnalata)."
    ).strip(),
}

SPIEGAZIONI = {
    "regole": (
        "Codifica esplicita delle norme prosodiche e metriche della tradizione italiana e novecentesca: "
        "nessi vocalici intraverbali, sinalefe e dialefe, scala graduata dei costi prosodici (1-6), "
        "computo delle clausole, accento di frase, profili accentuali, gradi dell'ictus, piedi ritmici, "
        "versi doppi o composti e criteri di valutazione delle ipotesi sul testo intero."
    ),
    "lessico_verificato": (
        "Parole controllate una per una manualmente: divisione in sillabe e posizione dell'accento tonico "
        "sono certificate. È la prima fonte consultata dal programma."
    ),
    "desinenze": (
        "Terminazioni morfologiche italiane ad accentazione regolare (ad es. «-zione» piana, «-abile» sdrucciola), "
        "derivate da Canepari (1999², § 1.12). Intervengono quando la forma non compare né nel lessico verificato "
        "né in PhonItalia."
    ),
    "lessico_stimato": (
        "Accenti stimati automaticamente da «espeak-ng». Costituisce l'ultimo livello di ripiego ed è sempre "
        "dichiarato esplicitamente quando incide sulla clausola del verso."
    ),
    "lessico_phonitalia": (
        "Dizionario fonologico di pronuncia dell'italiano contemporaneo (Goslin, Galluzzi e Romani, 2014). "
        "Viene consultato subito dopo il lessico verificato e prima delle regole di terminazione."
    ),
}

_ETICHETTA_FONTE = {
    "verificato": "lessico prosodico verificato manualmente",
    "lessico_verificato": "lessico prosodico verificato manualmente",
    "phonitalia": "lessico fonologico PhonItalia 1.10 (Goslin, Galluzzi e Romani, 2014, pp. 872-886)",
    "desinenze": "regole sulle terminazioni di parola (Canepari, «Manuale di pronuncia italiana», 1999², § 1.12)",
    "desinenza": "regole sulle terminazioni di parola (Canepari, «Manuale di pronuncia italiana», 1999², § 1.12)",
    "stimato": "stima fonetica automatica di ripiego («espeak-ng», non certificata)",
    "lessico_stimato": "stima fonetica automatica di ripiego («espeak-ng», non certificata)",
    "scritto": "accento scritto nel testo (Serianni, «Grammatica italiana», 1988, cap. I, §§ 152-165)",
    "grafico": "accento scritto nel testo (Serianni, «Grammatica italiana», 1988, cap. I, §§ 152-165)",
}

_SEZIONI_REGOLE_INFO: dict[str, tuple[str, str, str]] = {
    "sineresi_dieresi_menichetti": (
        "Cultismi e desinenze dotte con iato regolare",
        "Aldo Menichetti, «Prima lezione di metrica», Roma-Bari, Laterza, 2013, cap. 3-4, p. 41; "
        "Id., «Metrica italiana», Padova, Antenore, 1993, cap. 3, pp. 189-201, 210-218.",
        "Nelle voci di tradizione dotta o latineggiante (terminazioni come «-ia» atona postconsonantica in "
        "latinismi, aggettivi in «-eo/-ea», ecc.) il nesso vocalico conserva valore bisillabico di iato in partenza.",
    ),
    "nessi_vocalici": (
        "Nessi vocalici intraverbali e filtri fonologici (dittongo, iato, sineresi, dieresi)",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 3, §§ 2-6, pp. 185-318; Id., «Prima lezione di metrica», "
        "2013, pp. 39-41; Luca Serianni, «Grammatica italiana», 1988, cap. I, §§ 26-30; "
        "Gerhard Rohlfs, «Grammatica storica della lingua italiana. I. Fonetica», 1966, §§ 272-283.",
        "Governa la distinzione fra dittonghi indivisibili («uo < ŏ», «ie < ĕ» in sillaba libera, labiovelari "
        "«qu-/gu-», «i» diacritica dopo palatale «ci-/gi-/sci-/gli-» o assorbita dopo geminata palatale), "
        "iati primari e secondari, nessi tonici in clausola (bisillabici in fine di verso, monosillabici "
        "all'interno) e oscillazioni ammesse nel reticolo.",
    ),
    "sinalefe": (
        "Incontri vocalici fra parole contigue (sinalefe e casi di dialefe in partenza)",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 4, pp. 327-358; "
        "Luca Serianni, «Grammatica italiana», 1988, cap. I, § 9.",
        "Fra vocale finale di parola e vocale iniziale della parola seguente (incluse le voci del verbo «avere» "
        "con «h-» muta) si applica in partenza la sinalefe, registrando sempre la dialefe come alternativa nel "
        "reticolo. Fanno eccezione in partenza le interiezioni in «-h» («oh», «ah», «eh»: Menichetti, p. 354) "
        "e le lettere alfabetiche maiuscole puntate isolate («26 A.»: Serianni, cap. I, § 9; Menichetti, p. 353).",
    ),
    "vocali_in_giuntura": (
        "Classificazione prosodica delle vocali in giuntura interverbale",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 4, § 3.3, pp. 316-317, 342.",
        "Distingue per ciascun incontro interverbale il profilo tonico/atono e mono-/bivocalico dei due margini "
        "(«v», «v́», «vv», «v́v», «vv́», «i grafica» come in «gli uomini»), base per il calcolo del costo della dialefe.",
    ),
    "costi_di_giuntura": (
        "Griglia graduata dei costi di dialefe (scala 1-6) e fattori contestuali",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 4, §§ 4-6, pp. 340-358; "
        "Paolo Giovannetti e Gianfranca Lavezzi, «La metrica italiana contemporanea», 2010, pp. 225-229.",
        "Ordina la resistenza alla dialefe dal grado 1 (dialefe agevole dopo vocale tonica finale o fra due toniche) "
        "al grado 6 (incontro fra due vocali atone, dove nella lingua poetica moderna e contemporanea la sinalefe è "
        "normale e la dialefe non è ammessa per la riconduzione sillabica forzata).",
    ),
    "costi_dei_nessi": (
        "Scala graduata dei costi dei bivi intraverbali (scala 1-6, commensurabile alle giunture)",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 3, §§ 2-6, pp. 189-309.",
        "Allinea sulla medesima scala 1-6 i fenomeni interni di parola: grado 1 per la dieresi di latinismo o il "
        "nesso tonico in fine di verso; grado 2 per sineresi protonica e iato oscillante fra vocali forti; grado 3 "
        "per chiusura su iato; grado 4 per dieresi sfavorita («mio, tuo, suo, io, via, sia, due» interni); grado 5 "
        "per dieresi d'eccezione postbembesca («mai, poi, noi, voi, sei, lui, lei, cui» interni); grado 6 per "
        "infrazione del decalogo.",
    ),
    "monosillabi_in_coda_di_verso": (
        "Monosillabi in sede finale di verso",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 2, pp. 101-104, e cap. 5, p. 391.",
        "Ogni monosillabo posto in fine di verso (anche se proclitico nel discorso ordinario) riceve l'ictus "
        "finale e determina clausola tronca.",
    ),
    "denominazione_tradizionale": (
        "Computo delle posizioni e denominazione tradizionale dei versi",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 2, pp. 93-109; "
        "Id., «Prima lezione di metrica», 2013, pp. 26-29.",
        "La misura nominale italiana si ottiene contando una posizione convenzionale dopo l'ultima tonica: "
        "posizioni effettive + 1 per i versi tronchi, + 0 per i piani, − 1 per gli sdruccioli, − 2 per i "
        "bisdruccioli, − 3 per i trisdruccioli.",
    ),
    "parole_senza_accento_strutturale": (
        "Particelle proclitiche prive di accento strutturale autonomo",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 4, pp. 330-336, 349, 352.",
        "Articoli determinativi e indeterminativi, preposizioni semplici e preposizioni articolate: nella catena "
        "fonosintattica si appoggiano alla parola seguente restando atoni («˘»), salvo posizione finale di verso.",
    ),
    "accento_di_frase": (
        "Statuto prosodico dei monosillabi e accento di frase",
        "Aldo Menichetti, «Metrica italiana», 1993, pp. 330-336, 342, 349-354, 369-372, 403-419.",
        "Ripartisce le forme brevi in tre classi: atone (clitici, congiunzioni, «non»), toniche (pronomi obliqui "
        "forti, interiezioni) e ad accento opzionale («?»: voci verbali brevi come «è, fu, ha», avverbi come «più, "
        "già», possessivi e aggettivi apocopati), con promozione automatica a toniche in posposizione sintattica "
        "(«madre mia», «dissi io»: Menichetti, pp. 403, 409, 419).",
    ),
    "forme_con_elisione": (
        "Forme con elisione grafica interna (apostrofo)",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 4, pp. 327, 336-339.",
        "Nelle grafie unite da apostrofo («dell'anima», «l'ombra», «c'è») la consonante elisa si salda alla vocale "
        "seguente senza generare bivio di dialefe; le eventuali sillabe proclitiche precedenti l'apostrofo («dell'») "
        "mantengono natura atona.",
    ),
    "cellule_ritmiche": (
        "Scomposizione in cellule ritmiche elementari",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 1, pp. 29-33, e cap. 5, pp. 370-375.",
        "Segmentazione della stringa accentuale in unità ritmiche minime attorno agli appoggi tonici.",
    ),
    "piedi_ritmici": (
        "Piedi ritmici (giambo, trocheo, dattilo, anapesto, anfibraco, peoni)",
        "Aldo Menichetti, «Metrica italiana», 1993, pp. 31-32, 47, 132-134, 372; "
        "Paolo Giovannetti e Gianfranca Lavezzi, «La metrica italiana contemporanea», 2010, p. 244.",
        "Riconosce le scansioni integralmente podiche del verso (con eventuale anacrusi o catalessi documentata) "
        "e le cadenze podiche ricorrenti nei versi lunghi novecenteschi.",
    ),
    "reticolo": (
        "Reticolo delle letture in parallelo e valutazione delle ipotesi sul testo",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 2, pp. 89-172, e pp. 245-255; "
        "Paolo Giovannetti e Gianfranca Lavezzi, «La metrica italiana contemporanea», 2010, pp. 225-247.",
        "Sul verso isolato il programma conserva in parallelo tutte le letture prosodicamente ammissibili; "
        "la selezione avviene solo sul testo intero (o sul macrotesto), misurando la regolarità oltre il caso "
        "rispetto al corpus di riferimento e impedendo riconduzioni artificiose (soglia sul costo massimo del bivio "
        "e fattore di parsimonia sulle letture alternative).",
    ),
    "versi_doppi": (
        "Versi doppi e versi composti (cesura, indipendenza dei membri, giuntura d'emistichio)",
        "Aldo Menichetti, «Metrica italiana», 1993, pp. 89, 128, 135-152, 165, 169, 243, 358-359, 432-439; "
        "Paolo Giovannetti e Gianfranca Lavezzi, «La metrica italiana contemporanea», 2010, pp. 236-247.",
        "Analizza la scomposizione dei versi lunghi in due emistichi autonomi (ad es. settenari doppi / martelliani, "
        "ottonari doppi, novenari doppi, accoppiamenti parisillabi o imparisillabi), calcolando autonomamente la "
        "clausola del primo membro e ammettendo sia sinalefe sia dialefe all'incontro fra gli emistichi.",
    ),
    "isotonia": (
        "Isotonia (metrica accentuale a numero costante di ictus)",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 1, pp. 19-20, e cap. 2, pp. 96-97; "
        "Paolo Giovannetti e Gianfranca Lavezzi, «La metrica italiana contemporanea», 2010, pp. 230-236.",
        "Verifica l'ipotesi che i versi di un componimento, pur variando nel numero delle sillabe, convergano su "
        "un numero costante di accenti principali per verso.",
    ),
    "memorie_metriche": (
        "Memorie e clausole metriche interne al verso lungo",
        "Aldo Menichetti, «Metrica italiana», 1993, pp. 13, 147-153, 412.",
        "Individua emistichi o cadenze tradizionali riconoscibili all'interno di versi liberi o eccedenti la misura "
        "endecasillabica.",
    ),
    "gradi_dell_ictus": (
        "Gerarchia degli accenti nel verso: ictus portante, pieno, subordinato e sede atona",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 5, pp. 369, 394-400, 404, 407.",
        "Distingue le sedi strutturali del modello metrico (portanti, inclusi i monosillabi ad accento opzionale "
        "promossi dal metro, come «fu» in 6ª sede nell'«Infinito»), gli altri accenti lessicali (pieni) e le "
        "sedi opzionali fuori schema (subordinate).",
    ),
    "notazione": (
        "Simboli della notazione prosodica",
        "Convenzione grafica del programma basata su Aldo Menichetti, «Metrica italiana», 1993, cap. 5, p. 369.",
        "«˘» indica posizione atona (debole), «´» posizione tonica (forte), «?» sede ad accento non predeterminato "
        "(monosillabo ad accento di frase opzionale oppure forma assente dai repertori lessicali).",
    ),
    "profilo_accentuale": (
        "Modelli accentuali dei metri italiani (profili canonici, distorti e anomali)",
        "Aldo Menichetti, «Metrica italiana», 1993, cap. 5, §§ 2-8, pp. 394-440; "
        "Paolo Giovannetti e Gianfranca Lavezzi, «La metrica italiana contemporanea», 2010, pp. 226, 229.",
        "Classifica ogni realizzazione sillabica secondo gli schemi ritmici della tradizione italiana (ad es. "
        "endecasillabo canonico di 4ª e/o 6ª contro i tipi distorti di 5ª o di 2ª-7ª/3ª-8ª; novenario di 2ª-5ª-8ª; "
        "ottonario di 3ª-7ª; decasillabo di 3ª-6ª-9ª) e privilegia, a parità d'ipotesi, la lettura più conforme "
        "ai modelli abituali e di minor costo prosodico.",
    ),
}

_PAGINE_PROFILO_PER_MISURA = {
    5: "Menichetti, «Metrica italiana», 1993, cap. 5, § 8, pp. 438-439 (quinario: 1ª-4ª o 2ª-4ª)",
    6: "Menichetti, «Metrica italiana», 1993, cap. 5, § 7, pp. 436-438 (senario canonico di 2ª-5ª e varianti)",
    7: "Menichetti, «Metrica italiana», 1993, cap. 5, § 6, pp. 432-436 (settenario con attacco libero 1ª-4ª e clausola di 6ª)",
    8: "Menichetti, «Metrica italiana», 1993, cap. 5, § 5, pp. 429-432 (ottonario trocaico canonico di 3ª-7ª e varianti dattiliche)",
    9: "Menichetti, «Metrica italiana», 1993, cap. 5, § 4, pp. 426-429 (novenario dattilico-anfibrachico di 2ª-5ª-8ª e varianti di 4ª-8ª / 3ª-5ª-8ª)",
    10: "Menichetti, «Metrica italiana», 1993, cap. 5, § 3, pp. 424-426 (decasillabo anapestico di 3ª-6ª-9ª e varianti)",
    11: "Menichetti, «Metrica italiana», 1993, cap. 5, § 2, pp. 394-424 (endecasillabo canonico «a minore» di 4ª e «a maiore» di 6ª, pp. 394-402; tipi non canonici di 5ª o 2ª-7ª / 3ª-8ª, pp. 396, 412-414)",
}

_SPIEGAZIONE_TIPO_GIUNTURA = {
    "v v": "vocale finale atona + vocale iniziale atona (sinalefe regolare)",
    "vv v": "nesso vocalico finale atono + vocale iniziale atona (sinalefe regolare)",
    "v vv": "vocale finale atona + nesso iniziale atono (sinalefe regolare)",
    "v v́": "vocale finale atona + vocale iniziale tonica",
    "v v?": "vocale finale atona + monosillabo ad accento opzionale",
    "v́ v": "vocale finale tonica + vocale iniziale atona (dialefe agevole)",
    "v́ v́": "incontro fra due vocali entrambe toniche (dialefe fortemente favorita)",
    "v́ v?": "vocale finale tonica + monosillabo ad accento opzionale",
    "v? v": "monosillabo ad accento opzionale + vocale iniziale atona",
    "v? v́": "monosillabo ad accento opzionale + vocale iniziale tonica",
    "v? v?": "incontro fra due monosillabi ad accento opzionale",
    "i grafica": "«i» diacritica / palatale davanti a vocale («gli», ecc.)",
}

_RE_I_DIACRITICA = re.compile(r"(?:ci|gi|sci|gli)[aouàòùáóú]", re.IGNORECASE)
_RE_PALATALE_GEMINATA = re.compile(r"(?:cci|ggi|gli|sci|zz|zi|ssi)[aeouàèéòù]", re.IGNORECASE)
_RE_LABIOVELARE_O_UO = re.compile(r"(?:qu|gu)[aeiouàèéìíòóùú]|[^aeiíoòuù]uo", re.IGNORECASE)


def _scrivi(testo: str = "") -> None:
    print(testo)


def _sillabe_con_tonica(sillabe: tuple[str, ...] | list[str], tonica: int | None) -> str:
    elenco = list(sillabe)
    if tonica is not None and 0 <= tonica < len(elenco):
        elenco[tonica] = elenco[tonica].upper()
    return "-".join(elenco)


def _trova_nome_desinenza(parola: str, desinenze) -> tuple[str, dict] | None:
    """Restituisce `(suffisso, dati)` della desinenza di Canepari più lunga applicata."""
    if desinenze is None:
        return None
    p = parola_dopo_elisione(parola)
    regole = desinenze.dati.get("regole", {})
    migliore = None
    for suff, dati in regole.items():
        if p.endswith(suff) and len(p) > len(suff):
            if migliore is None or len(suff) > len(migliore[0]):
                migliore = (suff, dati)
    return migliore


def _fonte_accento_parola(
    parola: str,
    indice: int,
    parole: list[str],
    r,
    regole,
    desinenze,
) -> tuple[str, str]:
    """Restituisce `(chiave_breve, descrizione_bibliografica)` per la fonte prosodica di `parola`."""
    in_coda = indice == len(parole) - 1
    if in_coda and len(r.sillabe) == 1 and monosillabi_in_coda_tonici(regole):
        return (
            "monosillabo_in_coda",
            "monosillabo in fine di verso, sempre tonico in sede di clausola "
            "(Menichetti, «Metrica italiana», 1993, cap. 2, pp. 101-104; cap. 5, p. 391)",
        )

    classe_frase = classe_accento_frase(parola, regole)
    if classe_frase == ATONA:
        return (
            "frase_atona",
            "particella proclitica atona nell'accento di frase "
            "(Menichetti, «Metrica italiana», 1993, cap. 4, pp. 330-336, 349, 352; cap. 5, pp. 369-372)",
        )
    if posposta_tonica(parole, indice, regole):
        return (
            "frase_posposta",
            "possessivo o pronome soggetto posposto, promosso a tonico per posizione sintattica "
            "(Menichetti, «Metrica italiana», 1993, cap. 5, pp. 403, 409, 419)",
        )
    if classe_frase == TONICA:
        return (
            "frase_tonica",
            "monosillabo tonico per statuto prosodico "
            "(Menichetti, «Metrica italiana», 1993, cap. 4, pp. 350, 354)",
        )
    if classe_frase == OPZIONALE:
        return (
            "frase_opzionale",
            "monosillabo/bisillabo ad accento di frase opzionale («?»: promovibile a ictus o subordinabile "
            "nel gruppo ritmico; Menichetti, «Metrica italiana», 1993, pp. 331-335, 369, 405-410)",
        )

    radice = parola_dopo_elisione(parola)
    if _tonica_da_accento_scritto(radice, list(r.sillabe)) is not None:
        return ("grafico", _ETICHETTA_FONTE["grafico"])

    if r.accento_lessicale is None:
        if len(r.sillabe) == 1:
            return (
                "monosillabo_pieno",
                "monosillabo lessicale pieno (tonico; Menichetti, «Metrica italiana», 1993, pp. 330-334)",
            )
        return ("ignoto", "accento lessicale non presente nei repertori consultati (segnalato con «?»)")

    if r.fonte_accento in ("desinenza", "desinenze"):
        trovata = _trova_nome_desinenza(parola, desinenze)
        if trovata is not None:
            suff, _ = trovata
            return (
                "desinenza",
                f"terminazione «-{suff}» (Canepari, «Manuale di pronuncia italiana», 1999², § 1.12)",
            )
        return ("desinenza", _ETICHETTA_FONTE["desinenza"])

    chiave = r.fonte_accento or "verificato"
    return (chiave, _ETICHETTA_FONTE.get(chiave, str(chiave)))


def _note_fonologiche_parola(parola: str, r, regole) -> list[str]:
    """Rileva le regole fonologiche intraverbali effettivamente intervenute sulla parola."""
    note: list[str] = []
    p_norm = parola.replace("’", "'")
    radice = parola_dopo_elisione(p_norm)
    lettere_bivi = {b.lettera for b in r.bivi}

    if "'" in p_norm and not p_norm.endswith("'"):
        note.append(
            "elisione grafica interna con apostrofo: la vocale elisa non genera bivio di dialefe "
            "(Menichetti, «Metrica italiana», 1993, cap. 4, pp. 327, 336-339)"
        )

    if r.iato_in_fine_di_verso:
        note.append(
            "nesso di vocale tonica seguita da vocale finale atona in clausola di verso, scandito come bisillabico "
            "in partenza (Menichetti, «Metrica italiana», 1993, pp. 103, 186, 243, 270-296, 308)"
        )

    cultismi = ((regole.dati.get("sineresi_dieresi_menichetti") or {}).get("desinenze_dotte_forza_iato") or [])
    for des in cultismi:
        if radice.endswith(des) and len(radice) > len(des) and len(r.sillabe) >= 2:
            note.append(
                f"terminazione dotta «-{des}» con iato regolare "
                "(Menichetti, «Prima lezione di metrica», 2013, p. 41; Id., «Metrica italiana», 1993, pp. 210-218)"
            )
            break

    if _RE_I_DIACRITICA.search(radice) or _RE_PALATALE_GEMINATA.search(radice):
        # Segnala la regola sulla i diacritica / palatale quando nella sillaba c'è la sequenza senza bivio.
        if any(_RE_I_DIACRITICA.search(s) or _RE_PALATALE_GEMINATA.search(s) for s in r.sillabe):
            note.append(
                "«i» diacritica o assorbita dopo consonante palatale: non costituisce nucleo sillabico autonomo "
                "né ammette dieresi (Menichetti, «Prima lezione di metrica», 2013, pp. 40-41; Id., «Metrica italiana», "
                "1993, pp. 192-195, 342; Serianni, «Grammatica italiana», 1988, cap. I, §§ 26-30; "
                "Rohlfs, «Fonetica», 1966, §§ 272-283)"
            )

    if any(
        ("qu" in s or "gu" in s or "uo" in s) and sum(1 for c in s if c in VOCALI) >= 2
        for s in r.sillabe
    ):
        note.append(
            "«u» semiconsonante in dittongo romanzo «uo < ŏ» o nesso labiovelare «qu-/gu-»: "
            "indivisibile in dieresi (Menichetti, «Metrica italiana», 1993, cap. 3, pp. 187, 206, 238)"
        )

    decalogo = ((regole.dati.get("nessi_vocalici") or {}).get("decalogo") or {})
    radici_ie = tuple(decalogo.get("radici_ie_romanzo") or ())
    parole_ie = set(decalogo.get("parole_ie_romanzo") or ())
    radice_pura = "".join(c for c in unicodedata.normalize("NFD", radice) if c.isalpha()).lower()
    if any("ie" in s for s in r.sillabe) and not any(
        radice[b : b + 2].lower() == "ie" for b in lettere_bivi
    ):
        if radice_pura in parole_ie or any(rad in radice_pura for rad in radici_ie):
            note.append(
                "dittongo ascendente romanzo «ie < ĕ» in sillaba libera: indivisibile in dieresi "
                "(Menichetti, «Prima lezione di metrica», 2013, p. 39; Id., «Metrica italiana», 1993, pp. 189-191, 206)"
            )

    return note


def spiega_verso(verso: str, livelli: tuple, scrivi: Callable = _scrivi) -> None:
    """Stampa il dossier puntuale delle regole e dei lessici effettivamente applicati
    dal programma per arrivare alla scansione di `verso`."""
    regole, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia = livelli
    ret = reticolo_del_verso(verso, regole, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia)
    parole = tokenizza(verso)
    cultismi = (regole.dati.get("sineresi_dieresi_menichetti") or {}).get("desinenze_dotte_forza_iato")
    nessi_voc = regole.dati.get("nessi_vocalici")
    risultati_parole = sillaba_parole(
        parole,
        lessico_accenti,
        desinenze,
        lessico_stimato,
        cultismi,
        lessico_phonitalia,
        nessi_voc,
    )

    scrivi("")
    scrivi(f"Riferimenti bibliografici e lessicali per il verso: «{verso}»")
    scrivi("─" * 68)

    # 1. Normalizzazione di lettura (solo se intervenuta)
    letto = testo_da_leggere(verso)
    if letto != verso:
        scrivi("1. Normalizzazione di lettura:")
        scrivi(f"   «{verso}» → «{letto}»")
        scrivi(
            "   Fonte: Luca Serianni, «Grammatica italiana», Torino, UTET, 1988, cap. I, § 9 "
            "(nomi delle lettere alfabetiche) e cap. VI, §§ 8-29 (numerali cardinali, ordinali e percentuali)."
        )
        scrivi("")

    # 2. Analisi parola per parola: sillabazione, fonte dell'accento e regole intraverbali
    scrivi("Sillabazione, fonte dell'accento e regole fonologiche (parola per parola):")
    indice_bivio_interno = 0
    for idx, (p, r) in enumerate(zip(parole, risultati_parole)):
        if in_sospeso(p) and not r.sillabe:
            pulita = p.removeprefix(SOSPESO)
            scrivi(
                f"  • «{pulita}»: forma lasciata in sospeso (sigla, simbolo o grafia non sillababile in modo univoco; "
                "il programma non introduce conteggi congetturali)."
            )
            continue
        pulita = p.removeprefix(SOSPESO)
        sill_str = _sillabe_con_tonica(r.sillabe, r.accento_lessicale)
        _, descr_fonte = _fonte_accento_parola(pulita, idx, [x.removeprefix(SOSPESO) for x in parole], r, regole, desinenze)
        scrivi(f"  • «{pulita}» → {sill_str}")
        scrivi(f"      Accento: {descr_fonte}.")
        for nota in _note_fonologiche_parola(pulita, r, regole):
            scrivi(f"      Regola fonologica: {nota}.")
        for b in r.bivi:
            costo = costo_del_bivio(ret, indice_bivio_interno, regole)
            indice_bivio_interno += 1
            cit = b.motivo or "Menichetti, «Metrica italiana», 1993, cap. 3, pp. 189-309"
            if "Menichetti" not in cit:
                cit = f"{cit} (Menichetti, «Metrica italiana», 1993, cap. 3, pp. 189-309)"
            escluso = (
                "; escluso dalla riconduzione sillabica automatica per evitare forzature "
                "(Menichetti, 1993, pp. 245-255; Giovannetti-Lavezzi, 2010, pp. 225-229)"
                if costo > 4
                else ""
            )
            scrivi(
                f"      Bivio intraverbale (pos. {b.posizione_metrica}): «{b.letture[0]}» in partenza / "
                f"«{b.letture[1]}» in alternativa, costo prosodico {costo}/6 — {cit}{escluso}."
            )

    # 3. Giunture interverbali
    giunture = [(k, b) for k, b in enumerate(ret.scansione.bivi) if b.giuntura is not None]
    scrivi("")
    scrivi("Giunture vocaliche fra parole (sinalefe e dialefe):")
    if not giunture:
        scrivi("  • Nessun incontro vocalico fra parole contigue nel verso.")
    else:
        for k, b in giunture:
            g = b.giuntura
            prima, dopo = b.parole
            costo = costo_del_bivio(ret, k, regole)
            tipo_norm = unicodedata.normalize("NFC", g.tipo)
            spieg_tipo = _SPIEGAZIONE_TIPO_GIUNTURA.get(tipo_norm, f"tipo prosodico «{g.tipo}»")
            fattori_txt = ""
            if g.fattori:
                elenco_f = ", ".join(f"{nome} ({peso:+d})" for nome, peso in g.fattori)
                fattori_txt = f"; fattori contestuali: {elenco_f}"
            atone = "\u0301" not in unicodedata.normalize("NFD", g.tipo) and "?" not in g.tipo
            nota_atone = (
                " — incontro fra due vocali atone: nella metrica moderna e contemporanea la dialefe "
                "non viene usata per ricondurre artificialmente il verso a misura "
                "(Menichetti, «Metrica italiana», 1993, pp. 347, 354; "
                "Giovannetti e Lavezzi, «La metrica italiana contemporanea», 2010, pp. 225-229)"
                if atone and b.letture[-1] == "dialefe"
                else ""
            )
            motivo_extra = f" ({b.motivo})" if b.motivo else ""
            scrivi(
                f"  • pos. {b.posizione_metrica}, «{prima}» / «{dopo}»: «{b.letture[0]}» in partenza, "
                f"«{b.letture[1]}» come alternativa; {spieg_tipo}, grado di costo {costo}/6{fattori_txt}{motivo_extra}."
            )
            scrivi(
                f"      Fonte: Aldo Menichetti, «Metrica italiana», 1993, cap. 4, §§ 3-6, pp. 316-317, 337-358{nota_atone}."
            )

    # 4. Clausola, misura, profilo accentuale, ictus, piedi e divisioni
    scrivi("")
    scrivi("Clausola, misura e profilo ritmico-accentuale:")
    l0 = ret.letture[0]
    corr = {"tronca": "+1 posizione convenzionale", "piana": "nessuna correzione (±0)", "sdrucciola": "−1 posizione", "bisdrucciola": "−2 posizioni", "trisdrucciola": "−3 posizioni"}.get(
        l0.clausola, l0.clausola
    )
    scrivi(
        f"  • Clausola e denominazione: uscita {l0.clausola} ({corr}) → {l0.posizioni} posizioni effettive, "
        f"{l0.denominazione} (Menichetti, «Metrica italiana», 1993, cap. 2, pp. 93-109; "
        "Id., «Prima lezione di metrica», 2013, pp. 26-29)."
    )
    prof0 = descrivi_profilo(l0, regole)
    if prof0 is not None and l0.misura is not None:
        rif_misura = _PAGINE_PROFILO_PER_MISURA.get(
            l0.misura,
            "Menichetti, «Metrica italiana», 1993, cap. 5, pp. 369, 394-440; Giovannetti-Lavezzi, 2010, pp. 226, 229",
        )
        scrivi(f"  • Profilo accentuale di partenza: {prof0} — {rif_misura}.")
    gradi0 = descrivi_gradi(l0, regole, [p.removeprefix(SOSPESO) for p in parole])
    if gradi0:
        scrivi(
            f"  • Gerarchia degli ictus: {gradi0} "
            "(Menichetti, «Metrica italiana», 1993, cap. 5, pp. 369, 394-400, 404, 407)."
        )
    # Segnala eventuali letture alternative canoniche su misure tradizionali
    alt_canoniche = [
        (l, descrivi_profilo(l, regole))
        for l in ret.letture[1:]
        if l.misura in _PAGINE_PROFILO_PER_MISURA and (descrivi_profilo(l, regole) or "").startswith("canonico")
    ]
    if alt_canoniche:
        es_l, es_prof = alt_canoniche[0]
        rif_alt = _PAGINE_PROFILO_PER_MISURA[es_l.misura]
        scrivi(
            f"  • Riconduzione metrica nel reticolo: con {descrivi_scelte(ret, es_l)} il verso realizza un "
            f"{es_l.denominazione} ({es_prof}) — {rif_alt}; criterio di preferenza in "
            "Menichetti, «Metrica italiana», 1993, p. 407."
        )
    if l0.piedi:
        nomi_piedi = ", ".join(s.piede.replace("peonio_", "peonio ") for s in l0.piedi)
        scrivi(
            f"  • Scansione podica rilevata: {nomi_piedi} "
            "(Menichetti, «Metrica italiana», 1993, pp. 31-32, 131-136; "
            "Giovannetti e Lavezzi, «La metrica italiana contemporanea», 2010, p. 244)."
        )
    if ret.divisioni:
        from metrica.versi_doppi import descrivi as descrivi_div

        div_txt = "; ".join(descrivi_div(d) for d in ret.divisioni[:3])
        scrivi(
            f"  • Scomposizione in verso doppio o composto: {div_txt} "
            "(Menichetti, «Metrica italiana», 1993, pp. 89-91, 135-152, 358-359; "
            "Giovannetti e Lavezzi, «La metrica italiana contemporanea», 2010, pp. 236-247)."
        )


def spiega_poesia(
    poesia: dict,
    livelli: tuple,
    peritesto=None,
    frequenze=None,
    scrivi: Callable = _scrivi,
) -> None:
    """Stampa la nota metodologica e bibliografica puntuale per un intero componimento,
    riepilogando le fonti lessicali e le regole effettivamente intervenute nei suoi versi."""
    from metrica.ipotesi import graduatoria

    regole, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia = livelli
    cultismi = (regole.dati.get("sineresi_dieresi_menichetti") or {}).get("desinenze_dotte_forza_iato")
    nessi_voc = regole.dati.get("nessi_vocalici")

    scrivi("")
    scrivi(f"Riferimenti bibliografici e lessicali per «{poesia.get('titolo', '')}» ({poesia.get('poeta', '')})")
    scrivi("─" * 72)

    versi_validi = list(versi_da_scandire(poesia, peritesto))
    numeri_validi = {int(v["n"]) for v, _ in versi_validi}
    prosa_set = versi_in_prosa(poesia, peritesto)
    esclusi_peritesto = [
        (v["n"], "prosa" if int(v["n"]) in prosa_set else "peritesto")
        for v in poesia.get("versi", [])
        if int(v["n"]) not in numeri_validi
    ]
    if not versi_validi:
        scrivi("Nessun verso sottoposto a scansione metrica.")
        return

    conteggio_fonti: Counter[str] = Counter()
    esempi_phonitalia: list[str] = []
    esempi_desinenze: list[str] = []
    esempi_stimati: list[str] = []
    esempi_ignoti: list[str] = []

    versi_con_giunture: list[int] = []
    versi_con_atone: list[int] = []
    versi_con_bivi_interni: list[int] = []
    versi_tronchi: list[int] = []
    versi_sdruccioli: list[int] = []
    versi_normalizzati: list[int] = []
    reticoli = []

    for v, testo in versi_validi:
        nv = v["n"]
        if testo_da_leggere(testo) != testo:
            versi_normalizzati.append(nv)
        ret = reticolo_del_verso(testo, regole, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia)
        reticoli.append(ret)
        parole = tokenizza(testo)
        risultati_p = sillaba_parole(
            parole, lessico_accenti, desinenze, lessico_stimato, cultismi, lessico_phonitalia, nessi_voc
        )
        parole_pulite = [p.removeprefix(SOSPESO) for p in parole]
        for idx, (p, r) in enumerate(zip(parole, risultati_p)):
            if in_sospeso(p) and not r.sillabe:
                continue
            pulita = parole_pulite[idx]
            chiave, _ = _fonte_accento_parola(pulita, idx, parole_pulite, r, regole, desinenze)
            conteggio_fonti[chiave] += 1
            if chiave == "phonitalia" and pulita.lower() not in esempi_phonitalia and len(esempi_phonitalia) < 5:
                esempi_phonitalia.append(pulita.lower())
            elif chiave in ("desinenza", "desinenze") and len(esempi_desinenze) < 5:
                trov = _trova_nome_desinenza(pulita, desinenze)
                etic = f"«{pulita.lower()}» (-{trov[0]})" if trov else f"«{pulita.lower()}»"
                if etic not in esempi_desinenze:
                    esempi_desinenze.append(etic)
            elif chiave == "stimato" and pulita.lower() not in esempi_stimati:
                esempi_stimati.append(pulita.lower())
            elif chiave == "ignoto" and pulita.lower() not in esempi_ignoti:
                esempi_ignoti.append(pulita.lower())

        bivi_g = [b for b in ret.scansione.bivi if b.giuntura is not None]
        bivi_i = [b for b in ret.scansione.bivi if b.giuntura is None]
        if bivi_g:
            versi_con_giunture.append(nv)
            if any(
                "\u0301" not in unicodedata.normalize("NFD", b.giuntura.tipo) and "?" not in b.giuntura.tipo
                for b in bivi_g
            ):
                versi_con_atone.append(nv)
        if bivi_i:
            versi_con_bivi_interni.append(nv)
        cl = ret.letture[0].clausola
        if cl == "tronca":
            versi_tronchi.append(nv)
        elif cl in ("sdrucciola", "bisdrucciola", "trisdrucciola"):
            versi_sdruccioli.append(nv)

    # Sezione 1: Fonti dell'accento
    scrivi("1. Fonti lessicali e prosodiche impiegate sulle parole del testo:")
    n_frase = sum(
        conteggio_fonti[k]
        for k in ("frase_atona", "frase_opzionale", "frase_tonica", "frase_posposta", "monosillabo_in_coda", "monosillabo_pieno")
    )
    if n_frase:
        scrivi(
            f"  • Regole sull'accento di frase e sui monosillabi ({n_frase} occorrenze): "
            "Aldo Menichetti, «Metrica italiana», Padova, Antenore, 1993, cap. 4, pp. 330-336, 349-354, "
            "e cap. 5, pp. 369-372, 403-419 (monosillabi in clausola: pp. 101-104)."
        )
    if conteggio_fonti["verificato"]:
        scrivi(
            f"  • Lessico prosodico verificato manualmente ({conteggio_fonti['verificato']} occorrenze): "
            "divisione sillabica e sede tonica controllate voce per voce."
        )
    if conteggio_fonti["grafico"]:
        scrivi(
            f"  • Accento grafico esplicito nel testo ({conteggio_fonti['grafico']} occorrenze): "
            "Luca Serianni, «Grammatica italiana», Torino, UTET, 1988, cap. I, §§ 152-165."
        )
    if conteggio_fonti["phonitalia"]:
        es = ", ".join(f"«{w}»" for w in esempi_phonitalia)
        scrivi(
            f"  • Lessico fonologico PhonItalia 1.10 ({conteggio_fonti['phonitalia']} occorrenze, es. {es}): "
            "Jeremy Goslin, Carlo Galluzzi e Cristina Romani, «PhonItalia: a phonological lexicon for Italian», "
            "«Behavior Research Methods», 46 (2014), pp. 872-886."
        )
    n_des = conteggio_fonti["desinenza"] + conteggio_fonti["desinenze"]
    if n_des:
        es = ", ".join(esempi_desinenze)
        scrivi(
            f"  • Regole d'accentazione per suffisso ({n_des} occorrenze, es. {es}): "
            "Luciano Canepari, «Manuale di pronuncia italiana» (DiPI), Bologna, Zanichelli, 1999², § 1.12."
        )
    if conteggio_fonti["stimato"]:
        es = ", ".join(f"«{w}»" for w in esempi_stimati[:8])
        scrivi(
            f"  • Stima automatica di ripiego «espeak-ng» ({conteggio_fonti['stimato']} occorrenze: {es}): "
            "livello non certificato usato solo in assenza dagli altri repertori."
        )
    if conteggio_fonti["ignoto"]:
        es = ", ".join(f"«{w}»" for w in esempi_ignoti[:8])
        scrivi(f"  • Forme prive di accento noto ({conteggio_fonti['ignoto']} occorrenze: {es}), indicate con «?».")

    # Sezione 2: Regole prosodiche attivate nei versi del componimento
    scrivi("")
    scrivi("2. Regole prosodiche applicate nei versi del componimento:")
    if esclusi_peritesto:
        vv_escl = ", ".join(f"r. {n} ({m})" for n, m in esclusi_peritesto[:6])
        scrivi(f"  • Righe escluse dalla scansione metrica perché non versali ({vv_escl}).")
    if versi_normalizzati:
        vv = ", ".join(f"v. {n}" for n in versi_normalizzati[:6])
        scrivi(
            f"  • Trascrizione fonetica di cifre, sigle o simboli ({vv}): "
            "Luca Serianni, «Grammatica italiana», 1988, cap. I, § 9 e cap. VI, §§ 8-29."
        )
    if versi_con_giunture:
        vv = ", ".join(f"v. {n}" for n in versi_con_giunture[:8]) + ("…" if len(versi_con_giunture) > 8 else "")
        scrivi(
            f"  • Incontri vocalici interverbali in {len(versi_con_giunture)} versi ({vv}): "
            "sinalefe in partenza e calcolo graduato della dialefe (scala 1-6) secondo "
            "Aldo Menichetti, «Metrica italiana», 1993, cap. 4, pp. 316-317, 327-358."
        )
    if versi_con_atone:
        scrivi(
            f"  • Esclusione della dialefe forzata fra vocali atone in {len(versi_con_atone)} versi: "
            "Paolo Giovannetti e Gianfranca Lavezzi, «La metrica italiana contemporanea», Roma, Carocci, 2010, "
            "pp. 225-229; Menichetti, «Metrica italiana», 1993, pp. 347, 354."
        )
    if versi_con_bivi_interni:
        vv = ", ".join(f"v. {n}" for n in versi_con_bivi_interni[:8]) + ("…" if len(versi_con_bivi_interni) > 8 else "")
        scrivi(
            f"  • Nessi vocalici intraverbali con oscillazione nel reticolo in {len(versi_con_bivi_interni)} versi ({vv}), "
            "nel rispetto dei filtri fonologici sui dittonghi romanzi e sulla «i» diacritica: "
            "Menichetti, «Metrica italiana», 1993, cap. 3, pp. 185-309; Id., «Prima lezione di metrica», "
            "Roma-Bari, Laterza, 2013, pp. 39-41; Serianni, 1988, cap. I, §§ 26-30; Rohlfs, «Fonetica», 1966, §§ 272-283."
        )
    scrivi(
        "  • Computo delle clausole e denominazione tradizionale dei versi"
        + (f" (versi tronchi: {len(versi_tronchi)}; sdruccioli/bisdruccioli: {len(versi_sdruccioli)})" if (versi_tronchi or versi_sdruccioli) else " (tutti i versi a uscita piana)")
        + ": Menichetti, «Metrica italiana», 1993, cap. 2, pp. 93-109; Id., «Prima lezione di metrica», 2013, pp. 26-29."
    )

    # Sezione 3: Ipotesi metrica sul testo intero
    scrivi("")
    scrivi("3. Criteri metricologici per la valutazione sul testo intero:")
    if frequenze is not None:
        try:
            grad = graduatoria(reticoli, regole, frequenze)
        except ValueError:
            grad = ()
        if grad:
            vinc = grad[0]
            tipo = vinc.ipotesi.tipo
            rif_tipo = {
                "misura_unica": "Menichetti, «Metrica italiana», 1993, cap. 2, pp. 89-130, e cap. 5, pp. 394-440",
                "polimetria": "Menichetti, «Metrica italiana», 1993, cap. 2, pp. 122-131; Giovannetti e Lavezzi, «La metrica italiana contemporanea», 2010, pp. 225-235",
                "anisosillabismo": "Menichetti, «Metrica italiana», 1993, cap. 2, pp. 153-172; Giovannetti e Lavezzi, 2010, pp. 229-236",
                "verso_doppio": "Menichetti, «Metrica italiana», 1993, pp. 135-152, 358-359; Giovannetti e Lavezzi, 2010, pp. 236-247",
                "verso_composto": "Menichetti, «Metrica italiana», 1993, pp. 135-152; Giovannetti e Lavezzi, 2010, pp. 236-247",
                "piedi": "Menichetti, «Metrica italiana», 1993, pp. 31-32, 131-136; Giovannetti e Lavezzi, 2010, p. 244",
                "verso_lungo": "Giovannetti e Lavezzi, «La metrica italiana contemporanea», 2010, pp. 236-247; Menichetti, 1993, pp. 147-153",
                "isotonia": "Menichetti, «Metrica italiana», 1993, pp. 19-20, 96-97; Giovannetti e Lavezzi, 2010, pp. 230-236",
            }.get(tipo, "Menichetti, «Metrica italiana», 1993, pp. 89-172; Giovannetti e Lavezzi, 2010, pp. 225-247")
            scrivi(f"  • Ipotesi prevalente: «{vinc.nome()}» — {rif_tipo}.")
    scrivi(
        "  • Selezione delle letture nel reticolo: privilegio dei profili accentuali canonici rispetto ai distorti "
        "e agli anomali (Menichetti, «Metrica italiana», 1993, p. 407), precedenza della dieresi di latinismo "
        "sulla dialefe (ivi, p. 304) e contenimento delle forzature prosodiche "
        "(ivi, pp. 245-255; Giovannetti e Lavezzi, 2010, pp. 225-229)."
    )
    scrivi("")
    scrivi("Nota: la selezione del numero di un singolo verso consente di esaminare il dettaglio parola per parola.")


def elenco_impronte(file_per_nome: dict, scrivi: Callable = _scrivi) -> None:
    """Elenca i cinque repertori di regole e lessici con i rispettivi riferimenti bibliografici."""
    scrivi("Repertorio delle fonti metricologiche e lessicali consultate dal programma:")
    scrivi("Per determinare l'accento delle parole il programma interroga nell'ordine:")
    scrivi("1) regole sull'accento di frase e accento grafico; 2) lessico verificato;")
    scrivi("3) PhonItalia 1.10; 4) terminazioni di Canepari; 5) ripiego automatico espeak-ng.")
    scrivi("")
    for i, nome in enumerate(NOMI, 1):
        f = file_per_nome.get(nome)
        stato = "" if f is not None else " (non attivo)"
        scrivi(f"  {i}  {TITOLI_LIVELLI[nome]}{stato}")


def _voci(f) -> dict:
    return f.dati.get("voci", {})


def _sezioni_regole(f) -> list[tuple[str, dict | object]]:
    return [(k, v) for k, v in f.dati.items() if k not in ("versione", "fonte")]


def _intestazione(nome: str, f, scrivi: Callable) -> None:
    scrivi("")
    scrivi(f"== {TITOLI_LIVELLI[nome]} ==")
    scrivi(SPIEGAZIONI[nome])
    scrivi(f"Riferimento bibliografico: {FONTI_LIVELLI[nome]}")


def _riassumi_valore_regola(chiave: str, valore) -> list[str]:
    """Formatta in prosa leggibile i contenuti salienti di una sezione di `scansione.yaml`."""
    righe: list[str] = []
    if not isinstance(valore, dict):
        return righe
    for sotto, dato in valore.items():
        if sotto in ("stato", "fonte", "nota"):
            continue
        etichetta = sotto.replace("_", " ")
        if isinstance(dato, (str, int, float, bool)):
            val_txt = "sì" if dato is True else ("no" if dato is False else str(dato))
            righe.append(f"  • {etichetta}: {val_txt}")
        elif isinstance(dato, list):
            campione = ", ".join(f"«{x}»" if isinstance(x, str) else str(x) for x in dato[:12])
            extra = f" … (totale: {len(dato)})" if len(dato) > 12 else ""
            righe.append(f"  • {etichetta}: {campione}{extra}")
        elif isinstance(dato, dict):
            motivo = dato.get("motivo") or dato.get("fonte")
            if motivo:
                righe.append(f"  • {etichetta}: {motivo}")
            elif "gradi" in sotto or sotto == "gradi":
                voci_g = ", ".join(f"{k.replace('_', ' ')} = grado {v}" for k, v in list(dato.items())[:10])
                righe.append(f"  • {etichetta}: {voci_g}")
            else:
                sotto_chiavi = [k.replace("_", " ") for k in dato.keys() if k not in ("stato", "fonte")][:8]
                if sotto_chiavi:
                    righe.append(f"  • {etichetta}: {', '.join(sotto_chiavi)}")
    return righe


def sfoglia_regole(f, chiedi: Callable, scrivi: Callable = _scrivi) -> None:
    sezioni = _sezioni_regole(f)
    while True:
        scrivi("")
        scrivi("Capitoli delle regole prosodiche e metriche:")
        for i, (k, _v) in enumerate(sezioni, 1):
            titolo = _SEZIONI_REGOLE_INFO.get(k, (k.replace("_", " ").capitalize(), "", ""))[0]
            scrivi(f"  {i:2d}  {titolo}")
        scrivi("   m  ritorno al menù precedente")
        scelta = chiedi("> ").strip().lower()
        if not scelta or scelta in ("m", "q", "esci"):
            return
        try:
            k, v = sezioni[int(scelta) - 1]
        except (ValueError, IndexError):
            scrivi("Selezione non valida.")
            continue
        titolo, fonte_def, sintesi = _SEZIONI_REGOLE_INFO.get(
            k,
            (
                k.replace("_", " ").capitalize(),
                (v.get("fonte") if isinstance(v, dict) else None) or FONTI_LIVELLI["regole"],
                "",
            ),
        )
        scrivi("")
        scrivi(f"── {titolo} ──")
        if sintesi:
            scrivi(sintesi)
        fonte_eff = fonte_def or (v.get("fonte") if isinstance(v, dict) else "")
        if fonte_eff:
            scrivi(f"Fonte bibliografica: {fonte_eff}")
        dettagli = _riassumi_valore_regola(k, v)
        if dettagli:
            scrivi("Parametri e casistica codificati:")
            for r in dettagli[:25]:
                scrivi(r)


def _riga_voce(nome: str, parola: str, dato) -> str:
    if nome == "lessico_verificato":
        sill = list(dato["sillabe"])
        t = dato["tonica"]
        sill[t] = sill[t].upper()
        return f"  {parola}: {'-'.join(sill)}"
    if nome == "desinenze":
        d = dato["distanza_da_fine"]
        pos = {
            0: "sull'ultima sillaba (parola tronca)",
            1: "sulla penultima (parola piana)",
            2: "sulla terzultima (parola sdrucciola)",
            3: "sulla quartultima (parola bisdrucciola)",
        }.get(d, f"a {d + 1} sillabe dalla fine")
        ex = f", es. «{dato['esempio']}»" if dato.get("esempio") else ""
        return f"  -{parola}: accento {pos}{ex}"
    return f"  {parola}: sillaba tonica n° {dato + 1}"


def _tabella(nome: str, f) -> dict:
    return f.dati["regole"] if nome == "desinenze" else _voci(f)


def sfoglia_lessico(nome: str, f, chiedi: Callable, scrivi: Callable = _scrivi) -> None:
    """Cerca per inizio di parola (o terminazione, per le desinenze) oppure sfoglia l'elenco."""
    tab = _tabella(nome, f)
    scrivi(f"Voci registrate nel repertorio: {len(tab):,}".replace(",", "."))
    if nome == "lessico_verificato":
        scrivi("La sillaba tonica è indicata in MAIUSCOLO.")
    elif nome == "desinenze":
        scrivi("La posizione dell'accento è indicata rispetto alla fine della parola.")
    else:
        scrivi("La sillaba tonica è contata da sinistra a partire da 1.")
    while True:
        q = chiedi(
            "Lettere iniziali della forma da ricercare"
            + (" (o terminazione)" if nome == "desinenze" else "")
            + ", «tutte» per le prime 50 voci, Invio per tornare indietro: "
        ).strip().lower()
        if not q or q in ("m", "q", "esci"):
            return
        if q == "tutte":
            trovate = sorted(tab)
        else:
            q_pulita = q.lstrip("-")
            trovate = sorted(p for p in tab if p.startswith(q_pulita))
            if nome == "desinenze":
                trovate = sorted(set(trovate) | {p for p in tab if q_pulita.startswith(p) or p.endswith(q_pulita)})
        if not trovate:
            scrivi("Nessuna voce corrispondente.")
            continue
        scrivi(f"{len(trovate)} voci trovate" + (": mostrate le prime 50" if len(trovate) > 50 else ""))
        for p in trovate[:50]:
            scrivi(_riga_voce(nome, p, tab[p]))
        if len(trovate) > 50:
            scrivi("  … specificare ulteriori lettere per restringere la ricerca.")


def dove_sta_la_parola(parola: str, file_per_nome: dict, scrivi: Callable = _scrivi) -> None:
    """Mostra per una parola in quali repertori compare, come viene sillabata e da quale
    fonte bibliografica o lessicale proviene la decisione del programma."""
    p = parola.lower().strip()
    if not p:
        return
    scrivi("")
    scrivi(f"Verifica lessicale e prosodica della forma «{p}»:")
    etichette_lessici = (
        ("lessico_verificato", "Lessico verificato manualmente"),
        ("lessico_phonitalia", "PhonItalia 1.10 (Goslin et al., 2014)"),
        ("lessico_stimato", "Lessico stimato di ripiego (espeak-ng)"),
    )
    for nome, etic in etichette_lessici:
        f = file_per_nome.get(nome)
        if f is None or p not in _voci(f):
            scrivi(f"  • {etic}: assente")
        else:
            dettaglio = _riga_voce(nome, p, _voci(f)[p]).split(": ", 1)[-1]
            scrivi(f"  • {etic}: {dettaglio}")
    des = file_per_nome.get("desinenze")
    trovata_des = _trova_nome_desinenza(p, des)
    if trovata_des is not None:
        suff, dato_des = trovata_des
        dettaglio_des = _riga_voce("desinenze", suff, dato_des).strip()
        scrivi(f"  • Terminazioni di Canepari (1999², § 1.12): {dettaglio_des}")
    else:
        scrivi("  • Terminazioni di Canepari (1999², § 1.12): nessuna desinenza specifica")

    regole = file_per_nome.get("regole")
    dati_regole = regole.dati if regole is not None else {}
    cultismi = (dati_regole.get("sineresi_dieresi_menichetti") or {}).get("desinenze_dotte_forza_iato")
    nessi = dati_regole.get("nessi_vocalici")
    r = sillaba(
        p,
        file_per_nome.get("lessico_verificato"),
        des,
        file_per_nome.get("lessico_stimato"),
        cultismi_forza_iato=cultismi,
        lessico_phonitalia=file_per_nome.get("lessico_phonitalia"),
        nessi_vocalici=nessi,
    )
    if r.accento_lessicale is None and (regole is None or classe_accento_frase(p, regole) is None):
        scrivi("  → Sillabazione: " + "-".join(r.sillabe))
        scrivi("  → L'accento di questa forma non è presente nei repertori (nei versi comparirà «?»).")
        return
    sill_str = _sillabe_con_tonica(r.sillabe, r.accento_lessicale)
    scrivi(f"  → Sillabazione adottata: {sill_str}")
    if regole is not None:
        _, descr_fonte = _fonte_accento_parola(p, 0, [p, "parola"], r, regole, des)
    else:
        chiave_fonte = "grafico" if _tonica_da_accento_scritto(p, list(r.sillabe)) is not None else r.fonte_accento
        descr_fonte = _ETICHETTA_FONTE.get(chiave_fonte, str(chiave_fonte))
    scrivi(f"  → Fonte dell'accento: {descr_fonte}.")
    if regole is not None:
        for nota in _note_fonologiche_parola(p, r, regole):
            scrivi(f"  → Regola fonologica: {nota}.")


def menu_impronte(file_per_nome: dict, chiedi: Callable, scrivi: Callable = _scrivi) -> None:
    """Menù interattivo per consultare i repertori di regole, desinenze e lessici o verificare una forma."""
    while True:
        scrivi("")
        elenco_impronte(file_per_nome, scrivi)
        scrivi("  6  Verifica di una singola forma nei lessici e nelle regole d'accentazione")
        scrivi("  m  Ritorno al menù precedente")
        scelta = chiedi("> ").strip().lower()
        if not scelta or scelta in ("m", "q", "esci"):
            return
        if scelta == "6":
            parola = chiedi("Forma da verificare (Invio per annullare): ").strip()
            if parola:
                dove_sta_la_parola(parola, file_per_nome, scrivi)
            continue
        try:
            nome = NOMI[int(scelta) - 1]
        except (ValueError, IndexError):
            scrivi("Inserire un numero da 1 a 6 (oppure «m» per tornare al menù precedente).")
            continue
        f = file_per_nome.get(nome)
        if f is None:
            scrivi("Repertorio non attivo.")
            continue
        _intestazione(nome, f, scrivi)
        if nome == "regole":
            sfoglia_regole(f, chiedi, scrivi)
        else:
            sfoglia_lessico(nome, f, chiedi, scrivi)
