"""
GapLab - Step 3: correlazione tra visualizzazioni Wikipedia e visitatori reali (2016-2019).

Fonti
  Visitatori : data/fruizione_2016_2019.csv  - serie per sito dai PDF Regione Siciliana "Fruizione Luoghi
               della Cultura" 2015-2016, 2016-2017, 2017-2018, 2018-2019 (colonna TOTALE; nel 2019 esclusi i
               "provenienti da altri siti" per non contare due volte un visitatore).
               Validata in 07_estrai_fruizione.py e 08_valida_fruizione.py (subtotali di provincia,
               doppia fonte per 2016-2018, trascrizione manuale 2018-2019 = estrazione automatica).
  Wikipedia  : data/processed/pageviews_annuali.csv (output di 01_pageviews.py)
  Abbinamento: data/siti.csv, colonna match = esatta / ampia / proxy / nessuna

Regole di inclusione (dichiarate e applicate in quest'ordine)
  R1  il sito ha almeno una voce Wikipedia (match != nessuna)
  R2  si esclude l'anno se il sito è stato aperto solo per parte dell'anno (vedi ESCLUSI)
  R3  visitatori > 0 e visualizzazioni > 0

Analisi
  - set "completo": match esatta + ampia + proxy
  - set "rigoroso": solo match esatta
  - Spearman rho con p-value e intervallo di confidenza al 95% (bootstrap sui siti)
  - Pearson r sui logaritmi (le due grandezze variano su 3 ordini di grandezza)
  - rho con sole visualizzazioni IT: controllo, perché molti musei minori non hanno voce EN

Uso: python src/03_correlazione.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "data" / "processed"
N_BOOT = 10_000

# R2 - anni con apertura parziale, ricavati dalla colonna NOTE del PDF
ESCLUSI = {
    ("museo_gela", 2019): "museo chiuso per lavori, aperte solo le aree",
    ("san_francesco_borgia", 2018): "chiuso da luglio 2018",
    ("san_francesco_borgia", 2019): "chiuso",
    ("santa_venera_pozzo", 2019): "chiuso da giugno 2019",
    ("albergo_povere", 2019): "da luglio 2019 aperto solo per eventi",
    ("villino_florio", 2018): "non ancora aperto",
    ("palazzo_aiutamicristo", 2018): "non ancora aperto",
    ("palazzo_aiutamicristo", 2019): "aperto solo 5 mesi",
    ("solunto", 2019): "aperto da aprile 2019",
    ("kamarina", 2018): "chiuso da novembre 2018",
    ("kamarina", 2019): "chiuso",
    ("parco_forza", 2019): "chiuso per lavori da marzo 2019",
    ("castello_eurialo", 2018): "riaperto solo a settembre 2019: 2018 incerto",
    ("castello_eurialo", 2019): "riaperto da settembre 2019",
    ("ipogeo_siracusa", 2018): "non aperto",
    ("ipogeo_siracusa", 2019): "apertura nel corso del 2019",
    ("cave_cusa", 2019): "chiuse da aprile 2019",
    # dalle note dei PDF 2016-2017 e 2017-2018 (aggiunte con l'estensione al 2016-2017)
    ("museo_lentini", 2016): "apertura agosto 2016",
    ("villa_de_pasquale", 2017): "apertura aprile 2017",
    ("maredolce", 2017): "aperto da aprile 2017",
    ("castello_eurialo", 2017): "aperto fino a giugno 2017",
    ("tonnara_favignana", 2017): "chiuso da novembre",
    ("oratorio_bianchi", 2018): "aperto da luglio 2018",
    ("monte_iato", 2018): "da agosto 2018 aperto solo per eventi",
    ("palazzo_cappellani", 2018): "chiuso da agosto 2018",
    # dalle pagine-note del PDF 2015-2016 (pagine 6-10, collegate alle righe in note_pdf.csv da 07_estrai_fruizione.py)
    ("castello_a_mare", 2016): "aperto da set 2015 - chiuso da feb a giu 2016",
    ("santa_venera_pozzo", 2016): "chiuso da dic 2014 fino a mar 2016",
    ("casa_verga", 2016): "chiuso dal 10/09/2015 a feb 2016",
    ("tonnara_favignana", 2016): "da nov 2016 chiuso",
}
# Regola R2: si esclude l'anno se il sito apre, chiude o resta aperto solo per eventi per almeno due mesi
# dell'anno. Non si escludono cambi di gestione e chiusure temporanee di un mese (Castello Grifeo dic. 2017,
# Solunto dic. 2018).
ANNI = [2016, 2017, 2018, 2019]


def rho_con_ic(x, y, rng):
    """Spearman rho, p-value e intervallo di confidenza 95% con bootstrap sui siti."""
    rho, p = stats.spearmanr(x, y)
    x, y = np.asarray(x), np.asarray(y)
    n = len(x)
    boot = []
    for _ in range(N_BOOT):
        i = rng.integers(0, n, n)
        boot.append(stats.spearmanr(x[i], y[i])[0])
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    return rho, p, lo, hi


def prepara(anno):
    vis = pd.read_csv(BASE / "data" / "fruizione_2016_2019.csv")   # serie validata da 08_valida_fruizione.py
    siti = pd.read_csv(BASE / "data" / "siti.csv", keep_default_na=False)
    wiki = pd.read_csv(OUT / "pageviews_annuali.csv")

    df = vis[["sito_id", "prov", "nome_pdf", f"vis_{anno}"]].rename(columns={f"vis_{anno}": "visitatori"})
    df = df.merge(siti[["sito_id", "match"]], on="sito_id")
    passi = {"siti nel PDF": len(df)}

    df = df[df["match"] != "nessuna"]
    passi["R1 con voce Wikipedia"] = len(df)

    df = df[[(s, anno) not in ESCLUSI for s in df["sito_id"]]]
    passi["R2 aperti tutto l'anno"] = len(df)

    df = df.merge(wiki[wiki["anno"] == anno], on="sito_id", how="left").fillna({"views_it": 0, "views_en": 0, "views_tot": 0})
    df = df[(df["visitatori"] > 0) & (df["views_tot"] > 0)]
    passi["R3 valori > 0"] = len(df)
    return df, passi


def main():
    rng = np.random.default_rng(42)
    risultati = []
    for anno in ANNI:
        df, passi = prepara(anno)
        print(f"\n================ {anno} ================")
        print("  " + "  ->  ".join(f"{k}: {v}" for k, v in passi.items()))

        for nome_set, sub in [("completo", df), ("rigoroso (solo esatta)", df[df["match"] == "esatta"])]:
            rho, p, lo, hi = rho_con_ic(sub["views_tot"], sub["visitatori"], rng)
            r_log, p_log = stats.pearsonr(np.log10(sub["views_tot"]), np.log10(sub["visitatori"]))
            sub_it = sub[sub["views_it"] > 0]
            rho_it, p_it, lo_it, hi_it = rho_con_ic(sub_it["views_it"], sub_it["visitatori"], rng)
            print(f"\n  Set {nome_set}: n = {len(sub)}")
            print(f"    Spearman rho (IT+EN) = {rho:.3f}  IC95% [{lo:.2f}, {hi:.2f}]  p = {p:.1e}")
            print(f"    Spearman rho (solo IT) = {rho_it:.3f}  IC95% [{lo_it:.2f}, {hi_it:.2f}]  p = {p_it:.1e}")
            print(f"    Pearson r su log10   = {r_log:.3f}  p = {p_log:.1e}")
            risultati.append({"anno": anno, "set": nome_set, "n": len(sub),
                              "rho": rho, "rho_ic95_lo": lo, "rho_ic95_hi": hi, "p_rho": p,
                              "rho_solo_it": rho_it, "rho_solo_it_ic95_lo": lo_it, "rho_solo_it_ic95_hi": hi_it,
                              "pearson_log": r_log, "p_pearson_log": p_log})

    ris = pd.DataFrame(risultati)
    p_cols = ["p_rho", "p_pearson_log"]  # p-value in notazione scientifica: arrotondati a 4 cifre diventerebbero 0
    ris = ris.round({c: 4 for c in ris.columns if c not in p_cols})
    ris.to_csv(OUT / "correlazioni.csv", index=False, float_format="%.4g")
    print(f"\nRisultati salvati in {OUT / 'correlazioni.csv'}")


if __name__ == "__main__":
    main()
