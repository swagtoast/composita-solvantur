"""Test end-to-end del pacchetto autonomo «Composita Solvantur.html».

Verifica che:
1. `scripts/costruisci_applicazione.py` generi un singolo file HTML valido,
   auto-contenuto, privo di testi o conteggi derivati da corpora protetti da
   diritto d'autore (`corpus/*.jsonl`, `regole/frequenze_ipotesi.yaml`,
   `regole/corpus_di_riferimento/*`, `regole/esclusioni_corpus.yaml`), di file
   di lavoro (`.md`) e di credenziali;
2. l'interfaccia HTML esponga la distinzione cromatica dei versi (`.verso-testo`
   in `#ffffff`), il caricamento semplificato del corpus di studio e l'opzione
   «Utilizza il corpus di studio anche come corpus di riferimento», senza alcun
   «corpus di riferimento predefinito»;
3. il blocco `#pacchetto-locale`, scompattato in una cartella isolata (come
   avviene in `/app` dentro Pyodide), esegua senza errori `#glue`, la scansione
   con dossier bibliografico puntuale (privo di stringhe `sha256:`), l'uso del
   corpus di studio come corpus di riferimento, lo studio a scala variabile e il
   caricamento di un corpus di riferimento esterno `.xlsx`.
"""

from __future__ import annotations

import base64
import gzip
import json
import os
import re
import sys
from pathlib import Path

from scripts.costruisci_applicazione import costruisci_file, costruisci_html

RADICE = Path(__file__).resolve().parent.parent


def _estrai_blocchi(html: str) -> tuple[dict, str]:
    m_pkg = re.search(r'<script id="pacchetto-locale" type="text/plain">(.*?)</script>', html, re.DOTALL)
    assert m_pkg is not None, "Manca il blocco #pacchetto-locale nell'HTML generato"
    pacchetto = json.loads(gzip.decompress(base64.b64decode(m_pkg.group(1).strip())).decode("utf-8"))

    m_glue = re.search(r'<script type="text/x-python" id="glue">(.*?)</script>', html, re.DOTALL)
    assert m_glue is not None, "Manca il blocco Python #glue nell'HTML generato"
    return pacchetto, m_glue.group(1)


def test_pacchetto_autonomo_contenuti_e_sicurezza(tmp_path: Path) -> None:
    uscita = tmp_path / "Composita Solvantur.html"
    generato = costruisci_file(RADICE, uscita=uscita, versione="1.0.1-test", ramo="master")
    assert generato == uscita
    html = uscita.read_text(encoding="utf-8")

    assert "github_pat_" not in html
    assert "ghp_" not in html
    assert "<title>Composita solvantur</title>" in html
    assert "--verso:#ffffff" in html
    assert "Utilizza il corpus di studio anche come corpus di riferimento" in html
    assert "Corpus di riferimento predefinito" not in html
    assert "Mengaldo" not in html

    # La rigenerazione è deterministica e idempotente.
    assert costruisci_html(RADICE, versione="1.0.1-test", ramo="master") == html

    pacchetto, _ = _estrai_blocchi(html)
    assert pacchetto["versione"] == "1.0.1-test"
    assert pacchetto["ramo"] == "master"

    testi = pacchetto["testi"]
    binari = pacchetto["binari"]

    assert not any(p.endswith(".jsonl") for p in testi)
    assert not any(p.endswith(".md") for p in testi)
    assert "regole/frequenze_ipotesi.yaml" not in testi
    assert "regole/esclusioni_corpus.yaml" not in testi
    assert not any(p.startswith("regole/corpus_di_riferimento") for p in testi)

    assert "metrica/sillabazione.py" in testi
    assert "metrica/scansione.py" in testi
    assert "metrica/studio_corpus.py" in testi
    assert "metrica/grafici_corpus.py" in testi
    assert "scripts/demo_menu.py" in testi
    assert "regole/scansione.yaml" in testi
    assert set(binari) == {
        "corpus/modello_corpus_di_studio.xlsx",
        "corpus/modello_corpus_di_riferimento.xlsx",
    }


def test_esecuzione_end_to_end_glue_in_ambiente_isolato(tmp_path: Path, monkeypatch) -> None:
    html = costruisci_html(RADICE, versione="1.0.1-test", ramo="master")
    pacchetto, codice_glue = _estrai_blocchi(html)

    app_dir = tmp_path / "app"
    for rel, contenuto in pacchetto["testi"].items():
        dest = app_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(contenuto, encoding="utf-8")
    for rel, b64 in pacchetto["binari"].items():
        dest = app_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(base64.b64decode(b64))

    cwd_precedente = Path.cwd()
    path_precedente = list(sys.path)
    monkeypatch.setenv("COMPOSITA_APP_DIR", str(app_dir))
    try:
        ambiente: dict = {"__name__": "__main__"}
        exec(compile(codice_glue, "<glue>", "exec"), ambiente)
        ambiente["VERSIONE"] = "1.0.1-test (master)"

        # 1. Modelli Excel scaricabili con un clic
        b64_studio = ambiente["modello_xlsx_b64"]("studio")
        b64_rif = ambiente["modello_xlsx_b64"]("riferimento")
        assert base64.b64decode(b64_studio)[:2] == b"PK"
        assert base64.b64decode(b64_rif)[:2] == b"PK"

        # 2. Lettura ravvicinata: scansione di un verso e riferimenti bibliografici puntuali senza hash
        menu_iniziale = json.loads(ambiente["sessione"]("[]"))
        assert not menu_iniziale["finito"]
        assert "Composita solvantur" in menu_iniziale["testo"]
        assert "sha256" not in menu_iniziale["testo"]

        scansione_e_fonti = json.loads(
            ambiente["sessione"](json.dumps(["2", "Sempre caro mi fu quest'ermo colle,", "r", "m"]))
        )
        assert not scansione_e_fonti["finito"]
        assert "endecasillabo" in scansione_e_fonti["testo"]
        assert "Menichetti, «Metrica italiana», 1993" in scansione_e_fonti["testo"]
        assert "sha256:" not in scansione_e_fonti["testo"]

        # 3. Caricamento del corpus di studio e opzione «Utilizza il corpus di studio anche come corpus di riferimento»
        ambiente["CORPUS_NUOVO"] = base64.b64decode(b64_studio)
        ambiente["NOME_CORPUS"] = "modello_corpus_di_studio.xlsx"

        # Senza riferimento scelto, studio_prepara guida l'utente senza errori di runtime
        prep_senza_rif = json.loads(ambiente["studio_prepara"]())
        assert "errore" in prep_senza_rif
        assert "Utilizza il corpus di studio anche come corpus di riferimento" in prep_senza_rif["errore"]

        # Attivazione della spunta «Utilizza il corpus di studio anche come corpus di riferimento»
        inizio_int = json.loads(ambiente["riferimento_da_studio_inizia"]())
        assert inizio_int["poesie"] >= 1
        while True:
            esito_int = json.loads(ambiente["corpus_di_riferimento_passo"](5))
            if esito_int["finito"]:
                break
        assert esito_int.get("errore", "") == ""
        assert ambiente["RIFERIMENTO_INTERNO"] is True
        assert "stesso corpus di studio" in ambiente["corpus_di_riferimento_in_uso"]()

        prep = json.loads(ambiente["studio_prepara"]())
        assert "errore" not in prep
        assert prep["interno"] is True

        avvio = json.loads(ambiente["studio_avvia"]("{}", True))
        assert avvio["totale"] >= 1
        assert avvio["esclusi"] == []
        for _ in range(avvio["totale"] + 2):
            passo = json.loads(ambiente["studio_passo"]())
            if passo["finito"]:
                break
        assert passo["finito"]

        opzioni = json.loads(ambiente["grafici_dallo_studio"]())
        assert "per" in opzioni and "grafici" in opzioni
        elenco = json.loads(ambiente["elenco_componimenti"]())
        assert len(elenco) == avvio["totale"]

        # Rimando diretto dall'elenco dei componimenti alla lettura ravvicinata + bibliografia del componimento
        lettura_comp = json.loads(ambiente["sessione_poesia"](1, json.dumps(["r"])))
        assert not lettura_comp["finito"]
        assert elenco[0]["componimento"] in lettura_comp["testo"]
        assert "Riferimenti bibliografici e lessicali" in lettura_comp["testo"]
        assert "sha256:" not in lettura_comp["testo"]

        # 4. Caricamento di un corpus di riferimento esterno da .xlsx
        inizio_rif = json.loads(
            ambiente["corpus_di_riferimento_inizia"]("modello_corpus_di_riferimento.xlsx", b64_rif)
        )
        assert inizio_rif["poesie"] >= 1
        while True:
            esito_rif = json.loads(ambiente["corpus_di_riferimento_passo"](5))
            if esito_rif["finito"]:
                break
        assert esito_rif.get("errore", "") == ""
        assert ambiente["RIFERIMENTO_INTERNO"] is False
        assert ambiente["PROFILI"] is not None
        assert ambiente["PROFILI"]["corpus"] == "modello_corpus_di_riferimento.xlsx"
    finally:
        os.chdir(cwd_precedente)
        sys.path[:] = path_precedente
