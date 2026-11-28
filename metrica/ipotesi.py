"""Ipotesi metriche sul testo intero e loro graduatoria per regolarità oltre il caso.

Riferimenti bibliografici:
- Aldo Menichetti, Metrica italiana. Fondamenti metrici, prosodia, rima,
  Padova, Antenore, 1993, cap. 2, pp. 89-172 (serie monometriche, polimetria
  omogenea, anisosillabismo, versi doppi e composti, verso a piedi, isotonia);
- Paolo Giovannetti e Gianfranca Lavezzi, La metrica italiana contemporanea,
  Roma, Carocci, 2010, pp. 225-247, 279 (criterio immanente della serie
  testuale, resistenza ai riduzionismi e inerzia verticale).

Ogni ipotesi candidata viene valutata sull'intero componimento (e poi sulla
raccolta d'autore intesa come macrotesto) misurando quanto la regolarità
osservata ecceda la frequenza attesa per caso su un corpus di riferimento
indipendente (`regole/frequenze_ipotesi.yaml`). Un'ipotesi più stretta cede il
passo a un'ipotesi più ampia che la includa solo quando la seconda risulti
fondata e accolga un numero di versi resistenti superiore alla soglia di
tolleranza dichiarata in `regole/scansione.yaml` (Menichetti, 1993, pp. 132, 144).
Il corpus di riferimento funge esclusivamente da stima empirica del caso e mai
da macrotesto.
"""

from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass, replace
from itertools import combinations

from metrica.profilo import (
    CANONICO,
    DISTORTO,
    classe_del_profilo,
    costo_del_bivio,
    costo_della_lettura,
    migliori,
    sezione,
)
from metrica.regole import RegoleMetriche, _carica_yaml
from metrica.reticolo import Lettura, ReticoloDelVerso
from metrica.versi_doppi import coppie_del_verso, sezione as sezione_versi_doppi

_ORDINE_DEI_TIPI = (
    "misura_unica",
    "polimetria",
    "anisosillabismo",
    "verso_doppio",
    "verso_composto",
    "verso_lungo",
    "piedi",
    "isotonia",
)
# Le ipotesi sui versi doppi e composti (dal 2026-10-14, metrica/versi_doppi.py):
# un verso le sostiene con una sua divisione in due membri.
TIPI_DOPPI = ("verso_doppio", "verso_composto")

_PLURALI = {
    1: "monosillabi",
    2: "bisillabi",
    3: "trisillabi",
    4: "quaternari",
    5: "quinari",
    6: "senari",
    7: "settenari",
    8: "ottonari",
    9: "novenari",
    10: "decasillabi",
    11: "endecasillabi",
    12: "dodecasillabi",
    13: "tredecasillabi",
    14: "quattordecasillabi",
}
_SINGOLARI = {
    1: "monosillabo",
    2: "bisillabo",
    3: "trisillabo",
    4: "quaternario",
    5: "quinario",
    6: "senario",
    7: "settenario",
    8: "ottonario",
    9: "novenario",
    10: "decasillabo",
    11: "endecasillabo",
    12: "dodecasillabo",
    13: "tredecasillabo",
    14: "quattordecasillabo",
}
_PIEDI_AL_PLURALE = {
    "giambo": "giambi",
    "trocheo": "trochei",
    "anfibraco": "anfibrachi",
    "anapesto": "anapesti",
    "dattilo": "dattili",
    "spondeo": "spondei",
}


def _plurale(n: int) -> str:
    return _PLURALI.get(n, f"versi di {n}")


def _singolare(n: int) -> str:
    return _SINGOLARI.get(n, f"verso di {n}")


def _articolo_e_singolare(n: int) -> str:
    """«l'endecasillabo», «il dodecasillabo»."""
    nome = _singolare(n)
    return f"l'{nome}" if nome[:1] in "aeiou" else f"il {nome}"


def _elenco(parti: list[str]) -> str:
    """«settenari ed endecasillabi», «quinari, settenari e novenari»."""
    if len(parti) == 1:
        return parti[0]
    ultima = parti[-1]
    congiunzione = "ed" if ultima[:1] == "e" else "e"
    return f"{', '.join(parti[:-1])} {congiunzione} {ultima}"


@dataclass(frozen=True)
class Ipotesi:
    """Un'ipotesi sul testo intero.

    - tipo: "misura_unica", "polimetria", "anisosillabismo" o "piedi";
    - misure: le misure ammesse (il numero del nome del verso), in ordine;
      vuoto per i piedi;
    - piede: il nome della cellula, solo per il tipo "piedi";
    - classe: per la polimetria con tutte le misure di un insieme della
      sezione reticolo («imparisillabi», «parisillabi»), il suo nome;
    - oltre: per il verso lungo, la misura che i suoi versi superano
      (11: oltre l'endecasillabo).
    """

    tipo: str
    misure: tuple[int, ...] = ()
    piede: str | None = None
    classe: str | None = None
    oltre: int | None = None

    @property
    def famiglia(self) -> str:
        if self.tipo in TIPI_DOPPI:
            return "versi doppi e composti"
        if self.tipo == "piedi":
            return "metrico-quantitativa"
        if self.tipo == "verso_lungo":
            return "verso lungo"
        if self.tipo == "isotonia":
            return "accentuale"
        return "metrico-sillabica"

    def ammette(self, misura: int | None) -> bool:
        """Se un verso di questa misura sostiene l'ipotesi (non per i
        piedi)."""
        if misura is None:
            return False
        if self.tipo == "verso_lungo":
            return misura > self.oltre
        return misura in self.misure

    def nome(self) -> str:
        if self.tipo == "isotonia":
            return f"isotonia: {self.misure[0]} accenti per verso"
        if self.tipo == "verso_lungo":
            return f"verso lungo (oltre {_articolo_e_singolare(self.oltre)})"
        if self.tipo == "verso_doppio":
            return f"versi doppi: {_plurale(self.misure[0])} doppi"
        if self.tipo == "verso_composto":
            return f"versi composti: membri {self.classe} ({', '.join(str(m) for m in self.misure)})"
        if self.tipo == "misura_unica":
            return f"misura unica: {_plurale(self.misure[0])}"
        if self.tipo == "polimetria":
            if self.classe:
                return f"polimetria canonica: {self.classe} ({', '.join(str(m) for m in self.misure)})"
            return f"polimetria canonica: {_elenco([_plurale(m) for m in self.misure])}"
        if self.tipo == "anisosillabismo":
            centro = _singolare(self.misure[len(self.misure) // 2])
            articolata = f"sull'{centro}" if centro[:1] in "aeiou" else f"sul {centro}"
            return f"anisosillabismo {articolata} ({self.misure[0]}-{self.misure[-1]})"
        piede = self.piede or ""
        plurale = _PIEDI_AL_PLURALE.get(piede, piede.replace("peonio_", "peoni "))
        return f"verso a piedi: {plurale}"

    def ammette_coppia(self, coppia: tuple[int, int]) -> bool:
        """Se una divisione con queste misure dei membri sostiene l'ipotesi
        (solo versi doppi e composti): due misure uguali per il verso
        doppio, due misure dell'insieme, anche uguali, per il composto."""
        a, b = coppia
        if self.tipo == "verso_doppio":
            return a == b == self.misure[0]
        if self.tipo == "verso_composto":
            return a in self.misure and b in self.misure
        return False

    def sostenuta(self, lettura: Lettura) -> bool:
        """Se la lettura corrisponde all'ipotesi."""
        if self.tipo == "piedi":
            return any(s.piede == self.piede and s.tutto_il_verso for s in lettura.piedi)
        return self.ammette(lettura.misura)


@dataclass(frozen=True)
class SostegnoDelVerso:
    """Un verso che sostiene un'ipotesi: il suo indice nel testo (da 0),
    le letture che le corrispondono con meno scelte alternative (indici
    in `letture` del suo reticolo), quante scelte servono e se la
    sostiene già nella lettura di partenza (altrimenti è ricondotto, o
    per l'anisosillabismo è un verso di misura vicina)."""

    verso: int
    letture: tuple[int, ...]
    scelte: int
    in_partenza: bool = True
    # La classe del profilo accentuale della prima lettura (metrica/profilo.py):
    # "canonico", "distorto", "anomalo", o None (misura senza modelli, o
    # regole senza la sezione profilo_accentuale).
    classe: str | None = None


@dataclass(frozen=True)
class Valutazione:
    """Un'ipotesi valutata sul testo.

    - n_versi: i versi valutabili (con un nome; quelli con parole in
      sospeso o senza sillabe restano fuori, per tutte le ipotesi);
    - sostegni, resistenze: i versi che la sostengono e quelli che le
      resistono (indici nel testo); i sostegni con `scelte` > 0 sono i
      versi ricondotti all'ipotesi da una lettura alternativa;
    - fuori: i versi non valutabili;
    - frequenza: quanto spesso un verso qualunque del corpus pilota la
      sostiene nella lettura di partenza (la misura del caso);
    - fondatezza: meno il logaritmo in base 10 della probabilità che
      versi presi a caso la sostengano almeno altrettanto bene (vedi
      fondatezza()); 0 se il testo non fa meglio del caso.
    """

    ipotesi: Ipotesi
    n_versi: int
    sostegni: tuple[SostegnoDelVerso, ...]
    resistenze: tuple[int, ...]
    fuori: tuple[int, ...]
    frequenza: float
    fondatezza: float
    piedi_ricorrenti: tuple[str, ...] = ()
    cede_a: tuple[tuple[Ipotesi, int], ...] = ()

    def nome(self) -> str:
        """Il nome dell'ipotesi; per il verso lungo, con i piedi che
        ricorrono o «atonale»."""
        if self.ipotesi.tipo != "verso_lungo":
            return self.ipotesi.nome()
        oltre = _articolo_e_singolare(self.ipotesi.oltre)
        if not self.piedi_ricorrenti:
            return f"verso lungo atonale (oltre {oltre})"
        piedi = _elenco([_PIEDI_AL_PLURALE.get(p, p.replace("peonio_", "peoni ")) for p in self.piedi_ricorrenti])
        return f"verso lungo (oltre {oltre}), ricorrono: {piedi}"

    @property
    def in_partenza(self) -> int:
        """Quanti versi la sostengono già nella lettura di partenza."""
        return sum(1 for s in self.sostegni if s.in_partenza)

    @property
    def ricondotti(self) -> int:
        """Quanti versi la sostengono solo con una lettura alternativa (o,
        per l'anisosillabismo, con una misura vicina)."""
        return sum(1 for s in self.sostegni if not s.in_partenza)

    @property
    def scelte(self) -> int:
        """Quante scelte alternative servono in tutto ai versi che la
        sostengono."""
        return sum(s.scelte for s in self.sostegni)


def carica_frequenze(percorso: str = "regole/frequenze_ipotesi.yaml") -> RegoleMetriche:
    """Le frequenze di riferimento, con la loro impronta."""
    return _carica_yaml(percorso)


def _valutabile(reticolo: ReticoloDelVerso) -> bool:
    partenza = reticolo.letture[0]
    return partenza.misura is not None and partenza.posizioni > 0


def ictus_della_lettura(lettura: Lettura, regole) -> frozenset[int]:
    """I numeri di accenti che la lettura può avere (isotonia, §C.7, MI
    pp. 96-97): gli accenti di parola, più quanti si vuole degli accenti
    opzionali (le sedi senza simbolo: il programma non sceglie se il
    monosillabo prende l'accento, p. 369)."""
    forte = regole.dati["notazione"]["forte"]
    forti = sum(1 for x in lettura.simboli if x == forte)
    opzionali = sum(1 for x in lettura.simboli if x is None)
    return frozenset(range(forti, forti + opzionali + 1))


def ictus_del_verso(reticolo: ReticoloDelVerso, regole, in_partenza: bool = False) -> frozenset[int]:
    """I numeri di accenti di tutte le letture del verso (o della sola
    lettura di partenza); vuoto senza la sezione isotonia (regola P5)."""
    if regole is None or regole.dati.get("isotonia") is None:
        return frozenset()
    letture = reticolo.letture[:1] if in_partenza else reticolo.letture
    return frozenset(k for l in letture for k in ictus_della_lettura(l, regole))


def _dialefe_fra_atone(reticolo: ReticoloDelVerso, lettura: Lettura) -> bool:
    """Se la lettura fa una dialefe in una giuntura senza vocale tonica:
    due atone (gradi 5 e 6 della griglia, «v v», «vv v», «v vv»), dove
    per Menichetti «normalmente si ha sinalefe» (p. 354) e la sinalefe «è
    di rigore» (p. 347). Una giuntura con un accento opzionale o
    sconosciuto («?») non conta come fra atone."""
    for b in lettura.scelte:
        bivio = reticolo.scansione.bivi[b]
        if bivio.tipo != "sinalefe_dialefe" or bivio.letture[-1] != "dialefe" or bivio.giuntura is None:
            continue
        tipo = unicodedata.normalize("NFD", bivio.giuntura.tipo)
        if "\u0301" not in tipo and "?" not in tipo:
            return True
    return False


def letture_per_le_misure(reticolo: ReticoloDelVerso, regole=None) -> tuple[int, ...]:
    """Gli indici delle letture che possono ricondurre il verso a una misura.

    Con `dialefe_solo_con_vocale_tonica` e `costo_massimo_bivio` nella sezione
    `reticolo.ipotesi` (Giovannetti e Lavezzi, La metrica italiana
    contemporanea, 2010, pp. 225-229; Menichetti, Metrica italiana, 1993,
    pp. 245-255, 327-334, 347, 354) restano escluse dalla riconduzione
    sillabica sia le dialefi fra due vocali atone («moli˅ed») sia i bivi
    intraverbali di grado >= 5 (dieresi d'eccezione postbembesche come «se-i»,
    «ma-i» interne e infrazioni del decalogo come «no-i-a»). La lettura di
    partenza resta sempre ammessa."""
    parametri = ((regole.dati.get("reticolo") or {}).get("ipotesi") or {}) if regole is not None else {}
    solo_tonica = bool(parametri.get("dialefe_solo_con_vocale_tonica"))
    costo_max = parametri.get("costo_massimo_bivio") if solo_tonica else None
    if not solo_tonica and costo_max is None:
        return tuple(range(len(reticolo.letture)))
    ammesse = []
    for k, l in enumerate(reticolo.letture):
        if k == 0:
            ammesse.append(0)
            continue
        if solo_tonica and _dialefe_fra_atone(reticolo, l):
            continue
        if costo_max is not None and any(
            reticolo.scansione.bivi[b].giuntura is None and costo_del_bivio(reticolo, b, regole) > costo_max
            for b in l.scelte
        ):
            continue
        ammesse.append(k)
    return tuple(ammesse)


def misure_del_verso(reticolo: ReticoloDelVerso, in_partenza: bool = False, regole=None) -> frozenset[int]:
    """Le misure di tutte le letture del verso (o della sola lettura di
    partenza), senza quelle che letture_per_le_misure esclude."""
    indici = (0,) if in_partenza else letture_per_le_misure(reticolo, regole)
    letture = [reticolo.letture[k] for k in indici]
    return frozenset(l.misura for l in letture if l.misura is not None)


def piedi_del_verso(reticolo: ReticoloDelVerso, in_partenza: bool = False) -> frozenset[str]:
    """I piedi in cui una lettura del verso (o la lettura di partenza) è
    tutta.

    Un verso è tutto in un piede anche con un accento nell'anacrusi o nella
    catalessi, purché segnalato (Menichetti, Metrica italiana, 1993,
    pp. 131-136): nella lettura di partenza conta solo senza accenti fuori
    dai piedi; con un accento fuori il verso sostiene l'ipotesi come i versi
    ricondotti, e vale quanto è raro che un verso della sua misura lo
    faccia (metrica/piedi.py, accenti_fuori)."""
    letture = reticolo.letture[:1] if in_partenza else reticolo.letture
    return frozenset(
        s.piede for l in letture for s in l.piedi if s.tutto_il_verso and (not in_partenza or s.accenti_fuori == 0)
    )


def _chiave(insieme) -> str:
    return ",".join(str(x) for x in sorted(insieme))


def misure_per_classe(reticolo: ReticoloDelVerso, regole, classi: tuple[str, ...]) -> frozenset[int]:
    """Le misure delle letture del verso il cui profilo accentuale è di una
    delle classi indicate (metrica/profilo.py)."""
    trovate = set()
    for k in letture_per_le_misure(reticolo, regole):
        l = reticolo.letture[k]
        classe = classe_del_profilo(l, regole)
        if l.misura is not None and classe is not None and classe.classe in classi:
            trovate.add(l.misura)
    return frozenset(trovate)


def profilo_del_verso(reticolo: ReticoloDelVerso, regole=None) -> str:
    """Il verso come lo registra il file delle frequenze: misura della
    lettura di partenza, misure di tutte le letture, piedi della lettura
    di partenza, piedi di tutte le letture, separati da «|». Con la
    sezione profilo_accentuale delle regole (R4, 2026-10-14) anche le
    misure raggiunte da una lettura di profilo canonico e quelle raggiunte
    da una lettura di profilo canonico o distorto."""
    campi = [
        str(reticolo.letture[0].misura),
        _chiave(misure_del_verso(reticolo, regole=regole)),
        _chiave(piedi_del_verso(reticolo, in_partenza=True)),
        _chiave(piedi_del_verso(reticolo)),
    ]
    if sezione(regole) is not None:
        campi.append(_chiave(misure_per_classe(reticolo, regole, (CANONICO,))))
        campi.append(_chiave(misure_per_classe(reticolo, regole, (CANONICO, DISTORTO))))
    if reticolo.divisioni:
        # Versi doppi e composti (2026-10-14): le coppie di misure dei membri,
        # nella lettura di partenza («d:») e in una lettura qualunque («D:»).
        campi.append("d:" + _chiave_coppie(coppie_del_verso(reticolo, in_partenza=True)))
        campi.append("D:" + _chiave_coppie(coppie_del_verso(reticolo)))
    if regole is not None and regole.dati.get("isotonia") is not None:
        # Isotonia (2026-10-14): i numeri di accenti della lettura di
        # partenza («i:») e di una lettura qualunque («I:»).
        campi.append("i:" + _chiave(ictus_del_verso(reticolo, regole, in_partenza=True)))
        campi.append("I:" + _chiave(ictus_del_verso(reticolo, regole)))
    return "|".join(campi)


def _chiave_coppie(coppie) -> str:
    return ",".join(f"{a}+{b}" for a, b in sorted(coppie))


def _coppie_da_chiave(testo: str) -> frozenset[tuple[int, int]]:
    return frozenset(tuple(int(x) for x in c.split("+")) for c in testo.split(",") if c)


@dataclass(frozen=True)
class _Profilo:
    misura: int
    misure: frozenset[int]
    piedi_in_partenza: frozenset[str]
    piedi: frozenset[str]
    # R4: le misure raggiunte con un profilo canonico, e con un profilo
    # canonico o distorto; None se il file delle frequenze non le ha.
    misure_canoniche: frozenset[int] | None = None
    misure_non_anomale: frozenset[int] | None = None
    # Versi doppi e composti: le coppie di misure dei membri, nella lettura
    # di partenza e in una lettura qualunque.
    coppie_in_partenza: frozenset[tuple[int, int]] = frozenset()
    coppie: frozenset[tuple[int, int]] = frozenset()
    # Isotonia: i numeri di accenti della lettura di partenza e di una
    # lettura qualunque.
    ictus_in_partenza: frozenset[int] = frozenset()
    ictus: frozenset[int] = frozenset()


def _profilo_del_reticolo(reticolo: ReticoloDelVerso, regole=None) -> _Profilo:
    return _Profilo(
        ictus_in_partenza=ictus_del_verso(reticolo, regole, in_partenza=True),
        ictus=ictus_del_verso(reticolo, regole),
        misura=reticolo.letture[0].misura,
        misure=misure_del_verso(reticolo, regole=regole),
        piedi_in_partenza=piedi_del_verso(reticolo, in_partenza=True),
        piedi=piedi_del_verso(reticolo),
        coppie_in_partenza=coppie_del_verso(reticolo, in_partenza=True),
        coppie=coppie_del_verso(reticolo),
    )


# I profili già letti, per impronta del file delle frequenze: leggerli costa
# quasi tutto il tempo della graduatoria, e servono a ogni ipotesi.
_PROFILI_LETTI: dict[str, list[tuple[_Profilo, int]]] = {}


def _profili(frequenze: RegoleMetriche) -> list[tuple[_Profilo, int]]:
    letti = _PROFILI_LETTI.get(frequenze.hash)
    if letti is None:
        letti = _PROFILI_LETTI[frequenze.hash] = _leggi_profili(frequenze)
    return letti


def _leggi_profili(frequenze: RegoleMetriche) -> list[tuple[_Profilo, int]]:
    righe = []
    for chiave, conta in frequenze.dati["versi"].items():
        campi = chiave.split("|")
        coppie_partenza = next((_coppie_da_chiave(c[2:]) for c in campi if c.startswith("d:")), frozenset())
        coppie = next((_coppie_da_chiave(c[2:]) for c in campi if c.startswith("D:")), frozenset())
        ictus_partenza = next((_numeri(c[2:]) for c in campi if c.startswith("i:")), frozenset())
        ictus = next((_numeri(c[2:]) for c in campi if c.startswith("I:")), frozenset())
        campi = [c for c in campi if not c.startswith(("d:", "D:", "i:", "I:"))]
        misura, misure, piedi_partenza, piedi = campi[:4]
        canoniche = frozenset(int(x) for x in campi[4].split(",") if x) if len(campi) > 4 else None
        non_anomale = frozenset(int(x) for x in campi[5].split(",") if x) if len(campi) > 5 else None
        righe.append(
            (
                _Profilo(
                    misura=int(misura),
                    misure=frozenset(int(x) for x in misure.split(",") if x),
                    piedi_in_partenza=frozenset(x for x in piedi_partenza.split(",") if x),
                    piedi=frozenset(x for x in piedi.split(",") if x),
                    misure_canoniche=canoniche,
                    misure_non_anomale=non_anomale,
                    coppie_in_partenza=coppie_partenza,
                    coppie=coppie,
                    ictus_in_partenza=ictus_partenza,
                    ictus=ictus,
                ),
                conta,
            )
        )
    return righe


def _numeri(testo: str) -> frozenset[int]:
    return frozenset(int(x) for x in testo.split(",") if x)


def _centro(ipotesi: Ipotesi) -> int:
    return ipotesi.misure[len(ipotesi.misure) // 2]


def _in_partenza(ipotesi: Ipotesi, profilo: _Profilo) -> bool:
    """Se il verso sostiene l'ipotesi nella lettura di partenza.

    Per l'anisosillabismo su N (Menichetti, p. 153: ai versi di misura
    canonica «si frammischiano» versi che «oltrepassano o non
    raggiungono» la misura) in partenza contano solo i versi di N; i
    versi di N - 1 e N + 1 sono accolti come gli altri versi ricondotti,
    con il loro valore (vedi MisuraDelCaso.peso_ricondotto). Così
    l'anisosillabismo sul decasillabo non vince sugli endecasillabi
    dell'Infinito solo perché due versi, senza la dieresi di «quïete»,
    contano 10."""
    if ipotesi.tipo == "piedi":
        return ipotesi.piede in profilo.piedi_in_partenza
    if ipotesi.tipo in TIPI_DOPPI:
        return any(ipotesi.ammette_coppia(c) for c in profilo.coppie_in_partenza)
    if ipotesi.tipo == "isotonia":
        return ipotesi.misure[0] in profilo.ictus_in_partenza
    if ipotesi.tipo == "anisosillabismo":
        return profilo.misura == _centro(ipotesi)
    return ipotesi.ammette(profilo.misura)


def _in_una_lettura(ipotesi: Ipotesi, profilo: _Profilo) -> bool:
    if ipotesi.tipo == "piedi":
        return ipotesi.piede in profilo.piedi
    if ipotesi.tipo in TIPI_DOPPI:
        return any(ipotesi.ammette_coppia(c) for c in profilo.coppie)
    if ipotesi.tipo == "isotonia":
        return ipotesi.misure[0] in profilo.ictus
    if ipotesi.tipo == "verso_lungo":
        # Solo la lettura di partenza: una dialefe che allunga un
        # endecasillabo non ne fa un verso lungo.
        return ipotesi.ammette(profilo.misura)
    return bool(profilo.misure & set(ipotesi.misure))


@dataclass(frozen=True)
class MisuraDelCaso:
    """Quanto spesso, nel corpus pilota, un verso qualunque sostiene
    un'ipotesi (con la correzione di Laplace: un caso in più e uno in
    meno, così che niente abbia frequenza zero).

    - partenza: la frequenza dei versi che la sostengono nella lettura di
      partenza;
    - riconducibili: per ogni misura di partenza m, fra i versi di misura
      m che non la sostengono in partenza, la frequenza di quelli che una
      lettura alternativa riconduce all'ipotesi;
    - versi: quanti versi nel corpus;
    - distribuzione: il valore di un verso preso a caso (vedi
      fondatezza), come coppie (valore, probabilità).
    """

    partenza: float
    riconducibili: dict[int, float]
    versi: int
    distribuzione: tuple[tuple[float, float], ...]
    # R4 (2026-10-14): per la classe del profilo accentuale ("canonico",
    # "distorto"), per ogni misura di partenza m, la frequenza dei versi di
    # misura m che una lettura di quella classe (o migliore) riconduce
    # all'ipotesi. Vuoto se il file delle frequenze non ha le classi.
    riconducibili_per_classe: dict[str, dict[int, float]] | None = None

    def peso_in_partenza(self) -> float:
        return -math.log10(self.partenza)

    def peso_ricondotto(self, misura: int | None, classe: str | None = None) -> float:
        """Il valore di un verso di misura di partenza `misura` ricondotto
        all'ipotesi: meno il logaritmo della frequenza con cui i versi di
        quella misura vi si lasciano ricondurre (una misura mai vista vale
        come una metà: Laplace con nessun caso), ma mai più di un verso
        che la sostiene in partenza: la lettura di partenza viene prima,
        come nel protocollo.

        R4 (2026-10-14): se la lettura scelta ha un profilo canonico (o
        distorto) conta la frequenza con cui i versi di quella misura si
        lasciano ricondurre con un profilo canonico (o canonico o
        distorto): è più rara, quindi il verso vale di più. È il criterio
        «immanente» di Mengaldo (Giovannetti e Lavezzi, p. 226): il falso
        endecasillabo vale come endecasillabo se ne ha il ritmo."""
        tabella = (self.riconducibili_per_classe or {}).get(classe) if classe else None
        frequenze = tabella if tabella is not None else self.riconducibili
        return min(-math.log10(frequenze.get(misura, 0.5)), self.peso_in_partenza())


def misura_del_caso(ipotesi: Ipotesi, frequenze: RegoleMetriche) -> MisuraDelCaso:
    """La misura del caso per l'ipotesi, dal file delle frequenze."""
    profili = _profili(frequenze)
    n = frequenze.dati["n_versi"]
    in_partenza = sum(c for p, c in profili if _in_partenza(ipotesi, p))
    q0 = (in_partenza + 1) / (n + 2)
    # R4: le classi solo per le ipotesi sulle misure e se il file le ha.
    con_classi = ipotesi.tipo in ("misura_unica", "polimetria", "anisosillabismo") and all(
        p.misure_canoniche is not None and p.misure_non_anomale is not None for p, _ in profili
    )
    # Per ogni misura: versi che non la sostengono in partenza, quanti una
    # lettura qualunque riconduce, quanti una lettura canonica o distorta,
    # quanti una lettura canonica.
    per_misura: dict[int, list[int]] = {}
    for p, c in profili:
        if _in_partenza(ipotesi, p):
            continue
        conti = per_misura.setdefault(p.misura, [0, 0, 0, 0])
        conti[0] += c
        if _in_una_lettura(ipotesi, p):
            conti[1] += c
            if con_classi and p.misure_non_anomale & set(ipotesi.misure):
                conti[2] += c
            if con_classi and p.misure_canoniche & set(ipotesi.misure):
                conti[3] += c
    riconducibili = {m: (r + 1) / (d + 2) for m, (d, r, _, _) in per_misura.items()}
    per_classe = None
    if con_classi:
        per_classe = {
            DISTORTO: {m: (r + 1) / (d + 2) for m, (d, _, r, _) in per_misura.items()},
            CANONICO: {m: (r + 1) / (d + 2) for m, (d, _, _, r) in per_misura.items()},
        }
    distribuzione: dict[float, float] = {}
    w0 = -math.log10(q0)
    distribuzione[w0] = in_partenza / n
    for m, (_, r, r_non_anomali, r_canonici) in per_misura.items():
        # Ogni verso vale per la classe migliore che lo riconduce.
        gruppi = [(r - r_non_anomali, riconducibili[m])]
        if per_classe is not None:
            gruppi += [
                (r_non_anomali - r_canonici, per_classe[DISTORTO][m]),
                (r_canonici, per_classe[CANONICO][m]),
            ]
        else:
            gruppi = [(r, riconducibili[m])]
        for conta, frequenza in gruppi:
            if conta:
                peso = min(-math.log10(frequenza), w0)
                distribuzione[peso] = distribuzione.get(peso, 0.0) + conta / n
    resto = 1.0 - sum(distribuzione.values())
    distribuzione[0.0] = distribuzione.get(0.0, 0.0) + max(resto, 0.0)
    return MisuraDelCaso(
        partenza=q0,
        riconducibili=riconducibili,
        versi=n,
        distribuzione=tuple(sorted((v, p) for v, p in distribuzione.items() if p > 0)),
        riconducibili_per_classe=per_classe,
    )


def fondatezza(valore: float, n: int, distribuzione) -> float:
    """Meno il logaritmo in base 10 della probabilità che n versi presi a
    caso, ciascuno con un valore dato da `distribuzione` (coppie valore,
    probabilità), valgano in tutto almeno `valore`.

    La probabilità esatta chiederebbe di sommare tutti i testi casuali
    possibili; il programma usa il limite di Chernoff, che la stima per
    eccesso: la fondatezza che ne viene non è mai più alta di quella vera.
    Quando il valore è il massimo possibile (ogni verso al valore più
    alto) il limite è esatto: per n versi tutti in partenza con frequenza
    q, n volte meno il logaritmo di q."""
    if n == 0:
        return 0.0
    media = sum(v * p for v, p in distribuzione)
    if valore <= n * media + 1e-12:
        return 0.0
    massimo = max(v for v, _ in distribuzione)
    p_massimo = sum(p for v, p in distribuzione if v == massimo)
    if valore >= n * massimo - 1e-9:
        if valore > n * massimo + 1e-9:
            return math.inf
        return -n * math.log10(p_massimo)

    def log_m(lam: float) -> float:
        esponenti = [lam * v + math.log(p) for v, p in distribuzione]
        alto = max(esponenti)
        return alto + math.log(sum(math.exp(e - alto) for e in esponenti))

    def media_inclinata(lam: float) -> float:
        lm = log_m(lam)
        return sum(v * math.exp(lam * v + math.log(p) - lm) for v, p in distribuzione)

    # Si cerca lambda con media inclinata = valore / n (la funzione da
    # massimizzare è concava): bisezione, deterministica.
    obiettivo = valore / n
    basso, alto = 0.0, 1.0
    while media_inclinata(alto) < obiettivo and alto < 1e6:
        alto *= 2
    for _ in range(200):
        mezzo = (basso + alto) / 2
        if media_inclinata(mezzo) < obiettivo:
            basso = mezzo
        else:
            alto = mezzo
    lam = (basso + alto) / 2
    return max((lam * valore - n * log_m(lam)) / math.log(10), 0.0)


def valuta(ipotesi: Ipotesi, reticoli: list[ReticoloDelVerso], frequenze: RegoleMetriche, regole=None) -> Valutazione:
    """L'ipotesi sul testo: chi la sostiene, chi le resiste, quanto è
    fondata."""
    sostegni = []
    resistenze = []
    fuori = []
    for indice, reticolo in enumerate(reticoli):
        if not _valutabile(reticolo):
            fuori.append(indice)
            continue
        profilo = _profilo_del_reticolo(reticolo, regole)
        if _in_partenza(ipotesi, profilo):
            sostegni.append(SostegnoDelVerso(verso=indice, letture=(0,), scelte=0, classe=_classe(reticolo, 0, ipotesi, regole)))
            continue
        if ipotesi.tipo == "verso_lungo":
            # Il verso lungo non riconduce: vedi _in_una_lettura.
            resistenze.append(indice)
            continue
        if ipotesi.tipo in TIPI_DOPPI:
            # Versi doppi e composti: ricondotto se una lettura dei membri
            # (una dieresi, una dialefe dentro un membro) dà la coppia.
            if _in_una_lettura(ipotesi, profilo):
                sostegni.append(SostegnoDelVerso(verso=indice, letture=(0,), scelte=1, in_partenza=False))
            else:
                resistenze.append(indice)
            continue
        if ipotesi.tipo == "isotonia":
            # Isotonia: ricondotto dalle letture alternative che danno quel
            # numero di accenti, con meno scelte.
            corrispondenti = [
                (len(l.scelte), k)
                for k, l in enumerate(reticolo.letture)
                if ipotesi.misure[0] in ictus_della_lettura(l, regole)
            ]
            if not corrispondenti:
                resistenze.append(indice)
                continue
            minimo = min(c for c, _ in corrispondenti)
            scelti = tuple(k for c, k in corrispondenti if c == minimo)
            sostegni.append(SostegnoDelVerso(verso=indice, letture=scelti, scelte=minimo, in_partenza=False))
            continue
        # Le misure si raggiungono solo con le letture ammesse; i piedi con
        # tutte (Menichetti, Metrica italiana, 1993, p. 358).
        parametri_ip = ((regole.dati.get("reticolo") or {}).get("ipotesi") or {}) if regole is not None else {}
        ammesse = range(len(reticolo.letture)) if ipotesi.tipo == "piedi" else letture_per_le_misure(reticolo, regole)
        corrispondenti = [(len(reticolo.letture[k].scelte), k) for k in ammesse if ipotesi.sostenuta(reticolo.letture[k])]
        if (
            ipotesi.tipo == "anisosillabismo"
            and regole is not None
            and parametri_ip.get("anti_procruste_su_canonici")
        ):
            # Clausola anti-Procruste (Giovannetti-Lavezzi, 2010, pp. 226-229):
            # se la lettura di partenza (C = 0) possiede già un profilo
            # canonico tradizionale, non la si stira con bivi costosi (c >= 3)
            # verso letture anisosillabiche prive di profilo canonico.
            cl_partenza = classe_del_profilo(reticolo.letture[0], regole)
            if cl_partenza is not None and cl_partenza.classe == CANONICO:
                corrispondenti = [
                    (s, k)
                    for s, k in corrispondenti
                    if (
                        (cl_k := classe_del_profilo(reticolo.letture[k], regole)) is not None
                        and cl_k.classe == CANONICO
                    )
                    or all(costo_del_bivio(reticolo, b, regole) < 3 for b in reticolo.letture[k].scelte)
                ]
        if ipotesi.tipo == "anisosillabismo":
            # Prima alla misura centrale, se una lettura lo riconduce lì;
            # altrimenti resta un verso di misura vicina.
            centrali = [(s, k) for s, k in corrispondenti if reticolo.letture[k].misura == _centro(ipotesi)]
            corrispondenti = centrali or corrispondenti
        if not corrispondenti:
            resistenze.append(indice)
            continue
        indici = [k for _, k in corrispondenti]
        if ipotesi.tipo == "piedi":
            minimo = min(s for s, _ in corrispondenti)
            scelti = [k for s, k in corrispondenti if s == minimo]
        else:
            scelti = migliori(reticolo, indici, regole)
        sostegni.append(
            SostegnoDelVerso(
                verso=indice,
                letture=tuple(scelti),
                scelte=len(reticolo.letture[scelti[0]].scelte),
                in_partenza=False,
                classe=_classe(reticolo, scelti[0], ipotesi, regole),
            )
        )
    n = len(reticoli) - len(fuori)
    caso = misura_del_caso(ipotesi, frequenze)
    gamma = (
        float((((regole.dati.get("reticolo") or {}).get("ipotesi") or {}).get("gamma_riconduzione", 1.0)))
        if regole is not None
        else 1.0
    )

    def _peso_sostegno(s: SostegnoDelVerso) -> float:
        if s.in_partenza:
            return caso.peso_in_partenza()
        base = caso.peso_ricondotto(reticoli[s.verso].letture[0].misura, s.classe)
        if regole is None or gamma >= 1.0:
            return base
        c_tot = max(1, costo_della_lettura(reticoli[s.verso], reticoli[s.verso].letture[s.letture[0]], regole))
        return base * (gamma ** (c_tot - 1))

    valore = sum(_peso_sostegno(s) for s in sostegni)
    return Valutazione(
        ipotesi=ipotesi,
        n_versi=n,
        sostegni=tuple(sostegni),
        resistenze=tuple(resistenze),
        fuori=tuple(fuori),
        frequenza=caso.partenza,
        fondatezza=fondatezza(valore, n, caso.distribuzione) + 0.0,
        piedi_ricorrenti=_piedi_ricorrenti(ipotesi, [reticoli[s.verso] for s in sostegni], frequenze, regole)
        if ipotesi.tipo == "verso_lungo" and regole is not None
        else (),
    )


def _classe(reticolo: ReticoloDelVerso, k: int, ipotesi: Ipotesi, regole) -> str | None:
    """La classe del profilo della lettura k (metrica/profilo.py), per le
    ipotesi sulle misure; None per i piedi e il verso lungo."""
    if ipotesi.tipo not in ("misura_unica", "polimetria", "anisosillabismo"):
        return None
    classe = classe_del_profilo(reticolo.letture[k], regole)
    return classe.classe if classe else None


def _piedi_ricorrenti(ipotesi: Ipotesi, reticoli: list[ReticoloDelVerso], frequenze: RegoleMetriche, regole) -> tuple[str, ...]:
    """I piedi che ricorrono nei versi lunghi del testo più di quanto
    farebbero per caso (regola H8, provvisoria, 2026-10-14). Un verso conta
    per un piede se la sua lettura di partenza ne ha una sequenza
    (metrica/piedi.py). La misura del caso è la quota dei versi lunghi del
    corpus pilota con quel piede (`versi_lunghi` nel file delle frequenze);
    il piede ricorre se lo hanno almeno due versi e almeno la quota
    `verso_lungo.quota_dei_piedi` dei versi lunghi (sistematicamente), e
    se la sua fondatezza (vedi fondatezza()) arriva alla soglia
    `verso_lungo.fondatezza_dei_piedi`. Nell'ordine delle cellule."""
    parametri = ((regole.dati.get("reticolo") or {}).get("ipotesi") or {}).get("verso_lungo") or {}
    soglia = parametri.get("fondatezza_dei_piedi")
    lunghi = frequenze.dati.get("versi_lunghi") or {}
    if soglia is None or not lunghi or lunghi.get("oltre") != ipotesi.oltre or not reticoli:
        return ()
    n_corpus = lunghi["n_versi"]
    trovati = []
    for piede in regole.dati["cellule_ritmiche"]:
        con_il_piede = sum(1 for r in reticoli if any(s.piede == piede for s in r.letture[0].piedi))
        if con_il_piede < 2 or con_il_piede < parametri.get("quota_dei_piedi", 0) * len(reticoli):
            continue
        q = ((lunghi.get("piedi") or {}).get(piede, 0) + 1) / (n_corpus + 2)
        if fondatezza(con_il_piede, len(reticoli), ((0.0, 1 - q), (1.0, q))) >= soglia:
            trovati.append(piede)
    return tuple(trovati)


def candidate(reticoli: list[ReticoloDelVerso], regole) -> list[Ipotesi]:
    """Le ipotesi da provare sul testo, dalle misure e dai piedi che le sue
    letture contengono, secondo la sezione reticolo di
    regole/scansione.yaml. Senza la sezione, nessuna (regola P5)."""
    parametri = (regole.dati.get("reticolo") or {}).get("ipotesi")
    if parametri is None:
        return []
    valutabili = [r for r in reticoli if _valutabile(r)]
    if len(valutabili) < parametri.get("versi_minimi", 1):
        # Un verso solo non fa una serie (Menichetti, p. 144).
        return []
    misure = sorted(set().union(*(misure_del_verso(r, regole=regole) for r in valutabili)) if valutabili else set())
    ipotesi: list[Ipotesi] = []
    if parametri.get("misura_unica"):
        ipotesi += [Ipotesi("misura_unica", (m,)) for m in misure]
    for nome_classe, classe in (parametri.get("polimetria") or {}).items():
        presenti = [m for m in sorted(classe) if m in misure]
        ipotesi += [Ipotesi("polimetria", coppia) for coppia in combinations(presenti, 2)]
        if len(presenti) >= 2 and len(classe) > 2:
            ipotesi.append(Ipotesi("polimetria", tuple(sorted(classe)), classe=nome_classe))
    scarto = parametri.get("anisosillabismo")
    if scarto:
        ipotesi += [Ipotesi("anisosillabismo", tuple(range(m - scarto, m + scarto + 1))) for m in misure if m > scarto]
    lungo = parametri.get("verso_lungo")
    if lungo and any(r.letture[0].misura > lungo["oltre"] for r in valutabili):
        ipotesi.append(Ipotesi("verso_lungo", oltre=lungo["oltre"]))
    if parametri.get("piedi"):
        presenti = set().union(*(piedi_del_verso(r) for r in valutabili)) if valutabili else set()
        ordine = list(regole.dati["cellule_ritmiche"])
        ipotesi += [Ipotesi("piedi", (), p) for p in ordine if p in presenti]
    doppi = sezione_versi_doppi(regole)
    if doppi is not None:
        # Versi doppi e composti (2026-10-14): dalle coppie di misure delle
        # divisioni dei versi (metrica/versi_doppi.py).
        coppie = set().union(*(coppie_del_verso(r) for r in valutabili)) if valutabili else set()
        if doppi.get("ipotesi_doppi"):
            ipotesi += [Ipotesi("verso_doppio", (m,)) for m in sorted({a for a, b in coppie if a == b})]
        if doppi.get("ipotesi_composti"):
            for nome_classe, classe in (parametri.get("polimetria") or {}).items():
                membri = tuple(m for m in sorted(classe) if doppi["membro_minimo"] <= m <= doppi["membro_massimo"])
                if any(a != b and a in membri and b in membri for a, b in coppie):
                    ipotesi.append(Ipotesi("verso_composto", membri, classe=nome_classe))
    isotonia = regole.dati.get("isotonia")
    if isotonia is not None:
        # Isotonia (§C.7, 2026-10-14): i numeri di accenti delle letture di
        # partenza, fra il minimo e il massimo della sezione.
        presenti = set().union(*(ictus_del_verso(r, regole, in_partenza=True) for r in valutabili))
        ipotesi += [
            Ipotesi("isotonia", (k,))
            for k in sorted(presenti)
            if isotonia["accenti_minimi"] <= k <= isotonia["accenti_massimi"]
        ]
    return ipotesi


def _contiene(larga: Ipotesi, stretta: Ipotesi) -> bool:
    """Se `larga` ammette tutte le misure di `stretta` e qualcuna in più
    (i piedi restano fuori)."""
    if "piedi" in (larga.tipo, stretta.tipo) or larga == stretta or stretta.tipo == "verso_lungo":
        return False
    if "isotonia" in (larga.tipo, stretta.tipo):
        # Il numero degli accenti non è una misura.
        return False
    if (larga.tipo in TIPI_DOPPI) != (stretta.tipo in TIPI_DOPPI):
        # Un verso doppio di settenari non è un settenario: le misure dei
        # membri non sono misure del verso.
        return False
    if larga.tipo == "verso_lungo":
        return all(larga.ammette(m) for m in stretta.misure)
    return set(stretta.misure) < set(larga.misure)


def resistenze_tollerate(n_versi: int, regole) -> int | None:
    """Quanti versi resistenti un'ipotesi può lasciare a una più larga
    senza cederle il passo (regola H7): la quota della sezione reticolo
    sul numero dei versi, per difetto, e almeno il minimo. None senza la
    voce (regola P5: nessuna ipotesi cede)."""
    parametri = (((regole.dati.get("reticolo") or {}).get("ipotesi")) or {}).get("resistenze_tollerate")
    if parametri is None:
        return None
    return max(parametri["minimo"], math.floor(parametri["quota"] * n_versi + 1e-9))


def _cessioni(valutazioni: list[Valutazione], regole) -> list[Valutazione]:
    """Ogni valutazione con le ipotesi più larghe a cui cede il passo e
    quanti versi in più ciascuna spiega (regola H7)."""
    risultato = []
    for stretta in valutazioni:
        tollerate = resistenze_tollerate(stretta.n_versi, regole)
        cede = []
        if tollerate is not None and stretta.resistenze:
            resistenti = set(stretta.resistenze)
            for larga in valutazioni:
                if larga.fondatezza <= 0 or not _contiene(larga.ipotesi, stretta.ipotesi):
                    continue
                sostenuti_dalla_larga = {s.verso for s in larga.sostegni}
                accolti = len(resistenti & sostenuti_dalla_larga)
                # I versi che la larga perde (il verso lungo non riconduce
                # nessun verso): contano contro.
                persi = sum(1 for s in stretta.sostegni if s.verso not in sostenuti_dalla_larga)
                if accolti - persi > tollerate:
                    cede.append((larga.ipotesi, accolti - persi))
        if stretta.ipotesi.tipo == "isotonia" and (regole.dati.get("isotonia") or {}).get("cede_alle_misure"):
            # Isotonia (§C.7): il numero degli accenti «si sostituisce al
            # principio sillabico-ritmico» (MI p. 96) solo dove questo non
            # regge. Cede il passo a ogni ipotesi sulle misure (o sui versi
            # doppi e composti) sostenuta da almeno altrettanti versi.
            for larga in valutazioni:
                if larga.fondatezza <= 0 or larga.ipotesi.famiglia not in ("metrico-sillabica", "versi doppi e composti"):
                    continue
                if len(larga.sostegni) >= len(stretta.sostegni):
                    cede.append((larga.ipotesi, len(larga.sostegni) - len(stretta.sostegni)))
        risultato.append(replace(stretta, cede_a=tuple(cede)))
    return risultato


def _piu_larga_e_uguale(larga: Valutazione, stretta: Valutazione) -> bool:
    """Se `larga` ammette tutte le misure di `stretta` e qualcuna in più,
    ma è sostenuta dagli stessi versi nello stesso modo: allora non
    aggiunge nulla e resta fuori dalla graduatoria (un sonetto non è anche
    «anisosillabismo sull'endecasillabo»: nessun verso è di misura
    vicina)."""
    if not _contiene(larga.ipotesi, stretta.ipotesi):
        return False
    return {(s.verso, s.in_partenza) for s in larga.sostegni} == {(s.verso, s.in_partenza) for s in stretta.sostegni}


def graduatoria(reticoli: list[ReticoloDelVerso], regole, frequenze: RegoleMetriche) -> list[Valutazione]:
    """Tutte le ipotesi candidate, dalla più fondata alla meno fondata,
    tranne quelle più larghe di un'altra che non aggiungono nessun verso
    (vedi _piu_larga_e_uguale). A parità di fondatezza, prima quella che chiede meno scelte
    alternative, poi l'ordine dei tipi (dal più stretto al più largo). Poi
    l'ipotesi più larga a cui un'altra cede il passo sale subito sopra di
    lei (regola H7, vedi _cessioni)."""
    valutazioni = [valuta(i, reticoli, frequenze, regole) for i in candidate(reticoli, regole)]
    valutazioni = [v for v in valutazioni if not any(_piu_larga_e_uguale(v, altra) for altra in valutazioni)]
    valutazioni = _cessioni(valutazioni, regole)
    ordinate = sorted(
        valutazioni,
        key=lambda v: (
            -round(v.fondatezza, 9),
            v.scelte,
            _ORDINE_DEI_TIPI.index(v.ipotesi.tipo),
            v.ipotesi.misure,
            v.ipotesi.piede or "",
        ),
    )
    # Regola H7: l'ipotesi più larga a cui un'altra cede il passo sale
    # subito sopra di lei, e prende il suo posto; le altre restano
    # nell'ordine della fondatezza. «Contiene» è un ordine stretto: ogni
    # spostamento porta più in alto un'ipotesi più larga, e gli
    # spostamenti finiscono (il limite è solo una garanzia).
    for _ in range(len(ordinate) ** 2 + 1):
        da_spostare = None
        for i, v in enumerate(ordinate):
            larghe = {ipotesi for ipotesi, _ in v.cede_a}
            dopo = [j for j in range(i + 1, len(ordinate)) if ordinate[j].ipotesi in larghe]
            if dopo:
                da_spostare = (i, dopo[0])
                break
        if da_spostare is None:
            break
        i, j = da_spostare
        ordinate.insert(i, ordinate.pop(j))
    return ordinate
