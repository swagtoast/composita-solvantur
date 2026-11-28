"""Memorie metriche: versi tradizionali a cavallo di versi brevi
(trans-versali) o dentro un verso lungo (subversali).

Riferimento bibliografico: Aldo Menichetti, Metrica italiana, Padova,
Antenore, 1993, pp. 13, 147-153, 412. Nei metri liberi si osserva «la
saltuaria occorrenza di qualche verso tradizionale», soprattutto
l'endecasillabo e il settenario (p. 148):
- trans-versale: la ricomposizione di versi brevi consecutivi (es.
  Palazzeschi, «Saldo / fine stagione, / prezzo fisso», endecasillabo
  trans-versale; Ungaretti, «dentro l'ombra / del / sonno», settenario, p. 150);
- subversale: un emistichio di verso lungo (Campana, p. 147; Montale, p. 151).
La ricognizione avviene a pausazione normale (senza dialefe automatica a
fine verso breve) e segnala solo sequenze dotate di profilo accentuale
canonico (p. 152), come annotazione descrittiva che non altera la misura.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Memoria:
    """Una memoria metrica: i versi (indici nel testo, da 0), il testo
    letto, la misura e il nome tradizionale, il profilo."""

    versi: tuple[int, ...]
    testo: str
    misura: int
    nome: str
    profilo: str


def sezione(regole) -> dict | None:
    return regole.dati.get("memorie_metriche") if regole is not None else None


def trans_versali(testi: list[str], reticoli, regole, lessici) -> list[Memoria]:
    """Le memorie trans-versali: gruppi di versi consecutivi (da due fino
    a `versi_massimi`), ciascuno più corto della misura cercata, che letti
    di seguito danno una delle `misure` della sezione con un profilo
    canonico. Un verso entra in un gruppo solo (il primo trovato, il più
    lungo)."""
    from metrica.profilo import CANONICO, classe_del_profilo, descrivi_profilo
    from metrica.reticolo import reticolo_del_verso

    parametri = sezione(regole)
    if parametri is None:
        return []
    misure = set(parametri["misure"])
    massimo = parametri.get("versi_massimi", 3)
    trovate: list[Memoria] = []
    usati: set[int] = set()
    for inizio in range(len(testi)):
        # Prima i gruppi più lunghi: Palazzeschi «Saldo / fine stagione, /
        # prezzo fisso» è un endecasillabo, non il settenario dei primi due.
        for quanti in range(massimo, 1, -1):
            gruppo = list(range(inizio, inizio + quanti))
            if gruppo[-1] >= len(testi) or usati & set(gruppo):
                continue
            parziali = [reticoli[k].letture[0].posizioni for k in gruppo]
            if sum(parziali) > max(misure) + quanti:
                continue
            testo = " ".join(testi[k].strip() for k in gruppo)
            lettura = reticolo_del_verso(testo, regole, *lessici, divisioni=False).letture[0]
            if lettura.misura not in misure:
                continue
            if any(reticoli[k].letture[0].misura is not None and reticoli[k].letture[0].misura >= lettura.misura for k in gruppo):
                continue
            classe = classe_del_profilo(lettura, regole)
            if classe is None or classe.classe != CANONICO:
                continue
            trovate.append(Memoria(tuple(gruppo), testo, lettura.misura, lettura.denominazione, descrivi_profilo(lettura, regole)))
            usati.update(gruppo)
            break
    return trovate


def subversali(reticolo, regole) -> list[tuple[str, str]]:
    """Le memorie subversali di un verso più lungo delle `misure`: i
    membri delle sue divisioni (metrica/versi_doppi.py) che hanno una delle
    misure con un profilo canonico, come coppie (testo del membro,
    descrizione)."""
    parametri = sezione(regole)
    partenza = reticolo.letture[0]
    if parametri is None or partenza.misura is None or partenza.misura <= max(parametri["misure"]):
        return []
    misure = set(parametri["misure"])
    trovate: list[tuple[str, str]] = []
    for d in reticolo.divisioni:
        for k in (0, 1):
            if d.partenza[k] in misure and d.canonici[k] and d.membri[k] not in {t for t, _ in trovate}:
                trovate.append((d.membri[k], f"{d.nomi[k]}, profilo {d.profili[k]}"))
    return trovate
