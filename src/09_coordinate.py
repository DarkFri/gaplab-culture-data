"""
GapLab - Step 9: coordinate geografiche dei siti, per la mappa.

Regola, nell'ordine (la colonna "fonte_coord" dichiara quale e' stata usata):
  1. coordinate principali della voce it.wikipedia del sito (prop=coordinates); la voce e' quella gia' risolta
     in data/processed/titoli_risolti.csv (se un sito ha piu' voci, la prima);
  2. se la voce non le ha, la proprieta' P625 (coordinate) dell'elemento Wikidata collegato alla stessa voce;
  3. se manca anche quella, le coordinate della voce del comune indicato nel PDF regionale (se il nome del
     comune porta a una disambiguazione si provano "<nome> (Italia)" e "<nome> (comune)").
Controlli:
  - ogni punto deve cadere nel riquadro della Sicilia e delle isole minori;
  - distanza tra il sito e il centro del suo comune: oltre SOGLIA_KM il sito viene segnalato, per scovare
    voci sbagliate (es. una voce su un'opera o un omonimo fuori regione).

Fonti: Wikipedia in italiano e Wikidata (dati CC BY-SA / CC0).
Cache: data/raw/coordinate.json (cancellarla per riscaricare).
Output: data/processed/coordinate_siti.csv

Uso: python src/09_coordinate.py   (dopo 04_gap.py)
"""

import json
import math
import time
from pathlib import Path

import pandas as pd
import requests

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "data" / "processed"
CACHE = BASE / "data" / "raw" / "coordinate.json"
HEADERS = {"User-Agent": "GapLab-datathon-script/1.0 (analisi open data patrimonio culturale)"}
SICILIA = {"lat": (35.4, 39.0), "lon": (11.9, 15.8)}   # riquadro con Lampedusa, Pantelleria ed Eolie
SOGLIA_KM = 25


def chiedi(url, params):
    """GET con pausa e un nuovo tentativo: le API Wikimedia rispondono a volte con errori temporanei."""
    for tentativo in range(4):
        time.sleep(1.5 + 10 * tentativo)   # in caso di 429 (troppe richieste) si aspetta di piu'
        r = requests.get(url, headers=HEADERS, timeout=30, params=params)
        if r.status_code == 200 and r.text.strip().startswith("{"):
            return r.json()
    r.raise_for_status()
    raise RuntimeError(f"Risposta non valida da {url}")


def da_wikipedia(titoli):
    """Per ogni titolo: coordinate principali della voce e codice dell'elemento Wikidata. Segue i redirect."""
    trovate = {}
    titoli = list(dict.fromkeys(titoli))
    for i in range(0, len(titoli), 50):
        blocco = titoli[i:i + 50]
        q = chiedi("https://it.wikipedia.org/w/api.php", {
            "action": "query", "format": "json", "prop": "coordinates|pageprops", "ppprop": "wikibase_item|disambiguation",
            "titles": "|".join(blocco), "redirects": 1, "colimit": "max", "coprimary": "primary"})["query"]
        # titolo richiesto -> titolo finale (normalizzazioni, poi redirect)
        finale = {t: t for t in blocco}
        for chiave in ("normalized", "redirects"):
            for x in q.get(chiave, []):
                for t in blocco:
                    if finale[t] == x["from"]:
                        finale[t] = x["to"]
        pagine = {p["title"]: p for p in q["pages"].values()}
        for t in blocco:
            p = pagine.get(finale[t], {})
            c = (p.get("coordinates") or [None])[0]
            trovate[t] = {"lat": c["lat"] if c else None, "lon": c["lon"] if c else None,
                          "wikidata": p.get("pageprops", {}).get("wikibase_item"),
                          "valida": bool(p) and "missing" not in p and "disambiguation" not in p.get("pageprops", {})}
    return trovate


def candidati_comune(comune):
    """Su it.wikipedia molti comuni hanno il nome di una disambiguazione (es. "Augusta", "Mineo", "Lipari"):
    si prova il nome semplice, poi "<nome> (Italia)", poi "<nome> (comune)". Vince il primo che e' una voce vera."""
    return [comune, f"{comune} (Italia)", f"{comune} (comune)"]


def da_wikidata(qids):
    """Per ogni elemento Wikidata: prima coordinata (proprieta' P625), o None. Una richiesta ogni 50 elementi."""
    trovate = {}
    qids = list(dict.fromkeys(qids))
    for i in range(0, len(qids), 50):
        e = chiedi("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "format": "json",
                                                           "ids": "|".join(qids[i:i + 50]), "props": "claims"})
        for qid, ent in e["entities"].items():
            trovate[qid] = None
            for claim in ent.get("claims", {}).get("P625", []):
                v = claim["mainsnak"].get("datavalue", {}).get("value")
                if v:
                    trovate[qid] = {"lat": v["latitude"], "lon": v["longitude"]}
                    break
    return trovate


def km(lat1, lon1, lat2, lon2):
    """Distanza in km sulla sfera (formula dell'emisenoverso)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(a))


def main():
    g = pd.read_csv(OUT / "gap_index.csv")
    tit = pd.read_csv(OUT / "titoli_risolti.csv").drop_duplicates("sito_id")   # prima voce del sito
    df = g[["sito_id", "nome_pdf", "comune", "prov", "classe"]].merge(tit[["sito_id", "wiki_it"]], on="sito_id", how="left")

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    cache.setdefault("wikipedia", {}); cache.setdefault("wikidata", {})
    tutti = list(df["wiki_it"].dropna()) + [c for x in df["comune"] for c in candidati_comune(x)]
    mancanti = [t for t in tutti if t not in cache["wikipedia"]]
    if mancanti:
        cache["wikipedia"].update(da_wikipedia(mancanti))
    voce_comune = {x: next((c for c in candidati_comune(x) if cache["wikipedia"][c]["valida"]), None)
                   for x in df["comune"].unique()}
    senza = [cache["wikipedia"][t]["wikidata"] for t in list(df["wiki_it"].dropna()) + [v for v in voce_comune.values() if v]
             if cache["wikipedia"][t]["lat"] is None and cache["wikipedia"][t]["wikidata"]]
    da_chiedere = [q for q in senza if q not in cache["wikidata"]]
    if da_chiedere:
        cache["wikidata"].update(da_wikidata(da_chiedere))
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")

    def posizione(titolo):
        """(lat, lon, fonte) di una voce: prima Wikipedia, poi Wikidata dello stesso elemento; altrimenti None."""
        w = cache["wikipedia"].get(titolo) or {}
        if w.get("lat") is not None:
            return w["lat"], w["lon"], "Wikipedia"
        c = cache["wikidata"].get(w.get("wikidata") or "")
        if c:
            return c["lat"], c["lon"], f"Wikidata {w['wikidata']}"
        return None

    righe = []
    for _, r in df.iterrows():
        sito = posizione(r["wiki_it"])
        com = posizione(voce_comune[r["comune"]]) if voce_comune[r["comune"]] else None
        if sito:
            lat, lon = sito[:2]
            fonte = "voce Wikipedia del sito" if sito[2] == "Wikipedia" else sito[2]
        elif com:
            lat, lon, fonte = com[0], com[1], f"voce del comune ({com[2]})"
        else:
            lat, lon, fonte = None, None, "NESSUNA"
        dist = km(lat, lon, com[0], com[1]) if lat is not None and com else None
        righe.append({**r, "voce_comune": voce_comune[r["comune"]], "lat": lat, "lon": lon, "fonte_coord": fonte,
                      "km_dal_comune": round(dist, 1) if dist is not None else None})
    out = pd.DataFrame(righe)
    out["in_sicilia"] = out["lat"].between(*SICILIA["lat"]) & out["lon"].between(*SICILIA["lon"])
    out.to_csv(OUT / "coordinate_siti.csv", index=False)

    print(out["fonte_coord"].str.replace(r"Q\d+", "Q…", regex=True).value_counts().to_string())
    print("\nSiti senza coordinate nella voce Wikipedia:")
    print(out[out.fonte_coord != "voce Wikipedia del sito"][["sito_id", "wiki_it", "comune", "fonte_coord", "km_dal_comune"]]
          .to_string(index=False))
    print("\nComuni trovati con un titolo diverso dal nome (il nome semplice e' una disambiguazione):")
    print({k: v for k, v in voce_comune.items() if v != k})
    senza = out[out["km_dal_comune"].isna()]
    print(f"Siti senza controllo di distanza dal comune: {len(senza)}")
    fuori = out[~out["in_sicilia"]]
    print(f"\nPunti fuori dalla Sicilia o senza coordinate: {len(fuori)}")
    if len(fuori):
        print(fuori[["sito_id", "wiki_it", "lat", "lon", "fonte_coord"]].to_string(index=False))
    lontani = out[out["km_dal_comune"] > SOGLIA_KM]
    print(f"Siti a piu' di {SOGLIA_KM} km dal centro del loro comune (da controllare): {len(lontani)}")
    if len(lontani):
        print(lontani[["sito_id", "wiki_it", "comune", "km_dal_comune"]].to_string(index=False))


if __name__ == "__main__":
    main()
