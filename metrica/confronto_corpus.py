"""Confronti inferenziali fra gruppi di componimenti mediante test di permutazione.

Per valutare se la differenza osservata fra due o più gruppi (raccolte,
sezioni, fasce cronologiche) ecceda la variabilità casuale interna al corpus,
si permutano casualmente **i componimenti interi** fra i gruppi (mai i singoli
versi, che all'interno dello stesso componimento non sono osservazioni
indipendenti), preservando la numerosità di ciascun gruppo:
- statistica di test: differenza assoluta fra le quote per due gruppi; somma
  pesata degli scarti quadratici dalla quota complessiva per più gruppi; somma
  delle statistiche sulle voci per l'intera famiglia, e correzione di
  Holm-Bonferroni sulle singole voci (Sture Holm, A Simple Sequentially
  Rejective Multiple Test Procedure, «Scandinavian Journal of Statistics», 6,
  1979, pp. 65-70);
- stima di p-value esatto di Monte Carlo: $(k + 1) / (N + 1)$ sui
  rimescolamenti definiti (Phipson e Smyth, Permutation P-values Should Never
  Be Zero, «Statistical Applications in Genetics and Molecular Biology», 9,
  2010), con seme fisso riproducibile `20261201`;
- andamento diacronico: correlazione per ranghi di Spearman fra anno e valore
  del componimento, valutata per permutazione con correzione di Holm per famiglia.
"""

from __future__ import annotations

import random

from metrica.somme_corpus import SICURO, Voce, _componimento, _famiglia_inclusa, normalizza, raggruppa, voci

SEME = 20261201
RIMESCOLAMENTI_TERMINALE = 10_000
RIMESCOLAMENTI_PAGINA = 2_000
MINIMO_COMPONIMENTI = 5

# Le famiglie generali confrontate per default (prive di vincoli su singole misure).
FAMIGLIE = (
    "misure",
    "misure: fasce",
    "misure: insiemi",
    "densità accentuale",
    "figure metriche ogni 100 versi",
    "uscite del verso",
)


def _numero(x: float, cifre: int = 1) -> str:
    testo = f"{x:,.{cifre}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    if "," in testo:
        testo = testo.rstrip("0").rstrip(",")
    return testo


def _su_mille(p: float) -> str:
    x = p * 1000
    return _numero(x) if x < 10 else _numero(round(x), 0)


def frase(p: float) -> str:
    """«una differenza così grande esce mescolando a caso in 3 casi su 1.000»."""
    return f"una differenza così grande esce mescolando a caso in {_su_mille(p)} casi su 1.000"


def holm(valori: list[float]) -> list[float]:
    """La correzione di Holm per confronti multipli: i valori corretti,
    nello stesso ordine."""
    m = len(valori)
    ordine = sorted(range(m), key=lambda i: valori[i])
    corretti = [0.0] * m
    massimo = 0.0
    for rango, i in enumerate(ordine):
        massimo = max(massimo, min(1.0, (m - rango) * valori[i]))
        corretti[i] = massimo
    return corretti


# --- I dati per componimento ----------------------------------------------


def _per_componimento(righe: list[dict], elenco: list[Voce]) -> tuple[list[tuple], list[list[tuple[float, int]]]]:
    """Per ogni componimento (nell'ordine della tabella) e per ogni voce,
    (numeratore, denominatore)."""
    poesie: dict[tuple, list[dict]] = {}
    for r in righe:
        poesie.setdefault(_componimento(r), []).append(r)
    chiavi = list(poesie)
    dati = []
    for k in chiavi:
        versi = poesie[k]
        riga = []
        for voce in elenco:
            den = [r for r in versi if voce.dentro is None or voce.dentro(r)]
            riga.append((sum(float(voce.conta(r)) for r in den), len(den)))
        dati.append(riga)
    return chiavi, dati


def _quote(indici: list[int], dati, j: int, per_componimento: bool, scala: float) -> float | None:
    if per_componimento:
        valori = [dati[i][j][0] / dati[i][j][1] for i in indici if dati[i][j][1]]
        return scala * sum(valori) / len(valori) if valori else None
    num = sum(dati[i][j][0] for i in indici)
    den = sum(dati[i][j][1] for i in indici)
    return scala * num / den if den else None


def _peso(indici, dati, j, per_componimento) -> float:
    if per_componimento:
        return float(sum(1 for i in indici if dati[i][j][1]))
    return float(sum(dati[i][j][1] for i in indici))


def _statistica(gruppi: list[list[int]], dati, j: int, per_componimento: bool, scala: float) -> float | None:
    quote = [_quote(g, dati, j, per_componimento, scala) for g in gruppi]
    validi = [(q, g) for q, g in zip(quote, gruppi) if q is not None]
    if len(validi) < 2:
        return None
    if len(gruppi) == 2:
        return abs(validi[0][0] - validi[1][0])
    tutti = [i for g in gruppi for i in g]
    totale = _quote(tutti, dati, j, per_componimento, scala)
    return sum(_peso(g, dati, j, per_componimento) * (q - totale) ** 2 for q, g in validi)


def confronta(studio: dict, per: str = "raccolta", famiglie=FAMIGLIE, peso: str = "versi", solo_sicuri: bool = False,
              rimescolamenti: int = RIMESCOLAMENTI_TERMINALE, seme: int = SEME, ampiezza: int = 10) -> list[dict]:
    """Il confronto contro il caso fra i gruppi del raggruppamento, per ogni
    voce delle famiglie indicate e per ogni famiglia intera. Una riga per
    voce (e una per famiglia, con voce «tutta la famiglia»)."""
    tabella: list[dict] = []
    for passo in confronta_a_passi(studio, per, famiglie, peso, solo_sicuri, rimescolamenti, seme, ampiezza):
        if isinstance(passo, list):
            tabella = passo
    return tabella


def confronta_a_passi(
    studio: dict,
    per: str = "raccolta",
    famiglie=FAMIGLIE,
    peso: str = "versi",
    solo_sicuri: bool = False,
    rimescolamenti: int = RIMESCOLAMENTI_TERMINALE,
    seme: int = SEME,
    ampiezza: int = 10,
):
    """Come confronta, ma un passo alla volta (per l'avanzamento nella
    pagina): produce (fatti, da fare) ogni 100 rimescolamenti e, alla fine,
    la tabella."""
    tutte = [normalizza(r) for r in studio["versi"]]
    righe = [r for r in tutte if r["affidabilità"] == SICURO] if solo_sicuri else tutte
    elenco = [v for v in voci(tutte) if _famiglia_inclusa(v.famiglia, famiglie)]
    if not elenco or per in ("componimento", "tutto il corpus"):
        yield []
        return
    chiavi, dati = _per_componimento(righe, elenco)
    posto = {k: i for i, k in enumerate(chiavi)}
    # I gruppi: componimenti per gruppo, nell'ordine di raggruppa.
    gruppi_nominati = []
    for nome, versi in raggruppa(righe, per, ampiezza):
        indici = sorted({posto[_componimento(r)] for r in versi})
        gruppi_nominati.append((nome, indici))
    if len(gruppi_nominati) < 2:
        yield []
        return
    nomi = [n for n, _ in gruppi_nominati]
    gruppi = [g for _, g in gruppi_nominati]
    dimensioni = [len(g) for g in gruppi]
    per_componimento = peso == "componimenti"
    scale = [100.0 if v.ogni_cento else 1.0 for v in elenco]
    osservate = [_statistica(gruppi, dati, j, per_componimento, scale[j]) for j in range(len(elenco))]
    # Il rimescolamento: i componimenti si redistribuiscono fra i gruppi,
    # ciascuno con lo stesso numero di prima.
    generatore = random.Random(seme)
    tutti = [i for g in gruppi for i in g]
    almeno = [0] * len(elenco)
    validi_perm = [0] * len(elenco)
    famiglie_presenti = list(dict.fromkeys(v.famiglia for v in elenco))
    da_fare = rimescolamenti * (1 + sum(1 for f in famiglie_presenti if sum(v.famiglia == f for v in elenco) > 1))
    for passo in range(rimescolamenti):
        if passo % 100 == 0:
            yield (passo, da_fare)
        mescolati = tutti[:]
        generatore.shuffle(mescolati)
        nuovi, inizio = [], 0
        for d in dimensioni:
            nuovi.append(mescolati[inizio : inizio + d])
            inizio += d
        for j in range(len(elenco)):
            if osservate[j] is None:
                continue
            s = _statistica(nuovi, dati, j, per_componimento, scale[j])
            if s is not None:
                validi_perm[j] += 1
                if s >= osservate[j] - 1e-12:
                    almeno[j] += 1
    # La statistica di una famiglia intera (somma delle statistiche delle
    # sue voci) si rifà con lo stesso seme: _famiglia_intera.
    fatti = rimescolamenti
    pochi = [n for n, d in zip(nomi, dimensioni) if d < MINIMO_COMPONIMENTI]
    avviso = (
        "Pochi componimenti in " + ", ".join(f"«{n}»" for n in pochi)
        + f" (meno di {MINIMO_COMPONIMENTI}): il confronto è poco informativo."
        if pochi
        else ""
    )
    comuni = {
        "raggruppamento": per,
        "gruppi": ", ".join(nomi),
        "componimenti per gruppo": ", ".join(str(d) for d in dimensioni),
        "peso": peso,
        "solo versi sicuri": solo_sicuri,
        "rimescolamenti": rimescolamenti,
        "seme": seme,
        "avviso": avviso,
        "corpus di riferimento": "Caso interno allo studio (rimescolamento dei componimenti): non dipende dal corpus di riferimento.",
    }
    tabella = []
    for famiglia in famiglie_presenti:
        indici_voci = [j for j, v in enumerate(elenco) if v.famiglia == famiglia and osservate[j] is not None]
        if not indici_voci:
            continue
        p = [(almeno[j] + 1) / (validi_perm[j] + 1) if validi_perm[j] else 1.0 for j in indici_voci]
        corretti = holm(p) if len(p) > 1 else p
        for j, pj, cj in zip(indici_voci, p, corretti):
            v = elenco[j]
            valori = [_quote(g, dati, j, per_componimento, scale[j]) for g in gruppi]
            riga = dict(comuni)
            riga.update(
                {
                    "famiglia": famiglia,
                    "voce": v.nome,
                    "valori per gruppo": ", ".join("" if x is None else _numero(x, 4) for x in valori),
                    "differenza": round(valori[0] - valori[1], 4) if len(gruppi) == 2 and None not in valori[:2] else None,
                    "statistica": round(osservate[j], 6),
                    "quota dei rimescolamenti": round(pj, 5),
                    "quota corretta": round(cj, 5),
                    "confronti nella famiglia": len(p),
                    "in parole": frase(cj) + (f" (corretto per {len(p)} confronti)" if len(p) > 1 else ""),
                }
            )
            tabella.append(riga)
        if len(indici_voci) > 1:
            intera = None
            for passo in _famiglia_intera(famiglia, indici_voci, gruppi, dimensioni, dati, per_componimento, scale, rimescolamenti, seme):
                if isinstance(passo, dict):
                    intera = passo
                else:
                    yield (fatti + passo, da_fare)
            fatti += rimescolamenti
            tabella.append(dict(comuni, **intera))
    yield [{c: r.get(c) for c in COLONNE_CONFRONTI} for r in tabella]


def _famiglia_intera(famiglia, indici_voci, gruppi, dimensioni, dati, per_componimento, scale, rimescolamenti, seme) -> dict:
    """Una statistica unica per la famiglia (la somma delle statistiche
    delle sue voci), con lo stesso rimescolamento (stesso seme)."""

    def somma(gr) -> float | None:
        valori = [_statistica(gr, dati, j, per_componimento, scale[j]) for j in indici_voci]
        definiti = [v for v in valori if v is not None]
        return sum(definiti) if definiti else None

    osservata = somma(gruppi)
    generatore = random.Random(seme)
    tutti = [i for g in gruppi for i in g]
    almeno = 0
    validi = 0
    for passo in range(rimescolamenti):
        if passo % 100 == 0:
            yield passo
        mescolati = tutti[:]
        generatore.shuffle(mescolati)
        nuovi, inizio = [], 0
        for d in dimensioni:
            nuovi.append(mescolati[inizio : inizio + d])
            inizio += d
        s = somma(nuovi)
        if s is not None and osservata is not None:
            validi += 1
            if s >= osservata - 1e-12:
                almeno += 1
    p = (almeno + 1) / (validi + 1) if validi else 1.0
    yield {
        "famiglia": famiglia,
        "voce": "tutta la famiglia",
        "statistica": round(osservata or 0.0, 6),
        "quota dei rimescolamenti": round(p, 5),
        "quota corretta": round(p, 5),
        "confronti nella famiglia": 1,
        "in parole": frase(p),
    }


COLONNE_CONFRONTI = (
    "raggruppamento",
    "gruppi",
    "componimenti per gruppo",
    "famiglia",
    "voce",
    "valori per gruppo",
    "differenza",
    "statistica",
    "quota dei rimescolamenti",
    "quota corretta",
    "confronti nella famiglia",
    "in parole",
    "peso",
    "solo versi sicuri",
    "rimescolamenti",
    "seme",
    "avviso",
    "corpus di riferimento",
)


# --- L'andamento nel tempo -------------------------------------------------


def _ranghi(valori: list[float]) -> list[float]:
    """I ranghi, con la media per i pari merito."""
    ordine = sorted(range(len(valori)), key=lambda i: valori[i])
    ranghi = [0.0] * len(valori)
    i = 0
    while i < len(ordine):
        j = i
        while j + 1 < len(ordine) and valori[ordine[j + 1]] == valori[ordine[i]]:
            j += 1
        for k in range(i, j + 1):
            ranghi[ordine[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranghi


def spearman(x: list[float], y: list[float]) -> float | None:
    """La correlazione per ranghi di Spearman (Pearson sui ranghi)."""
    if len(x) < 3:
        return None
    rx, ry = _ranghi(x), _ranghi(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    if vx == 0 or vy == 0:
        return None
    return cov / (vx * vy) ** 0.5


COLONNE_ANDAMENTO = (
    "famiglia",
    "voce",
    "componimenti con anno",
    "correlazione per ranghi con l'anno",
    "quota dei rimescolamenti",
    "quota corretta",
    "confronti nella famiglia",
    "in parole",
    "rimescolamenti",
    "seme",
    "avviso",
)


def andamento(studio: dict, famiglie=FAMIGLIE, solo_sicuri: bool = False, rimescolamenti: int = RIMESCOLAMENTI_TERMINALE, seme: int = SEME) -> list[dict]:
    """«Cresce nel tempo?»: per ogni voce, la correlazione per ranghi fra
    l'anno e la quota del componimento, e quanto spesso un rimescolamento
    dei valori fra i componimenti dà una correlazione almeno altrettanto
    forte (in valore assoluto). Vuoto senza la colonna anno."""
    tabella: list[dict] = []
    for passo in andamento_a_passi(studio, famiglie, solo_sicuri, rimescolamenti, seme):
        if isinstance(passo, list):
            tabella = passo
    return tabella


def andamento_a_passi(studio: dict, famiglie=FAMIGLIE, solo_sicuri: bool = False, rimescolamenti: int = RIMESCOLAMENTI_TERMINALE, seme: int = SEME):
    """Come andamento, un passo alla volta: produce (voci fatte, voci) e,
    alla fine, la tabella con correzione di Holm per famiglia."""
    tutte = [normalizza(r) for r in studio["versi"]]
    righe = [r for r in tutte if r["affidabilità"] == SICURO] if solo_sicuri else tutte
    righe = [r for r in righe if r.get("anno") is not None]
    elenco = [v for v in voci(tutte) if _famiglia_inclusa(v.famiglia, famiglie)]
    if not righe or not elenco:
        yield []
        return
    chiavi, dati = _per_componimento(righe, elenco)
    anno_di = {_componimento(r): r["anno"] for r in righe}
    anni = [anno_di[k] for k in chiavi]
    if len(set(anni)) < 2:
        yield []
        return
    grezze = []
    for j, voce in enumerate(elenco):
        yield (j, len(elenco))
        coppie = [(anni[i], dati[i][j][0] / dati[i][j][1]) for i in range(len(chiavi)) if dati[i][j][1]]
        x = [a for a, _ in coppie]
        y = [v for _, v in coppie]
        rho = spearman(x, y)
        if rho is None:
            continue
        # Mescolare i valori = mescolare i loro ranghi: la correlazione si
        # rifà sui ranghi già calcolati (stessa media e varianza).
        rx, ry = _ranghi(x), _ranghi(y)
        mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
        cx = [a - mx for a in rx]
        cy = [b - my for b in ry]
        norma = (sum(a * a for a in cx) * sum(b * b for b in cy)) ** 0.5
        generatore = random.Random(seme)
        almeno = 0
        for _ in range(rimescolamenti):
            generatore.shuffle(cy)
            r = sum(a * b for a, b in zip(cx, cy)) / norma
            if abs(r) >= abs(rho) - 1e-12:
                almeno += 1
        p = (almeno + 1) / (rimescolamenti + 1)
        grezze.append(
            {
                "famiglia": voce.famiglia,
                "voce": voce.nome,
                "componimenti con anno": len(coppie),
                "correlazione per ranghi con l'anno": round(rho, 4),
                "_p": p,
                "quota dei rimescolamenti": round(p, 5),
                "rimescolamenti": rimescolamenti,
                "seme": seme,
                "avviso": "" if len(coppie) >= MINIMO_COMPONIMENTI else f"meno di {MINIMO_COMPONIMENTI} componimenti: poco informativo",
            }
        )
    tabella = []
    for famiglia in dict.fromkeys(r["famiglia"] for r in grezze):
        blocco = [r for r in grezze if r["famiglia"] == famiglia]
        p_fam = [r["_p"] for r in blocco]
        corretti = holm(p_fam) if len(p_fam) > 1 else p_fam
        for r, cj in zip(blocco, corretti):
            riga = {k: v for k, v in r.items() if k != "_p"}
            riga["quota corretta"] = round(cj, 5)
            riga["confronti nella famiglia"] = len(p_fam)
            riga["in parole"] = (
                f"una correlazione così forte esce mescolando a caso in {_su_mille(cj)} casi su 1.000"
                + (f" (corretto per {len(p_fam)} confronti)" if len(p_fam) > 1 else "")
            )
            tabella.append({c: riga.get(c) for c in COLONNE_ANDAMENTO})
    yield tabella


def file_dei_confronti(
    studio: dict,
    nome_del_foglio: str,
    data: str,
    rimescolamenti: int = RIMESCOLAMENTI_TERMINALE,
    per: str = "raccolta",
    peso: str = "versi",
    solo_sicuri: bool = False,
    ampiezza: int = 10,
    famiglie=FAMIGLIE,
) -> list[tuple[str, bytes]]:
    """I CSV del confronto fra i gruppi del raggruppamento e, se il foglio
    ha l'anno, dell'andamento nel tempo."""
    from metrica.studio_corpus import in_csv, nome_file

    file = []
    confronti = confronta(studio, per, famiglie=famiglie, peso=peso, solo_sicuri=solo_sicuri, rimescolamenti=rimescolamenti, ampiezza=ampiezza)
    if confronti:
        file.append((nome_file(nome_del_foglio, f"confronto-per-{'-'.join(per.split())}", data), in_csv(confronti, COLONNE_CONFRONTI)))
    nel_tempo = andamento(studio, famiglie=famiglie, solo_sicuri=solo_sicuri, rimescolamenti=rimescolamenti)
    if nel_tempo:
        file.append((nome_file(nome_del_foglio, "andamento-nel-tempo", data), in_csv(nel_tempo, COLONNE_ANDAMENTO)))
    return file


__all__ = [
    "SEME",
    "andamento",
    "andamento_a_passi",
    "confronta",
    "confronta_a_passi",
    "file_dei_confronti",
    "frase",
    "holm",
    "spearman",
]
