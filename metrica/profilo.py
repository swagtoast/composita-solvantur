"""Profilo accentuale di una lettura, gradi dell'ictus e ordinamento delle letture.

Riferimenti bibliografici:
- Aldo Menichetti, Metrica italiana, Padova, Antenore, 1993, cap. 5,
  pp. 304, 345, 369, 379, 382, 394-440;
- Paolo Giovannetti e Gianfranca Lavezzi, La metrica italiana contemporanea,
  Roma, Carocci, 2010, pp. 226, 229.

Quando un verso ammette più letture conformi a un'ipotesi metrica, il modulo
privilegia gli schemi accentuali abituali della tradizione («prima di
rassegnarsi a adottare un profilo anomalo» verificare se la lingua consenta
«andamenti più conformi ai modelli ritmici abituali», Menichetti, 1993, p. 407),
distinguendo profili `canonici` (es. 4ª e/o 6ª + 10ª nell'endecasillabo,
p. 394), `distorti` («versi di 11» di 5ª, 3ª-8ª, 2ª-7ª, 2ª-8ª: pp. 396,
412-414) e `anomali`, e ordinando a parità per numero minimo di scelte,
dieresi su latinismi (p. 304), catene trivocaliche (p. 345), grado di costo
della dialefe (pp. 347-356) e assenza di contraccenti rilevanti (pp. 403-406).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from metrica.reticolo import Lettura, ReticoloDelVerso

CANONICO = "canonico"
DISTORTO = "distorto"
ANOMALO = "anomalo"
_RANGO = {CANONICO: 0, DISTORTO: 1, None: 1, ANOMALO: 2}


@dataclass(frozen=True)
class ClasseDelProfilo:
    """La classe del profilo di una lettura e il modello che la dà (le
    sedi del modello, senza l'ultimo accento; None per l'anomalo)."""

    classe: str
    modello: tuple[int, ...] | None


def sezione(regole) -> dict | None:
    """La sezione profilo_accentuale, o None (regola P5)."""
    if regole is None:
        return None
    return regole.dati.get("profilo_accentuale")


def _modelli(regole, misura: int | None) -> dict | None:
    parametri = sezione(regole)
    if parametri is None or misura is None:
        return None
    modelli = parametri.get("modelli") or {}
    return modelli.get(misura) or modelli.get(str(misura))


def sedi_forti(lettura: Lettura, regole) -> frozenset[int]:
    """Le sedi (contate da 1) che possono portare un accento: quelle con
    l'accento di parola e quelle senza simbolo (accento opzionale, parola
    promovibile: Menichetti, p. 369). Non le sedi deboli."""
    debole = regole.dati["notazione"]["debole"]
    return frozenset(i + 1 for i, s in enumerate(lettura.simboli) if s != debole)


def classe_del_profilo(lettura: Lettura, regole) -> ClasseDelProfilo | None:
    """La classe del profilo della lettura secondo i modelli della sua
    misura; None senza la sezione o per una misura senza modelli."""
    modelli = _modelli(regole, lettura.misura)
    if modelli is None:
        return None
    forti = sedi_forti(lettura, regole)
    for nome, chiave in ((CANONICO, "canonici"), (DISTORTO, "distorti")):
        for modello in modelli.get(chiave) or []:
            if set(modello) <= forti:
                return ClasseDelProfilo(nome, tuple(modello))
    return ClasseDelProfilo(ANOMALO, None)


def _sedi(sedi) -> str:
    nomi = [f"{s}ª" for s in sedi]
    if len(nomi) == 1:
        return nomi[0]
    return f"{' '.join(nomi[:-1])} e {nomi[-1]}"


def descrivi_profilo(lettura: Lettura, regole) -> str | None:
    """«canonico, a maiore (6ª)», «distorto, di 5ª», «anomalo» (regola
    R5); None se la lettura non ha classe. Per l'endecasillabo, a maiore
    se l'appoggio è in 6ª e non in 4ª, a minore se è in 4ª e non in 6ª;
    con tutte e due le sedi il programma non sa quale prevalga (MI pp.
    398-400) e le nomina entrambe."""
    classe = classe_del_profilo(lettura, regole)
    if classe is None:
        return None
    if classe.classe == ANOMALO:
        return ANOMALO
    if lettura.misura == 11 and classe.classe == CANONICO:
        forti = sedi_forti(lettura, regole)
        if 6 in forti and 4 not in forti:
            return "canonico, a maiore (6ª)"
        if 4 in forti and 6 not in forti:
            return "canonico, a minore (4ª)"
        return "canonico, di 4ª e 6ª"
    if not classe.modello:
        return classe.classe
    return f"{classe.classe}, di {_sedi(classe.modello)}"


def _tipo_risolto(tipo: str) -> str:
    """Il tipo della giuntura con l'accento opzionale letto come tonico
    («v v?» → «v v́»): un monosillabo della «regoletta» può portare
    l'accento richiesto dal verso (Menichetti, p. 369)."""
    return unicodedata.normalize("NFC", tipo.replace("v?", "v́"))


def _costo_delle_dialefi(reticolo: ReticoloDelVerso, lettura: Lettura, regole) -> tuple[int, int]:
    """La somma dei gradi delle giunture lette con la dialefe (più alto il
    grado, più è di rigore la sinalefe: sezione costi_di_giuntura) e la
    somma dei pesi dei loro fattori."""
    gradi = {
        unicodedata.normalize("NFC", k): v
        for k, v in ((regole.dati.get("costi_di_giuntura") or {}).get("gradi") or {}).items()
    }
    totale_gradi = 0
    totale_fattori = 0
    for b in lettura.scelte:
        g = reticolo.scansione.bivi[b].giuntura
        if g is None:
            continue
        grado = g.costo if g.costo is not None else gradi.get(_tipo_risolto(g.tipo))
        totale_gradi += grado or 0
        totale_fattori += sum(peso for _, peso in g.fattori)
    return totale_gradi, totale_fattori


def _contro_la_catena(reticolo: ReticoloDelVerso, lettura: Lettura, regole) -> int:
    """Quante catene di tre vocali con un monosillabo tonico o
    promovibile in mezzo la lettura divide dopo il monosillabo e non
    prima («speranza ha˅ il» invece di «speranza˅ ha^ il»: caso 27 della
    griglia, Menichetti p. 345)."""
    if (sezione(regole) or {}).get("catena_con_monosillabo_tonico") != "dialefe_prima":
        return 0
    per_catena: dict[int, list[int]] = {}
    for k, b in enumerate(reticolo.scansione.bivi):
        if b.giuntura is not None and b.giuntura.catena is not None:
            per_catena.setdefault(b.giuntura.catena, []).append(k)
    scelte = set(lettura.scelte)
    contro = 0
    for indici in per_catena.values():
        if len(indici) != 2:
            continue
        prima, dopo = indici
        mezzo = reticolo.scansione.bivi[prima].giuntura.tipo.split(" ")[-1]
        if _tipo_risolto(mezzo) != unicodedata.normalize("NFC", "v́"):
            continue
        if dopo in scelte and prima not in scelte:
            contro += 1
    return contro


def _dieresi_latine(reticolo: ReticoloDelVerso, lettura: Lettura, regole) -> int:
    """Quante dieresi di latinismi la lettura sceglie (Menichetti, Metrica
    italiana, 1993, p. 304: la dieresi del latinismo di Tipo B prevale sulla
    dialefe). I latinismi sono le parole e i suffissi della voce
    `latinismi_dieresi_prima_della_dialefe` (sezione `nessi_vocalici`)."""
    voce = (regole.dati.get("nessi_vocalici") or {}).get("latinismi_dieresi_prima_della_dialefe")
    if not voce:
        return 0
    parole = set(voce.get("parole") or [])
    suffissi = tuple(voce.get("suffissi") or [])
    conta = 0
    for b in lettura.scelte:
        bivio = reticolo.scansione.bivi[b]
        if bivio.giuntura is not None or bivio.tipo != "sineresi_dieresi" or not bivio.parole:
            continue
        radice = bivio.parole[0].lower().replace("’", "'").rsplit("'", 1)[-1]
        parola = "".join(c for c in unicodedata.normalize("NFD", radice) if c.isalpha())
        if parola in parole or parola.endswith(suffissi):
            conta += 1
    return conta


def costo_del_bivio(reticolo: ReticoloDelVerso, indice_bivio: int, regole) -> int:
    """Costo linguistico graduato (1..6) del singolo bivio alternativo scelto,
    sulla scala unificata di giunture interverbali e nessi intraverbali
    (Menichetti, Metrica italiana, 1993, capp. 3-4, pp. 189-358)."""
    if regole is None:
        return 1
    bivio = reticolo.scansione.bivi[indice_bivio]
    if bivio.giuntura is not None:
        g = bivio.giuntura
        if bivio.letture == ("dialefe", "sinalefe"):
            return 3  # sinalefe dopo interiezione in -h o davanti a lettera puntata (MI p. 354)
        costi_g = regole.dati.get("costi_di_giuntura")
        if costi_g is None:
            return 1
        if g.tipo == "i grafica":
            return 4  # «gli˅ uomini» (MI pp. 316-317)
        gradi_g = {
            unicodedata.normalize("NFC", k): v
            for k, v in (costi_g.get("gradi") or {}).items()
        }
        base = g.costo if g.costo is not None else gradi_g.get(_tipo_risolto(g.tipo), 4)
        aggiustamento = sum(peso for _, peso in g.fattori)
        return max(1, min(6, base + aggiustamento))

    costi_n = regole.dati.get("costi_dei_nessi")
    if costi_n is None:
        return 1
    gradi_n = costi_n.get("gradi") or {}
    motivo = bivio.motivo or ""
    if bivio.letture == ("iato", "sineresi"):
        return int(gradi_n.get("sineresi_protonica", 2))
    if bivio.letture == ("sineresi", "iato"):
        return int(gradi_n.get("iato_oscillante_vocali_forti", 2))
    if bivio.letture == ("iato", "dittongo"):
        if "artificialmente sineretica" in motivo:
            return int(gradi_n.get("trittongo_sineretico", 4))
        return int(gradi_n.get("chiusura_su_iato", 3))
    if bivio.letture == ("dittongo", "iato"):
        if "infrazione del decalogo" in motivo:
            return int(gradi_n.get("infrazione_decalogo", 6))
        if "in fine di verso il nesso" in motivo:
            return int(gradi_n.get("dieresi_in_fine_di_verso", 1))
        parola_grezza = (bivio.parole[0] if bivio.parole else "").lower()
        radice_grezza = parola_grezza.replace("’", "'").rsplit("'", 1)[-1]
        parola_norm = "".join(c for c in unicodedata.normalize("NFD", radice_grezza) if c.isalpha())
        nessi = regole.dati.get("nessi_vocalici") or {}
        voce_lat = nessi.get("latinismi_dieresi_prima_della_dialefe") or {}
        parole_lat = set(voce_lat.get("parole") or ()) | set(
            (nessi.get("decalogo") or {}).get("latinismi_con_iato") or ()
        )
        suffissi_lat = tuple(voce_lat.get("suffissi") or ())
        if parola_norm in parole_lat or (suffissi_lat and parola_norm.endswith(suffissi_lat)):
            return int(gradi_n.get("dieresi_latinismo", 1))
        eccezioni_postbembesche = set(costi_n.get("parole_dieresi_di_eccezione") or ())
        if parola_norm in eccezioni_postbembesche or radice_grezza in eccezioni_postbembesche:
            return int(gradi_n.get("dieresi_di_eccezione", 5))
        return int(gradi_n.get("dieresi_sfavorita", 4))
    return 1


def costo_della_lettura(reticolo: ReticoloDelVerso, lettura: Lettura, regole) -> int:
    """Costo linguistico complessivo della lettura alternativa, dato dalla
    somma dei costi graduati dei bivi scelti più la penalità per l'eventuale
    rottura della catena trivocalica dopo monosillabo tonico (Menichetti,
    Metrica italiana, 1993, p. 345, caso 27)."""
    if not lettura.scelte:
        return 0
    return sum(costo_del_bivio(reticolo, b, regole) for b in lettura.scelte) + 2 * _contro_la_catena(
        reticolo, lettura, regole
    )


def _contraccenti(lettura: Lettura, regole) -> int:
    """I contraccenti della lettura nelle sedi più rilevanti della sua
    misura (accento di parola su tutte e due le sedi), senza quelli
    attutiti da una sinalefe sulla seconda sede (Menichetti, pp. 382, 404,
    406)."""
    modelli = _modelli(regole, lettura.misura) or {}
    forte = regole.dati["notazione"]["forte"]
    conta = 0
    for a, b in modelli.get("contraccenti") or []:
        if b > len(lettura.simboli):
            continue
        if lettura.simboli[a - 1] == forte and lettura.simboli[b - 1] == forte:
            prima, ultima = lettura.parole[b - 1] if b - 1 < len(lettura.parole) else (0, 0)
            if prima == ultima:
                conta += 1
    return conta


def _non_preferito(lettura: Lettura, regole) -> int:
    """1 se la lettura non ha, con accenti di parola sicuri, nessuno dei
    modelli «più comuni» della misura (p. 428); 0 se ne ha uno o se la
    misura non ne dichiara."""
    preferiti = (_modelli(regole, lettura.misura) or {}).get("preferiti")
    if not preferiti:
        return 0
    forte = regole.dati["notazione"]["forte"]
    sicure = {i + 1 for i, s in enumerate(lettura.simboli) if s == forte}
    return 0 if any(set(m) <= sicure for m in preferiti) else 1


def rango(lettura: Lettura, regole) -> int:
    """Il rango della classe del profilo: 0 canonico, 1 distorto o senza
    classe, 2 anomalo."""
    classe = classe_del_profilo(lettura, regole)
    return _RANGO[classe.classe if classe else None]


def migliori(reticolo: ReticoloDelVerso, indici: list[int], regole) -> list[int]:
    """Fra le letture `indici` del reticolo, quelle con la classe di profilo
    accentuale migliore e, a parità di classe, con il costo linguistico
    minimo sulla scala unificata (o con meno scelte se `costi_dei_nessi` non
    è presente), ordinate per preferenza prosodica e ritmica (Menichetti,
    Metrica italiana, 1993, pp. 304, 345, 394-440). Senza la sezione
    `profilo_accentuale`: le letture con meno scelte nell'ordine dei bivi."""
    if not indici:
        return []
    letture = reticolo.letture
    if sezione(regole) is None:
        minimo = min(len(letture[k].scelte) for k in indici)
        return [k for k in indici if len(letture[k].scelte) == minimo]

    if regole.dati.get("costi_dei_nessi") is not None:
        primi = min(
            (rango(letture[k], regole), costo_della_lettura(reticolo, letture[k], regole))
            for k in indici
        )
        gruppo = [
            k
            for k in indici
            if (rango(letture[k], regole), costo_della_lettura(reticolo, letture[k], regole)) == primi
        ]
        return sorted(
            gruppo,
            key=lambda k: (
                len(letture[k].scelte),
                -_dieresi_latine(reticolo, letture[k], regole),
                _contro_la_catena(reticolo, letture[k], regole),
                _contraccenti(letture[k], regole),
                _non_preferito(letture[k], regole),
                k,
            ),
        )

    primi = min((rango(letture[k], regole), len(letture[k].scelte)) for k in indici)
    gruppo = [k for k in indici if (rango(letture[k], regole), len(letture[k].scelte)) == primi]

    def dieresi(k: int) -> frozenset[int]:
        return frozenset(b for b in letture[k].scelte if reticolo.scansione.bivi[b].giuntura is None)

    costi = {k: _costo_delle_dialefi(reticolo, letture[k], regole) for k in gruppo}
    posto_del_costo = {}
    for k in gruppo:
        stessi = sorted({costi[j] for j in gruppo if dieresi(j) == dieresi(k)})
        posto_del_costo[k] = stessi.index(costi[k])

    def chiave(k: int):
        lettura = letture[k]
        return (
            -_dieresi_latine(reticolo, lettura, regole),
            _contro_la_catena(reticolo, lettura, regole),
            posto_del_costo[k],
            _contraccenti(lettura, regole),
            _non_preferito(lettura, regole),
            k,
        )

    return sorted(gruppo, key=chiave)


# Gradi dell'ictus (Menichetti, Metrica italiana, 1993, pp. 369, 395, 397,
# 399-400, 404, 407).
PORTANTE = "portante"
PIENO = "pieno"
SUBORDINATO = "subordinato"
ATONO = "atono"


def gradi_dell_ictus(lettura: Lettura, regole) -> tuple[str | None, ...] | None:
    """Il grado dell'ictus in ogni posizione della lettura (sezione
    gradi_dell_ictus; None senza, regola P5):
    - portante: l'ultimo accento del verso e le sedi del modello (o dei
      modelli, per l'endecasillabo di 4ª e 6ª) che danno il profilo
      canonico o distorto (MI pp. 394-395). Una sede portante senza
      simbolo è un accento opzionale che prende l'ictus: «fu» in 6ª
      nell'*Infinito* (pp. 399-400, 407), ictus e non accento di parola;
    - pieno: gli altri accenti di parola (p. 397);
    - subordinato: le sedi senza simbolo fuori dal modello, accenti
      opzionali che il verso può lasciare cadere (pp. 369, 404);
    - atono: le sedi deboli.
    Il grado è None se la sede non ha simbolo e la misura non ha modelli."""
    if regole is None or regole.dati.get("gradi_dell_ictus") is None:
        return None
    debole = regole.dati["notazione"]["debole"]
    forte = regole.dati["notazione"]["forte"]
    portanti: set[int] = set()
    forti = [i + 1 for i, s in enumerate(lettura.simboli) if s == forte]
    if lettura.misura is not None and forti:
        portanti.add(forti[-1])
    classe = classe_del_profilo(lettura, regole)
    if classe is not None and classe.modello:
        tutte = sedi_forti(lettura, regole)
        chiave = "canonici" if classe.classe == CANONICO else "distorti"
        for modello in _modelli(regole, lettura.misura).get(chiave) or []:
            if set(modello) <= tutte:
                portanti.update(modello)
    gradi: list[str | None] = []
    for sede, s in enumerate(lettura.simboli, start=1):
        if s == debole:
            gradi.append(ATONO)
        elif sede in portanti:
            gradi.append(PORTANTE)
        elif s == forte:
            gradi.append(PIENO)
        else:
            gradi.append(SUBORDINATO if classe is not None else None)
    return tuple(gradi)


def descrivi_gradi(lettura: Lettura, regole, parole: list[str] | None = None) -> str | None:
    """«portanti 6ª («fu», ictus su accento opzionale) e 10ª; pieni 1ª, 3ª
    e 8ª; subordinati —». None senza la sezione."""
    gradi = gradi_dell_ictus(lettura, regole)
    if gradi is None:
        return None
    forte = regole.dati["notazione"]["forte"]
    parti = []
    for grado, nome in ((PORTANTE, "portanti"), (PIENO, "pieni"), (SUBORDINATO, "subordinati")):
        sedi = []
        for sede, g in enumerate(gradi, start=1):
            if g != grado:
                continue
            testo = f"{sede}ª"
            if grado == PORTANTE and lettura.simboli[sede - 1] != forte:
                parola = ""
                if parole is not None and sede - 1 < len(lettura.parole):
                    parola = f"«{parole[lettura.parole[sede - 1][-1]]}», "
                testo += f" ({parola}ictus su accento opzionale)"
            sedi.append(testo)
        if sedi:
            parti.append(f"{nome} {_sedi_in_testo(sedi)}")
    return "; ".join(parti) if parti else None


def _sedi_in_testo(sedi: list[str]) -> str:
    if len(sedi) == 1:
        return sedi[0]
    return f"{', '.join(sedi[:-1])} e {sedi[-1]}"
