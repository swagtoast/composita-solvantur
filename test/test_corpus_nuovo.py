# Verifica il lettore del corpus nuovo (metrica/corpus_nuovo.py): righe del
# foglio, strofe, avvisi, e la lettura di un vero .xlsx e di un .csv.
import io
import zipfile

from metrica.corpus_nuovo import leggi_file, leggi_righe

INTESTAZIONE = ["autore", "raccolta", "componimento", "testo", "indicazioni di formattazione"]


def test_righe_strofe_e_avvisi():
    poesie, avvisi = leggi_righe(
        [
            INTESTAZIONE,
            ["Mario Rossi", "Prime prove", "Sera", "  Nel mezzo d'un cammino\nresto  fermo\n\ne ascolto.", "corsivo"],
            ["Mario Rossi", "Prime prove", "Vuota", ""],
            ["", "Prime prove", "", "chiaro il sole"],
        ]
    )
    assert [p["titolo"] for p in poesie] == ["Sera", "riga 4"]
    assert any("Vuota" in a for a in avvisi) and any("autore" in a for a in avvisi)
    sera = poesie[0]
    assert sera["id"] == "nuovo-001" and sera["poeta"] == "Mario Rossi" and sera["raccolta"] == "Prime prove"
    assert [v["testo"] for v in sera["versi"]] == ["Nel mezzo d’un cammino", "resto fermo", "e ascolto."]
    assert [v["strofa"] for v in sera["versi"]] == [1, 1, 2] and sera["n_strofe"] == 2


def test_colonne_mancanti():
    assert leggi_righe([["autore", "testo"], ["x", "y"]])[0] == []
    assert leggi_file("x.csv", b"")[0] == []


def test_csv_con_testo_su_piu_righe():
    dati = '﻿"autore";"raccolta";"componimento";"testo"\n"A";"R";"T";"uno\ndue\n\ntre"\n'.encode()
    poesie, _ = leggi_file("c.csv", dati)
    assert [v["strofa"] for v in poesie[0]["versi"]] == [1, 1, 2]


def test_xlsx_minimo():
    def foglio(righe):
        celle = "".join(
            f'<row r="{i}">' + "".join(f'<c r="{"ABCD"[j]}{i}" t="inlineStr"><is><t>{t}</t></is></c>' for j, t in enumerate(r)) + "</row>"
            for i, r in enumerate(righe, 1)
        )
        return f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{celle}</sheetData></worksheet>'

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Componimenti" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", foglio([INTESTAZIONE[:4], ["A", "R", "T", "uno\ndue"]]))
    poesie, avvisi = leggi_file("c.xlsx", buf.getvalue())
    assert not avvisi and poesie[0]["n_versi"] == 2


# --- Colonne facoltative (2026-11-04, studi di corpus) ---------------------

from metrica.corpus_nuovo import AVVISO_SENZA_ANNO, ha_anno, macrotesti, nome_macrotesto


def test_senza_anno_come_prima():
    poesie, avvisi = leggi_righe([["autore", "raccolta", "componimento", "testo"], ["A", "R", "T", "uno\ndue"]])
    assert not avvisi and not ha_anno(poesie)
    assert "anno" not in poesie[0] and "sezione" not in poesie[0] and "redazione" not in poesie[0]
    assert "anno" in AVVISO_SENZA_ANNO


def test_anno_e_nomi_alternativi():
    intestazione = ["Autore", "Raccolta", "Sezione", "Componimento", "Testo", "Anno  Prima Edizione", "Anno redazione", "peritesto"]
    poesie, avvisi = leggi_righe(
        [
            intestazione,
            ["A", "R", "Uno", "T1", "uno", "1941.0", "1966", "x"],
            ["A", "R", "Uno", "T2", "due", " 1941 ", "", ""],
            ["A", "R", "Due", "T3", "tre", "verso il 1940", "", ""],
        ]
    )
    assert [p["anno"] for p in poesie] == [1941, 1941, None]
    assert poesie[0]["redazione"] == "1966" and poesie[1]["redazione"] == ""
    assert [p["sezione"] for p in poesie] == ["Uno", "Uno", "Due"]
    assert len(avvisi) == 1 and "riga 4" in avvisi[0] and "T3" in avvisi[0]


def test_anno_preferito_a_anno_prima_edizione():
    poesie, _ = leggi_righe([["autore", "raccolta", "componimento", "testo", "anno prima edizione", "anno"], ["A", "R", "T", "v", "1900", "1950"]])
    assert poesie[0]["anno"] == 1950


def test_stessa_raccolta_in_due_edizioni():
    intestazione = ["autore", "raccolta", "componimento", "testo", "anno"]
    poesie, _ = leggi_righe(
        [
            intestazione,
            ["U", "L'Allegria", "Fiume", "a", "1942"],
            ["U", "L'Allegria", "Fiume", "b", "1916"],
            ["U", "Inedite", "X", "c", "1930"],
            ["U", "Inedite", "Y", "d", "1925"],
            ["V", "Senza", "Z", "e", ""],
        ]
    )
    gruppi, avvisi = macrotesti(poesie)
    chiavi = [k for k, _ in gruppi]
    # In ordine di anno; le inedite con anni diversi restano un macrotesto solo;
    # la raccolta senza anno va in fondo.
    assert chiavi == [("U", "L’Allegria", 1916), ("U", "Inedite"), ("U", "L’Allegria", 1942), ("V", "Senza")]
    assert len(avvisi) == 1 and "edizioni" in avvisi[0]
    assert nome_macrotesto(chiavi[0]) == "L’Allegria (1916)" and nome_macrotesto(chiavi[1]) == "Inedite"
