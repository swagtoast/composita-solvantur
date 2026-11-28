# Questo file verifica una convenzione di terminologia del progetto: nel codice il grado di certezza di un
# dato si chiama «affidabilità» (negli identificatori `affidabilita`), mai
# con il calco dall'inglese *confidence*. I testi dei poeti e i lessici
# delle parole sono dati e restano come sono: qui si guarda solo il codice.
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent

# Composto in due pezzi perché questo file non trovi sé stesso.
CALCO = "confiden" + "z"


def test_il_codice_dice_affidabilita_e_non_il_calco():
    trovati = []
    for cartella in ("metrica", "scripts", "test"):
        for percorso in sorted((RADICE / cartella).rglob("*.py")):
            righe = percorso.read_text(encoding="utf-8").splitlines()
            for n, riga in enumerate(righe, start=1):
                if CALCO in riga.lower():
                    trovati.append(f"{percorso.relative_to(RADICE)}:{n}")
    assert trovati == []
