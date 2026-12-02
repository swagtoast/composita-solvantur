"""Le somme per gruppo dello studio del corpus (dal 2026-11-04).

Si calcolano **solo** dalla tabella verso per verso e da quella per
componimento (metrica/studio_corpus.py): così i grafici, le tabelle
scaricate e le somme danno sempre gli stessi numeri, e chi ha il CSV può
rifare ogni conto. Le righe possono venire dal JSON dell'analisi o dal CSV
riletto (metrica/studio_corpus.da_csv): qui si normalizzano.

Tre regole di calcolo (istruzioni del 2026-11-04, §2.2):

1. Conta la lettura scelta dal reticolo; per le voci che dipendono dalla
   misura e dalla classe del profilo si calcola anche la **forbice**: il
   valore più basso e più alto che si avrebbe scegliendo, verso per verso,
   un'altra lettura ammessa (colonna «letture possibili»). Le alternative
   non si dividono a metà.
2. **Peso**: ogni verso conta uno (default); a scelta ogni componimento
   conta uno (media delle quote dei componimenti). Ogni riga riporta anche
   il valore con l'altro peso e segnala quando i due divergono.
3. La **fondatezza** non si somma e non si fa la media: delle ipotesi si
   contano solo le categorie.

Il filtro «solo versi sicuri» tiene i versi con affidabilità «sicuro». Ogni
riga riporta i denominatori: versi, versi sicuri, componimenti.

Autore, anno, intervallo di anni e sezione servono solo a sommare: le
ipotesi restano quelle calcolate dentro ogni componimento e ogni raccolta.

Solo libreria standard: gira anche nella pagina HTML.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from metrica.studio_corpus import SICURO

RAGGRUPPAMENTI = ("componimento", "raccolta", "sezione", "autore", "anno", "intervallo di anni", "tutto il corpus")

# Soglie descrittive per le tabelle riepilogative di corpus:
# - misure tradizionali: dal bisillabo all'endecasillabo (Menichetti, MI, cap. 2);
MISURE_TRADIZIONALI = frozenset(range(2, 12))
# - versi lunghi: oltre l'endecasillabo, come l'ipotesi del verso lungo
#   (regole/scansione.yaml, reticolo.ipotesi.verso_lungo.oltre);
OLTRE_PER_I_LUNGHI = 11
# - i due pesi «divergono molto» quando la differenza supera 10 punti.
SOGLIA_DIVERGENZA = 0.10

SENZA_ANNO = "senza anno"
SENZA_SEZIONE = "senza sezione"

_INTERI = ("n", "anno", "strofa", "verso", "posizioni effettive", "misura in numero",
           "posizioni di partenza", "misura di partenza in numero", "contraccenti",
           "sinalefi", "dialefi toniche", "dialefi atone", "dieresi", "sineresi", "numero di letture",
           "posizione del componimento nella raccolta")


def _intero(valore):
    if valore is None or valore == "":
        return None
    if isinstance(valore, int):
        return valore
    try:
        return int(str(valore).replace(",", "."))
    except ValueError:
        return None


def _lista(valore) -> list:
    if valore is None or valore == "":
        return []
    if isinstance(valore, (list, tuple)):
        return list(valore)
    return str(valore).split(", ")


def normalizza(riga: dict) -> dict:
    """Una riga della tabella verso per verso con i tipi giusti, che venga
    dal JSON o dal CSV."""
    r = dict(riga)
    for c in _INTERI:
        if c in r:
            r[c] = _intero(r[c])
    r["ictus"] = [int(x) for x in _lista(r.get("ictus"))]
    if "ictus di partenza" in r:
        r["ictus di partenza"] = [int(x) for x in _lista(r.get("ictus di partenza"))]
    r["misure possibili"] = [int(x) for x in _lista(r.get("misure possibili"))]
    r["letture possibili"] = _lista(r.get("letture possibili"))
    r["parole in sospeso"] = _lista(r.get("parole in sospeso"))
    for c in ("sezione", "redazione", "piedi", "anacrusi", "catalessi", "classe del profilo", "tipo di endecasillabo",
              "clausola stimata", "membri del verso doppio"):
        r[c] = r.get(c) or ""
    return r


def _coppie_possibili(riga) -> list[tuple[int, str]]:
    """(misura, classe) di ogni lettura possibile; la classe è vuota per le
    misure senza modelli."""
    coppie = []
    for voce in riga["letture possibili"]:
        parti = voce.split(" ", 1)
        try:
            coppie.append((int(parti[0]), parti[1] if len(parti) > 1 else ""))
        except ValueError:
            continue
    if not coppie and riga["misura in numero"] is not None:
        coppie.append((riga["misura in numero"], riga["classe del profilo"]))
    return coppie


# --- Le voci --------------------------------------------------------------


@dataclass(frozen=True)
class Voce:
    """Una voce da sommare.

    - famiglia, nome: come compare nelle tabelle e nei grafici;
    - conta: per un verso, il valore nella lettura scelta (vero/falso per
      le quote, un numero per le voci «ogni 100 versi»);
    - dentro: quali versi fanno il denominatore (None = tutti);
    - possibili: i valori che il verso avrebbe con le letture possibili
      (per la forbice); None se la voce non ha forbice;
    - ogni_cento: la voce è un conteggio ogni 100 versi, non una quota.
    """

    famiglia: str
    nome: str
    conta: Callable
    dentro: Callable | None = None
    possibili: Callable | None = None
    ogni_cento: bool = False


def _per_misura(test: Callable[[int], bool]):
    """Conta e possibili per una voce che dipende solo dalla misura."""

    def conta(r):
        return r["misura in numero"] is not None and test(r["misura in numero"])

    def possibili(r):
        misure = [m for m, _ in _coppie_possibili(r)] or [None]
        return {m is not None and test(m) for m in misure}

    return conta, possibili


def _classe_dell_endecasillabo(classe: str):
    def conta(r):
        return r["classe del profilo"] == classe

    def possibili(r):
        classi = {c for m, c in _coppie_possibili(r) if m == 11} or {r["classe del profilo"]}
        return {c == classe for c in classi}

    return conta, possibili


def _e_endecasillabo(r):
    return r["misura in numero"] == 11


def _valutabile(r):
    return r["misura in numero"] is not None


def voci(righe: list[dict]) -> list[Voce]:
    """Tutte le voci da sommare, con quelle che dipendono dai dati (le
    misure, i tipi di endecasillabo, i piedi presenti nel corpus) in un
    ordine stabile."""
    elenco: list[Voce] = []
    misure = sorted({r["misura in numero"] for r in righe if r["misura in numero"] is not None})
    for m in misure:
        nome = next(r["misura"] for r in righe if r["misura in numero"] == m)
        conta, possibili = _per_misura(lambda x, m=m: x == m)
        elenco.append(Voce("misure", nome, conta, _valutabile, possibili))
    for nome, test in (
        ("ipometri (2-6)", lambda x: 2 <= x <= 6),
        ("settenario (7)", lambda x: x == 7),
        ("versi medi (8-10)", lambda x: 8 <= x <= 10),
        ("endecasillabo (11)", lambda x: x == 11),
        ("versi lunghi (> 11)", lambda x: x > OLTRE_PER_I_LUNGHI),
    ):
        conta, possibili = _per_misura(test)
        elenco.append(Voce("misure: fasce", nome, conta, _valutabile, possibili))
    for nome, test in (
        ("misura tradizionale", lambda x: x in MISURE_TRADIZIONALI),
        ("parisillabi", lambda x: x % 2 == 0),
        ("imparisillabi", lambda x: x % 2 == 1),
        ("versi lunghi", lambda x: x > OLTRE_PER_I_LUNGHI),
    ):
        conta, possibili = _per_misura(test)
        elenco.append(Voce("misure: insiemi", nome, conta, _valutabile, possibili))
    # Densità accentuale (numero di ictus per verso).
    for indice_c, etichetta_c in enumerate(("0", "1", "2", "3", "4", "5", "6", "7 o più")):
        if indice_c < 7:
            elenco.append(
                Voce("densità accentuale", f"{etichetta_c} ictus", lambda r, k=indice_c: len(r["ictus"]) == k, _valutabile)
            )
        else:
            elenco.append(Voce("densità accentuale", f"{etichetta_c} ictus", lambda r: len(r["ictus"]) >= 7, _valutabile))
    # Accenti: per ogni misura, la quota di versi con ictus in ciascuna posizione.
    for m in misure:
        nome = next(r["misura"] for r in righe if r["misura in numero"] == m)
        # Le sedi da 1 a m-1: in un verso di m sillabe l'ultimo accento
        # cade sulla sede m-1 e la sede m è atona (endecasillabo: 1ª-10ª).
        for posizione in range(1, max(1, m - 1) + 1):
            elenco.append(
                Voce(
                    f"ictus: {nome}",
                    f"{posizione}ª",
                    lambda r, p=posizione: p in r["ictus"],
                    lambda r, m=m: r["misura in numero"] == m,
                )
            )
    for classe in ("canonico", "distorto", "anomalo"):
        conta, possibili = _classe_dell_endecasillabo(classe)
        elenco.append(Voce("endecasillabi: classe del profilo", classe, conta, _e_endecasillabo, possibili))
    tipi = sorted({r["tipo di endecasillabo"] for r in righe if _e_endecasillabo(r) and r["tipo di endecasillabo"]})
    for tipo in tipi:
        elenco.append(Voce("endecasillabi: tipo", tipo, lambda r, t=tipo: r["tipo di endecasillabo"] == t, _e_endecasillabo))
    elenco.append(Voce("endecasillabi: tipo", "anomalo (senza tipo)", lambda r: not r["tipo di endecasillabo"], _e_endecasillabo))
    elenco.append(Voce("accenti", "versi con contraccenti", lambda r: (r.get("contraccenti") or 0) > 0, lambda r: r["classe del profilo"] != ""))
    # Piedi e versi doppi o composti.
    elenco.append(Voce("piedi", "versi a piedi", lambda r: bool(r["piedi"]), _valutabile))
    piedi = sorted({p for r in righe for p in _lista(r["piedi"])})
    for piede in piedi:
        elenco.append(Voce("piedi: tipo", piede.replace("_", " "), lambda r, p=piede: p in _lista(r["piedi"]), lambda r: bool(r["piedi"])))
    elenco.append(Voce("piedi", "con anacrusi", lambda r: any(int(x) > 0 for x in _lista(r["anacrusi"])), lambda r: bool(r["piedi"])))
    elenco.append(Voce("piedi", "con catalessi", lambda r: any(int(x) > 0 for x in _lista(r["catalessi"])), lambda r: bool(r["piedi"])))
    elenco.append(Voce("versi doppi e composti", "versi doppi o composti", lambda r: bool(r["membri del verso doppio"]), _valutabile))
    membri_doppi = sorted({r["membri del verso doppio"] for r in righe if r["membri del verso doppio"]})
    for m_doppio in membri_doppi:
        elenco.append(
            Voce(
                "versi doppi: membri",
                m_doppio,
                lambda r, m=m_doppio: r["membri del verso doppio"] == m,
                lambda r: bool(r["membri del verso doppio"]),
            )
        )
    # Giunture, ogni 100 versi.
    for nome in ("sinalefi", "dialefi toniche", "dialefi atone", "dieresi", "sineresi"):
        elenco.append(Voce("figure metriche ogni 100 versi", nome, lambda r, n=nome: r[n] or 0, ogni_cento=True))
    elenco.append(Voce("figure metriche", "versi che chiedono una scelta fra letture", lambda r: bool(r["forbice"])))
    # Clausole.
    for clausola in ("piana", "tronca", "sdrucciola", "bisdrucciola"):
        elenco.append(Voce("uscite del verso", clausola, lambda r, c=clausola: r["clausola"] == c))
    elenco.append(Voce("uscite del verso", "clausola stimata o presunta", lambda r: bool(r["clausola stimata"])))
    # Affidabilità.
    for nome in ("sicuro", "con alternative", "clausola stimata", "parole in sospeso"):
        elenco.append(Voce("affidabilità", nome, lambda r, n=nome: r["affidabilità"] == n))
    return elenco


# --- I gruppi -------------------------------------------------------------


def chiave_del_gruppo(riga: dict, per: str, ampiezza: int = 10) -> str:
    if per == "tutto il corpus":
        return "tutto il corpus"
    if per == "componimento":
        return f"{riga['raccolta']}: {riga['componimento']}"
    if per == "raccolta":
        return riga.get("macrotesto") or riga["raccolta"]
    if per == "sezione":
        return f"{riga['raccolta']}: {riga['sezione']}" if riga.get("sezione") else f"{riga['raccolta']}: {SENZA_SEZIONE}"
    if per == "autore":
        return riga["autore"]
    anno = riga.get("anno")
    if anno is None:
        return SENZA_ANNO
    if per == "anno":
        return str(anno)
    if per == "intervallo di anni":
        inizio = (anno // ampiezza) * ampiezza
        return f"{inizio}-{inizio + ampiezza - 1}"
    raise ValueError(f"raggruppamento sconosciuto: {per}")


def raggruppa(righe: list[dict], per: str, ampiezza: int = 10) -> list[tuple[str, list[dict]]]:
    """I gruppi nell'ordine della tabella (raccolte in ordine di anno, poi di
    prima comparsa); per anno e intervallo di anni in ordine di anno, con i
    versi senza anno in fondo."""
    gruppi: dict[str, list[dict]] = {}
    for r in righe:
        gruppi.setdefault(chiave_del_gruppo(r, per, ampiezza), []).append(r)
    chiavi = list(gruppi)
    if per in ("anno", "intervallo di anni"):
        chiavi.sort(key=lambda k: (k == SENZA_ANNO, int(k.split("-")[0]) if k != SENZA_ANNO else 0))
    return [(k, gruppi[k]) for k in chiavi]


def _componimento(r) -> tuple:
    return (r.get("macrotesto") or r["raccolta"], r.get("posizione del componimento nella raccolta"), r["componimento"])


def _quota(righe: list[dict], voce: Voce, per_componimento: bool) -> dict:
    """Valore, forbice, numeratore e denominatore di una voce su un gruppo."""

    def su(versi):
        den = [r for r in versi if voce.dentro is None or voce.dentro(r)]
        if not den:
            return None
        valori = [voce.conta(r) for r in den]
        numeratore = sum(float(v) for v in valori)
        if voce.possibili is not None:
            insiemi = [voce.possibili(r) | {voce.conta(r)} for r in den]
            minimo = sum(float(min(s)) for s in insiemi)
            massimo = sum(float(max(s)) for s in insiemi)
        else:
            minimo = massimo = numeratore
        scala = 100.0 if voce.ogni_cento else 1.0
        n = len(den)
        return {"valore": scala * numeratore / n, "minimo": scala * minimo / n, "massimo": scala * massimo / n,
                "numeratore": numeratore, "denominatore": n}

    if not per_componimento:
        return su(righe)
    per_poesia: dict[tuple, list[dict]] = {}
    for r in righe:
        per_poesia.setdefault(_componimento(r), []).append(r)
    risultati = [x for x in (su(v) for v in per_poesia.values()) if x is not None]
    if not risultati:
        return None
    k = len(risultati)
    return {
        "valore": sum(x["valore"] for x in risultati) / k,
        "minimo": sum(x["minimo"] for x in risultati) / k,
        "massimo": sum(x["massimo"] for x in risultati) / k,
        "numeratore": sum(x["numeratore"] for x in risultati),
        "denominatore": sum(x["denominatore"] for x in risultati),
        "componimenti con la voce": k,
    }


COLONNE_SOMME = (
    "raggruppamento",
    "gruppo",
    "famiglia",
    "voce",
    "valore",
    "forbice minima",
    "forbice massima",
    "peso",
    "valore con l'altro peso",
    "i due pesi divergono",
    "numeratore",
    "denominatore",
    "versi del gruppo",
    "versi sicuri del gruppo",
    "componimenti del gruppo",
    "solo versi sicuri",
    "corpus di riferimento",
)


def _arrotonda(x):
    return None if x is None else round(x, 4)


def _famiglia_inclusa(famiglia: str, ammesse) -> bool:
    for f in ammesse:
        if famiglia == f or (f.endswith("*") and famiglia.startswith(f[:-1])):
            return True
    return False


def somme(
    studio: dict,
    per: str = "raccolta",
    peso: str = "versi",
    solo_sicuri: bool = False,
    ampiezza: int = 10,
    famiglie=None,
) -> list[dict]:
    """La tabella delle somme per gruppo, una riga per gruppo e voce. `peso`
    è «versi» (ogni verso conta uno) o «componimenti» (media delle quote
    dei componimenti). Se `famiglie` è indicato, filtra le sole famiglie
    richieste."""
    if peso not in ("versi", "componimenti"):
        raise ValueError(f"peso sconosciuto: {peso} (deve essere «versi» o «componimenti»)")
    tutte = [normalizza(r) for r in studio["versi"]]
    usate = [r for r in tutte if r["affidabilità"] == SICURO] if solo_sicuri else tutte
    elenco = voci(tutte)
    if famiglie is not None:
        elenco = [v for v in elenco if _famiglia_inclusa(v.famiglia, famiglie)]
    tabella = []
    for gruppo, righe in raggruppa(usate, per, ampiezza):
        tutte_del_gruppo = [r for r in tutte if chiave_del_gruppo(r, per, ampiezza) == gruppo]
        comuni = {
            "raggruppamento": per,
            "gruppo": gruppo,
            "peso": peso,
            "versi del gruppo": len(tutte_del_gruppo),
            "versi sicuri del gruppo": sum(1 for r in tutte_del_gruppo if r["affidabilità"] == SICURO),
            "componimenti del gruppo": len({_componimento(r) for r in tutte_del_gruppo}),
            "solo versi sicuri": solo_sicuri,
            "corpus di riferimento": "Somme descrittive: non dipendono dal corpus di riferimento.",
        }
        for voce in elenco:
            q = _quota(righe, voce, peso == "componimenti")
            if q is None:
                continue
            altro = _quota(righe, voce, peso != "componimenti")
            divergono = altro is not None and abs(altro["valore"] - q["valore"]) > SOGLIA_DIVERGENZA * (100 if voce.ogni_cento else 1)
            riga = dict(comuni)
            riga.update(
                {
                    "famiglia": voce.famiglia,
                    "voce": voce.nome,
                    "valore": _arrotonda(q["valore"]),
                    "forbice minima": _arrotonda(q["minimo"]),
                    "forbice massima": _arrotonda(q["massimo"]),
                    "valore con l'altro peso": _arrotonda(altro["valore"]) if altro else None,
                    "i due pesi divergono": divergono,
                    "numeratore": _arrotonda(q["numeratore"]),
                    "denominatore": q["denominatore"],
                }
            )
            tabella.append({c: riga.get(c) for c in COLONNE_SOMME})
    return tabella


# --- Le somme sulla tabella per componimento -----------------------------


COLONNE_IPOTESI = ("raggruppamento", "gruppo", "categoria dell'ipotesi", "componimenti", "quota dei componimenti", "componimenti del gruppo")


def _chiave_componimento(c: dict, per: str, ampiezza: int) -> str:
    riga = dict(c)
    riga["anno"] = _intero(c.get("anno"))
    return chiave_del_gruppo(riga, per, ampiezza)


def ipotesi_per_gruppo(studio: dict, per: str = "raccolta", ampiezza: int = 10) -> list[dict]:
    """Per ogni gruppo, quanti componimenti vanno in ciascuna categoria
    dell'ipotesi vincente (la fondatezza non si somma)."""
    componimenti = studio["componimenti"]
    categorie = []
    for c in componimenti:
        if c["categoria dell'ipotesi"] not in categorie:
            categorie.append(c["categoria dell'ipotesi"])
    gruppi: dict[str, list[dict]] = {}
    for c in componimenti:
        gruppi.setdefault(_chiave_componimento(c, per, ampiezza), []).append(c)
    chiavi = list(gruppi)
    if per in ("anno", "intervallo di anni"):
        chiavi.sort(key=lambda k: (k == SENZA_ANNO, int(k.split("-")[0]) if k != SENZA_ANNO else 0))
    tabella = []
    for k in chiavi:
        n = len(gruppi[k])
        for categoria in categorie:
            quanti = sum(1 for c in gruppi[k] if c["categoria dell'ipotesi"] == categoria)
            tabella.append(
                {"raggruppamento": per, "gruppo": k, "categoria dell'ipotesi": categoria, "componimenti": quanti,
                 "quota dei componimenti": round(quanti / n, 4), "componimenti del gruppo": n}
            )
    return tabella


# --- I file delle somme ----------------------------------------------------


def raggruppamenti_utili(studio: dict) -> list[str]:
    """I raggruppamenti che hanno senso per questo corpus: sempre il corpus
    intero e la raccolta; l'autore se ce n'è più d'uno; la sezione se il
    foglio ne ha; l'anno se il foglio ha la colonna anno."""
    versi = studio["versi"]
    utili = ["tutto il corpus", "raccolta"]
    if len({r["autore"] for r in versi}) > 1:
        utili.append("autore")
    if any(r.get("sezione") for r in versi):
        utili.append("sezione")
    if any(r.get("anno") not in (None, "") for r in versi):
        utili.append("anno")
    return utili


def file_delle_somme(
    studio: dict,
    nome_del_foglio: str,
    data: str,
    raggruppamenti=None,
    peso: str = "versi",
    solo_sicuri: bool = False,
    famiglie=None,
    includi_ipotesi: bool = True,
) -> list[tuple[str, bytes]]:
    """Per ogni raggruppamento, le somme delle voci selezionate e, quando
    richieste, le categorie delle ipotesi, come CSV per Excel."""
    from metrica.studio_corpus import in_csv, nome_file

    file = []
    for per in raggruppamenti or raggruppamenti_utili(studio):
        etichetta = "-".join(per.split())
        righe_somme = somme(studio, per, peso, solo_sicuri, famiglie=famiglie)
        if righe_somme or famiglie is None:
            file.append((nome_file(nome_del_foglio, f"somme-per-{etichetta}", data), in_csv(righe_somme, COLONNE_SOMME)))
        if includi_ipotesi:
            file.append((nome_file(nome_del_foglio, f"ipotesi-per-{etichetta}", data), in_csv(ipotesi_per_gruppo(studio, per), COLONNE_IPOTESI)))
    return file
