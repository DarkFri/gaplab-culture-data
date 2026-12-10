"""
GapLab - Supporto: cerca su it.wikipedia le voci candidate per i siti non ancora abbinati.

Per ogni sito di data/fruizione_2018_2019.csv che non compare in data/siti.csv
cerca "<nome nel PDF> <comune>" e stampa i primi 4 risultati.
La scelta finale del titolo è fatta a mano (e registrata in data/siti.csv).

Uso: python src/00_cerca_titoli.py
"""

import time
from pathlib import Path

import pandas as pd
import requests

BASE = Path(__file__).resolve().parent.parent
HEADERS = {"User-Agent": "GapLab-datathon-script/1.0 (analisi open data patrimonio culturale)"}


def cerca(testo):
    for _ in range(8):
        time.sleep(1.5)
        r = requests.get("https://it.wikipedia.org/w/api.php", headers=HEADERS, timeout=30, params={
            "action": "query", "list": "search", "srsearch": testo, "srlimit": 4, "format": "json"})
        if r.status_code != 429:
            r.raise_for_status()
            return [x["title"] for x in r.json()["query"]["search"]]
        time.sleep(int(r.headers.get("retry-after", 30)) + 1)


fruizione = pd.read_csv(BASE / "data" / "fruizione_2018_2019.csv")
gia_fatti = set(pd.read_csv(BASE / "data" / "siti.csv")["sito_id"])

for _, s in fruizione[~fruizione["sito_id"].isin(gia_fatti)].iterrows():
    nome = s["nome_pdf"].replace('"', "")
    print(f"{s['sito_id']:<22} [{s['comune']}] {nome}\n    -> {cerca(f'{nome} {s['comune']}')}")
