"""Versi doppi, versi composti e imitazioni barbare.

Riferimenti bibliografici:
- Aldo Menichetti, Metrica italiana, Padova, Antenore, 1993, pp. 89-91, 128,
  135-152, 165, 169, 243, 358-359, 432-439;
- Paolo Giovannetti e Gianfranca Lavezzi, La metrica italiana contemporanea,
  Roma, Carocci, 2010, pp. 236-247, 279.

Criteri prosodici:
- è doppio il verso costituito da due emistichi isometri (quinario, senario,
  settenario, ottonario, novenario doppio), composto quello formato da misure
  eterometre (7 + 5, 5 + 7, 11 + 5, 7 + 9 ecc.);
- ciascun membro è computato con clausola autonoma come fine di verso
  (Menichetti, 1993, pp. 135-137, 169, 243), escludendo cesure dopo proclitiche
  atone;
- in cesura sono parimenti ammesse dialefe (pp. 136, 358-359) e sinalefe
  interemistichica (p. 165; Giovannetti-Lavezzi, 2010, pp. 241-244);
- tutte le cesure metricamente ammissibili vengono registrate in parallelo
  (Menichetti, p. 144; Giovannetti-Lavezzi, pp. 242-244), demandando la
  selezione alla serie testuale (`metrica/ipotesi.py`).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Divisione:
    """Un taglio del verso in due membri.

    - dopo_parola: l'indice (in tokenizza) dell'ultima parola del primo
      membro;
    - membri: il testo dei due membri;
    - partenza: la misura di ciascun membro nella sua lettura di partenza
      (None se non ha nome);
    - misure: le misure di tutte le letture di ciascun membro (i bivi
      dentro il membro: dieresi, dialefe...);
    - nomi: il nome tradizionale di ciascun membro nella lettura di
      partenza («settenario piano», con la clausola);
    - giuntura_vocalica: se il primo membro finisce e il secondo comincia
      con una vocale: lì sinalefe e dialefe sono tutte e due ammesse;
    - escluse: le coppie che la regola non ammette per questa divisione
      (sezione versi_doppi, primo_membro_non_tronco).
    """

    dopo_parola: int
    membri: tuple[str, str]
    partenza: tuple[int | None, int | None]
    misure: tuple[frozenset[int], frozenset[int]]
    nomi: tuple[str, str]
    giuntura_vocalica: bool
    escluse: frozenset[tuple[int, int]] = frozenset()
    # Il profilo accentuale di ciascun membro nella sua lettura di partenza
    # (metrica/profilo.py) e se è canonico: serve alle memorie subversali
    # (metrica/memorie.py).
    profili: tuple[str | None, str | None] = (None, None)
    canonici: tuple[bool, bool] = (False, False)

    def coppie(self, in_partenza: bool = False) -> frozenset[tuple[int, int]]:
        """Le coppie di misure dei due membri: nella lettura di partenza di
        ciascuno, o in una lettura qualunque (tranne le coppie escluse:
        il quinario doppio col primo membro tronco, MI p. 432)."""
        if in_partenza:
            if None in self.partenza:
                return frozenset()
            return frozenset({(self.partenza[0], self.partenza[1])}) - self.escluse
        return frozenset((a, b) for a in self.misure[0] for b in self.misure[1]) - self.escluse


def sezione(regole) -> dict | None:
    """La sezione versi_doppi delle regole; None senza (regola P5)."""
    return regole.dati.get("versi_doppi") if regole is not None else None


def _membri_ammessi(parametri: dict) -> frozenset[int]:
    return frozenset(range(parametri["membro_minimo"], parametri["membro_massimo"] + 1))


def _parole_atone(regole) -> frozenset[str]:
    """Le parole senza accento: articoli e preposizioni
    (parole_senza_accento_strutturale) e le atone dell'accento di frase
    (pronomi atoni, congiunzioni, «non»)."""
    parole: set[str] = set()
    for voce in (regole.dati.get("parole_senza_accento_strutturale") or {}).values():
        if isinstance(voce, list):
            parole.update(p.lower() for p in voce)
    for voce in ((regole.dati.get("accento_di_frase") or {}).get("atone") or {}).values():
        parole.update(p.lower() for p in voce)
    return frozenset(parole)


def divisioni_del_verso(verso: str, partenza, regole, lessici) -> tuple:
    """Tutte le divisioni del verso in due membri ammesse dalla sezione
    versi_doppi (vuoto senza la sezione, o per un verso più corto di
    `posizioni_minime`). `partenza` è la lettura di partenza del verso
    intero (metrica/reticolo.py); `lessici` sono lessico, desinenze,
    lessico stimato e PhonItalia, come per reticolo_del_verso."""
    from metrica.profilo import CANONICO, classe_del_profilo, descrivi_profilo
    from metrica.reticolo import reticolo_del_verso
    from metrica.scansione import SOSPESO, _parole_con_intervalli, indici_giunture

    parametri = sezione(regole)
    if parametri is None or partenza.misura is None or partenza.posizioni < parametri["posizioni_minime"]:
        return ()
    ammessi = _membri_ammessi(parametri)
    normalizzato, trovate = _parole_con_intervalli(verso)
    parole = [p for p, _, _ in trovate]
    if any(p.startswith(SOSPESO) for p in parole):
        return ()
    giunture = set(indici_giunture(parole, regole))
    atone = _parole_atone(regole) if parametri.get("non_dopo_parole_atone") else frozenset()
    # Quante posizioni del verso intero stanno prima della fine della
    # parola k: serve solo a non provare i tagli che non possono dare due
    # membri ammessi (un membro vale il numero delle sue posizioni, più o
    # meno una per la clausola e per la giuntura).
    fino_a = [0] * len(parole)
    for posizione, (_, ultima) in enumerate(partenza.parole, start=1):
        for k in range(ultima, len(parole)):
            fino_a[k] = max(fino_a[k], posizione)
    divisioni = []
    for k in range(len(parole) - 1):
        if parole[k].lower() in atone:
            continue
        primo = fino_a[k]
        secondo = partenza.posizioni - primo
        if primo + 2 < min(ammessi) or primo - 2 > max(ammessi):
            continue
        if secondo + 2 < min(ammessi) or secondo - 2 > max(ammessi):
            continue
        taglio = trovate[k + 1][1]
        testo_primo = normalizzato[:taglio].rstrip()
        testo_secondo = normalizzato[taglio:]
        r1 = reticolo_del_verso(testo_primo, regole, *lessici, divisioni=False)
        r2 = reticolo_del_verso(testo_secondo, regole, *lessici, divisioni=False)
        misure = tuple(
            frozenset(l.misura for l in r.letture if l.misura is not None and l.misura in ammessi) for r in (r1, r2)
        )
        if not misure[0] or not misure[1]:
            continue
        p1, p2 = r1.letture[0], r2.letture[0]
        escluse = frozenset(
            (m, m) for m in (parametri.get("primo_membro_non_tronco") or []) if p1.clausola == "tronca"
        )
        divisioni.append(
            Divisione(
                dopo_parola=k,
                membri=(testo_primo, testo_secondo),
                partenza=(
                    p1.misura if p1.misura in ammessi else None,
                    p2.misura if p2.misura in ammessi else None,
                ),
                misure=misure,
                nomi=(p1.denominazione, p2.denominazione),
                giuntura_vocalica=k in giunture,
                escluse=escluse,
                profili=(descrivi_profilo(p1, regole), descrivi_profilo(p2, regole)),
                canonici=tuple(
                    (c := classe_del_profilo(p, regole)) is not None and c.classe == CANONICO for p in (p1, p2)
                ),
            )
        )
    return tuple(divisioni)


def coppie_del_verso(reticolo, in_partenza: bool = False) -> frozenset[tuple[int, int]]:
    """Le coppie di misure di tutte le divisioni del verso."""
    return frozenset(c for d in reticolo.divisioni for c in d.coppie(in_partenza))


def descrivi(divisione: Divisione) -> str:
    """Una riga breve: «7 + 7 dopo «Felicita» (settenario piano + settenario
    piano; alla giuntura sinalefe o dialefe)»."""
    a, b = divisione.partenza
    misure = f"{a if a is not None else '?'} + {b if b is not None else '?'}"
    ultima = divisione.membri[0].split()[-1].strip(",.;:!?…—–()[]«»\"'") if divisione.membri[0].split() else ""
    parti = [f"{divisione.nomi[0]} + {divisione.nomi[1]}"]
    altre = sorted(divisione.coppie() - divisione.coppie(in_partenza=True))
    if altre:
        parti.append("con altre letture " + ", ".join(f"{x} + {y}" for x, y in altre[:4]))
    if divisione.giuntura_vocalica:
        parti.append("alla giuntura sinalefe o dialefe")
    return f"{misure} dopo «{ultima}» ({'; '.join(parti)})"


def in_dati(divisione: Divisione) -> dict:
    """La divisione come dizionario, per il file di scandisci."""
    return {
        "dopo_parola": divisione.dopo_parola,
        "membri": list(divisione.membri),
        "partenza": list(divisione.partenza),
        "misure": [sorted(m) for m in divisione.misure],
        "nomi": list(divisione.nomi),
        "giuntura_vocalica": divisione.giuntura_vocalica,
    }


def divisione_che_sostiene(reticolo, ipotesi) -> tuple[Divisione, tuple[int, int], bool] | None:
    """La prima divisione del verso che sostiene un'ipotesi sui versi doppi
    o composti, con la coppia di misure e se la sostiene nella lettura di
    partenza dei membri (prima quelle in partenza)."""
    for in_partenza in (True, False):
        for d in reticolo.divisioni:
            for coppia in sorted(d.coppie(in_partenza)):
                if ipotesi.ammette_coppia(coppia):
                    return d, coppia, in_partenza
    return None


def metro_barbaro(ipotesi, reticoli, sostegni, regole) -> str | None:
    """Il metro barbaro che i versi composti imitano (§C.7, MI pp.
    139-140): quello le cui coppie (sezione versi_doppi, metri_barbari)
    sono le coppie di almeno la quota dei versi che sostengono l'ipotesi.
    None se nessuno, o senza la voce."""
    parametri = sezione(regole) or {}
    metri = parametri.get("metri_barbari")
    if not metri or not sostegni:
        return None
    coppie = []
    for s in sostegni:
        trovata = divisione_che_sostiene(reticoli[s.verso], ipotesi)
        coppie.append(trovata[1] if trovata else None)
    for nome, ammesse in metri.items():
        ammesse = {tuple(c) for c in ammesse}
        if sum(1 for c in coppie if c in ammesse) >= parametri.get("quota_dei_metri_barbari", 1) * len(coppie):
            return nome
    return None
