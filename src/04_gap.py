"""
GapLab - Step 4: indice di gap per sito.

Idea
  Se l'attenzione online (visualizzazioni Wikipedia) e i visitatori reali fossero perfettamente
  allineati, ogni sito starebbe sulla retta di regressione log-log visitatori ~ visualizzazioni.
  Il gap e' la distanza del sito da quella retta (residuo in log10):

    gap < 0  -> il sito riceve MENO visitatori di quanti ne "meriterebbe" per l'interesse online
                (sottoutilizzato: famoso online, vuoto dal vivo)
    gap > 0  -> riceve PIU' visitatori di quanto l'interesse online farebbe prevedere
                (sotto pressione dal vivo, poco visibile online)

  fattore = 10 ** gap  -> "riceve x volte i visitatori attesi" (0,25 = un quarto degli attesi).

Metodo
  - stessi siti e stesse regole di inclusione R1-R3 dello step 3 (set completo)
  - regressione OLS di log10(visitatori) su log10(visualizzazioni IT+EN), un modello per anno
  - gap del sito = media dei residui degli anni disponibili (2018, 2019)
  - classi: sottoutilizzato se fattore < 0,5; sotto pressione se fattore > 2; altrimenti in linea
  - affidabile = abbinamento "esatta" (la voce Wikipedia parla proprio del sito)
  - stabilita': correlazione tra il gap 2018 e il gap 2019 degli stessi siti, e quota di siti nella stessa classe

Output: data/processed/gap_index.csv, gap_modelli.csv, gap_stabilita.csv, gap_per_anno.csv

Uso: python src/04_gap.py
"""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "data" / "processed"

spec = importlib.util.spec_from_file_location("corr", BASE / "src" / "03_correlazione.py")
corr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(corr)


def main():
    righe, modelli = [], []
    for anno in corr.ANNI:
        df, _ = corr.prepara(anno)
        x, y = np.log10(df["views_tot"]), np.log10(df["visitatori"])
        fit = stats.linregress(x, y)
        df = df.assign(anno=anno, atteso=10 ** (fit.intercept + fit.slope * x), resid=y - (fit.intercept + fit.slope * x))
        righe.append(df)
        modelli.append({"anno": anno, "n": len(df), "pendenza": fit.slope, "intercetta": fit.intercept,
                        "r2": fit.rvalue ** 2, "dev_std_residui": df["resid"].std(ddof=2)})
        print(f"{anno}: n={len(df)}  log10(vis) = {fit.intercept:.2f} + {fit.slope:.2f}*log10(views)  R2={fit.rvalue**2:.2f}")

    lungo = pd.concat(righe)

    # Gap di ogni sito anno per anno (serve al grafico di stabilita' in 10_grafici_extra.py)
    per_anno = lungo[["sito_id", "anno", "visitatori", "views_tot", "atteso", "resid"]].copy()
    per_anno["fattore"] = 10 ** per_anno["resid"]
    per_anno.round({"atteso": 0, "resid": 4, "fattore": 4}).to_csv(OUT / "gap_per_anno.csv", index=False)

    # Stabilita' del gap: residuo dello stesso sito in anni diversi
    w = lungo.pivot(index="sito_id", columns="anno", values="resid")
    classe_anno = lambda s: pd.Series(np.select([10 ** s < 0.5, 10 ** s > 2], ["sotto", "pressione"], "linea"), index=s.index)
    stab = []
    for a1 in corr.ANNI:
        for a2 in corr.ANNI:
            if a2 <= a1:
                continue
            c = w[[a1, a2]].dropna()
            stab.append({"anno_1": a1, "anno_2": a2, "siti": len(c), "r_pearson": stats.pearsonr(c[a1], c[a2])[0],
                         "stessa_classe": int((classe_anno(c[a1]) == classe_anno(c[a2])).sum())})
    stab = pd.DataFrame(stab)
    # siti presenti in tutti e quattro gli anni: la classe e' sempre la stessa?
    tutti = w.dropna()
    classi = tutti.apply(classe_anno)
    sempre = int((classi.nunique(axis=1) == 1).sum())
    stab = pd.concat([stab, pd.DataFrame([{"anno_1": min(corr.ANNI), "anno_2": max(corr.ANNI), "siti": len(tutti),
                                           "r_pearson": np.nan, "stessa_classe": sempre}])])
    print(stab.round(3).to_string(index=False))
    print(f"Siti presenti in tutti gli anni: {len(tutti)}; stessa classe in tutti: {sempre}")
    stab.round(4).to_csv(OUT / "gap_stabilita.csv", index=False)
    siti = pd.read_csv(BASE / "data" / "siti.csv", keep_default_na=False)[["sito_id", "wiki_it"]]
    vis = pd.read_csv(BASE / "data" / "fruizione_2018_2019.csv")[["sito_id", "comune"]]

    gap = (lungo.groupby(["sito_id", "prov", "nome_pdf", "match"])
           .agg(anni=("anno", "count"), visitatori_medi=("visitatori", "mean"), views_medie=("views_tot", "mean"),
                visitatori_attesi=("atteso", "mean"), gap=("resid", "mean"))
           .reset_index()
           .merge(siti, on="sito_id").merge(vis, on="sito_id"))
    gap["fattore"] = 10 ** gap["gap"]
    # visitatori attesi coerenti con il gap: reali / attesi = fattore (la media per anno dei valori previsti
    # darebbe un rapporto leggermente diverso, perche' il gap e' una media di logaritmi)
    gap["visitatori_attesi"] = gap["visitatori_medi"] / gap["fattore"]
    gap["classe"] = np.select([gap["fattore"] < 0.5, gap["fattore"] > 2], ["sottoutilizzato", "sotto pressione"], "in linea")
    gap["affidabile"] = gap["match"] == "esatta"
    gap["visitatori_mancanti"] = (gap["visitatori_attesi"] - gap["visitatori_medi"]).clip(lower=0)
    gap = gap.sort_values("gap").reset_index(drop=True)
    gap.insert(0, "rank", gap.index + 1)

    cols = ["rank", "sito_id", "nome_pdf", "comune", "prov", "wiki_it", "match", "affidabile", "anni",
            "visitatori_medi", "views_medie", "visitatori_attesi", "visitatori_mancanti", "gap", "fattore", "classe"]
    gap[cols].round({"visitatori_medi": 0, "views_medie": 0, "visitatori_attesi": 0, "visitatori_mancanti": 0,
                     "gap": 4, "fattore": 4}).to_csv(OUT / "gap_index.csv", index=False)
    pd.DataFrame(modelli).round(4).to_csv(OUT / "gap_modelli.csv", index=False)

    pd.set_option("display.width", 220)
    show = gap[["rank", "nome_pdf", "comune", "match", "visitatori_medi", "views_medie", "visitatori_attesi", "fattore", "classe"]]
    print("\nConteggio classi:\n", gap["classe"].value_counts().to_string())
    print("\n--- Tutti i siti, dal piu' sottoutilizzato al piu' sotto pressione ---")
    print(show.round({"visitatori_medi": 0, "views_medie": 0, "visitatori_attesi": 0, "fattore": 2}).to_string(index=False))


if __name__ == "__main__":
    main()
