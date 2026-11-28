"""Corpus di riferimento in miniatura basato esclusivamente su testi italiani di
pubblico dominio (Dante, Petrarca, Leopardi, Manzoni, Carducci, Pascoli,
Gozzano), usato dai test automatici per verificare la graduatoria delle ipotesi
e l'esclusione dinamica dell'autore senza dipendere da corpora protetti da
diritto d'autore."""

from __future__ import annotations

import functools
import hashlib
import json
from pathlib import Path

from metrica.corpus_di_riferimento import CalcoloCorpusDiRiferimento
from metrica.regole import (
    RegoleMetriche,
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)

POESIE_PUBBLICO_DOMINIO = [
    {
        "id": "pd-0001",
        "poeta": "GIACOMO LEOPARDI",
        "raccolta": "Canti",
        "titolo": "L'infinito",
        "versi": [
            {"n": 1, "strofa": 1, "testo": "Sempre caro mi fu quest'ermo colle,"},
            {"n": 2, "strofa": 1, "testo": "e questa siepe, che da tanta parte"},
            {"n": 3, "strofa": 1, "testo": "dell'ultimo orizzonte il guardo esclude."},
            {"n": 4, "strofa": 1, "testo": "Ma sedendo e mirando, interminati"},
            {"n": 5, "strofa": 1, "testo": "spazi di là da quella, e sovrumani"},
            {"n": 6, "strofa": 1, "testo": "silenzi, e profondissima quiete"},
            {"n": 7, "strofa": 1, "testo": "io nel pensier mi fingo; ove per poco"},
            {"n": 8, "strofa": 1, "testo": "il cor non si spaura. E come il vento"},
            {"n": 9, "strofa": 1, "testo": "odo stormir tra queste piante, io quello"},
            {"n": 10, "strofa": 1, "testo": "infinito silenzio a questa voce"},
        ],
    },
    {
        "id": "pd-0002",
        "poeta": "GIACOMO LEOPARDI",
        "raccolta": "Canti",
        "titolo": "Il sabato del villaggio (estratto)",
        "versi": [
            {"n": 1, "strofa": 1, "testo": "La donzelletta vien dalla campagna,"},
            {"n": 2, "strofa": 1, "testo": "in sul calar del sole,"},
            {"n": 3, "strofa": 1, "testo": "col suo fascio dell'erba; e reca in mano"},
            {"n": 4, "strofa": 1, "testo": "un mazzolin di rose e di viole,"},
            {"n": 5, "strofa": 1, "testo": "onde, siccome suole,"},
            {"n": 6, "strofa": 1, "testo": "ornare ella si appresta"},
            {"n": 7, "strofa": 1, "testo": "dimani, al dì di festa, il petto e il crine."},
        ],
    },
    {
        "id": "pd-0003",
        "poeta": "FRANCESCO PETRARCA",
        "raccolta": "Rerum vulgarium fragmenta",
        "titolo": "Chiare, fresche et dolci acque (estratto)",
        "versi": [
            {"n": 1, "strofa": 1, "testo": "Chiare, fresche et dolci acque,"},
            {"n": 2, "strofa": 1, "testo": "ove le belle membra"},
            {"n": 3, "strofa": 1, "testo": "pose colei che sola a me par donna;"},
            {"n": 4, "strofa": 1, "testo": "gentil ramo ove piacque"},
            {"n": 5, "strofa": 1, "testo": "con sospir mi rimembra"},
            {"n": 6, "strofa": 1, "testo": "a lei di fare al bel fiancho colonna;"},
        ],
    },
    {
        "id": "pd-0004",
        "poeta": "ALESSANDRO MANZONI",
        "raccolta": "Inni sacri e odi",
        "titolo": "Il cinque maggio (estratto)",
        "versi": [
            {"n": 1, "strofa": 1, "testo": "Ei fu. Siccome immobile,"},
            {"n": 2, "strofa": 1, "testo": "dato il mortal sospiro,"},
            {"n": 3, "strofa": 1, "testo": "stette la spoglia immemore"},
            {"n": 4, "strofa": 1, "testo": "orba di tanto spiro,"},
            {"n": 5, "strofa": 2, "testo": "Soffermati sull'arida sponda,"},
            {"n": 6, "strofa": 2, "testo": "volti i guardi al varcato Ticino,"},
            {"n": 7, "strofa": 2, "testo": "tutti assorti nel novo destino,"},
            {"n": 8, "strofa": 2, "testo": "certi in cor dell'antica virtù,"},
            {"n": 9, "strofa": 3, "testo": "han giurato: Non fia che quest'onda"},
            {"n": 10, "strofa": 3, "testo": "scorra più tra due rive straniere:"},
            {"n": 11, "strofa": 3, "testo": "non fia loco ove sorgan barriere"},
            {"n": 12, "strofa": 3, "testo": "tra l'Italia e l'Italia, mai più!"},
            {"n": 13, "strofa": 4, "testo": "L'han giurato: altri forti a quel giuro"},
            {"n": 14, "strofa": 4, "testo": "Già le destre hanno strette le destre;"},
        ],
    },
    {
        "id": "pd-0005",
        "poeta": "GIOVANNI PASCOLI",
        "raccolta": "Myricae e Canti di Castelvecchio",
        "titolo": "Lavandare e La mia sera (estratti)",
        "versi": [
            {"n": 1, "strofa": 1, "testo": "Nel campo mezzo grigio e mezzo nero"},
            {"n": 2, "strofa": 1, "testo": "resta un aratro senza buoi, che pare"},
            {"n": 3, "strofa": 1, "testo": "dimenticato, tra il vapor leggiero."},
            {"n": 4, "strofa": 2, "testo": "Il giorno fu pieno di lampi;"},
            {"n": 5, "strofa": 2, "testo": "ma ora verranno le stelle,"},
            {"n": 6, "strofa": 2, "testo": "le tacite stelle. Nei campi"},
            {"n": 7, "strofa": 2, "testo": "c'è un breve gre gre di ranelle."},
            {"n": 8, "strofa": 2, "testo": "Le tremule foglie dei pioppi"},
            {"n": 9, "strofa": 2, "testo": "trascorre una gioia leggiera."},
        ],
    },
    {
        "id": "pd-0006",
        "poeta": "GIOSUÈ CARDUCCI",
        "raccolta": "Rime nuove e Odi barbare",
        "titolo": "San Martino e Alla stazione (estratti)",
        "versi": [
            {"n": 1, "strofa": 1, "testo": "La nebbia a gl'irti colli"},
            {"n": 2, "strofa": 1, "testo": "piovigginando sale,"},
            {"n": 3, "strofa": 1, "testo": "e sotto il maestrale"},
            {"n": 4, "strofa": 1, "testo": "urla e biancheggia il mar;"},
            {"n": 5, "strofa": 2, "testo": "Oh quei fanali come s'inseguono"},
            {"n": 6, "strofa": 2, "testo": "accidiosi là dietro gli alberi,"},
            {"n": 7, "strofa": 2, "testo": "tra i rami stillanti di pioggia"},
            {"n": 8, "strofa": 2, "testo": "sbadigliando la luce su 'l fango!"},
        ],
    },
    {
        "id": "pd-0007",
        "poeta": "GUIDO GOZZANO",
        "raccolta": "I colloqui",
        "titolo": "L'amica di nonna Speranza e Le due strade (estratti)",
        "versi": [
            {"n": 1, "strofa": 1, "testo": "Loreto impagliato ed il busto d'Alfieri, di Napoleone"},
            {"n": 2, "strofa": 1, "testo": "i fiori in cornice (le buone cose di pessimo gusto),"},
            {"n": 3, "strofa": 2, "testo": "Tra bande verdigialle d'innumeri ginestre"},
            {"n": 4, "strofa": 2, "testo": "la bella strada alpestre scendeva nella valle."},
            {"n": 5, "strofa": 3, "testo": "Perché tu mi dici: poeta?"},
            {"n": 6, "strofa": 3, "testo": "Io non sono che un piccolo fanciullo che piange."},
            {"n": 7, "strofa": 3, "testo": "Vedi: non ho che le lagrime da offrire al Silenzio."},
            {"n": 8, "strofa": 3, "testo": "Le mie tristezze sono povere tristezze comuni."},
            {"n": 9, "strofa": 3, "testo": "solamente perché i grandi angioli"},
            {"n": 10, "strofa": 3, "testo": "mi fanno tremare d'amore e di angoscia;"},
        ],
    },
]


@functools.lru_cache(maxsize=1)
def riferimento_di_prova() -> tuple[RegoleMetriche, dict]:
    """Restituisce `(frequenze, profili_per_poesia)` calcolati sul mini-corpus di pubblico dominio."""
    livelli = (
        carica_regole("regole/scansione.yaml"),
        carica_lessico_accenti("regole/lessico_accenti.yaml"),
        carica_desinenze_canepari("regole/desinenze_canepari.yaml"),
        carica_lessico_stimato("regole/lessico_accenti_stimato.yaml"),
        carica_lessico_phonitalia("regole/lessico_phonitalia.yaml"),
    )
    calcolo = CalcoloCorpusDiRiferimento(
        POESIE_PUBBLICO_DOMINIO,
        livelli,
        peritesto=None,
        nome="corpus_classici_pubblico_dominio",
    )
    dati = calcolo.calcola()
    impronta = "sha256:" + hashlib.sha256(json.dumps(dati, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    frequenze = RegoleMetriche(dati=dati, hash=impronta, percorso=Path("corpus_classici_pubblico_dominio"))
    profili = calcolo.profili_per_poesia(impronta_corpus="sha256:prova", fonte="test/_riferimento_prova.py")
    return frequenze, profili


def frequenze_di_prova() -> RegoleMetriche:
    return riferimento_di_prova()[0]


def profili_di_prova() -> dict:
    return riferimento_di_prova()[1]
