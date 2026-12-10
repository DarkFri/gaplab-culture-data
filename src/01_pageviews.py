"""
GapLab - Step 1: scarico delle visualizzazioni delle voci Wikipedia (pageviews) dei luoghi
della cultura regionali siciliani.

Input : data/siti.csv  (una riga per sito con biglietto; colonna wiki_it = titolo della voce
        su it.wikipedia; più voci separate da " | " vengono sommate; vuota = sito senza voce)
Output: data/processed/titoli_risolti.csv   -> titoli IT canonici + titoli EN (da interlink)
        data/processed/pageviews_mensili.csv -> formato lungo: sito_id, lingua, mese, views
        data/processed/pageviews_annuali.csv -> somma annua per sito (IT, EN, totale)
Cache : data/raw/wiki/<sito_id>.json  (riusata se il titolo in input non è cambiato;
        cancellare il file per forzare un nuovo download)

Fonte: Wikimedia REST API (https://wikimedia.org/api/rest_v1/), dati dal luglio 2015,
licenza CC0. Si contano solo gli accessi umani (agent=user), tutte le piattaforme.
Per ogni voce si sommano anche le visualizzazioni dei suoi redirect: chi arriva da un
redirect è contato sotto il redirect, e lo storico delle voci rinominate resta sotto il
vecchio titolo (es. Teatro romano di Catania, Museo Salinas).

Uso:  python src/01_pageviews.py
"""

import json
import time
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests

BASE = Path(__file__).resolve().parent.parent
SITI_CSV = BASE / "data" / "siti.csv"
CACHE_DIR = BASE / "data" / "raw" / "wiki"
OUT_DIR = BASE / "data" / "processed"

INIZIO = "2015070100"   # primo mese disponibile nell'API
FINE = "2025123100"
PAUSA = 1.5             # secondi tra una richiesta e l'altra
VERSIONE_CACHE = 2      # v2: somma anche i redirect (vecchi titoli e titoli alternativi)

# Wikimedia chiede un User-Agent descrittivo per i client automatici
HEADERS = {"User-Agent": "GapLab-datathon-script/1.0 (analisi open data patrimonio culturale)"}


def get(url, params=None):
    """GET con pausa e rispetto dell'header Retry-After in caso di errore 429."""
    for _ in range(8):
        time.sleep(PAUSA)
        r = requests.get(url, params=params, headers=HEADERS, timeout=30)
        if r.status_code != 429:
            return r
        attesa = int(r.headers.get("retry-after", 30)) + 1
        print(f"   limite richieste raggiunto, attendo {attesa}s...")
        time.sleep(attesa)
    r.raise_for_status()


def risolvi_titolo(titolo_it):
    """Segue i redirect su it.wikipedia e trova il titolo della voce inglese collegata."""
    params = {
        "action": "query", "format": "json", "redirects": 1,
        "titles": titolo_it, "prop": "langlinks|pageprops", "lllang": "en", "ppprop": "disambiguation",
    }
    r = get("https://it.wikipedia.org/w/api.php", params)
    r.raise_for_status()
    pagina = next(iter(r.json()["query"]["pages"].values()))
    if "missing" in pagina:
        return None, None, False
    titolo_en = pagina["langlinks"][0]["*"] if "langlinks" in pagina else None
    return pagina["title"], titolo_en, "pageprops" in pagina


def redirect_verso(lingua, titolo):
    """Titoli che reindirizzano alla voce (inclusi i vecchi nomi se la voce è stata spostata)."""
    params = {"action": "query", "format": "json", "titles": titolo, "prop": "redirects",
              "rdnamespace": 0, "rdlimit": "max"}
    r = get(f"https://{lingua}.wikipedia.org/w/api.php", params)
    r.raise_for_status()
    pagina = next(iter(r.json()["query"]["pages"].values()))
    return [x["title"] for x in pagina.get("redirects", [])]


def scarica_con_redirect(lingua, titolo):
    """Pageviews della voce + di tutti i suoi redirect, sommate per mese.

    Serve perché: (1) chi arriva da un redirect è contato sotto il titolo del redirect;
    (2) se la voce è stata rinominata, lo storico precedente resta sotto il vecchio titolo."""
    totale = defaultdict(int)
    titoli = [titolo] + redirect_verso(lingua, titolo)
    for t in titoli:
        for mese, views in scarica_pageviews(f"{lingua}.wikipedia", t):
            totale[mese] += views
    return sorted([m, v] for m, v in totale.items()), titoli


def scarica_pageviews(progetto, titolo):
    """Restituisce una lista di [mese, views] per una voce. Lista vuota se non ci sono dati."""
    articolo = quote(titolo.replace(" ", "_"), safe="")
    url = (
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
        f"{progetto}/all-access/user/{articolo}/monthly/{INIZIO}/{FINE}"
    )
    r = get(url)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    return [[item["timestamp"][:6], item["views"]] for item in r.json()["items"]]


def dati_sito(sito_id, wiki_input):
    """Scarica (o legge dalla cache) titoli e pageviews di tutte le voci di un sito."""
    cache = CACHE_DIR / f"{sito_id}.json"
    if cache.exists():
        dati = json.loads(cache.read_text(encoding="utf-8"))
        if dati.get("wiki_input") == wiki_input and dati.get("versione") == VERSIONE_CACHE:
            return dati

    voci = []
    for titolo in [t.strip() for t in wiki_input.split("|")]:
        titolo_it, titolo_en, disamb = risolvi_titolo(titolo)
        voce = {"input": titolo, "it": titolo_it, "en": titolo_en, "disambigua": disamb,
                "views_it": [], "views_en": [], "titoli_it": [], "titoli_en": []}
        if titolo_it:
            voce["views_it"], voce["titoli_it"] = scarica_con_redirect("it", titolo_it)
        if titolo_en:
            voce["views_en"], voce["titoli_en"] = scarica_con_redirect("en", titolo_en)
        voci.append(voce)

    dati = {"sito_id": sito_id, "wiki_input": wiki_input, "versione": VERSIONE_CACHE, "voci": voci}
    cache.write_text(json.dumps(dati, ensure_ascii=False, indent=1), encoding="utf-8")
    return dati


def main():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    siti = pd.read_csv(SITI_CSV, keep_default_na=False)
    siti = siti[siti["wiki_it"] != ""]          # i siti senza voce non hanno nulla da scaricare

    risolti, righe, problemi = [], [], 0
    for _, s in siti.iterrows():
        d = dati_sito(s["sito_id"], s["wiki_it"])
        somma = defaultdict(int)                # (lingua, mese) -> views sommate su tutte le voci
        for v in d["voci"]:
            stato = "NON TROVATO" if not v["it"] else ("DISAMBIGUA" if v["disambigua"] else "ok")
            problemi += stato != "ok"
            print(f"{s['sito_id']:<22} IT: {str(v['it'] or v['input']):<50} EN: {v['en'] or '-'}  [{stato}]")
            risolti.append({"sito_id": s["sito_id"], "wiki_it_input": v["input"], "wiki_it": v["it"],
                            "wiki_en": v["en"], "stato": stato,
                            "n_redirect_it": max(len(v["titoli_it"]) - 1, 0),
                            "n_redirect_en": max(len(v["titoli_en"]) - 1, 0),
                            "redirect_it": " | ".join(v["titoli_it"][1:]),
                            "redirect_en": " | ".join(v["titoli_en"][1:])})
            for lingua in ["it", "en"]:
                for mese, views in v[f"views_{lingua}"]:
                    somma[(lingua, mese)] += views
        for (lingua, mese), views in somma.items():
            righe.append({"sito_id": s["sito_id"], "lingua": lingua, "mese": mese, "views": views})

    pd.DataFrame(risolti).to_csv(OUT_DIR / "titoli_risolti.csv", index=False)

    mensili = pd.DataFrame(righe).sort_values(["sito_id", "lingua", "mese"])
    mensili.to_csv(OUT_DIR / "pageviews_mensili.csv", index=False)

    mensili["anno"] = mensili["mese"].str[:4].astype(int)
    annuali = mensili.pivot_table(index=["sito_id", "anno"], columns="lingua",
                                  values="views", aggfunc="sum", fill_value=0).reset_index()
    annuali = annuali.rename(columns={"it": "views_it", "en": "views_en"})
    annuali["views_tot"] = annuali["views_it"] + annuali["views_en"]
    annuali.columns.name = None
    annuali.to_csv(OUT_DIR / "pageviews_annuali.csv", index=False)

    print(f"\nSiti con voce: {len(siti)}  | voci con problemi: {problemi}  | righe mensili: {len(mensili)}")
    print(f"File salvati in {OUT_DIR}")


if __name__ == "__main__":
    main()
