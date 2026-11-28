"""Misura della copertura del lessico su un corpus jsonl.

Formalizza in un modulo testabile l'analisi usata per dare priorità alla
cura di regole/lessico_accenti.yaml: quali parole, non ancora coperte,
pesano di più (per frequenza totale, o solo in clausola — dove decidono la
denominazione tradizionale del verso).

Nota per chi non programma: questo file serve a rispondere a due domande
pratiche, utili per decidere su quali parole vale la pena lavorare per
primo:
1. Quali parole del corpus non hanno ancora un accento noto da nessuna
   fonte (né lessico verificato, né desinenza, né stima automatica)? Sono
   elencate dalla più frequente alla meno frequente, così si può dare
   priorità a chi "pesa" di più.
2. Su tutto il corpus, quanto siamo coperti in totale? Cioè: che
   percentuale di versi ha una clausola certa, e che percentuale di
   posizioni del verso ha un accento noto (distinguendo sempre fra "alta
   affidabilità", cioè verificato a mano, e "totale", che include anche le
   fonti meno affidabili)?
"""

from __future__ import annotations

import collections
import json

from metrica.accento import accento
from metrica.accento_frase import ATONA, TONICA, classe_accento_frase, parola_dopo_elisione
from metrica.peritesto import versi_da_scandire
from metrica.scansione import (
    DA_STABILIRE,
    in_sospeso,
    monosillabi_in_coda_tonici,
    posizioni,
    sillaba_parole,
    tokenizza,
)
from metrica.sillabazione import VOCALI_ACCENTATE


def _parole_esenti(regole) -> set[str]:
    """Le parole che, per convenzione dichiarata nelle regole, non hanno
    bisogno di un accento noto perché non contano ai fini dell'accento
    strutturale (articoli e preposizioni semplici): non vanno considerate
    "mancanti" nel conteggio della copertura."""
    esenti = set(regole.dati["parole_senza_accento_strutturale"]["articoli"])
    esenti |= set(regole.dati["parole_senza_accento_strutturale"]["preposizioni_semplici"])
    return esenti


def conta_parole_non_coperte(
    percorso_jsonl: str,
    regole,
    lessico_accenti,
    solo_clausola: bool = False,
    desinenze=None,
    lessico_stimato=None,
    lessico_phonitalia=None,
    peritesto=None,
) -> collections.Counter:
    """Scorre tutto il corpus e conta quante volte compare ciascuna parola
    che non è coperta da nessuna fonte di accento (né accento scritto, né
    lessico verificato, né PhonItalia, né desinenza valida, né stima, né
    regole sulle parole brevi/esenti). Se `solo_clausola` è vero, guarda
    solo l'ultima parola di ogni verso (quella che decide la denominazione
    tradizionale), altrimenti guarda tutte le parole di tutti i versi."""
    esenti = _parole_esenti(regole)
    cultismi_forza_iato = regole.dati.get("sineresi_dieresi_menichetti", {}).get("desinenze_dotte_forza_iato")
    nessi_vocalici = regole.dati.get("nessi_vocalici")
    mono_coda = monosillabi_in_coda_tonici(regole)
    conta: collections.Counter = collections.Counter()

    with open(percorso_jsonl, encoding="utf-8") as f:
        for riga in f:
            poesia = json.loads(riga)
            for _, testo in versi_da_scandire(poesia, peritesto):
                parole_tutte = tokenizza(testo)
                risultati_tutti = sillaba_parole(
                    parole_tutte,
                    lessico_accenti,
                    desinenze,
                    lessico_stimato,
                    cultismi_forza_iato,
                    lessico_phonitalia,
                    nessi_vocalici,
                )
                valide = [
                    (k, p, r)
                    for k, (p, r) in enumerate(zip(parole_tutte, risultati_tutti))
                    if not in_sospeso(p) and r.sillabe
                ]
                if not valide:
                    continue
                candidate = [valide[-1]] if solo_clausola else valide
                for k, parola, r in candidate:
                    parola_lower = parola.lower()
                    dopo = parola_dopo_elisione(parola)
                    in_fine = k == len(parole_tutte) - 1
                    if r.accento_lessicale is not None:
                        continue
                    if parola_lower[-1] in VOCALI_ACCENTATE or r.iato_in_fine_di_verso:
                        continue
                    if in_fine and mono_coda and len(r.sillabe) == 1:
                        continue
                    if not in_fine and (
                        parola_lower in esenti
                        or dopo in esenti
                        or classe_accento_frase(parola, regole) in (ATONA, TONICA)
                    ):
                        continue
                    conta[parola_lower] += 1

    return conta


def misura_copertura(
    percorso_jsonl: str,
    regole,
    lessico_accenti,
    desinenze=None,
    lessico_stimato=None,
    lessico_phonitalia=None,
    peritesto=None,
) -> dict:
    """Numeri di copertura su un corpus, separando sempre tre livelli
    invece di confonderli in un unico numero: alta affidabilità (accento
    grafico o lessico verificato a mano), media affidabilità (in più,
    PhonItalia: non verificato dal progetto ma da un dizionario aperto
    specifico per parola), e totale (in più, desinenze e stima da
    espeak-ng).

    Per ogni verso del corpus si calcola la scansione completa e si
    contano: quanti versi hanno una clausola certa, quanti una clausola
    stimata da espeak-ng o presunta (2026-10-08), quanti bivi (punti
    ambigui) emergono in media, e su quante posizioni del verso si riesce
    a stabilire l'accento a ciascuno dei tre livelli. Il peritesto
    dichiarato (metrica/peritesto.py) resta fuori.
    """
    n_versi = 0
    n_clausole_verificate = 0
    n_clausole_stimate = 0
    n_clausole_presunte = 0
    n_versi_in_sospeso = 0
    n_bivi_totali = 0
    n_posizioni_totali = 0
    n_posizioni_alta_affidabilita = 0
    n_posizioni_media_affidabilita = 0
    n_posizioni_totale_affidabilita = 0

    with open(percorso_jsonl, encoding="utf-8") as f:
        for riga in f:
            poesia = json.loads(riga)
            for _, testo in versi_da_scandire(poesia, peritesto):
                r = posizioni(testo, regole, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia)
                # Stessa scansione, calcolata tre volte con fonti via via
                # più permissive, per poter confrontare i livelli senza
                # confonderli: solo verificato; verificato + PhonItalia;
                # tutte le fonti disponibili insieme.
                simboli_alta = accento(r, regole, lessico_accenti)
                simboli_media = accento(r, regole, lessico_accenti, lessico_phonitalia=lessico_phonitalia)
                simboli_totali = accento(r, regole, lessico_accenti, desinenze, lessico_stimato, lessico_phonitalia)

                n_versi += 1
                n_clausole_verificate += int(r.clausola_verificata)
                n_clausole_stimate += int(r.clausola_fonte == "stimato")
                # Una clausola da stabilire (verso che finisce con una
                # parola in sospeso) non è presunta: manca tutto il conto.
                n_clausole_presunte += int(r.clausola_fonte is None and r.clausola != DA_STABILIRE)
                n_versi_in_sospeso += int(bool(r.in_sospeso))
                n_bivi_totali += len(r.bivi)
                n_posizioni_totali += len(simboli_totali)
                n_posizioni_alta_affidabilita += sum(1 for s in simboli_alta if s is not None)
                n_posizioni_media_affidabilita += sum(1 for s in simboli_media if s is not None)
                n_posizioni_totale_affidabilita += sum(1 for s in simboli_totali if s is not None)

    return {
        "n_versi": n_versi,
        "n_clausole_verificate": n_clausole_verificate,
        "n_clausole_stimate": n_clausole_stimate,
        "n_clausole_presunte": n_clausole_presunte,
        "n_versi_in_sospeso": n_versi_in_sospeso,
        "n_bivi_totali": n_bivi_totali,
        "n_posizioni_totali": n_posizioni_totali,
        "n_posizioni_media_affidabilita": n_posizioni_media_affidabilita,
        "n_posizioni_alta_affidabilita": n_posizioni_alta_affidabilita,
        "n_posizioni_totale_affidabilita": n_posizioni_totale_affidabilita,
    }
