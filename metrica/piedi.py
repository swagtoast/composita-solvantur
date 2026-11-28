"""Sequenze di piedi ritmici nella notazione ˘/´ di un verso.

Riferimenti bibliografici:
- Aldo Menichetti, Metrica italiana, Padova, Antenore, 1993, pp. 29-33, 47,
  132-134, 362, 367, 372;
- Paolo Giovannetti e Gianfranca Lavezzi, La metrica italiana contemporanea,
  Roma, Carocci, 2010, p. 244.

Individua le sequenze contigue (senza finestre sovrapposte) di cellule ritmiche
identiche o con sostituzioni ammesse (p. 134), ordinandole senza sopprimerne
alcuna secondo i criteri di Menichetti (p. 32): copertura dell'intero verso,
assenza di accenti esterni e di sostituzioni, anacrusi minima, minimo numero di
confini podici interni a parola e coincidenza lessicale (sdrucciole nel dattilo,
trisillabe tronche nell'anapesto).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SequenzaDiPiedi:
    """Una sequenza di piedi uguali, di seguito, in un verso.

    - piede, schema: il nome della cellula e i suoi simboli («anapesto»,
      «˘˘´»);
    - ripetizioni: quanti piedi;
    - inizio, fine: la prima e l'ultima posizione della sequenza, da 1;
    - tutto_il_verso: fuori dalla sequenza ci sono solo posizioni deboli
      (o senza simbolo), e prima meno posizioni di un piede;
    - anacrusi, clausola: quante posizioni prima e dopo la sequenza;
    - posizioni_incerte: quante posizioni senza simbolo la sequenza
      attraversa, leggendole come il piede le vuole;
    - confini_dentro_parola: quanti confini di piede (fra due piedi, e
      all'inizio e alla fine della sequenza se non sono i bordi del verso)
      cadono dentro una parola; None se le parole non sono note;
    - accenti_fuori: quante posizioni forti stanno fuori dalla sequenza,
      nell'anacrusi e dopo l'ultimo piede (ammesse su tutto il verso purché
      segnalate; Menichetti, Metrica italiana, 1993, pp. 131-136);
    - anacrusi_tonica, catalessi_tonica: se l'anacrusi, o il piede
      incompleto dopo l'ultimo, ha una posizione forte;
    - sostituzioni: i piedi della sequenza letti con una cellula
      sostitutiva (MI p. 134), come coppie (posto del piede da 1, nome
      della cellula);
    - parole_a_favore: quanti piedi della sequenza coincidono con una
      parola del tipo che il piede chiama (MI p. 32, terzo criterio: le
      sdrucciole nel dattilo, le trisillabe tronche nell'anapesto). Conta
      come indizio a favore a parità degli altri criteri, non come vincolo.
    """

    piede: str
    schema: str
    ripetizioni: int
    inizio: int
    fine: int
    tutto_il_verso: bool
    anacrusi: int
    clausola: int
    posizioni_incerte: int
    confini_dentro_parola: int | None
    accenti_fuori: int = 0
    anacrusi_tonica: bool = False
    catalessi_tonica: bool = False
    sostituzioni: tuple[tuple[int, str], ...] = ()
    schemi: tuple[str, ...] = ()
    parole_a_favore: int = 0

    def schemi_dei_piedi(self) -> tuple[str, ...]:
        """Lo schema di ogni piede della sequenza, sostituzioni comprese."""
        return self.schemi or (self.schema,) * self.ripetizioni


def cellule_ritmiche(regole) -> dict[str, str]:
    """L'inventario delle cellule, da regole/scansione.yaml, nell'ordine
    del file."""
    return dict(regole.dati["cellule_ritmiche"])


def _piede_qui(simboli, i: int, schema: str, accetta_incerte: bool) -> int | None:
    """Se il piede comincia alla posizione i (da 0), quante posizioni senza
    simbolo vi stanno; None se il piede non c'è."""
    if i + len(schema) > len(simboli):
        return None
    incerte = 0
    for simbolo, atteso in zip(simboli[i : i + len(schema)], schema):
        if simbolo is None:
            if not accetta_incerte:
                return None
            incerte += 1
        elif simbolo != atteso:
            return None
    if incerte == len(schema):
        # Un piede fatto solo di posizioni senza simbolo non dice nulla.
        return None
    return incerte


def _confini_dentro_parola(confini: list[int], parole_per_posizione) -> int | None:
    """Quanti confini cadono dentro una parola. Un confine c separa la
    posizione c - 1 dalla posizione c (da 0): è dentro una parola se
    l'ultima parola della prima è la prima parola della seconda."""
    if parole_per_posizione is None:
        return None
    return sum(1 for c in confini if parole_per_posizione[c - 1][1] == parole_per_posizione[c][0])


def _parola_del_piede(parole_per_posizione, a: int, lunghezza: int) -> int | None:
    """La parola che finisce con il piede (posizioni a .. a + lunghezza - 1,
    da 0) e lo occupa tutto: c'è nella prima posizione, è sola in quelle di
    mezzo, è la prima parola dell'ultima (dopo può venire una sinalefe) e
    non continua dopo. None altrimenti."""
    p = parole_per_posizione
    ultima = a + lunghezza - 1
    w = p[a][1]
    if any(p[k] != (w, w) for k in range(a + 1, ultima)) or p[ultima][0] != w:
        return None
    if ultima + 1 < len(p) and p[ultima + 1][0] == w:
        return None
    return w


def _parole_a_favore(simboli, piedi, inizio: int, parole_per_posizione, tipi: dict, forte: str) -> int:
    """Quanti piedi coincidono con una parola del tipo chiamato dal piede
    (MI p. 32): «l'andamento dattilico dovrebbe incrementare, nelle sedi
    previste, le sdrucciole, quello anapestico le trisillabe tronche».
    La sdrucciola ha l'accento sulla forte del dattilo e finisce col piede
    (può cominciare prima: «ànima», «malinconìa» no); la trisillaba tronca
    occupa da sola il piede, con l'accento sull'ultima («ritornò»)."""
    if parole_per_posizione is None:
        return 0
    conto = 0
    a = inizio
    for nome, lunghezza in piedi:
        tipo = tipi.get(nome)
        if tipo == "sdrucciola" and simboli[a] == forte and _parola_del_piede(parole_per_posizione, a, lunghezza) is not None:
            conto += 1
        elif (
            tipo == "trisillaba_tronca"
            and lunghezza == 3
            and simboli[a + 2] == forte
            and _parola_del_piede(parole_per_posizione, a, lunghezza) is not None
            and parole_per_posizione[a] == (parole_per_posizione[a][1],) * 2
            and (a == 0 or parole_per_posizione[a - 1][1] != parole_per_posizione[a][1])
        ):
            conto += 1
        a += lunghezza
    return conto


def _piedi_di_seguito(
    simboli, inizio: int, nome: str, schema: str, accetta_incerte: bool, ammesse, minimo_principali: int = 2
) -> tuple[list[tuple[str, int]], int]:
    """I piedi che si susseguono da `inizio`: il piede della sequenza o, dove
    manca, una cellula sostitutiva ammessa a quel posto (sezione
    piedi_ritmici, `sostituzioni`: MI p. 134, per l'anapesto di Pavese il
    peone IV a metà verso e il giambo al 2°, 3° o 4° posto). Restituisce
    le coppie (nome della cellula, lunghezza) e quante posizioni senza
    simbolo attraversano. Il piede della sequenza viene sempre prima della
    sostituzione; una sostituzione «interna» (a metà verso) non può essere
    l'ultimo piede; i piedi della sequenza devono essere almeno due e non
    meno delle sostituzioni, altrimenti la sequenza si ferma prima della
    prima sostituzione. Con le sostituzioni i piedi della sequenza devono
    essere almeno `minimo_principali`."""
    piedi: list[tuple[str, int, int]] = []
    fine = inizio
    usate: dict[str, int] = {}
    while True:
        qui = _piede_qui(simboli, fine, schema, accetta_incerte)
        if qui is not None:
            piedi.append((nome, len(schema), qui))
            fine += len(schema)
            continue
        if not piedi:
            break
        posto = len(piedi) + 1
        trovata = None
        for voce, cellula in ammesse:
            posti = voce.get("posti")
            if (posti == "interni" and posto == 1) or (posti != "interni" and posto not in posti):
                continue
            if usate.get(voce["piede"], 0) >= voce.get("massimo", 1):
                continue
            q = _piede_qui(simboli, fine, cellula, accetta_incerte)
            if q is not None:
                trovata = (voce["piede"], cellula, q)
                break
        if trovata is None:
            break
        sostituto, cellula, q = trovata
        piedi.append((sostituto, len(cellula), q))
        usate[sostituto] = usate.get(sostituto, 0) + 1
        fine += len(cellula)
    interne = {voce["piede"] for voce, _ in ammesse if voce.get("posti") == "interni"}
    while piedi and piedi[-1][0] != nome and piedi[-1][0] in interne:
        piedi.pop()
    principali = sum(1 for p, _, _ in piedi if p == nome)
    if principali < len(piedi) and (principali < minimo_principali or principali < len(piedi) - principali):
        primo = next(k for k, (p, _, _) in enumerate(piedi) if p != nome)
        piedi = piedi[:primo]
    return [(p, l) for p, l, _ in piedi], sum(q for _, _, q in piedi)


def sequenze_di_piedi(simboli, regole, parole_per_posizione=None) -> tuple[SequenzaDiPiedi, ...]:
    """Tutte le sequenze di piedi uguali della notazione di un verso,
    nell'ordine dichiarato in regole/scansione.yaml.

    `simboli` è la notazione di metrica/accento.py (None dove manca il
    simbolo); `parole_per_posizione`, se c'è, è il secondo risultato di
    accento_e_parole e serve a contare i confini dentro le parole.

    Per ogni cellula e per ogni posizione di partenza si conta quante volte
    il piede si ripete di seguito. Una sequenza si registra solo dal suo
    primo piede (se lo stesso piede c'è anche subito prima, la sequenza
    comincia là): così nessuna sequenza è contata due volte, a pezzi o in
    finestre sovrapposte.
    """
    parametri = regole.dati.get("piedi_ritmici")
    if parametri is None:
        # Regola P5: senza la sua sezione la regola provvisoria non vale, e
        # il programma torna a com'era prima, senza piedi.
        return ()
    debole = regole.dati["notazione"]["debole"]
    forte = regole.dati["notazione"]["forte"]
    n = len(simboli)
    trovate: list[SequenzaDiPiedi] = []
    cellule = cellule_ritmiche(regole)
    fuori = parametri.get("anacrusi_e_catalessi")
    sostituzioni = parametri.get("sostituzioni") or {}
    for nome, schema in cellule.items():
        lunghezza = len(schema)
        accetta_incerte = parametri["posizioni_incerte_nei_piedi"] and nome not in parametri[
            "piedi_solo_con_accenti_noti"
        ]
        voci = sostituzioni.get(nome) if isinstance(sostituzioni.get(nome), list) else []
        ammesse = [(voce, cellule[voce["piede"]]) for voce in voci if voce.get("piede") in cellule]
        for inizio in range(n):
            if inizio >= lunghezza and _piede_qui(simboli, inizio - lunghezza, schema, accetta_incerte) is not None:
                continue
            piedi, incerte = _piedi_di_seguito(
                simboli, inizio, nome, schema, accetta_incerte, ammesse, sostituzioni.get("piedi_minimi", 2)
            )
            if not piedi:
                continue
            ripetizioni = len(piedi)
            fine = inizio + sum(lunghezza_piede for _, lunghezza_piede in piedi)
            sostituiti = tuple((k + 1, p) for k, (p, _) in enumerate(piedi) if p != nome)
            prima, dopo = simboli[:inizio], simboli[fine:]
            forti_prima = sum(1 for s in prima if s == forte)
            forti_dopo = sum(1 for s in dopo if s == forte)
            if fuori:
                # Anacrusi e catalessi ammesse anche con accento, purché non più
                # lunghe del piede che si ripete (Menichetti, Metrica italiana,
                # 1993, pp. 131-136); le deboli dopo l'ultimo piede senza accento
                # costituiscono la clausola.
                anacrusi_ammessa = inizio <= lunghezza and (forti_prima == 0 or fuori.get("accenti_ammessi"))
                coda_ammessa = forti_dopo == 0 or (fuori.get("accenti_ammessi") and len(dopo) <= lunghezza)
                tutto_il_verso = anacrusi_ammessa and coda_ammessa
            else:
                fuori_deboli = forti_prima == 0 and forti_dopo == 0
                anacrusi_ammessa = inizio < lunghezza or not parametri["anacrusi_minore_di_un_piede"]
                tutto_il_verso = fuori_deboli and anacrusi_ammessa
            if forte in schema and debole not in schema:
                minimo = parametri["ripetizioni_minime_spondeo"]
            elif tutto_il_verso:
                minimo = parametri["ripetizioni_minime_tutto_il_verso"]
            else:
                minimo = parametri["ripetizioni_minime"]
            if ripetizioni < minimo:
                continue
            confini = [inizio]
            for _, lunghezza_piede in piedi:
                confini.append(confini[-1] + lunghezza_piede)
            confini = [c for c in confini if 0 < c < n]
            trovate.append(
                SequenzaDiPiedi(
                    piede=nome,
                    schema=schema,
                    ripetizioni=ripetizioni,
                    inizio=inizio + 1,
                    fine=fine,
                    tutto_il_verso=tutto_il_verso,
                    anacrusi=inizio,
                    clausola=n - fine,
                    posizioni_incerte=incerte,
                    confini_dentro_parola=_confini_dentro_parola(confini, parole_per_posizione),
                    accenti_fuori=forti_prima + forti_dopo if tutto_il_verso else 0,
                    anacrusi_tonica=tutto_il_verso and forti_prima > 0,
                    catalessi_tonica=tutto_il_verso and forti_dopo > 0,
                    sostituzioni=sostituiti,
                    schemi=tuple(cellule[p] for p, _ in piedi) if sostituiti else (),
                    parole_a_favore=_parole_a_favore(
                        simboli, piedi, inizio, parole_per_posizione, parametri.get("parole_a_favore") or {}, forte
                    ),
                )
            )

    ordine_cellule = list(cellule_ritmiche(regole))
    criteri = {
        "tutto_il_verso": lambda s: not s.tutto_il_verso,
        "anacrusi": lambda s: s.anacrusi,
        "confini_dentro_parola": lambda s: s.confini_dentro_parola or 0,
        "accenti_fuori": lambda s: s.accenti_fuori,
        "sostituzioni": lambda s: len(s.sostituzioni),
        "parole_a_favore": lambda s: -s.parole_a_favore,
    }
    chiave_dichiarata = [criteri[c] for c in parametri["ordine"]]
    return tuple(
        sorted(
            trovate,
            key=lambda s: (
                *(c(s) for c in chiave_dichiarata),
                -s.ripetizioni,
                s.inizio,
                ordine_cellule.index(s.piede),
            ),
        )
    )


def in_piedi(simboli, sequenza: SequenzaDiPiedi) -> str:
    """La notazione del verso divisa nei piedi della sequenza; le posizioni
    fuori dalla sequenza fra parentesi quadre: «[˘] ˘´˘ ˘´˘ ˘´˘ ˘´˘»."""
    testo = ["?" if s is None else s for s in simboli]
    parti = []
    if sequenza.inizio > 1:
        parti.append("[" + "".join(testo[: sequenza.inizio - 1]) + "]")
    a = sequenza.inizio - 1
    for schema in sequenza.schemi_dei_piedi():
        parti.append("".join(testo[a : a + len(schema)]))
        a += len(schema)
    if sequenza.fine < len(testo):
        parti.append("[" + "".join(testo[sequenza.fine :]) + "]")
    return " ".join(parti)


def descrivi(sequenza: SequenzaDiPiedi) -> str:
    """Una riga breve: «anapesto ×4, tutto il verso», «dattilo ×3,
    posizioni 3-11», «spondeo, posizioni 4-5»."""
    nome = sequenza.piede if sequenza.ripetizioni == 1 else f"{sequenza.piede} ×{sequenza.ripetizioni}"
    parti = [nome]
    if sequenza.tutto_il_verso:
        parti.append("tutto il verso")
        if sequenza.anacrusi:
            parti.append(f"anacrusi {sequenza.anacrusi}" + (" con accento" if sequenza.anacrusi_tonica else ""))
        if sequenza.catalessi_tonica:
            parti.append(f"catalessi con accento ({sequenza.clausola})")
    else:
        parti.append(f"posizioni {sequenza.inizio}-{sequenza.fine}")
    for posto, piede in sequenza.sostituzioni:
        parti.append(f"{piede} al {posto}° posto")
    if sequenza.posizioni_incerte:
        parti.append(f"{sequenza.posizioni_incerte} senza simbolo")
    if sequenza.parole_a_favore:
        parola = {"dattilo": "sdrucciol", "anapesto": "trisillab"}.get(sequenza.piede)
        if parola == "sdrucciol":
            parti.append(f"{sequenza.parole_a_favore} sdrucciol{'a' if sequenza.parole_a_favore == 1 else 'e'} nei piedi")
        elif parola == "trisillab":
            parti.append(f"{sequenza.parole_a_favore} trisillab{'a' if sequenza.parole_a_favore == 1 else 'e'} tronc{'a' if sequenza.parole_a_favore == 1 else 'he'} nei piedi")
    return ", ".join(parti)


def in_dati(simboli, sequenza: SequenzaDiPiedi) -> dict:
    """La sequenza come dizionario, per il file di scandisci."""
    return {
        "piede": sequenza.piede,
        "schema": sequenza.schema,
        "ripetizioni": sequenza.ripetizioni,
        "inizio": sequenza.inizio,
        "fine": sequenza.fine,
        "tutto_il_verso": sequenza.tutto_il_verso,
        "anacrusi": sequenza.anacrusi,
        "clausola": sequenza.clausola,
        "posizioni_incerte": sequenza.posizioni_incerte,
        "confini_dentro_parola": sequenza.confini_dentro_parola,
        "accenti_fuori": sequenza.accenti_fuori,
        "anacrusi_tonica": sequenza.anacrusi_tonica,
        "catalessi_tonica": sequenza.catalessi_tonica,
        "sostituzioni": [{"posto": posto, "piede": piede} for posto, piede in sequenza.sostituzioni],
        "parole_a_favore": sequenza.parole_a_favore,
        "in_piedi": in_piedi(simboli, sequenza),
    }
