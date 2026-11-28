#!/usr/bin/env python3
"""Costruisce il file singolo auto-contenuto «Composita Solvantur.html».

Impacchetta in un blocco compresso (`gzip` + `base64`) incorporato nella pagina:
- tutti i moduli Python di `metrica/` e il menù interattivo `scripts/demo_menu.py`;
- le regole metriche e i lessici fonologici di `regole/`;
- i due modelli Excel `corpus/modello_corpus_di_studio.xlsx` e
  `corpus/modello_corpus_di_riferimento.xlsx`.

Non include mai testi poetici o conteggi derivati da corpora protetti da diritto
d'autore (`corpus/*.jsonl`, `regole/frequenze_ipotesi*.yaml`,
`regole/corpus_di_riferimento/*`, `regole/esclusioni_corpus.yaml`) né documenti
di lavoro. Il file generato si apre con un semplice doppio clic su macOS e
Windows in qualsiasi browser moderno, senza terminale e senza token.
"""

from __future__ import annotations

import argparse
import base64
import gzip
import json
import re
import subprocess
from pathlib import Path

RADICE_PREDEFINITA = Path(__file__).resolve().parent.parent
SORGENTE_HTML = Path("web") / "composita-solvantur.html"
USCITA_PREDEFINITA = "Composita Solvantur.html"

SEGNAPOSTO_GLUE = '<script type="text/x-python" id="glue">'
RE_PACCHETTO_ESISTENTE = re.compile(
    r'<script id="pacchetto-locale" type="text/plain">.*?</script>\s*',
    re.DOTALL,
)

FILE_REGOLE_ESCLUSI = {
    "frequenze_ipotesi.yaml",
    "esclusioni_corpus.yaml",
}

MODELLI_BINARI = (
    "corpus/modello_corpus_di_studio.xlsx",
    "corpus/modello_corpus_di_riferimento.xlsx",
)


def _info_git(radice: Path) -> tuple[str, str]:
    """Ricava versione e ramo dal repository Git, con ripiego stabile."""
    versione = "1.0.0"
    ramo = "master"
    try:
        ramo_out = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=radice,
            capture_output=True,
            text=True,
            check=False,
        )
        if ramo_out.returncode == 0 and ramo_out.stdout.strip():
            ramo = ramo_out.stdout.strip()
        commit_out = subprocess.run(
            ["git", "log", "-1", "--format=%h %cs"],
            cwd=radice,
            capture_output=True,
            text=True,
            check=False,
        )
        if commit_out.returncode == 0 and commit_out.stdout.strip():
            parti = commit_out.stdout.strip().split()
            if len(parti) == 2:
                sha, data = parti
                g_m_a = "/".join(reversed(data.split("-")))
                versione = f"1.0.0 ({sha} del {g_m_a})"
            else:
                versione = f"1.0.0 ({parti[0]})"
    except OSError:
        pass
    return versione, ramo


def raccogli_pacchetto(
    radice: Path = RADICE_PREDEFINITA,
    versione: str | None = None,
    ramo: str | None = None,
) -> dict:
    """Raccoglie i file di testo e i modelli binari per l'applicazione autonoma."""
    radice = radice.resolve()
    ver_git, ramo_git = _info_git(radice)
    versione_finale = versione or ver_git
    ramo_finale = ramo or ramo_git

    percorsi_testo: list[Path] = []
    percorsi_testo.extend(sorted((radice / "metrica").glob("*.py")))
    percorsi_testo.append(radice / "scripts" / "demo_menu.py")
    percorsi_testo.extend(
        p
        for p in sorted((radice / "regole").glob("*.yaml"))
        if p.name not in FILE_REGOLE_ESCLUSI and not p.name.startswith("frequenze_ipotesi")
    )

    testi: dict[str, str] = {}
    for percorso in percorsi_testo:
        rel = percorso.relative_to(radice).as_posix()
        if rel.endswith(".jsonl") or rel.endswith(".md") or "corpus_di_riferimento/" in rel:
            raise ValueError(f"File non ammesso nel pacchetto autonomo: {rel}")
        if not percorso.is_file():
            raise FileNotFoundError(f"File richiesto mancante: {percorso}")
        testi[rel] = percorso.read_text(encoding="utf-8")

    binari: dict[str, str] = {}
    for rel in MODELLI_BINARI:
        percorso = radice / rel
        if not percorso.is_file():
            raise FileNotFoundError(f"Modello binario mancante: {percorso}")
        binari[rel] = base64.b64encode(percorso.read_bytes()).decode("ascii")

    return {
        "versione": versione_finale,
        "ramo": ramo_finale,
        "testi": testi,
        "binari": binari,
    }


def codifica_pacchetto(pacchetto: dict) -> str:
    """Serializza il pacchetto in JSON compresso con gzip deterministico e base64."""
    dati_json = json.dumps(
        pacchetto,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    compresso = gzip.compress(dati_json, compresslevel=9, mtime=0)
    return base64.b64encode(compresso).decode("ascii")


def costruisci_html(
    radice: Path = RADICE_PREDEFINITA,
    versione: str | None = None,
    ramo: str | None = None,
) -> str:
    """Restituisce l'HTML completo dell'applicazione autonoma."""
    radice = radice.resolve()
    sorgente = radice / SORGENTE_HTML
    html = sorgente.read_text(encoding="utf-8")
    html = RE_PACCHETTO_ESISTENTE.sub("", html)
    if SEGNAPOSTO_GLUE not in html:
        raise ValueError(f"Segnaposto {SEGNAPOSTO_GLUE!r} non trovato in {sorgente}")

    pacchetto = raccogli_pacchetto(radice, versione=versione, ramo=ramo)
    b64 = codifica_pacchetto(pacchetto)
    blocco = f'<script id="pacchetto-locale" type="text/plain">{b64}</script>\n\n'
    return html.replace(SEGNAPOSTO_GLUE, blocco + SEGNAPOSTO_GLUE, 1)


def costruisci_file(
    radice: Path = RADICE_PREDEFINITA,
    uscita: Path | None = None,
    versione: str | None = None,
    ramo: str | None = None,
) -> Path:
    """Scrive su disco il file singolo `Composita Solvantur.html`."""
    radice = radice.resolve()
    destinazione = (uscita or (radice / USCITA_PREDEFINITA)).resolve()
    html = costruisci_html(radice, versione=versione, ramo=ramo)
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    destinazione.write_text(html, encoding="utf-8")
    return destinazione


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Genera il file singolo auto-contenuto «Composita Solvantur.html»."
    )
    parser.add_argument(
        "-o",
        "--uscita",
        type=Path,
        default=None,
        help=f"Percorso del file HTML da generare (predefinito: {USCITA_PREDEFINITA}).",
    )
    parser.add_argument("--versione", default=None, help="Stringa di versione da incorporare.")
    parser.add_argument("--ramo", default=None, help="Nome del ramo da incorporare.")
    args = parser.parse_args(argv)

    destinazione = costruisci_file(
        RADICE_PREDEFINITA,
        uscita=args.uscita,
        versione=args.versione,
        ramo=args.ramo,
    )
    dim_mb = destinazione.stat().st_size / (1024 * 1024)
    print(f"Generato: {destinazione} ({dim_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
