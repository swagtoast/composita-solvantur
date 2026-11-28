"""Test di regressione sui bug strutturali del motore prosodico e del lettore .xlsx."""

from __future__ import annotations

import io
import json
import zipfile

import pytest

from metrica.copertura import conta_parole_non_coperte
from metrica.corpus_nuovo import leggi_file
from metrica.giunture import vocali_finali, vocali_iniziali
from metrica.impronte_guida import NOMI, dove_sta_la_parola
from metrica.regole import (
    carica_desinenze_canepari,
    carica_lessico_accenti,
    carica_lessico_phonitalia,
    carica_lessico_stimato,
    carica_regole,
)
from metrica.reticolo import reticolo_del_verso
from metrica.scansione import posizioni
from metrica.scansione_sillabica import riga_dei_simboli, scansione_sillabica
from metrica.sillabazione import lettera_tonica, sillaba

REGOLE = carica_regole()
LESSICO = carica_lessico_accenti()
DESINENZE = carica_desinenze_canepari()
STIMATO = carica_lessico_stimato()
PHONITALIA = carica_lessico_phonitalia()
LIVELLI = (LESSICO, DESINENZE, STIMATO, PHONITALIA)
NESSI = REGOLE.dati.get("nessi_vocalici")
FORTE = "´"


@pytest.mark.parametrize(
    "parola, indice_atteso",
    [
        ("fior", 2),
        ("ciel", 2),
        ("vien", 2),
        ("uom", 1),
        ("qua", 2),
        ("qui", 2),
        ("mio", 1),
        ("follia", 4),
    ],
)
def test_lettera_tonica_unificata_su_dittonghi_e_labiovelari(parola, indice_atteso):
    r = sillaba(parola, LESSICO, DESINENZE, STIMATO, None, PHONITALIA, nessi_vocalici=NESSI)
    assert lettera_tonica(parola, r) == indice_atteso


def test_reticolo_dieresi_su_monosillabo_tronco_conserva_tonica_e_clausola():
    # Con dieresi eccezionale «fi-ór» resta tronco sull'ultima sillaba, non piano («fì-or»).
    ret = reticolo_del_verso("un bel fior", REGOLE, *LIVELLI)
    alternative = [l for l in ret.letture if l.scelte]
    assert alternative
    assert alternative[0].sillabe[-1] == ("fi", "or")
    assert alternative[0].clausola == "tronca"


def test_vocali_iniziali_uom_come_uomo():
    r = sillaba("uom", LESSICO, DESINENZE, STIMATO, None, PHONITALIA, nessi_vocalici=NESSI)
    assert vocali_iniziali("uom", r, REGOLE).vocali == "o"


def test_y_e_j_conservano_grafia_nelle_sillabe_e_nelle_giunture():
    r_molly = sillaba("Molly", LESSICO, DESINENZE, STIMATO, None, PHONITALIA, nessi_vocalici=NESSI)
    assert r_molly.sillabe == ("mol", "ly")
    r_empj = sillaba("empj", LESSICO, DESINENZE, STIMATO, None, PHONITALIA, nessi_vocalici=NESSI)
    assert r_empj.sillabe == ("em", "pj")
    assert vocali_finali("empj", r_empj, REGOLE).vocali == "i"

    scansione = posizioni("empj occhi", REGOLE, *LIVELLI)
    giunture = [b.giuntura for b in scansione.bivi if b.tipo == "sinalefe_dialefe"]
    assert len(giunture) == 1
    assert giunture[0].tipo == "v v́"

    ret = reticolo_del_verso("Molly e Lily", REGOLE, *LIVELLI)
    assert scansione_sillabica("Molly e Lily", ret.letture[0]) == "Mol | ly e | Li | ly"
    riga = riga_dei_simboli("Molly e Lily", ret.letture[0], FORTE)
    assert riga is not None and "´" in riga


def test_apostrofo_tipografico_in_tonica_da_accento_scritto():
    assert sillaba("com’è").accento_lessicale == sillaba("com'è").accento_lessicale is None
    assert sillaba("dov’è").accento_lessicale == sillaba("dov'è").accento_lessicale is None
    assert sillaba("d’oblìo").accento_lessicale == sillaba("d'oblìo").accento_lessicale == 1


@pytest.mark.parametrize(
    "parola, sillabe_attese",
    [
        ("enrico", ("en", "ri", "co")),
        ("amleto", ("am", "le", "to")),
        ("inconscio", ("in", "con", "scio")),
        ("solstizio", ("sol", "sti", "zio")),
        ("aprire", ("a", "pri", "re")),
    ],
)
def test_divisione_gruppi_consonantici_muta_cum_liquida_e_s_impura(parola, sillabe_attese):
    assert sillaba(parola).sillabe == sillabe_attese


def test_clausola_fonte_grafico_su_parola_sdrucciola_accentata():
    r = posizioni("come una fólgore", REGOLE, LESSICO)
    assert r.clausola == "sdrucciola"
    assert r.clausola_verificata is True
    assert r.clausola_fonte == "grafico"


def test_impronte_guida_riconosce_accento_scritto_e_cultismi():
    file_per_nome = dict(zip(NOMI, (REGOLE, LESSICO, DESINENZE, STIMATO, PHONITALIA)))
    righe_folgore: list[str] = []
    dove_sta_la_parola("fólgore", file_per_nome, righe_folgore.append)
    assert any("accento scritto nel testo" in r for r in righe_folgore)

    righe_nostalgia: list[str] = []
    dove_sta_la_parola("nostalgia", file_per_nome, righe_nostalgia.append)
    assert any("no-stal-GI-a" in r for r in righe_nostalgia)


def test_copertura_non_segna_forme_elise_o_accentate_come_scoperte(tmp_path):
    percorso = tmp_path / "corpus.jsonl"
    poesia = {"id": "0001", "versi": [{"n": 1, "testo": "dell'anima fólgore e città"}]}
    percorso.write_text(json.dumps(poesia, ensure_ascii=False) + "\n", encoding="utf-8")
    conta = conta_parole_non_coperte(str(percorso), REGOLE, LESSICO, desinenze=DESINENZE, lessico_stimato=STIMATO, lessico_phonitalia=PHONITALIA)
    assert conta == {}


def test_xlsx_senza_attributo_r_con_percorso_relativo_e_bom():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "xl/workbook.xml",
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Componimenti" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="../xl/worksheets/sheet1.xml"/></Relationships>',
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
            '<row><c t="inlineStr"><is><t>\ufeffautore</t></is></c>'
            '<c t="inlineStr"><is><t>raccolta</t></is></c>'
            '<c t="inlineStr"><is><t>componimento</t></is></c>'
            '<c t="inlineStr"><is><t>testo</t></is></c></row>'
            '<row><c t="inlineStr"><is><t>Franco Fortini</t></is></c>'
            '<c t="inlineStr"><is><t>Foglio di via</t></is></c>'
            '<c t="inlineStr"><is><t>Varsavia 1944</t></is></c>'
            '<c t="inlineStr"><is><t>Non piangete per noi</t></is></c></row>'
            "</sheetData></worksheet>",
        )
    poesie, avvisi = leggi_file("test.xlsx", buf.getvalue())
    assert avvisi == []
    assert len(poesie) == 1
    assert poesie[0]["poeta"] == "Franco Fortini"
    assert poesie[0]["versi"][0]["testo"] == "Non piangete per noi"
