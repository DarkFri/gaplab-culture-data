# GapLab – Famosi online, vuoti dal vivo?

Square Heritage 2026 · Culture Data Challenge – Datathon · Team GapLab (Francesco Infarinato, Domenico Milone – ITS Academy Steve Jobs)

🥇 **Progetto vincitore** della Culture Data Challenge (Xenia Progetti, Polo XhiveLabs, novembre 2026).

![Attestato di merito: 1° posto alla Culture Data Challenge – Datathon, Square Heritage 2026](img/attestato_culture_data_challenge_2026.jpg)

Confronto tra l'attenzione online (visualizzazioni delle voci Wikipedia) e i visitatori reali dei luoghi della cultura regionali siciliani, 2016–2019, con un **indice di gap** per sito: quali siti ricevono molti meno visitatori di quanto il loro interesse online farebbe prevedere (sottoutilizzati) e quali molti di più (sotto pressione).

## Risultati principali

| Misura | Valore |
|---|---|
| Correlazione di Spearman letture–visitatori | ρ = 0,66 / 0,70 / 0,69 / 0,69 (2016–2019; n = 59 / 62 / 61 / 59), p < 10⁻⁷ |
| Varianza spiegata (log-log) | R² = 0,51–0,53 |
| Siti sottoutilizzati / in linea / sotto pressione | 19 / 31 / 17 su 67 (soglie: metà e doppio dei visitatori attesi) |
| Stabilità del gap | r = 0,93–0,98 tra anni consecutivi; 39 siti su 51 nella stessa classe in tutti e quattro gli anni |
| Vicinanza ai grandi attrattori | Castello Eurialo 5 km e Megara Hyblaea 17 km dalla Neapolis; Morgantina 15 km dalla Villa Romana del Casale |
| Validazione visitatori | 80/80 subtotali; 162/162 trascrizione = estrazione; 212/226 valori uguali tra i due report dello stesso anno |

## Il mio ruolo

Ho organizzato il lavoro del team e realizzato la maggior parte del progetto: raccolta ed estrazione dei dati dai PDF regionali, abbinamento con Wikipedia, analisi statistica, codice, grafici, verifica dei risultati e documentazione.

## Dati

| File | Contenuto | Fonte e licenza |
|---|---|---|
| `data/raw/fruizione/FRUIZIONE_*.pdf` | I quattro report originali 2015–2016, 2016–2017, 2017–2018, 2018–2019 | Regione Siciliana, Dip. Beni Culturali e Identità Siciliana ([pagina](https://www2.regione.sicilia.it/beniculturali/dirbenicult/musei/museifruizione.html)) |
| `data/fruizione_2018_2019.csv` | Trascrizione manuale degli 81 siti 2018–2019 (colonna TOTALE, esclusi i "provenienti da altri siti"); è anche l'anagrafica dei siti | Elaborazione GapLab |
| `data/fruizione_2016_2019.csv` | Serie validata 2016–2019 per sito, usata nelle analisi | Generata da `08_valida_fruizione.py` |
| `data/processed/validazione_*.csv`, `abbinamento_pdf_siti.csv` | Esiti dei controlli sui dati di fruizione | Generati da `07` e `08` |
| `data/processed/note_pdf.csv` | Tutte le note dei 4 PDF collegate alla riga del sito: base della regola R2 | Generato da `07` |
| `data/raw/coordinate.json`, `data/processed/coordinate_siti.csv` | Coordinate dei siti (voce Wikipedia, altrimenti Wikidata, altrimenti comune), con controllo di distanza dal comune | Wikipedia CC BY-SA, Wikidata CC0; generato da `09` |
| `data/raw/geo/limits_IT_regions.geojson` | Confini regionali ISTAT al 1/1/2026 | [openpolis/geojson-italy](https://github.com/openpolis/geojson-italy), CC BY |
| `data/siti.csv` | Abbinamento sito → voce di it.wikipedia, con qualità dell'abbinamento (esatta / ampia / proxy / nessuna) | Elaborazione GapLab |
| `data/raw/wiki/*.json` | Cache delle risposte della Wikimedia Pageviews API | Wikimedia, CC0 |
| `data/processed/*.csv` | Tutti i risultati intermedi e finali | Generati dagli script |

## Pipeline

Requisiti: Python 3.12, `pandas`, `numpy`, `scipy`, `requests`, `matplotlib`, `pdfplumber`, `pypdf`.

```
pip install pandas numpy scipy requests matplotlib pdfplumber pypdf
python src/07_estrai_fruizione.py        # estrae i 4 PDF regionali e le loro note; controlli riga e subtotali → fruizione_estratta.csv, note_pdf.csv
python src/08_valida_fruizione.py        # doppia fonte e trascrizione vs estrazione → data/fruizione_2016_2019.csv
python src/00_cerca_titoli.py            # supporto: cerca voci Wikipedia candidate per i siti non abbinati
python src/01_pageviews.py               # scarica le visualizzazioni IT + EN (redirect inclusi) → pageviews_*.csv
python src/02b_verifica_correlazione.py  # verifica di rho e p-value in 3 modi (formula, scipy, permutazione)
python src/03_correlazione.py            # correlazioni con IC bootstrap → correlazioni.csv
python src/04_gap.py                     # indice di gap per sito → gap_index.csv, gap_modelli.csv, gap_stabilita.csv, gap_per_anno.csv
python src/05_grafici.py                 # grafici → output/
python src/06_approfondimenti.py         # backtest, quota lettori EN, andamento 2019–2025 → approfondimenti_sintesi.csv
python src/09_coordinate.py              # coordinate dei siti da Wikipedia/Wikidata → coordinate_siti.csv
python src/10_grafici_extra.py           # stabilità del gap (2016 contro 2019) e mappa; elaborato 2 su due pagine → output/
```

`01_pageviews.py` riusa la cache in `data/raw/wiki/`: senza connessione tutti gli altri passi girano comunque.

## Regole di inclusione

1. **R1** – il sito ha almeno una voce Wikipedia (81 → 71).
2. **R2** – si esclude l'anno se il sito ha aperto, chiuso o funzionato solo per eventi per almeno due mesi, secondo le note dei PDF (→ 66 / 68 / 63 / 61 dal 2016 al 2019). L'elenco è in `ESCLUSI` di `03_correlazione.py`; tutte le note dei PDF sono in `note_pdf.csv`. Le note su biglietti e gestione non escludono il sito.
3. **R3** – visitatori e visualizzazioni maggiori di zero (→ 59 / 62 / 61 / 59; 67 siti distinti).

## Validazione dei visitatori

Ogni report regionale riporta due anni, quindi 2016, 2017 e 2018 compaiono in due PDF. Dove i due report differiscono si usa il valore in cui paganti + gratuiti = totale; a parità, il report più recente. Le 14 differenze sono elencate in `validazione_v2_doppia_fonte.csv`.

## Metodo dell'indice di gap

Per ogni anno: regressione OLS di log10(visitatori) su log10(visualizzazioni IT + EN). La retta dà i **visitatori attesi**; il gap è il residuo, mediato sugli anni disponibili, espresso come rapporto *reali / attesi*. Sottoutilizzato se < 0,5; sotto pressione se > 2.

## Limiti

- Le visualizzazioni misurano l'attenzione, non l'intenzione di visita.
- Il modello individua il potenziale strutturale ma non prevede le variazioni annue (backtest su tre coppie di anni: ρ 0,09–0,28 tra le variazioni).
- Solo Wikipedia in italiano e inglese; i report per sito sono pubblicati fino al 2021, e il 2020–2021 è falsato dalla pandemia.

## Uso dell'intelligenza artificiale

Il codice e i testi sono stati sviluppati con l'assistenza di Claude (Anthropic), come dichiarato nell'Allegato 3. Tutti i risultati sono stati verificati: subtotali e doppia fonte per i dati di fruizione, ricalcolo manuale della correlazione, test di permutazione, revisione umana dei testi.
