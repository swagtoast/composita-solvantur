# Questo file verifica l'interfaccia a riga di comando (metrica/cli.py):
# che i sottocomandi diano l'output atteso, che la ricerca di poesie nel
# corpus funzioni per id/poeta/titolo/testo libero, e che i casi limite
# (nessuna corrispondenza, più corrispondenze) siano gestiti come previsto.
import json
import re

from metrica.cli import analizza_query, main, trova_poesie


def _scrivi_jsonl(tmp_path, poesie):
    """Crea, in una cartella temporanea usata solo per il test, un
    piccolo file "corpus" con le poesie indicate, nello stesso formato
    del vero corpus.jsonl."""
    percorso = tmp_path / "corpus.jsonl"
    with open(percorso, "w", encoding="utf-8") as f:
        for p in poesie:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    return percorso


def test_mostra_poesia_per_id(tmp_path, capsys):
    # Cercando per id esatto, il sottocomando deve stampare la scansione
    # completa della poesia trovata (qui verifichiamo solo che alcune
    # informazioni chiave compaiano nell'output).
    percorso = _scrivi_jsonl(
        tmp_path,
        [
            {
                "id": "0001",
                "poeta": "AUTORE",
                "titolo": "Titolo di prova",
                "raccolta": "Raccolta",
                "versi": [{"n": 1, "testo": "Nel mezzo del cammin di nostra vita"}],
            }
        ],
    )
    main(["mostra-poesia", str(percorso), "--id", "0001"])
    out = capsys.readouterr().out
    assert "AUTORE" in out
    assert "Titolo di prova" in out
    assert "endecasillabo" in out


def test_mostra_poesia_id_non_trovato_esce_con_errore(tmp_path):
    # Un id che non esiste nel corpus deve interrompere il programma con
    # un errore chiaro, non restituire un risultato vuoto in silenzio.
    percorso = _scrivi_jsonl(tmp_path, [])
    try:
        main(["mostra-poesia", str(percorso), "--id", "9999"])
        assert False, "doveva sollevare SystemExit"
    except SystemExit:
        pass


def _corpus_due_poesie(tmp_path):
    """Un piccolo corpus di prova con due poesie dello stesso poeta, utile
    per testare le ricerche che possono dare più di un risultato."""
    return _scrivi_jsonl(
        tmp_path,
        [
            {
                "id": "0001",
                "poeta": "GIUSEPPE UNGARETTI",
                "titolo": "Veglia",
                "raccolta": "L'allegria",
                "versi": [{"n": 1, "testo": "Nel mezzo del cammin di nostra vita"}],
            },
            {
                "id": "0002",
                "poeta": "GIUSEPPE UNGARETTI",
                "titolo": "Fratelli",
                "raccolta": "L'allegria",
                "versi": [{"n": 1, "testo": "Sempre caro mi fu quest'ermo colle"}],
            },
        ],
    )


def test_mostra_poesia_per_poeta_e_titolo(tmp_path, capsys):
    # Cercando per poeta E titolo insieme, deve trovare esattamente quella
    # poesia, non le altre dello stesso poeta.
    percorso = _corpus_due_poesie(tmp_path)
    main(["mostra-poesia", str(percorso), "--poeta", "ungaretti", "--titolo", "veglia"])
    out = capsys.readouterr().out
    assert "Veglia" in out
    assert "Fratelli" not in out


def test_mostra_poesia_corrispondenze_multiple_elenca_senza_analizzare(tmp_path, capsys):
    # Se la ricerca trova più di una poesia, il programma deve elencarle
    # per farle scegliere, senza analizzarne una a caso.
    percorso = _corpus_due_poesie(tmp_path)
    main(["mostra-poesia", str(percorso), "--poeta", "ungaretti"])
    out = capsys.readouterr().out
    assert "Trovate 2 poesie" in out
    assert "0001" in out and "0002" in out
    assert "endecasillabo" not in out  # nessuna analisi effettiva svolta


def test_analizza_query_con_virgola_separa_poeta_e_titolo():
    # Con la virgola, il testo prima va interpretato come poeta e quello
    # dopo come titolo.
    poeta, titolo, libero = analizza_query("alfonso gatto, il pacchetto di nazionali")
    assert poeta == "alfonso gatto"
    assert titolo == "il pacchetto di nazionali"
    assert libero is None


def test_analizza_query_senza_virgola_e_testo_libero():
    # Senza virgola, il testo intero va cercato sia nel poeta sia nel
    # titolo (campo "libero").
    poeta, titolo, libero = analizza_query("ungaretti")
    assert poeta is None
    assert titolo is None
    assert libero == "ungaretti"


def test_analizza_query_vuota():
    assert analizza_query("   ") == (None, None, None)


def test_trova_poesie_libero_cerca_in_poeta_o_titolo(tmp_path):
    # La ricerca "libera" deve trovare corrispondenze sia quando il testo
    # compare nel nome del poeta, sia quando compare nel titolo.
    percorso = _corpus_due_poesie(tmp_path)
    per_poeta = trova_poesie(str(percorso), libero="ungaretti")
    assert len(per_poeta) == 2
    per_titolo = trova_poesie(str(percorso), libero="veglia")
    assert len(per_titolo) == 1
    assert per_titolo[0]["titolo"] == "Veglia"


def test_scandisci_scrive_il_motivo_dei_bivi(tmp_path):
    # Il motivo di un bivio (le indicazioni di Menichetti confermate il
    # 2026-09-23) va anche nel file di dati, non solo nella stampa a
    # schermo: qui «ha» è fra i monosillabi che favoriscono la dialefe.
    percorso = _scrivi_jsonl(
        tmp_path,
        [{"id": "0001", "poeta": "A", "titolo": "T", "raccolta": "R",
          "versi": [{"n": 1, "testo": "che ha la luna"}, {"n": 2, "testo": "nostra amata terra"}]}],
    )
    uscita = tmp_path / "scansione.jsonl"
    main(["scandisci", str(percorso), "-o", str(uscita)])
    righe = [json.loads(r) for r in uscita.read_text(encoding="utf-8").splitlines()]
    bivi_ha = [b for b in righe[0]["bivi"] if b["tipo"] == "sinalefe_dialefe"]
    assert bivi_ha and all(b["motivo"] for b in bivi_ha)
    bivi_senza = [b for b in righe[1]["bivi"] if b["tipo"] == "sinalefe_dialefe"]
    assert bivi_senza and all(b["motivo"] is None for b in bivi_senza)


def test_scandisci_scrive_i_dati_della_giuntura(tmp_path):
    # Tipo della griglia di Menichetti, pausa, catena, costo della dialefe
    # e fattori (2026-10-06): dati per il reticolo, nel file di dati.
    percorso = _scrivi_jsonl(
        tmp_path,
        [{"id": "0001", "poeta": "A", "titolo": "T", "raccolta": "R",
          "versi": [{"n": 1, "testo": "la città, antica"}]}],
    )
    uscita = tmp_path / "scansione.jsonl"
    main(["scandisci", str(percorso), "-o", str(uscita)])
    riga = json.loads(uscita.read_text(encoding="utf-8").splitlines()[0])
    giunture = [b["giuntura"] for b in riga["bivi"] if b["tipo"] == "sinalefe_dialefe"]
    assert giunture == [
        {"tipo": "v́ v", "pausa": True, "catena": None, "costo": 3, "fattori": {"pausa_dopo_vocale_tonica": -1}}
    ]
    assert all(b["giuntura"] is None for b in riga["bivi"] if b["tipo"] == "sineresi_dieresi")


def test_mostra_verso_stampa_la_giuntura(capsys):
    main(["mostra-verso", "la città, antica"])
    uscita = capsys.readouterr().out
    assert "giuntura: tipo v́ v, con pausa, costo della dialefe 3 su 6, pausa dopo vocale tonica -1" in uscita


def _bivi_stampati(uscita):
    """Le righe dei bivi stampate da mostra-verso, come terne (tipo,
    posizione, parole)."""
    return re.findall(r"- (\S+) in posizione (\d+), (.+?): ", uscita)


def test_mostra_verso_conta_la_posizione_dei_bivi_da_1(capsys):
    # «voi» è la 4ª posizione,
    # e il programma scriveva 3 (l'indice interno, contato da 0).
    main(["mostra-verso", "corsa tra voi; e dici, dici dove,"])
    assert _bivi_stampati(capsys.readouterr().out) == [
        ("sineresi_dieresi", "4", "in «voi»"),
        ("sinalefe_dialefe", "4", "fra «voi» e «e»"),
    ]


def test_mostra_verso_posizioni_dei_bivi_dopo_le_sinalefi(capsys):
    # Dopo ogni sinalefe l'indice interno andava avanti di uno: «-to^ab-»
    # è la 9ª posizione e risultava 11. I bivi sono in ordine di verso, e
    # la catena è indicata con la parola di mezzo, non con il suo indice.
    # Dal 2026-10-14 «schiena» non ha più il bivio: la i dopo ch non si
    # divide (decalogo, §C.9).
    main(["mostra-verso", "con le mani alla schiena e il volto abbronzato"])
    uscita = capsys.readouterr().out
    assert _bivi_stampati(uscita) == [
        ("sinalefe_dialefe", "4", "fra «mani» e «alla»"),
        ("sinalefe_dialefe", "7", "fra «schiena» e «e»"),
        ("sinalefe_dialefe", "7", "fra «e» e «il»"),
        ("sinalefe_dialefe", "9", "fra «volto» e «abbronzato»"),
    ]
    assert uscita.count("in catena con «e»") == 2
    assert "parola 5" not in uscita


def test_scandisci_scrive_la_posizione_dei_bivi(tmp_path):
    # Nel file di dati «posizione» è quella del verso (da 1, nella lettura
    # di partenza); l'indice interno della sillaba resta, col suo nome.
    percorso = _scrivi_jsonl(
        tmp_path,
        [{"id": "0001", "poeta": "A", "titolo": "T", "raccolta": "R",
          "versi": [{"n": 1, "testo": "corsa tra voi; e dici, dici dove,"}]}],
    )
    uscita = tmp_path / "scansione.jsonl"
    main(["scandisci", str(percorso), "-o", str(uscita)])
    riga = json.loads(uscita.read_text(encoding="utf-8").splitlines()[0])
    assert sorted((b["tipo"], b["posizione"], b["indice_sillaba"], b["parole"]) for b in riga["bivi"]) == [
        ("sinalefe_dialefe", 4, 3, ["voi", "e"]),
        ("sineresi_dieresi", 4, 3, ["voi"]),
    ]


def test_scandisci_salta_il_peritesto(tmp_path):
    # Dal 2026-10-07 la data in calce (regole/peritesto_corpus.yaml) non è
    # un verso: scandisci non la scrive. Poesia 0213 del pilota, v. 70.
    percorso = _scrivi_jsonl(
        tmp_path,
        [{"id": "0213", "poeta": "A", "titolo": "T", "raccolta": "R",
          "versi": [{"n": 69, "testo": "nostra amata terra"}, {"n": 70, "testo": "Cotici il 16 agosto 1916"}]}],
    )
    uscita = tmp_path / "scansione.jsonl"
    main(["scandisci", str(percorso), "-o", str(uscita)])
    righe = [json.loads(r) for r in uscita.read_text(encoding="utf-8").splitlines()]
    assert [r["verso_n"] for r in righe] == [69]


def test_mostra_poesia_segnala_il_peritesto(tmp_path, capsys):
    percorso = _scrivi_jsonl(
        tmp_path,
        [{"id": "0213", "poeta": "A", "titolo": "T", "raccolta": "R",
          "versi": [{"n": 69, "testo": "nostra amata terra"}, {"n": 70, "testo": "Cotici il 16 agosto 1916"}]}],
    )
    main(["mostra-poesia", str(percorso), "--id", "0213"])
    assert "peritesto, fuori dalla scansione" in capsys.readouterr().out


def test_scandisci_scrive_le_impronte_di_tutti_i_file(tmp_path):
    percorso = _scrivi_jsonl(
        tmp_path,
        [{"id": "0001", "poeta": "A", "titolo": "T", "raccolta": "R", "versi": [{"n": 1, "testo": "nostra amata terra"}]}],
    )
    uscita = tmp_path / "scansione.jsonl"
    main(["scandisci", str(percorso), "-o", str(uscita)])
    riga = json.loads(uscita.read_text(encoding="utf-8").splitlines()[0])
    assert set(riga["impronte"]) == {
        "regole", "lessico_verificato", "desinenze", "lessico_stimato", "lessico_phonitalia", "peritesto",
    }
    assert all(h.startswith("sha256:") for h in riga["impronte"].values())


def test_la_demo_scandisce_come_mostra_poesia(tmp_path, capsys):
    # La demo usa tutti i livelli di lessico (incluso PhonItalia) e coincide
    # con l'uscita del sottocomando `mostra-poesia`.
    import subprocess
    import sys
    from pathlib import Path

    if Path("corpus/poesie_pilota.jsonl").exists():
        demo = subprocess.run(
            [sys.executable, "scripts/demo.py", "ungaretti,", "dolina notturna"],
            capture_output=True, text=True, check=True,
        ).stdout
        main(["mostra-poesia", "corpus/poesie_pilota.jsonl", "--id", "0217"])
    else:
        percorso = _scrivi_jsonl(
            tmp_path,
            [{
                "id": "0001", "poeta": "GIACOMO LEOPARDI", "titolo": "L'infinito", "raccolta": "Canti",
                "versi": [
                    {"n": 1, "strofa": 1, "testo": "Sempre caro mi fu quest'ermo colle,"},
                    {"n": 2, "strofa": 1, "testo": "e questa siepe, che da tanta parte"},
                ],
            }],
        )
        demo = subprocess.run(
            [sys.executable, "scripts/demo.py", "--corpus", str(percorso), "leopardi,", "infinito"],
            capture_output=True, text=True, check=True,
        ).stdout
        main(["mostra-poesia", str(percorso), "--id", "0001"])
    assert demo.rstrip().endswith(capsys.readouterr().out.rstrip())


def test_mostra_poesia_avvisa_solo_la_clausola_presunta(tmp_path, capsys):
    # Avviso esplicito solo se l'accento finale è stimato da espeak-ng o ignoto.
    percorso = _scrivi_jsonl(
        tmp_path,
        [
            {
                "id": "0001",
                "poeta": "AUTORE",
                "titolo": "Titolo",
                "raccolta": "Raccolta",
                "versi": [
                    {"n": 1, "testo": "una grande nuvola"},
                    {"n": 2, "testo": "e lanciava la sua frombula"},
                ],
            }
        ],
    )
    main(["mostra-poesia", str(percorso), "--id", "0001"])
    righe = capsys.readouterr().out.splitlines()
    assert not any("verificata" in riga for riga in righe)
    assert sum("clausola presunta" in riga for riga in righe) == 1


def test_mostra_verso_senza_avviso_per_phonitalia(capsys):
    main(["mostra-verso", "una grande nuvola"])
    uscita = capsys.readouterr().out
    assert "clausola: sdrucciola\n" in uscita


def test_mostra_verso_con_avviso_per_la_clausola_presunta(capsys):
    main(["mostra-verso", "e lanciava la sua frombula"])
    assert "clausola: piana (presunta)" in capsys.readouterr().out


def test_scandisci_scrive_la_fonte_della_clausola(tmp_path):
    percorso = _scrivi_jsonl(
        tmp_path,
        [{"id": "0001", "poeta": "A", "titolo": "T", "raccolta": "R", "versi": [{"n": 1, "testo": "una grande nuvola"}]}],
    )
    uscita = tmp_path / "uscita.jsonl"
    main(["scandisci", str(percorso), "-o", str(uscita)])
    riga = json.loads(uscita.read_text(encoding="utf-8").splitlines()[0])
    assert riga["clausola_fonte"] == "phonitalia"
    assert riga["clausola_verificata"] is False
