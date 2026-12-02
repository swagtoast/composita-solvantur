"""Preparazione dei dati tabellari e delle serie per i grafici dello studio di corpus.

Ogni grafico deriva esclusivamente dalle tabelle dello studio (`metrica/somme_corpus.py`
e `metrica/studio_corpus.py`), garantendo identità numerica fra visualizzazione
SVG/PNG, tabella a schermo e CSV esportato.
"""

from __future__ import annotations

from metrica.somme_corpus import (
    SICURO,
    _componimento,
    chiave_del_gruppo,
    ipotesi_per_gruppo,
    normalizza,
    raggruppa,
    somme,
)

# Catalogo completo dei moduli selezionabili nello studio di corpus:
# (chiave, titolo, descrizione breve, preselezionato di default).
MODULI_STUDIO = (
    (
        "misure",
        "Misure sillabiche e fasce metriche",
        "singole misure, ripartizione per fasce metriche e forbice d'incertezza sul reticolo",
        True,
    ),
    (
        "ipotesi",
        "Regimi metrici dei componimenti",
        "categorie dell'ipotesi vincente sul testo (misura unica, polimetria, verso lungo, piedi…)",
        True,
    ),
    (
        "ictus_per_verso",
        "Densità accentuale e intervalli fra ictus",
        "numero di ictus per verso e distanza in posizioni fra ictus consecutivi",
        True,
    ),
    (
        "figure",
        "Giunture vocaliche e figure prosodiche",
        "esito degli incontri vocalici (sinalefe/dialefe) e incidenza di dialefi, dieresi e sineresi",
        True,
    ),
    (
        "uscite",
        "Uscite del verso",
        "clausole piane, tronche, sdrucciole e bisdrucciole",
        True,
    ),
    (
        "endecasillabi",
        "Endecasillabi: tipi ritmici e classi del profilo",
        "profili canonici, distorti e anomali; tipi a maiore e a minore",
        False,
    ),
    (
        "ictus",
        "Mappa posizionale degli ictus per misura",
        "distribuzione sede per sede su una misura sillabica selezionabile",
        False,
    ),
    (
        "piedi_e_doppi",
        "Piedi ritmici e versi doppi o composti",
        "scansioni podiche, anacrusi/catalessi e partizioni in emistichi",
        False,
    ),
    (
        "andamento",
        "Andamento sequenziale nel macrotesto e diacronia",
        "serie per componimento, media mobile opzionale e andamento per anno",
        False,
    ),
    (
        "confronti",
        "Test di permutazione fra gruppi e correlazione diacronica",
        "rimescolamenti per componimento (correzione di Holm-Bonferroni) e correlazione di Spearman",
        False,
    ),
)

GRAFICI = tuple((chiave, titolo) for chiave, titolo, _, _ in MODULI_STUDIO if chiave != "confronti")
MODULI_PREDEFINITI = tuple(chiave for chiave, _, _, predef in MODULI_STUDIO if predef)

# Le classi del numero di ictus per verso e della distanza fra due ictus
# (in posizioni): l'ultima raccoglie anche i valori più alti.
CLASSI_ICTUS = ("0", "1", "2", "3", "4", "5", "6", "7 o più")
CLASSI_DISTANZA = ("1", "2", "3", "4", "5", "6 o più")

# Famiglie di somme associate a ciascun modulo (per i CSV riepilogativi e i test).
FAMIGLIE_SOMME_PER_MODULO = {
    "misure": ("misure", "misure: fasce", "misure: insiemi"),
    "ictus_per_verso": ("densità accentuale",),
    "figure": ("figure metriche ogni 100 versi", "figure metriche"),
    "uscite": ("uscite del verso",),
    "endecasillabi": ("endecasillabi: classe del profilo", "endecasillabi: tipo", "accenti"),
    "ictus": ("ictus: *",),
    "piedi_e_doppi": ("piedi", "piedi: tipo", "versi doppi e composti", "versi doppi: membri"),
}

# Le famiglie di voci su cui si esegue il confronto contro il caso, per singolo grafico.
FAMIGLIE_DEL_CONFRONTO = {
    "misure": ("misure", "misure: fasce"),
    "ictus_per_verso": ("densità accentuale",),
    "figure": ("figure metriche ogni 100 versi",),
    "uscite": ("uscite del verso",),
    "endecasillabi": ("endecasillabi: tipo", "endecasillabi: classe del profilo"),
    "piedi_e_doppi": ("piedi", "versi doppi e composti"),
}

VALORI_DELL_ANDAMENTO = (
    "misura media",
    "escursione sillabica interna",
    "numero medio di ictus per verso",
    "quota di versi di misura tradizionale",
    "quota di versi lunghi (oltre 11 sillabe)",
    "quota di versi a piedi",
)

VALORI_PERCENTUALI = frozenset(
    {
        "quota di versi di misura tradizionale",
        "quota di versi lunghi (oltre 11 sillabe)",
        "quota di versi a piedi",
    }
)

DESCRITTIVO = "Grafico descrittivo: non dipende dal corpus di riferimento."
FINESTRA = 5


def famiglie_somme_per_moduli(moduli) -> tuple[str, ...]:
    """Le famiglie di `somme_corpus` corrispondenti ai moduli selezionati
    (includendo sempre i conteggi di affidabilità)."""
    scelti = set(moduli)
    uscita: list[str] = []
    for chiave, _ in GRAFICI:
        if chiave in scelti:
            for f in FAMIGLIE_SOMME_PER_MODULO.get(chiave, ()):
                if f not in uscita:
                    uscita.append(f)
    uscita.append("affidabilità")
    return tuple(uscita)


def famiglie_confronto_per_moduli(moduli) -> tuple[str, ...]:
    """Le famiglie da sottoporre ai test globali di permutazione e Spearman
    in base ai moduli selezionati dall'utente."""
    scelti = set(moduli)
    uscita: list[str] = []
    mappa = {
        "misure": ("misure", "misure: fasce", "misure: insiemi"),
        "ictus_per_verso": ("densità accentuale",),
        "figure": ("figure metriche ogni 100 versi",),
        "uscite": ("uscite del verso",),
        "endecasillabi": ("endecasillabi: classe del profilo", "endecasillabi: tipo"),
        "ictus": ("ictus: *",),
        "piedi_e_doppi": ("piedi", "versi doppi e composti"),
    }
    for chiave, _ in GRAFICI:
        if chiave in scelti:
            for f in mappa.get(chiave, ()):
                if f not in uscita:
                    uscita.append(f)
    return tuple(uscita)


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


def _barre_da_somme(tabella: list[dict], famiglia: str, gruppi: list[str], percento: bool = True, voci_fisse=None) -> dict:
    """Categorie = voci della famiglia, serie = gruppi."""
    righe = [r for r in tabella if r["famiglia"] == famiglia]
    voci = list(voci_fisse) if voci_fisse is not None else list(dict.fromkeys(r["voce"] for r in righe))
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
    valutabili = [r for r in versi if r["misura in numero"] is not None]
    if not valutabili:
        return None
    misure = [r["misura in numero"] for r in valutabili]
    if quale in ("misura media", "misura sillabica media"):
        return sum(misure) / len(misure)
    if quale == "escursione sillabica interna":
        return float(max(misure) - min(misure))
    if quale == "numero medio di ictus per verso":
        return sum(len(_ictus_del_verso(r)) for r in valutabili) / len(valutabili)
    if quale == "quota di versi di misura tradizionale":
        return sum(2 <= m <= 11 for m in misure) / len(misure)
    if quale == "quota di versi lunghi (oltre 11 sillabe)":
        return sum(m > 11 for m in misure) / len(misure)
    if quale == "quota di versi a piedi":
        return sum(bool(r["piedi"]) for r in valutabili) / len(valutabili)
    raise ValueError(f"valore sconosciuto: {quale}")


def _incontri_vocalici(righe: list[dict], gruppi: list[str], per: str, ampiezza: int, peso: str) -> tuple[dict, list, int]:
    """Pannello impilato della ripartizione percentuale degli incontri vocalici
    interverbali fra sinalefe, dialefe tonica e dialefe atona."""
    categorie = ["sinalefe", "dialefe tonica", "dialefe atona"]
    per_gruppo: dict[str, list[dict]] = {g: [] for g in gruppi}
    for r in righe:
        per_gruppo.setdefault(chiave_del_gruppo(r, per, ampiezza), []).append(r)

    def conti_versi(vv: list[dict]):
        sin = sum(r.get("sinalefi") or 0 for r in vv)
        dt = sum(r.get("dialefi toniche") or 0 for r in vv)
        da = sum(r.get("dialefi atone") or 0 for r in vv)
        tot = sin + dt + da
        if tot == 0:
            return None, 0
        return {"sinalefe": sin / tot, "dialefe tonica": dt / tot, "dialefe atona": da / tot}, tot

    barre = []
    righe_t = []
    totale_incontri = 0
    for g in gruppi:
        vv = per_gruppo.get(g, [])
        if peso == "componimenti":
            poesie: dict = {}
            for r in vv:
                poesie.setdefault(_componimento(r), []).append(r)
            esiti = [conti_versi(p) for p in poesie.values()]
            validi = [q for q, t in esiti if q is not None]
            n_inc = sum(t for _, t in esiti)
            quote = {c: sum(q[c] for q in validi) / len(validi) for c in categorie} if validi else None
        else:
            quote, n_inc = conti_versi(vv)
        totale_incontri += n_inc
        pezzi = [{"categoria": c, "quota": quote[c] if quote else 0} for c in categorie]
        barre.append({"nome": g, "pezzi": pezzi})
        for c in categorie:
            righe_t.append(
                [
                    "incontri vocalici fra parole",
                    g,
                    c,
                    "% degli incontri vocalici",
                    None if quote is None else round(100 * quote[c], 2),
                ]
            )
    pannello = {
        "tipo": "impilate",
        "sottotitolo": "esito degli incontri vocalici fra parole (%)",
        "categorie": categorie,
        "barre": barre,
        "unita": "%",
    }
    return pannello, righe_t, totale_incontri


def grafico(
    studio: dict,
    quale: str,
    per: str = "raccolta",
    peso: str = "versi",
    solo_sicuri: bool = False,
    ampiezza: int = 10,
    misura: int | None = None,
    valore: str = VALORI_DELL_ANDAMENTO[0],
    finestra: int = FINESTRA,
    media_mobile: bool = False,
) -> dict:
    """I dati di un grafico: {"quale", "titolo", "tipo", "pannelli", "conteggi",
    "riferimento", "colonne", "righe" (la tabella dei numeri), "avvisi"}."""
    if quale not in dict(GRAFICI):
        raise ValueError(f"grafico sconosciuto: {quale}")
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
        base["avvisi"].append("Il foglio non presenta la colonna anno: il raggruppamento per anno non è disponibile.")

    if quale == "misure":
        tabella = somme(studio, per, peso, solo_sicuri, ampiezza, famiglie=("misure", "misure: fasce"))
        singole = _barre_da_somme(tabella, "misure", gruppi, percento=True)
        fasce = _barre_da_somme(tabella, "misure: fasce", gruppi, percento=True)
        pannelli = [
            dict(singole, sottotitolo="singole misure sillabiche", unita="%"),
            dict(fasce, sottotitolo="ripartizione per fasce metriche", unita="%"),
        ]
        righe_t = []
        for etichetta_p, d_p in (("singole misure", singole), ("fasce metriche", fasce)):
            for s in d_p["serie"]:
                for v, p in zip(d_p["categorie"], s["punti"]):
                    if p is None:
                        continue
                    righe_t.append([etichetta_p, s["nome"], v, round(100 * p["valore"], 2), round(100 * p["minimo"], 2), round(100 * p["massimo"], 2)])
        divergono = sorted(set(singole["divergono"]) | set(fasce["divergono"]))
        if divergono:
            base["avvisi"].append(
                "Con l'altra ponderazione il valore varia di oltre 10 punti per: "
                + "; ".join(divergono[:6])
                + (" e altri" if len(divergono) > 6 else "")
                + " (incidenza concentrata in pochi componimenti lunghi)."
            )
        colonne = ["pannello", "gruppo", "voce", "valore (%)", "forbice minima", "forbice massima"]
        base.update(tipo="barre", pannelli=pannelli, colonne=colonne, righe=righe_t)
        return base

    if quale == "uscite":
        tabella = somme(studio, per, peso, solo_sicuri, ampiezza, famiglie=("uscite del verso",))
        dati = _barre_da_somme(tabella, "uscite del verso", gruppi, percento=True)
        tieni = [i for i, c in enumerate(dati["categorie"]) if c in ("piana", "tronca", "sdrucciola", "bisdrucciola")]
        dati["categorie"] = [dati["categorie"][i] for i in tieni]
        for s in dati["serie"]:
            s["punti"] = [s["punti"][i] for i in tieni]
        colonne, righe_t = _tabella_barre(dati, "%")
        if dati["divergono"]:
            base["avvisi"].append(
                "Con l'altra ponderazione il valore varia di oltre 10 punti per: "
                + "; ".join(dati["divergono"][:6])
                + (" e altri" if len(dati["divergono"]) > 6 else "")
                + "."
            )
        base.update(tipo="barre", pannelli=[dict(dati, unita="%")], colonne=colonne, righe=righe_t)
        return base

    if quale == "figure":
        tabella = somme(studio, per, peso, solo_sicuri, ampiezza, famiglie=("figure metriche ogni 100 versi",))
        pannello_inc, righe_inc, n_incontri = _incontri_vocalici(righe, gruppi, per, ampiezza, peso)
        marcate_voci = ("dialefi toniche", "dialefi atone", "dieresi", "sineresi")
        dati_marcate = _barre_da_somme(tabella, "figure metriche ogni 100 versi", gruppi, percento=False, voci_fisse=marcate_voci)
        pannello_marcate = dict(
            dati_marcate,
            tipo="barre",
            sottotitolo="figure prosodiche marcate (ogni 100 versi)",
            unita="ogni 100 versi",
        )
        tutte_figure = _barre_da_somme(tabella, "figure metriche ogni 100 versi", gruppi, percento=False)
        righe_fig = []
        for s in tutte_figure["serie"]:
            for v, p in zip(tutte_figure["categorie"], s["punti"]):
                if p is None:
                    continue
                righe_fig.append(["figure ogni 100 versi", s["nome"], v, "ogni 100 versi", round(p["valore"], 2)])
        base["conteggi"] += f" Incontri vocalici fra parole: {n_incontri}."
        if tutte_figure["divergono"]:
            base["avvisi"].append(
                "Con l'altra ponderazione il valore varia sensibilmente per: "
                + "; ".join(tutte_figure["divergono"][:6])
                + (" e altri" if len(tutte_figure["divergono"]) > 6 else "")
                + "."
            )
        colonne = ["pannello", "gruppo", "voce", "unità", "valore"]
        base.update(tipo="barre", pannelli=[pannello_inc, pannello_marcate], colonne=colonne, righe=righe_inc + righe_fig)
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

    if quale == "ictus":
        presenti = misure_per_la_mappa(studio, solo_sicuri)
        misure_disponibili = {m for m, _, _ in presenti}
        if misura is None or (misure_disponibili and misura not in misure_disponibili):
            misura = misura_principale(studio, solo_sicuri)
        nome = next((r["misura"] for r in tutte if r["misura in numero"] == misura), f"verso di {misura}")
        famiglia = f"ictus: {nome}"
        tabella = somme(studio, per, peso, solo_sicuri, ampiezza, famiglie=(famiglia,))
        dati = _barre_da_somme(tabella, famiglia, gruppi)
        quanti = {r["gruppo"]: r["denominatore"] for r in tabella if r["famiglia"] == famiglia}
        celle = []
        for i, posizione in enumerate(dati["categorie"]):
            celle.append([None if s["punti"][i] is None else s["punti"][i]["valore"] for s in dati["serie"]])
        colonne = ["posizione"] + [f"{g} (% di {quanti.get(g, 0)} versi)" for g in gruppi]
        righe_t = [[p] + [None if v is None else round(100 * v, 1) for v in riga] for p, riga in zip(dati["categorie"], celle)]
        base["titolo"] = f"{titolo}: {nome}"
        base.update(
            tipo="mappa",
            pannelli=[{"righe": dati["categorie"], "colonne": gruppi, "celle": celle, "denominatori": [quanti.get(g, 0) for g in gruppi]}],
            colonne=colonne,
            righe=righe_t,
            famiglia_ictus=famiglia,
        )
        return base

    if quale == "endecasillabi":
        tabella = somme(studio, per, peso, solo_sicuri, ampiezza, famiglie=("endecasillabi: tipo", "endecasillabi: classe del profilo"))
        pannelli = []
        righe_t = []
        for famiglia, sottotitolo in (("endecasillabi: tipo", "tipi ritmici"), ("endecasillabi: classe del profilo", "classi del profilo")):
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
        if not sum(quanti.values()):
            base["avvisi"].append("Nessun endecasillabo presente nei versi selezionati.")
        else:
            base["conteggi"] += " Endecasillabi per gruppo: " + ", ".join(f"{g} {quanti.get(g, 0)}" for g in gruppi) + "."
        base.update(tipo="impilate", pannelli=pannelli, colonne=["pannello", "gruppo", "voce", "valore (%)", "forbice minima", "forbice massima"], righe=righe_t)
        return base

    if quale == "piedi_e_doppi":
        tabella = somme(
            studio,
            per,
            peso,
            solo_sicuri,
            ampiezza,
            famiglie=("piedi", "piedi: tipo", "versi doppi e composti", "versi doppi: membri"),
        )
        righe_incidenza = [
            r
            for r in tabella
            if (r["famiglia"] == "piedi" and r["voce"] == "versi a piedi")
            or (r["famiglia"] == "versi doppi e composti" and r["voce"] == "versi doppi o composti")
        ]
        valori_inc = {(r["gruppo"], r["voce"]): r for r in righe_incidenza}
        voci_inc = ["versi a piedi", "versi doppi o composti"]
        serie_inc = []
        righe_t = []
        for g in gruppi:
            punti = []
            for v in voci_inc:
                rr = valori_inc.get((g, v))
                punti.append(
                    None
                    if rr is None
                    else {"valore": rr["valore"], "minimo": rr["forbice minima"], "massimo": rr["forbice massima"], "divergono": rr["i due pesi divergono"]}
                )
                if rr is not None:
                    righe_t.append(["incidenza complessiva", g, v, round(100 * rr["valore"], 2)])
            serie_inc.append({"nome": g, "punti": punti})
        pannelli = [
            {
                "sottotitolo": "incidenza sui versi valutabili (%)",
                "categorie": voci_inc,
                "serie": serie_inc,
                "percento": True,
                "unita": "%",
            }
        ]
        for famiglia, sottotitolo in (
            ("piedi: tipo", "tipi di piede (% dei versi a piedi)"),
            ("versi doppi: membri", "partizioni in emistichi (% dei versi doppi o composti)"),
        ):
            dati_sub = _barre_da_somme(tabella, famiglia, gruppi, percento=True)
            if dati_sub["categorie"]:
                pannelli.append(dict(dati_sub, sottotitolo=sottotitolo, unita="%"))
                for s in dati_sub["serie"]:
                    for v, p in zip(dati_sub["categorie"], s["punti"]):
                        if p is not None:
                            righe_t.append([sottotitolo, s["nome"], v, round(100 * p["valore"], 2)])
        if len(pannelli) == 1 and not any(
            p and p["valore"] > 0 for s in serie_inc for p in s["punti"]
        ):
            base["avvisi"].append("Nei versi selezionati non compaiono sequenze podiche complete né partizioni di versi doppi o composti.")
        base.update(tipo="barre", pannelli=pannelli, colonne=["pannello", "gruppo", "voce", "valore (%)"], righe=righe_t)
        return base

    if quale == "andamento":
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
        percento = valore in VALORI_PERCENTUALI
        col_valore = f"{valore} (%)" if percento else valore
        x = list(range(1, len(chiavi) + 1))
        numeri = numeri_dei_componimenti(studio)
        rimandi = [numeri.get(k) for k in chiavi]
        if media_mobile:
            base["titolo"] = f"{titolo} (media mobile su {finestra} componimenti)"
            col_mobile = f"media mobile su {finestra} componimenti" + (" (%)" if percento else "")
            pannelli = [
                {
                    "x": x,
                    "y": mobili,
                    "y_poesia": valori,
                    "media_mobile": True,
                    "stacca_raccolte": True,
                    "inizi": inizi,
                    "poesie": rimandi,
                    "nomi": [k[2] for k in chiavi],
                    "asse_x": "componimenti nell'ordine del corpus",
                    "asse_y": f"{valore} (media su {finestra} componimenti)",
                    "percento": percento,
                }
            ]
            colonne = ["posto", "macrotesto", "componimento", col_valore, col_mobile]
            righe_t = [[i + 1, k[0], k[2], _arrotonda(v, percento), _arrotonda(m, percento)] for i, (k, v, m) in enumerate(zip(chiavi, valori, mobili))]
            base["avvisi"].append(f"Media mobile sulle ultime {finestra} poesie, ricalcolata all'interno di ciascuna raccolta.")
            base.update(tipo="linea", pannelli=pannelli, colonne=colonne, righe=righe_t)
            return base
        pannelli = [
            {
                "x": x,
                "y": valori,
                "y_poesia": valori,
                "inizi": inizi,
                "poesie": rimandi,
                "nomi": [k[2] for k in chiavi],
                "asse_x": "componimenti nell'ordine del corpus",
                "asse_y": f"{valore} (per componimento)",
                "percento": percento,
            }
        ]
        colonne = ["posto", "macrotesto", "componimento", col_valore]
        righe_t = [[i + 1, k[0], k[2], _arrotonda(v, percento)] for i, (k, v) in enumerate(zip(chiavi, valori))]
        # Con l'anno: lo stesso indicatore raccolta per raccolta nel tempo.
        anni: dict = {}
        for k in chiavi:
            anno = poesie[k][0].get("anno")
            if anno is not None:
                anni.setdefault((k[0], anno), []).extend(poesie[k])
        if anni:
            punti = sorted(((a, nome, _valore_della_poesia(v, valore)) for (nome, a), v in anni.items()), key=lambda t: (t[0], t[1]))
            pannelli.append(
                {
                    "x": [p[0] for p in punti],
                    "y": [p[2] for p in punti],
                    "etichette": [p[1] for p in punti],
                    "asse_x": "anno",
                    "asse_y": f"{valore} (per raccolta)",
                    "percento": percento,
                    "sottotitolo": "fra le raccolte nel tempo",
                }
            )
        base.update(tipo="linea", pannelli=pannelli, colonne=colonne, righe=righe_t)
        return base

    if quale == "ictus_per_verso":
        pannelli, righe_t = _ictus_per_verso(righe, gruppi, per, ampiezza, peso)
        base["avvisi"].append("Ictus = posizioni forti (´) della lettura selezionata; gli accenti non predeterminati (?) restano esclusi.")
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
    posizione debole intermedia…)."""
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
        (CLASSI_ICTUS, numero, "numero di ictus per verso", "versi"),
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


def _componimenti_filtrati(studio: dict, righe: list[dict]) -> list[dict]:
    """La tabella per componimento ristretta ai componimenti che hanno
    versi fra le righe considerate (con il filtro dei versi sicuri)."""
    per_poesia = {_componimento(r) for r in righe}
    uscita = []
    for c in studio["componimenti"]:
        chiave = (c.get("macrotesto") or c["raccolta"], _intero(c.get("posizione del componimento nella raccolta")), c["componimento"])
        if chiave in per_poesia:
            uscita.append(c)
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


def misura_principale(studio: dict, solo_sicuri: bool = False) -> int:
    """La misura più frequente nel corpus (a parità di occorrenze, la più breve)."""
    elenco = misure_per_la_mappa(studio, solo_sicuri)
    if not elenco:
        return 11
    return min(elenco, key=lambda t: (-t[2], t[0]))[0]


def csv_del_grafico(dati: dict) -> bytes:
    """La tabella del grafico come CSV per Excel (come la tabella verso per
    verso), con la provenienza nelle ultime colonne."""
    from metrica.studio_corpus import in_csv

    colonne = list(dati["colonne"]) + ["grafico", "corpus di riferimento", "versione del programma"]
    righe = [
        dict(zip(dati["colonne"], r), **{"grafico": dati["titolo"], "corpus di riferimento": dati["riferimento"], "versione del programma": dati["versione"]})
        for r in dati["righe"]
    ]
    return in_csv(righe, colonne)


def confronto_del_grafico(studio: dict, dati: dict, peso: str = "versi", solo_sicuri: bool = False, ampiezza: int = 10, rimescolamenti: int = 2000):
    """Il confronto contro il caso per un grafico con due o più gruppi, un
    passo alla volta (`metrica/confronto_corpus.confronta_a_passi`): produce
    `(fatti, da fare)` e, alla fine, `{"frasi": [...], "righe": [...]}`."""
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
    if not tabella:
        yield {"frasi": ["Dati insufficienti per il test di permutazione su questo grafico."], "righe": []}
        return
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
        if righe[0]["avviso"] and righe[0]["avviso"] not in frasi:
            frasi.append(righe[0]["avviso"])
    quanti = f"{rimescolamenti:,}".replace(",", ".")
    frasi.append(f"Rimescolamenti dei componimenti fra i gruppi: {quanti}, seme {tabella[0]['seme']}.")
    yield {"frasi": frasi, "righe": tabella}
