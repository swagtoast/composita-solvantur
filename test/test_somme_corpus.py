# Verifica le somme per gruppo dello studio del corpus (metrica/somme_corpus.py)
# su un corpus finto: le somme dei gruppi tornano col totale, le quote stanno
# fra 0 e 1, la forbice contiene il valore, i denominatori sono giusti, e le
# somme dal CSV riletto sono le stesse.
import pytest

from metrica.somme_corpus import (
    COLONNE_SOMME,
    file_delle_somme,
    ipotesi_per_gruppo,
    raggruppa,
    raggruppamenti_utili,
    somme,
)
from metrica.studio_corpus import COLONNE_COMPONIMENTI, COLONNE_VERSI, da_csv, in_csv


def _verso(raccolta, anno, componimento, posto, misura, classe="", letture=None, affidabilita="sicuro", ictus=(), **altro):
    nomi = {7: "settenario", 9: "novenario", 10: "decasillabo", 11: "endecasillabo", 12: "dodecasillabo"}
    riga = {c: None for c in COLONNE_VERSI}
    riga.update(
        {
            "autore": "Autore Finto" if raccolta != "Terza" else "Altro Autore",
            "raccolta": raccolta,
            "macrotesto": raccolta,
            "sezione": "",
            "anno": anno,
            "componimento": componimento,
            "posizione del componimento nella raccolta": posto,
            "misura": nomi[misura],
            "misura in numero": misura,
            "classe del profilo": classe,
            "tipo di endecasillabo": "a maiore (6ª)" if classe == "canonico" else "",
            "letture possibili": letture or [f"{misura} {classe}".strip()],
            "forbice": bool(letture and len(letture) > 1),
            "affidabilità": affidabilita,
            "ictus": list(ictus),
            "clausola": "piana",
            "clausola stimata": "",
            "piedi": "",
            "anacrusi": "",
            "catalessi": "",
            "sinalefi": 1,
            "dialefi toniche": 0,
            "dialefi atone": 0,
            "dieresi": 0,
            "sineresi": 0,
            "contraccenti": 0,
        }
    )
    riga.update(altro)
    return riga


@pytest.fixture
def studio():
    versi = [
        _verso("Prima", 1941, "A", 1, 11, "canonico", ictus=(2, 6, 10)),
        _verso("Prima", 1941, "A", 1, 11, "anomalo", letture=["11 anomalo", "12"], affidabilita="con alternative", ictus=(3, 10)),
        _verso("Prima", 1941, "A", 1, 7, ictus=(2, 6)),
        _verso("Prima", 1941, "B", 2, 11, "canonico", ictus=(4, 10)),
        _verso("Seconda", 1965, "C", 1, 9, letture=["9", "10"], affidabilita="con alternative", ictus=(2, 5, 8)),
        _verso("Seconda", 1965, "C", 1, 12, sinalefi=3),
        _verso("Terza", None, "D", 1, 11, "distorto", ictus=(5, 10)),
    ]
    for n, r in enumerate(versi, 1):
        r["n"] = n
    componimenti = []
    for chiave in ("A", "B", "C", "D"):
        c = {k: None for k in COLONNE_COMPONIMENTI}
        primo = next(r for r in versi if r["componimento"] == chiave)
        c.update({k: primo[k] for k in ("autore", "raccolta", "anno", "componimento", "macrotesto", "sezione")})
        c["categoria dell'ipotesi"] = "misura unica" if chiave in "BD" else "polimetria"
        c["misura minima"] = 11
        c["misura massima"] = 11
        c["misura media"] = 11.0
        componimenti.append(c)
    return {"versi": versi, "componimenti": componimenti, "provenienza": {"corpus di riferimento": "Corpus di riferimento: prova."}}


def _voce(tabella, gruppo, voce):
    return next(r for r in tabella if r["gruppo"] == gruppo and r["voce"] == voce)


def test_gruppi_e_ordine(studio):
    assert [g for g, _ in raggruppa(studio["versi"], "raccolta")] == ["Prima", "Seconda", "Terza"]
    assert [g for g, _ in raggruppa(studio["versi"], "anno")] == ["1941", "1965", "senza anno"]
    assert [g for g, _ in raggruppa(studio["versi"], "intervallo di anni", 10)] == ["1940-1949", "1960-1969", "senza anno"]
    assert raggruppamenti_utili(studio) == ["tutto il corpus", "raccolta", "autore", "anno"]


def test_quote_forbice_e_denominatori(studio):
    for peso in ("versi", "componimenti"):
        for r in somme(studio, "raccolta", peso):
            assert r["forbice minima"] <= r["valore"] <= r["forbice massima"]
            if not r["famiglia"].endswith("ogni 100 versi"):
                assert 0 <= r["forbice minima"] and r["forbice massima"] <= 1
    tabella = somme(studio, "raccolta")
    endecasillabi = _voce(tabella, "Prima", "endecasillabo")
    assert endecasillabi["valore"] == 0.75 and endecasillabi["denominatore"] == 4
    # Il secondo verso potrebbe essere un dodecasillabo: la forbice scende a 2 su 4.
    assert endecasillabi["forbice minima"] == 0.5 and endecasillabi["forbice massima"] == 0.75
    anomali = _voce(tabella, "Prima", "anomalo")
    assert anomali["denominatore"] == 3 and anomali["numeratore"] == 1
    prima = _voce(tabella, "Prima", "sicuro")
    assert prima["versi del gruppo"] == 4 and prima["versi sicuri del gruppo"] == 3 and prima["componimenti del gruppo"] == 2
    # Ictus di 6ª fra gli endecasillabi della prima raccolta: 1 su 3.
    sesta = next(r for r in tabella if r["gruppo"] == "Prima" and r["famiglia"] == "ictus: endecasillabo" and r["voce"] == "6ª")
    assert sesta["valore"] == round(1 / 3, 4)
    assert _voce(tabella, "Seconda", "sinalefi")["valore"] == 200.0


def test_somme_dei_gruppi_e_totale(studio):
    totale = {(r["famiglia"], r["voce"]): r for r in somme(studio, "tutto il corpus")}
    for per in ("raccolta", "anno", "autore"):
        parti: dict = {}
        for r in somme(studio, per):
            chiave = (r["famiglia"], r["voce"])
            n, d = parti.get(chiave, (0, 0))
            parti[chiave] = (n + r["numeratore"], d + r["denominatore"])
        for chiave, (n, d) in parti.items():
            assert n == pytest.approx(totale[chiave]["numeratore"]) and d == totale[chiave]["denominatore"]


def test_peso_per_componimento(studio):
    endecasillabi = _voce(somme(studio, "raccolta", "componimenti"), "Prima", "endecasillabo")
    # A: 2 su 3, B: 1 su 1 → media 5/6; con il peso dei versi 3/4.
    assert endecasillabi["valore"] == round(5 / 6, 4) and endecasillabi["valore con l'altro peso"] == 0.75
    with pytest.raises(ValueError):
        somme(studio, "raccolta", "poesie")


def test_solo_versi_sicuri(studio):
    tabella = somme(studio, "raccolta", solo_sicuri=True)
    assert _voce(tabella, "Prima", "endecasillabo")["denominatore"] == 3
    assert _voce(tabella, "Prima", "endecasillabo")["versi del gruppo"] == 4


def test_ipotesi_e_fasce_metriche(studio):
    ipotesi = ipotesi_per_gruppo(studio, "raccolta")
    prima = {r["categoria dell'ipotesi"]: r["componimenti"] for r in ipotesi if r["gruppo"] == "Prima"}
    assert prima == {"polimetria": 1, "misura unica": 1}
    fasce = [r for r in somme(studio, "tutto il corpus") if r["famiglia"] == "misure: fasce"]
    assert sum(r["numeratore"] for r in fasce) == fasce[0]["denominatore"]
    assert sum(r["valore"] for r in fasce) == pytest.approx(1.0, abs=1e-3)


def test_dal_csv_le_stesse_somme(studio):
    riletto = {"versi": da_csv(in_csv(studio["versi"], COLONNE_VERSI)), "componimenti": studio["componimenti"], "provenienza": studio["provenienza"]}
    assert somme(riletto, "raccolta") == somme(studio, "raccolta")
    assert somme(riletto, "anno", "componimenti", True) == somme(studio, "anno", "componimenti", True)


def test_file(studio):
    file = file_delle_somme(studio, "prova.xlsx", "2026-11-04", ["raccolta"])
    assert [n for n, _ in file] == [
        "studio_prova_somme-per-raccolta_2026-11-04.csv",
        "studio_prova_ipotesi-per-raccolta_2026-11-04.csv",
    ]
    assert file[0][1].decode("utf-8-sig").splitlines()[0].split(";") == list(COLONNE_SOMME)
    senza_ipotesi = file_delle_somme(studio, "prova.xlsx", "2026-11-04", ["raccolta"], includi_ipotesi=False)
    assert [n for n, _ in senza_ipotesi] == ["studio_prova_somme-per-raccolta_2026-11-04.csv"]
