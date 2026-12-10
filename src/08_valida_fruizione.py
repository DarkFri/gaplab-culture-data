"""
GapLab - Step 8: validazione incrociata dei visitatori e costruzione della serie 2016-2019.

1. Abbina ogni riga estratta dai PDF (07_estrai_fruizione.py) al sito_id dell'anagrafica
   (data/fruizione_2018_2019.csv): stesso comune + nome piu' simile; le eccezioni sono in ALIAS.
2. Controllo V1: la trascrizione manuale 2018-2019 coincide con l'estrazione automatica dello stesso PDF?
3. Controllo V2: ogni anno 2016, 2017, 2018 compare in due PDF; i valori coincidono?
4. Regola di scelta del valore (dichiarata):
   - se i due PDF coincidono -> quel valore;
   - se differiscono e in uno solo dei due vale PAGANTI + GRATUITI = TOTALE -> quello coerente;
   - altrimenti -> il PDF piu' recente (dati consolidati), segnalato.
5. Output: data/fruizione_2016_2019.csv (una riga per sito, colonne vis_2016..vis_2019)
           data/processed/validazione_v1_trascrizione.csv, validazione_v2_doppia_fonte.csv

Uso: python src/08_valida_fruizione.py   (dopo 07_estrai_fruizione.py)
"""

import difflib
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "data" / "processed"

# Nomi dei comuni scritti diversamente nei PDF -> forma dell'anagrafica
COMUNI = {"san cipirrello": "san cipirello", "sancipirello": "san cipirello", "acicatena": "aci catena",
          "santa croce camarina": "santa croce camerina"}
# Abbinamenti forzati (pdf, comune nel PDF, inizio del nome nel PDF) -> sito_id.
# Servono dove il PDF registra il sito sotto un altro comune (es. il capoluogo) o con un nome diverso.
P1516, P1617 = "FRUIZIONE_2015_2016.pdf", "FRUIZIONE_2016_2017.pdf"
ALIAS = {
    (P1516, "Agrigento", "Monte Kronio"): "monte_kronio",            # sito di Sciacca, elencato sotto Agrigento
    (P1516, "Agrigento", "Palazzo Panitteri"): "palazzo_panitteri",  # Sambuca di Sicilia
    (P1516, "Agrigento", "Monte Adranone"): "monte_adranone",        # Sambuca di Sicilia
    (P1516, "Catania", "Museo di Adrano"): "museo_adrano",
    (P1516, "Enna", "Museo archeologico di Centuripe"): "museo_centuripe",
    (P1516, "Taormina", "Museo naturalistico regionale dell'Isolabella"): "isolabella",
    (P1516, "Palermo", "Albero dei poveri"): "albergo_povere",       # refuso del PDF per "Albergo delle Povere"
    (P1516, "Terrasini", "Museo di storia naturale"): "palazzo_aumale",  # museo ospitato in Palazzo D'Aumale
    (P1617, "Terrasini", "Museo di storia naturale"): "palazzo_aumale",
    (P1516, "Palazzolo Acreide", "Museo Palazzo Cappellani"): "palazzo_cappellani",  # museo di Siracusa
    (P1617, "Marsala", "Cave di Cusa"): "cave_cusa",                 # Campobello di Mazara
}
SOGLIA = 0.55   # sotto questa somiglianza il nome non viene abbinato e va controllato a mano


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("�", "")
    return re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\s+", " ", s)).strip()


def abbina(estr, anag):
    anag = anag.assign(c=anag["comune"].map(norm).replace(COMUNI), n=anag["nome_pdf"].map(norm))
    out = []
    for _, r in estr[["pdf", "comune", "sito"]].drop_duplicates().iterrows():
        c, n = COMUNI.get(norm(r.comune), norm(r.comune)), norm(r.sito)
        forzato = next((sid for (p, cc, inizio), sid in ALIAS.items()
                        if p == r.pdf and norm(cc) == c and n.startswith(norm(inizio))), None)
        if forzato:
            out.append({**r, "sito_id": forzato, "somiglianza": 1.0, "metodo": "alias"}); continue
        cand = anag[anag["c"] == c]
        if cand.empty:
            out.append({**r, "sito_id": None, "somiglianza": 0.0, "metodo": "comune assente"}); continue
        sim = cand["n"].map(lambda x: difflib.SequenceMatcher(None, n, x).ratio())
        i = sim.idxmax()
        ok = sim[i] >= SOGLIA
        out.append({**r, "sito_id": cand.loc[i, "sito_id"] if ok else None, "somiglianza": round(sim[i], 2),
                    "metodo": "nome simile" if ok else "sotto soglia"})
    m = pd.DataFrame(out)
    # due righe dello stesso PDF sullo stesso sito_id = abbinamento ambiguo
    dup = m[m["sito_id"].notna()].duplicated(["pdf", "sito_id"], keep=False)
    m.loc[dup[dup].index, "metodo"] = "AMBIGUO"
    return m


def main():
    estr = pd.read_csv(OUT / "fruizione_estratta.csv")
    anag = pd.read_csv(BASE / "data" / "fruizione_2018_2019.csv")
    m = abbina(estr, anag)
    m.to_csv(OUT / "abbinamento_pdf_siti.csv", index=False)
    print("Abbinamenti da controllare (non abbinati, ambigui o somiglianza < 0,8):")
    print(m[(m["metodo"] != "nome simile") | (m["somiglianza"] < 0.8)].to_string(index=False))

    e = estr.merge(m, on=["pdf", "comune", "sito"])
    e = e[e["sito_id"].notna() & (e["metodo"] != "AMBIGUO")]

    # V1: trascrizione manuale vs estrazione automatica (stesso PDF 2018-2019)
    auto = e[e["pdf"] == "FRUIZIONE_2018_2019.pdf"].pivot_table(index="sito_id", columns="anno", values="totale")
    v1 = anag.set_index("sito_id")[["vis_2018", "vis_2019"]].join(auto.rename(columns=lambda a: f"auto_{a}"))
    v1["ok_2018"] = (v1["vis_2018"].fillna(0) == v1["auto_2018"].fillna(0))
    v1["ok_2019"] = (v1["vis_2019"].fillna(0) == v1["auto_2019"].fillna(0))
    v1.to_csv(OUT / "validazione_v1_trascrizione.csv")
    print(f"\nV1 trascrizione manuale = estrazione automatica: 2018 {v1.ok_2018.sum()}/{len(v1)}, 2019 {v1.ok_2019.sum()}/{len(v1)}")
    print(v1[~(v1.ok_2018 & v1.ok_2019)].to_string())

    # V2: stesso anno in due PDF
    e["coerente"] = (e["paganti"].fillna(0) + e["gratuiti"].fillna(0) == e["totale"]) | (e["totale"] == 0)
    righe = []
    for anno in [2016, 2017, 2018]:
        a = e[e["anno"] == anno].sort_values("pdf")
        for sid, g in a.groupby("sito_id"):
            g = g.reset_index(drop=True)
            if len(g) == 1:
                righe.append({"anno": anno, "sito_id": sid, "pdf_A": g.pdf[0], "tot_A": g.totale[0],
                              "pdf_B": None, "tot_B": None, "esito": "una sola fonte", "valore": g.totale[0]}); continue
            A, B = g.iloc[0], g.iloc[-1]          # B = PDF piu' recente
            if A.totale == B.totale:
                esito, val = "coincide", B.totale
            elif B.coerente and not A.coerente:
                esito, val = "diverso: scelto il PDF coerente (recente)", B.totale
            elif A.coerente and not B.coerente:
                esito, val = "diverso: scelto il PDF coerente (vecchio)", A.totale
            else:
                esito, val = "diverso: scelto il PDF piu' recente", B.totale
            righe.append({"anno": anno, "sito_id": sid, "pdf_A": A.pdf, "tot_A": A.totale, "pdf_B": B.pdf,
                          "tot_B": B.totale, "esito": esito, "valore": val})
    v2 = pd.DataFrame(righe)
    v2.to_csv(OUT / "validazione_v2_doppia_fonte.csv", index=False)
    print("\nV2 stesso anno in due PDF:")
    print(v2.groupby(["anno", "esito"]).size().unstack(fill_value=0).to_string())
    diff = v2[v2["esito"].str.startswith("diverso")].copy()
    diff["scarto_%"] = ((diff["tot_A"] - diff["tot_B"]) / diff["tot_B"] * 100).round(1)
    print("\nValori diversi tra le due fonti:")
    print(diff[["anno", "sito_id", "tot_A", "tot_B", "scarto_%", "esito"]].to_string(index=False))

    # Serie finale 2016-2019: 2016-2017 dalla regola V2; 2018-2019 dalla trascrizione gia' usata (validata in V1 e V2)
    serie = anag[["sito_id", "prov", "comune", "nome_pdf"]].copy()
    for anno in [2016, 2017]:
        serie = serie.merge(v2[v2.anno == anno][["sito_id", "valore"]].rename(columns={"valore": f"vis_{anno}"}),
                            on="sito_id", how="left")
    serie = serie.merge(anag[["sito_id", "vis_2018", "vis_2019", "nota"]], on="sito_id")
    serie.to_csv(BASE / "data" / "fruizione_2016_2019.csv", index=False)
    print(f"\nSerie salvata: data/fruizione_2016_2019.csv  | siti con dato 2016: {serie.vis_2016.notna().sum()}, "
          f"2017: {serie.vis_2017.notna().sum()}, 2018: {serie.vis_2018.notna().sum()}, 2019: {serie.vis_2019.notna().sum()}")


if __name__ == "__main__":
    main()
