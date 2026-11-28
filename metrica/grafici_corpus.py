"""Preparazione dei dati tabellari e delle serie per i grafici dello studio di corpus.

Ogni grafico deriva esclusivamente dalle tabelle dello studio (`metrica/somme_corpus.py`
e `metrica/studio_corpus.py`), garantendo identità numerica fra visualizzazione
SVG/PNG, tabella a schermo e CSV esportato.
"""

from __future__ import annotations

from metrica.somme_corpus import (
    SICURO,
    _componimento,
    anisosillabismo_per_gruppo,
    chiave_del_gruppo,
    ipotesi_per_gruppo,
    normalizza,
    raggruppa,
    somme,
)

GRAFICI = (
    ("misure", "Misure dei versi"),
    ("ipotesi", "Ipotesi sul testo"),
    ("scarto", "Quanto ogni poesia si allontana dalla sua misura"),
    ("ictus", "Mappa degli ictus"),
    ("endecasillabi", "Endecasillabi: tipi e profili"),
    ("andamento", "Andamento nel macrotesto"),
    ("tendenza", "Andamento nel macrotesto (tendenza - media delle ultime 5 poesie)"),
    ("figure", "Figure metriche ogni 100 versi"),
    ("uscite", "Uscite del verso"),
    ("ictus_per_verso", "Quanti ictus per verso e a che distanza"),
)

# Le classi del numero di ictus per verso e della distanza fra due ictus
# (in posizioni): l'ultima raccoglie anche i valori più alti.
CLASSI_ICTUS = ("0", "1", "2", "3", "4", "5", "6", "7 o più")
CLASSI_DISTANZA = ("1", "2", "3", "4", "5", "6 o più")

# Le famiglie di voci su cui si fa il confronto contro il caso, per grafico.
FAMIGLIE_DEL_CONFRONTO = {
    "misure": ("misure",),
    "endecasillabi": ("endecasillabi: tipo", "endecasillabi: classe del profilo"),
    "figure": ("figure metriche ogni 100 versi",),
    "uscite": ("uscite del verso",),
}

VALORI_DELL_ANDAMENTO = (
    "quota di endecasillabi a profilo anomalo",
    "quota di versi di misura tradizionale",
    "quota di versi a piedi",
    "misura media",
)

DESCRITTIVO = "Grafico descrittivo: non dipende dal corpus di riferimento."
# L'andamento nel macrotesto si mostra componimento per componimento, senza
# media; il grafico della tendenza aggiunge la media mobile sulle ultime 5
# poesie, calcolata all'interno di ciascuna raccolta.
FINESTRA = 5


def _numero(x, cifre=1) -> str:
    if x is None:
        return ""
    return f"{x:.{cifre}f}".replace(".", ",")


def _percento(x) -> str:
    return "" if x is None else _numero(100 * x) + "%"


def _intestazione(studio: dict, righe: list[dict], per: str, gruppi: list[str], peso: str, solo_sicuri: bool) -> dict:
    sicuri = sum(1 for r in righe if r["affidabilità"] == SICURO)
    componimenti = len({_componimento(r) for r in righe})
    pesi = "ogni verso conta uno" if peso == "versi" else "ogni componimento conta uno"
    return {
        "gruppi": gruppi,
        "raggruppamento": per,
        "conteggi": (
            f"{len(righe)} versi, {componimenti} componimenti; versi sicuri {sicuri} "
            f"({_percento(sicuri / len(righe)) if righe else '0%'}). "
            f"Raggruppamento: {per}; {pesi}" + ("; solo versi sicuri" if solo_sicuri else "") + "."
        ),
        "versione": (studio.get("provenienza") or {}).get("versione del programma", ""),
    }


def _barre_da_somme(tabella: list[dict], famiglia: str, gruppi: list[str], percento: bool = True) -> dict:
    """Categorie = voci della famiglia, serie = gruppi."""
    righe = [r for r in tabella if r["famiglia"] == famiglia]
    voci = list(dict.fromkeys(r["voce"] for r in righe))
    valori = {(r["gruppo"], r["voce"]): r for r in righe}
    serie = []
    for g in gruppi:
        punti = []
        for v in voci:
            r = valori.get((g, v))
            punti.append(
                None
                if r is None
                else {"valore": r["valore"], "minimo": r["forbice minima"], "massimo": r["forbice massima"], "divergono": r["i due pesi divergono"]}
            )
        serie.append({"nome": g, "punti": punti})
    divergono = sorted({f"{r['gruppo']}: {r['voce']}" for r in righe if r["i due pesi divergono"]})
    return {"categorie": voci, "serie": serie, "percento": percento, "divergono": divergono}


def _tabella_barre(dati: dict, unita: str) -> tuple[list[str], list[list]]:
    colonne = ["gruppo", "voce", f"valore ({unita})", "forbice minima", "forbice massima"]
    scala = 100 if dati["percento"] else 1
    righe = []
    for s in dati["serie"]:
        for v, p in zip(dati["categorie"], s["punti"]):
            if p is None:
                continue
            righe.append([s["nome"], v, round(scala * p["valore"], 2), round(scala * p["minimo"], 2), round(scala * p["massimo"], 2)])
    return colonne, righe


def _media_mobile(valori: list, finestra: int) -> list:
    """La media sulle ultime `finestra` poesie (quelle con un valore)."""
    uscita = []
    for i in range(len(valori)):
        ultimi = [v for v in valori[max(0, i - finestra + 1) : i + 1] if v is not None]
        uscita.append(sum(ultimi) / len(ultimi) if ultimi else None)
    return uscita


def _valore_della_poesia(versi: list[dict], quale: str):
    if quale == "quota di endecasillabi a profilo anomalo":
        endecasillabi = [r for r in versi if r["misura in numero"] == 11]
        return sum(r["classe del profilo"] == "anomalo" for r in endecasillabi) / len(endecasillabi) if endecasillabi else None
    valutabili = [r for r in versi if r["misura in numero"] is not None]
    if not valutabili:
        return None
    if quale == "quota di versi di misura tradizionale":
        return sum(2 <= r["misura in numero"] <= 11 for r in valutabili) / len(valutabili)
    if quale == "quota di versi a piedi":
        return sum(bool(r["piedi"]) for r in valutabili) / len(valutabili)
    if quale == "misura media":
        return sum(r["misura in numero"] for r in valutabili) / len(valutabili)
    raise ValueError(f"valore sconosciuto: {quale}")


def grafico(
    studio: dict,
    quale: str,
    per: str = "raccolta",
    peso: str = "versi",
    solo_sicuri: bool = False,
    ampiezza: int = 10,
    misura: int = 11,
    valore: str = VALORI_DELL_ANDAMENTO[0],
    finestra: int = FINESTRA,
    asse_y: str = "quota",
) -> dict:
    """I dati di un grafico: {"quale", "titolo", "tipo", "pannelli", "conteggi",
    "riferimento", "colonne", "righe" (la tabella dei numeri), "avvisi"}."""
    titolo = dict(GRAFICI)[quale]
    tutte = [normalizza(r) for r in studio["versi"]]
    righe = [r for r in tutte if r["affidabilità"] == SICURO] if solo_sicuri else tutte
    gruppi = [g for g, _ in raggruppa(righe, per, ampiezza)]
    base = {"quale": quale, "titolo": titolo, "riferimento": DESCRITTIVO, "avvisi": []}
    if per == "componimento":
        # Ogni gruppo è una poesia: il grafico rimanda alla sua lettura ravvicinata.
        numeri = numeri_dei_componimenti(studio)
        base["poesie_dei_gruppi"] = {}
        for r in righe:
            base["poesie_dei_gruppi"].setdefault(chiave_del_gruppo(r, per, ampiezza), numeri.get(_componimento(r)))
    base.update(_intestazione(studio, righe, per, gruppi, peso, solo_sicuri))
    if per == "anno" and not any(r.get("anno") is not None for r in tutte):
        base["avvisi"].append("il foglio non ha la colonna anno: il raggruppamento per anno non è disponibile")
    tabella = somme(studio, per, peso, solo_sicuri, ampiezza) if quale in ("misure", "ictus", "endecasillabi", "figure", "uscite") else []

    if quale in ("misure", "figure", "uscite"):
        famiglia = {"misure": "misure", "figure": "figure metriche ogni 100 versi", "uscite": "uscite del verso"}[quale]
        dati = _barre_da_somme(tabella, famiglia, gruppi, percento=quale != "figure")
        if quale == "uscite":
            tieni = [i for i, c in enumerate(dati["categorie"]) if c in ("piana", "tronca", "sdrucciola", "bisdrucciola")]
            dati["categorie"] = [dati["categorie"][i] for i in tieni]
            for s in dati["serie"]:
                s["punti"] = [s["punti"][i] for i in tieni]
        unita = "%" if dati["percento"] else "ogni 100 versi"
        colonne, righe_t = _tabella_barre(dati, unita)
        if dati["divergono"]:
            base["avvisi"].append(
                "Con l'altro peso il valore cambia di più di 10 punti per: " + "; ".join(dati["divergono"][:6])
                + (" e altri" if len(dati["divergono"]) > 6 else "") + ". Il risultato dipende da poche poesie lunghe."
            )
        base.update(tipo="barre", pannelli=[dict(dati, unita=unita)], colonne=colonne, righe=righe_t)
        return base

    if quale == "ipotesi":
        ipotesi = ipotesi_per_gruppo({"componimenti": _componimenti_filtrati(studio, righe)}, per, ampiezza)
        categorie = list(dict.fromkeys(r["categoria dell'ipotesi"] for r in ipotesi))
        barre = []
        for g in dict.fromkeys(r["gruppo"] for r in ipotesi):
            pezzi = {r["categoria dell'ipotesi"]: r for r in ipotesi if r["gruppo"] == g}
            barre.append({"nome": g, "pezzi": [{"categoria": c, "conta": pezzi[c]["componimenti"], "quota": pezzi[c]["quota dei componimenti"]} for c in categorie]})
        base["riferimento"] = (studio.get("provenienza") or {}).get("corpus di riferimento", "")
        colonne = ["gruppo", "categoria dell'ipotesi", "componimenti", "quota dei componimenti (%)"]
        righe_t = [[r["gruppo"], r["categoria dell'ipotesi"], r["componimenti"], round(100 * r["quota dei componimenti"], 2)] for r in ipotesi]
        base.update(tipo="impilate", pannelli=[{"categorie": categorie, "barre": barre, "unita": "componimenti"}], colonne=colonne, righe=righe_t)
        return base

    if quale == "scarto":
        numeri = numeri_dei_componimenti(studio)
        componimenti_scarto = _componimenti_filtrati(studio, righe, ricalcola_scarto=solo_sicuri)
        base_di = {}
        for c in componimenti_scarto:
            chiave = (c.get("macrotesto") or c["raccolta"], _intero(c.get("posizione del componimento nella raccolta")), c["componimento"])
            base_di[chiave] = _intero(c.get("misura di base"))
        poesie: dict = {}
        for r in righe:
            poesie.setdefault(_componimento(r), []).append(r)
        punti = []
        for chiave, versi in poesie.items():
            b = base_di.get(chiave)
            misure = [r["misura in numero"] for r in versi if r["misura in numero"] is not None]
            if b is None or not misure:
                continue
            y = (sum(m != b for m in misure) / len(misure)) if asse_y == "quota" else sum(abs(m - b) for m in misure) / len(misure)
            punti.append({"x": b, "y": y, "gruppo": chiave_del_gruppo(versi[0], per, ampiezza), "nome": chiave[2], "versi": len(versi), "poesia": numeri.get(chiave)})
        etichetta = "quota di versi di misura diversa dalla misura di base" if asse_y == "quota" else "scarto medio in sillabe"
        colonne = ["gruppo", "componimento", "versi", "misura di base", etichetta]
        righe_t = [[p["gruppo"], p["nome"], p["versi"], p["x"], round(100 * p["y"], 2) if asse_y == "quota" else round(p["y"], 3)] for p in punti]
        medie = anisosillabismo_per_gruppo({"componimenti": componimenti_scarto}, per, ampiezza)
        base.update(
            tipo="punti",
            pannelli=[{"punti": punti, "gruppi": gruppi, "asse_x": "misura di base (sillabe)", "asse_y": etichetta, "percento": asse_y == "quota"}],
            colonne=colonne,
            righe=righe_t,
            medie=medie,
        )
        return base

    if quale == "ictus":
        nome = next((r["misura"] for r in tutte if r["misura in numero"] == misura), f"verso di {misura}")
        famiglia = f"ictus: {nome}"
        dati = _barre_da_somme(tabella, famiglia, gruppi)
        quanti = {r["gruppo"]: r["denominatore"] for r in tabella if r["famiglia"] == famiglia}
        celle = []
        for i, posizione in enumerate(dati["categorie"]):
            celle.append([None if s["punti"][i] is None else s["punti"][i]["valore"] for s in dati["serie"]])
        colonne = ["posizione"] + [f"{g} (% di {quanti.get(g, 0)} versi)" for g in gruppi]
        righe_t = [[p] + [None if v is None else round(100 * v, 1) for v in riga] for p, riga in zip(dati["categorie"], celle)]
        base["titolo"] = f"{titolo}: {nome}"
        base.update(tipo="mappa", pannelli=[{"righe": dati["categorie"], "colonne": gruppi, "celle": celle, "denominatori": [quanti.get(g, 0) for g in gruppi]}],
                    colonne=colonne, righe=righe_t, famiglia_ictus=famiglia)
        return base

    if quale == "endecasillabi":
        pannelli = []
        righe_t = []
        for famiglia, sottotitolo in (("endecasillabi: tipo", "tipi"), ("endecasillabi: classe del profilo", "classi del profilo")):
            dati = _barre_da_somme(tabella, famiglia, gruppi)
            barre = []
            for s in dati["serie"]:
                pezzi = [
                    {"categoria": c, "quota": p["valore"] if p else 0, "minimo": p["minimo"] if p else 0, "massimo": p["massimo"] if p else 0}
                    for c, p in zip(dati["categorie"], s["punti"])
                ]
                barre.append({"nome": s["nome"], "pezzi": pezzi})
                righe_t += [[sottotitolo, s["nome"], x["categoria"], round(100 * x["quota"], 2), round(100 * x["minimo"], 2), round(100 * x["massimo"], 2)] for x in pezzi]
            pannelli.append({"sottotitolo": sottotitolo, "categorie": dati["categorie"], "barre": barre, "unita": "%"})
        quanti = {r["gruppo"]: r["denominatore"] for r in tabella if r["famiglia"] == "endecasillabi: classe del profilo"}
        base["conteggi"] += " Endecasillabi per gruppo: " + ", ".join(f"{g} {quanti.get(g, 0)}" for g in gruppi) + "."
        base.update(tipo="impilate", pannelli=pannelli, colonne=["pannello", "gruppo", "voce", "valore (%)", "forbice minima", "forbice massima"], righe=righe_t)
        return base

    if quale in ("andamento", "tendenza"):
        poesie: dict = {}
        for r in righe:
            poesie.setdefault(_componimento(r), []).append(r)
        chiavi = list(poesie)
        valori = [_valore_della_poesia(poesie[k], valore) for k in chiavi]
        # La media mobile ricomincia a ogni raccolta, così non mescola la
        # fine di un macrotesto con l'inizio del successivo.
        mobili = [None] * len(chiavi)
        for macrotesto in dict.fromkeys(k[0] for k in chiavi):
            posti = [i for i, k in enumerate(chiavi) if k[0] == macrotesto]
            for i, m in zip(posti, _media_mobile([valori[i] for i in posti], finestra)):
                mobili[i] = m
        inizi = []
        for i, k in enumerate(chiavi):
            if i == 0 or chiavi[i - 1][0] != k[0]:
                inizi.append({"posto": i + 1, "nome": k[0]})
        percento = valore != "misura media"
        x = list(range(1, len(chiavi) + 1))
        numeri = numeri_dei_componimenti(studio)
        rimandi = [numeri.get(k) for k in chiavi]
        if quale == "tendenza":
            base["titolo"] = f"Andamento nel macrotesto (tendenza - media delle ultime {finestra} poesie)"
            pannelli = [{"x": x, "y": mobili, "y_poesia": valori, "inizi": inizi, "poesie": rimandi, "nomi": [k[2] for k in chiavi],
                         "asse_x": "poesie nell'ordine del corpus", "asse_y": f"{valore} (media delle ultime {finestra} poesie)", "percento": percento}]
            colonne = ["posto", "macrotesto", "componimento", valore, f"media delle ultime {finestra}"]
            righe_t = [[i + 1, k[0], k[2], _arrotonda(v, percento), _arrotonda(m, percento)] for i, (k, v, m) in enumerate(zip(chiavi, valori, mobili))]
            base["avvisi"].append(f"Media delle ultime {finestra} poesie, calcolata dentro ogni raccolta.")
            base.update(tipo="linea", pannelli=pannelli, colonne=colonne, righe=righe_t)
            return base
        pannelli = [{"x": x, "y": valori, "y_poesia": valori, "inizi": inizi, "poesie": rimandi, "nomi": [k[2] for k in chiavi],
                     "asse_x": "poesie nell'ordine del corpus", "asse_y": f"{valore} (poesia per poesia)", "percento": percento}]
        colonne = ["posto", "macrotesto", "componimento", valore]
        righe_t = [[i + 1, k[0], k[2], _arrotonda(v, percento)] for i, (k, v) in enumerate(zip(chiavi, valori))]
        # Con l'anno: lo stesso valore raccolta per raccolta nel tempo.
        anni: dict = {}
        for k in chiavi:
            anno = poesie[k][0].get("anno")
            if anno is not None:
                anni.setdefault((k[0], anno), []).extend(poesie[k])
        if anni:
            punti = sorted(((a, nome, _valore_della_poesia(v, valore)) for (nome, a), v in anni.items()), key=lambda t: (t[0], t[1]))
            pannelli.append({"x": [p[0] for p in punti], "y": [p[2] for p in punti], "etichette": [p[1] for p in punti],
                             "asse_x": "anno", "asse_y": f"{valore} (raccolta per raccolta)", "percento": percento, "sottotitolo": "fra le raccolte nel tempo"})
        base.update(tipo="linea", pannelli=pannelli, colonne=colonne, righe=righe_t)
        return base

    if quale == "ictus_per_verso":
        pannelli, righe_t = _ictus_per_verso(righe, gruppi, per, ampiezza, peso)
        base["avvisi"].append("Ictus = posizioni forti (´) della lettura scelta; gli accenti non decisi (?) non contano.")
        base.update(tipo="barre", pannelli=pannelli, colonne=["pannello", "gruppo", "classe", "valore (%)", "versi o distanze contati"], righe=righe_t)
        return base

    raise ValueError(f"grafico sconosciuto: {quale}")


def numeri_dei_componimenti(studio: dict) -> dict:
    """Il numero di ogni componimento nella tabella per componimento (la
    colonna «n»), dalla chiave (macrotesto, posizione, titolo): serve ai
    grafici per rimandare dalla poesia alla sua lettura ravvicinata."""
    numeri = {}
    for i, c in enumerate(studio["componimenti"], 1):
        chiave = (c.get("macrotesto") or c["raccolta"], _intero(c.get("posizione del componimento nella raccolta")), c["componimento"])
        numeri.setdefault(chiave, _intero(c.get("n")) or i)
    return numeri


def _ictus_del_verso(r: dict) -> list[int]:
    ictus = r.get("ictus") or []
    if isinstance(ictus, str):
        ictus = [int(x) for x in ictus.replace(",", " ").split() if x.strip().isdigit()]
    return sorted(int(x) for x in ictus)


def _classe(valore: int, classi: tuple) -> str:
    return classi[min(valore, len(classi) - 1)] if classi[0] == "0" else classi[min(max(valore, 1), len(classi)) - 1]


def _ictus_per_verso(righe: list[dict], gruppi: list[str], per: str, ampiezza: int, peso: str) -> tuple[list[dict], list]:
    """Due pannelli di barre: la quota di versi con 0, 1, 2… ictus e la quota
    delle distanze fra due ictus consecutivi (1 = ictus contigui, 2 = una
    posizione debole in mezzo…). Gli ictus sono le posizioni forti della
    notazione (´); gli accenti non decisi (?) non contano."""
    per_gruppo: dict = {g: [] for g in gruppi}
    for r in righe:
        per_gruppo.setdefault(chiave_del_gruppo(r, per, ampiezza), []).append(r)

    def quote(versi, valori_di, classi):
        if peso == "componimenti":
            poesie: dict = {}
            for r in versi:
                poesie.setdefault(_componimento(r), []).append(r)
            insiemi = [[_classe(v, classi) for r in vv for v in valori_di(r)] for vv in poesie.values()]
            insiemi = [x for x in insiemi if x]
            if not insiemi:
                return None, 0
            return {c: sum(x.count(c) / len(x) for x in insiemi) / len(insiemi) for c in classi}, sum(len(x) for x in insiemi)
        tutti = [_classe(v, classi) for r in versi for v in valori_di(r)]
        if not tutti:
            return None, 0
        return {c: tutti.count(c) / len(tutti) for c in classi}, len(tutti)

    numero = lambda r: [len(_ictus_del_verso(r))]
    distanze = lambda r: [b - a for a, b in zip(_ictus_del_verso(r), _ictus_del_verso(r)[1:])]
    pannelli, righe_t = [], []
    for classi, valori_di, sottotitolo, cosa in (
        (CLASSI_ICTUS, numero, "quanti ictus ha il verso", "versi"),
        (CLASSI_DISTANZA, distanze, "distanza fra due ictus consecutivi (in posizioni)", "distanze"),
    ):
        serie = []
        for g in gruppi:
            q, n = quote(per_gruppo.get(g, []), valori_di, classi)
            punti = [None if q is None else {"valore": q[c], "minimo": q[c], "massimo": q[c]} for c in classi]
            serie.append({"nome": g, "punti": punti})
            righe_t += [[sottotitolo, g, c, None if q is None else round(100 * q[c], 2), n] for c in classi]
        pannelli.append({"sottotitolo": sottotitolo, "categorie": list(classi), "serie": serie, "percento": True, "unita": "% delle " + cosa if cosa == "distanze" else "%"})
    return pannelli, righe_t


def _arrotonda(v, percento):
    if v is None:
        return None
    return round(100 * v, 2) if percento else round(v, 3)


def _intero(x):
    if x is None or x == "":
        return None
    try:
        return int(float(str(x).replace(",", ".")))
    except ValueError:
        return None


def _componimenti_filtrati(studio: dict, righe: list[dict], ricalcola_scarto: bool = False) -> list[dict]:
    """La tabella per componimento ristretta ai componimenti che hanno
    versi fra le righe considerate (con il filtro dei versi sicuri); se
    `ricalcola_scarto` è vero, ricalcola anche misura di base e scarti
    sui soli versi filtrati."""
    from metrica.studio_corpus import _misura_di_base

    per_poesia: dict = {}
    for r in righe:
        per_poesia.setdefault(_componimento(r), []).append(r)
    uscita = []
    for c in studio["componimenti"]:
        chiave = (c.get("macrotesto") or c["raccolta"], _intero(c.get("posizione del componimento nella raccolta")), c["componimento"])
        if chiave not in per_poesia:
            continue
        if not ricalcola_scarto:
            uscita.append(c)
            continue
        copia = dict(c)
        misure = [r["misura in numero"] for r in per_poesia[chiave] if r["misura in numero"] is not None]
        base = _misura_di_base(misure)
        copia["misura di base"] = base
        if base is not None and misure:
            scarti = [abs(m - base) for m in misure]
            n = len(scarti)
            copia["quota entro la misura di base ±1"] = round(sum(1 for s in scarti if s <= 1) / n, 4)
            copia["quota entro la misura di base ±2"] = round(sum(1 for s in scarti if s <= 2) / n, 4)
            copia["quota fuori dalla misura di base ±2"] = round(sum(1 for s in scarti if s > 2) / n, 4)
            copia["scarto medio in sillabe"] = round(sum(scarti) / n, 3)
        else:
            for col in (
                "quota entro la misura di base ±1",
                "quota entro la misura di base ±2",
                "quota fuori dalla misura di base ±2",
                "scarto medio in sillabe",
            ):
                copia[col] = None
        uscita.append(copia)
    return uscita


def misure_per_la_mappa(studio: dict, solo_sicuri: bool = False) -> list[tuple[int, str, int]]:
    """Le misure presenti, con il nome e quanti versi: per la tendina della
    mappa degli ictus."""
    conti: dict = {}
    for r in studio["versi"]:
        r = normalizza(r)
        if solo_sicuri and r["affidabilità"] != SICURO:
            continue
        if r["misura in numero"] is not None:
            m = r["misura in numero"]
            conti.setdefault(m, [r["misura"], 0])[1] += 1
    return [(m, nome, n) for m, (nome, n) in sorted(conti.items())]


def csv_del_grafico(dati: dict) -> bytes:
    """La tabella del grafico come CSV per Excel (come la tabella verso per
    verso), con la provenienza nelle ultime colonne."""
    from metrica.studio_corpus import in_csv

    colonne = list(dati["colonne"]) + ["grafico", "corpus di riferimento", "versione del programma"]
    righe = [dict(zip(dati["colonne"], r), **{"grafico": dati["titolo"], "corpus di riferimento": dati["riferimento"], "versione del programma": dati["versione"]}) for r in dati["righe"]]
    return in_csv(righe, colonne)


def confronto_del_grafico(studio: dict, dati: dict, peso: str = "versi", solo_sicuri: bool = False, ampiezza: int = 10, rimescolamenti: int = 2000):
    """Il confronto contro il caso per un grafico con due o più gruppi, un
    passo alla volta (metrica/confronto_corpus.confronta_a_passi): produce
    (fatti, da fare) e, alla fine, {"frasi": [...], "righe": [...]}. Per i
    grafici senza voci da confrontare (ipotesi, scarto, andamento) le frasi
    lo dicono."""
    from metrica.confronto_corpus import confronta_a_passi

    if dati["quale"] == "ictus":
        famiglie = (dati["famiglia_ictus"],)
    else:
        famiglie = FAMIGLIE_DEL_CONFRONTO.get(dati["quale"])
    if len(dati["gruppi"]) < 2:
        yield {"frasi": ["Un solo gruppo: nessun confronto."], "righe": []}
        return
    if not famiglie:
        yield {"frasi": ["Per questo grafico il confronto contro il caso non è previsto."], "righe": []}
        return
    tabella = []
    for passo in confronta_a_passi(studio, dati["raggruppamento"], famiglie, peso, solo_sicuri, rimescolamenti, ampiezza=ampiezza):
        if isinstance(passo, list):
            tabella = passo
        else:
            yield passo
    frasi = []
    for famiglia in famiglie:
        righe = [r for r in tabella if r["famiglia"] == famiglia]
        if not righe:
            continue
        intera = next((r for r in righe if r["voce"] == "tutta la famiglia"), None)
        voci = [r for r in righe if r["voce"] != "tutta la famiglia"]
        nome = famiglia.split(": ", 1)[-1]
        if intera:
            frasi.append(f"{nome.capitalize()}, tutte le voci insieme: {intera['in parole']}.")
        if voci:
            prima = min(voci, key=lambda r: r["quota corretta"])
            frasi.append(f"La voce con la differenza meno frequente per caso è «{prima['voce']}»: {prima['in parole']}.")
        if righe[0]["avviso"]:
            frasi.append(righe[0]["avviso"])
    quanti = f"{rimescolamenti:,}".replace(",", ".")
    frasi.append(f"Rimescolamenti dei componimenti fra i gruppi: {quanti}, seme {tabella[0]['seme'] if tabella else ''}.")
    yield {"frasi": frasi, "righe": tabella}
