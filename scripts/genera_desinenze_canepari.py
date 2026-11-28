"""Genera regole/desinenze_canepari.yaml a partire dall'appendice §1.12
"Terminazioni e desinenze" di L. Canepari, Manuale di pronuncia italiana /
DiPI, Bologna, Zanichelli, 1999.

Metodo: non si interpreta la notazione fonetica personale di Canepari; si
prende invece, per ciascuna regola, la coppia (desinenza, parola di esempio
in ortografia normale) che l'appendice fornisce, ed espeak-ng deriva
meccanicamente la posizione dell'accento in quella parola rappresentativa.
Le desinenze segnalate come doppie o ambigue (es. "-ano" verbo vs aggettivo,
"-ere" infinito tonico/atono) sono escluse a monte.

Correzioni da trascrizione: nelle desinenze in cui espeak-ng legge la parola
di esempio in modo diverso dalla trascrizione fornita da Canepari, prevale
la trascrizione dell'autore (CORREZIONI_DA_TRASCRIZIONE).

Uno script una tantum: non fa parte di metrica/ (nessun codice a runtime
lo richiama).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _ipa import indice_tonico, sillabe_dopo_accento, trascrivi_ipa_batch  # noqa: E402
from metrica.sillabazione import sillaba  # noqa: E402

# Coppie (desinenza, parola di esempio) da L. Canepari, Manuale di pronuncia
# italiana / DiPI, 1999, appendice §1.12. Escluse le desinenze marcate
# nell'appendice come doppie/ambigue (es. "-ano" 3pl/agg., "-ere" infinito
# tonico/atono, "-ia"/"-io" generiche, "-filo", "-foro", "-scafo", "-ono",
# "-Vale", "-olV") o troppo generiche/rare per essere applicate con sicurezza.
DESINENZE_ESEMPI = {
    "abile": "lavabile", "acchio": "sbatacchio", "acchione": "furbacchione",
    "acchiotto": "orsacchiotto", "accio": "libraccio", "aceo": "cartaceo",
    "aggine": "testardaggine", "aggio": "salvataggio", "aglia": "gentaglia",
    "aglio": "fermaglio", "aia": "migliaia", "aio": "acquaio",
    "aiolo": "boscaiolo", "aneo": "istantaneo",
    "antropo": "filantropo",
    "ario": "calendario", "arono": "parlarono", "assero": "portassero",
    "assimo": "mangiassimo", "astico": "sarcastico", "attolo": "giocattolo",
    "avano": "contavano", "avamo": "contavamo", "avate": "contavate",
    "bolo": "discobolo",
    "cardio": "pericardio", "cefalo": "microcefalo", "cidio": "omicidio",
    "cida": "omicida", "colo": "agricolo", "crate": "burocrate",
    "crono": "isocrono", "dromo": "ippodromo",
    "ecchio": "sonnecchio", "ebbero": "farebbero", "ere_prendere": "prendere",
    "erono": "poterono", "esimo": "ventesimo",
    "essero": "volessero", "essimo": "sapessimo", "ettero": "stettero",
    "etudine": "inquietudine", "evano": "potevano", "evamo": "potevamo",
    "evate": "potevate", "evole": "servizievole", "evolo": "benevolo",
    "fago": "antropofago", "fero": "fiammifero",
    "sfero": "emisfero", "fice": "artefice", "ficio": "calzaturificio",
    "fico": "prolifico", "fisi": "ipofisi",
    "fito": "tallofito", "fobo": "idrofobo",
    "fono": "telefono", "frago": "fedifrago",
    "fuga": "transfuga", "fugo": "febbrifugo",
    "gamo": "bigamo", "gene": "collagene",
    "geno": "lacrimogeno", "gino": "misogino",
    "gonio": "sporogonio", "gono": "poligono", "grado": "retrogrado",
    "grafo": "autografo", "iale": "micidiale",
    "iamo": "sappiamo", "iano": "italiano", "iate": "possiate",
    "iatra": "psichiatra", "ibile": "discutibile",
    "icchio": "canticchio", "iccio": "rossiccio", "iciattolo": "mostriciattolo",
    "ico": "logico", "ide": "equide", "iera": "infermiera",
    "iere": "barbiere", "iero": "giornaliero", "ietto": "vecchietto",
    "iggine": "pioviggine", "igia": "alterigia", "igiano": "parmigiano",
    "ineo": "femmineo", "ino": "calzino", "iodo": "diodo", "iolo": "oriolo",
    "ione": "ribellione", "iota": "corfiota", "irono": "partirono",
    "ismo": "monoteismo", "issero": "capissero", "issimo": "altissimo",
    "ista": "monoteista", "istico": "giornalistico", "itico": "paralitico",
    "itudine": "gratitudine", "ivano": "salivano", "ivamo": "salivamo",
    "ivate": "salivate", "izia": "giustizia", "izio": "avventizio",
    "logo": "fonologo", "mane": "cleptomane",
    "mania": "cleptomania",
    "metro": "cronometro", "nauta": "cosmonauta",
    "nomo": "astronomo", "odo": "catodo", "ognolo": "verdognolo",
    "oico": "benzoico", "oide": "metalloide", "oio": "corridoio",
    "onimo": "omonimo", "orio": "laboratorio",
    "osio": "glucosio", "para": "deipara", "paro": "oviparo",
    "pata": "omeopata", "patico": "cardiopatico",
    "pausa": "menopausa", "pede": "quadrupede",
    "pedico": "enciclopedico", "plice": "duplice", "plo": "quadruplo",
    "podo": "gasteropodo", "rai": "dovrai", "rei": "vorrei",
    "rebbero": "potrebbero", "scopio": "telescopio",
    "scopo": "oroscopo", "sofo": "filosofo", "sono": "consono",
    "tecnico": "zootecnico", "tero": "dittero",
    "tesi": "antitesi", "tipico": "linotipico",
    "tipo": "stereotipo", "tomico": "anatomico",
    "tomo": "osteotomo", "tonico": "vagotonico",
    "tono": "baritono", "uale": "concorsuale", "uano": "lituano",
    "ubile": "solubile", "ucchio": "mangiucchio", "uccio": "calduccio",
    "ucolo": "maestrucolo", "uggine": "ruggine", "uglio": "miscuglio",
    "urgico": "chirurgico",
    "ussero": "produssero", "vago": "girovago", "vendolo": "fruttivendolo",
    "voro": "carnivoro", "zione": "istruzione", "zoico": "protozoico",
    "zoo": "protozoo",
}

# Correzioni ricontrollate sulla trascrizione di Canepari (DiPI, §1.12):
# qui espeak-ng ha letto piana una parola di esempio che Canepari trascrive
# sdrucciola, e ha letto piano «dovrai», che Canepari trascrive tronco come
# «vorrei». Non corrette: "iatra" (Canepari trascrive piano /psiˈkjatra/),
# "para", "paro", "pata" (ambigue con prepara, riparo, stampata) e "iodo"
# (Canepari /ˈdiodo/, dove con la divisione di partenza dio-do la distanza 1
# colloca già l'accento sulla i).
CORREZIONI_DA_TRASCRIZIONE = {
    "cefalo": (2, "mikroˈtʃɛfalo", "2026-10-05"),
    "frago": (2, "feˈdifrago", "2026-10-05"),
    "fuga": (2, "ˈtransfuga", "2026-10-05"),
    "fugo": (2, "febˈbrifugo", "2026-10-05"),
    "gamo": (2, "ˈbigamo", "2026-10-05"),
    "tomo": (2, "osteˈɔtomo", "2026-10-05"),
    "tono": (2, "baˈritono", "2026-10-05"),
    "rai": (0, "doˈvrai", "2026-10-05"),
    "fito": (2, "talˈlɔfito", "2026-10-09"),
}

# Suffissi dotti in -ia di origine greca (algia, antropia, archia, bolia,
# cardia, crazia, eria, fagia, filia, fobia, fonia, gamia, genia, gonia,
# grafia, iatria, logia, manzia, metria, nomia, onimia, patia, pedia,
# scopia, tomia, tonia, urgia, uria...) sono regolati a parte tramite
# `desinenze_dotte_forza_iato` in regole/scansione.yaml (Menichetti,
# Metrica italiana, 1993, pp. 210-218).


def main() -> None:
    """Genera il file regole/desinenze_canepari.yaml.

    Per ciascuna desinenza dell'elenco sopra: si prende la sua parola di
    esempio, la si sillaba con il nostro sillabatore e si chiede a
    espeak-ng dove cade l'accento in quella parola. Combinando i due dati
    si ricava a quante sillabe dalla fine della parola cade l'accento, e
    questo numero — non la parola specifica, ma la distanza dalla fine —
    è ciò che viene salvato come regola per l'intera desinenza (valida
    quindi per qualunque altra parola che finisca allo stesso modo).
    Le desinenze per cui il calcolo non riesce (nessun accento marcato,
    o un indice che non corrisponde a una sillaba reale) vengono scartate
    e segnalate a schermo, non salvate con un valore indovinato.
    """
    chiavi = sorted(DESINENZE_ESEMPI)
    esempi = [DESINENZE_ESEMPI[k] for k in chiavi]
    trascrizioni = trascrivi_ipa_batch(esempi)

    righe = [
        "# Regole di desinenza, derivate da L. Canepari, Manuale di pronuncia",
        "# italiana / DiPI, Bologna, Zanichelli, 1999, appendice §1.12",
        "# \"Terminazioni e desinenze\".",
        "#",
        "# Metodo: per ciascuna desinenza, la distanza dell'accento dalla fine",
        "# della parola è derivata da espeak-ng applicato alla parola di",
        "# esempio indicata da Canepari come rappresentativa per quella",
        "# desinenza. Escluse a monte le desinenze segnalate come doppie o",
        "# ambigue (dipendenti dalla categoria grammaticale).",
        "#",
        "# Corrette sulle trascrizioni di Canepari le voci in cui espeak-ng",
        "# si discostava dalla trascrizione dell'appendice (CORREZIONI_DA_TRASCRIZIONE).",
        'versione: "2026-10-09"',
        'fonte: "Canepari, Manuale di pronuncia italiana / DiPI, 1999, §1.12"',
        "regole:",
    ]

    scartate = []
    for chiave, esempio, ipa in zip(chiavi, esempi, trascrizioni):
        # Si sillaba la parola di esempio con il nostro sillabatore (non
        # con espeak-ng, di cui non ci si fida per il conteggio) e si
        # recupera da espeak solo l'informazione sulla posizione
        # dell'accento in quella singola parola.
        r = sillaba(esempio)
        n = len(r.sillabe)
        dopo = sillabe_dopo_accento(ipa)
        if dopo is None:
            scartate.append((chiave, esempio, "nessun accento primario in IPA"))
            continue
        indice = indice_tonico(n, dopo)
        if indice is None:
            scartate.append((chiave, esempio, f"indice non valido (n={n}, dopo={dopo})"))
            continue
        distanza = n - 1 - indice
        desinenza = chiave.split("_")[0]  # "ere_prendere" -> "ere"
        voce = f'distanza_da_fine: {distanza}, esempio: "{esempio}"'
        if desinenza in CORREZIONI_DA_TRASCRIZIONE:
            # Vale la trascrizione di Canepari, non la lettura di espeak-ng.
            distanza, trascrizione, data = CORREZIONI_DA_TRASCRIZIONE[desinenza]
            voce = (
                f'distanza_da_fine: {distanza}, esempio: "{esempio}", '
                f'trascrizione: "{trascrizione}", corretta: "{data}"'
            )
        righe.append(f'  "{desinenza}": {{{voce}}}')

    righe.append("")
    percorso = Path(__file__).resolve().parent.parent / "regole" / "desinenze_canepari.yaml"
    percorso.write_text("\n".join(righe), encoding="utf-8")

    print(f"Scritte {len(chiavi) - len(scartate)} regole in {percorso}")
    if scartate:
        print(f"Scartate {len(scartate)}:")
        for chiave, esempio, motivo in scartate:
            print(f"  - {chiave} ({esempio}): {motivo}")


if __name__ == "__main__":
    main()
