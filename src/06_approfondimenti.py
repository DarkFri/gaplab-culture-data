"""
GapLab - Step 6: approfondimenti a supporto del valore applicativo.

1. Backtest: modello stimato su un anno, usato per prevedere i visitatori dell'anno dopo (2016->2017,
   2017->2018, 2018->2019), confrontato con la previsione "come l'anno prima" -> backtest.csv.
2. Quota di lettori in inglese (proxy del pubblico straniero) per i siti sottoutilizzati.
3. Andamento dell'interesse 2019 -> 2025: variazione delle visualizzazioni di ogni sito, rispetto alla
   variazione mediana di tutti i siti (Wikipedia nel complesso perde traffico: confrontiamo i siti tra loro).

Uso: python src/06_approfondimenti.py   (dopo 04_gap.py)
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


def backtest_coppia(a1, a2):
    """Modello stimato sull'anno a1, usato per prevedere i visitatori dell'anno a2."""
    d1, _ = corr.prepara(a1)
    d2, _ = corr.prepara(a2)
    fit = stats.linregress(np.log10(d1["views_tot"]), np.log10(d1["visitatori"]))
    prev = 10 ** (fit.intercept + fit.slope * np.log10(d2["views_tot"]))
    err = np.log10(d2["visitatori"]) - np.log10(prev)
    # confronto: previsione "ingenua" = visitatori dell'anno prima dello stesso sito
    j = d2.merge(d1[["sito_id", "visitatori", "views_tot"]], on="sito_id", suffixes=("", "_prima"))
    err_naive = np.log10(j["visitatori"]) - np.log10(j["visitatori_prima"])
    # le variazioni annue delle visualizzazioni seguono quelle delle visite?
    rho_var, p_var = stats.spearmanr(np.log(j["views_tot"] / j["views_tot_prima"]),
                                     np.log(j["visitatori"] / j["visitatori_prima"]))
    return {"da": a1, "a": a2, "n": len(d2), "quota_entro_fattore_2": (np.abs(err) <= np.log10(2)).mean(),
            "errore_mediano_fattore": 10 ** np.median(np.abs(err)),
            "errore_mediano_fattore_naive_anno_prima": 10 ** np.median(np.abs(err_naive)),
            "n_variazioni": len(j), "rho_variazioni_annue": rho_var, "p_variazioni_annue": p_var}


def backtest():
    b = pd.DataFrame([backtest_coppia(a, a + 1) for a in corr.ANNI[:-1]])
    b.round(4).to_csv(OUT / "backtest.csv", index=False)
    print("Backtest anno -> anno successivo:")
    print(b.round(3).to_string(index=False))
    return {"backtest_errore_mediano_min": b.errore_mediano_fattore.min(),
            "backtest_errore_mediano_max": b.errore_mediano_fattore.max(),
            "backtest_naive_max": b.errore_mediano_fattore_naive_anno_prima.max(),
            "rho_variazioni_min": b.rho_variazioni_annue.min(), "rho_variazioni_max": b.rho_variazioni_annue.max()}


def lingue_e_trend():
    g = pd.read_csv(OUT / "gap_index.csv")
    pv = pd.read_csv(OUT / "pageviews_annuali.csv")
    base = pv[pv["anno"].isin(corr.ANNI)].groupby("sito_id")[["views_it", "views_en", "views_tot"]].sum()
    base["quota_en"] = base["views_en"] / base["views_tot"]
    v19 = pv[pv["anno"] == 2019].set_index("sito_id")["views_tot"]
    v25 = pv[pv["anno"] == 2025].set_index("sito_id")["views_tot"]
    t = pd.DataFrame({"views_2019": v19, "views_2025": v25}).dropna()
    t = t[t["views_2019"] > 0]
    t["var_2019_2025"] = t["views_2025"] / t["views_2019"]
    mediana = t["var_2019_2025"].median()
    t["var_relativa"] = t["var_2019_2025"] / mediana
    out = g.merge(base[["quota_en"]], left_on="sito_id", right_index=True, how="left") \
           .merge(t[["views_2019", "views_2025", "var_2019_2025", "var_relativa"]], left_on="sito_id", right_index=True, how="left")
    out.round(3).to_csv(OUT / "gap_approfondimenti.csv", index=False)

    print(f"\nVariazione mediana delle visualizzazioni 2019->2025 (tutti i siti): x{mediana:.2f}")
    print(f"Quota EN mediana: tutti {out['quota_en'].median():.2f} | sottoutilizzati "
          f"{out.loc[out.classe == 'sottoutilizzato', 'quota_en'].median():.2f} | sotto pressione "
          f"{out.loc[out.classe == 'sotto pressione', 'quota_en'].median():.2f}")
    # var_2019_2025 = variazione assoluta delle letture; var_relativa = la stessa divisa per la mediana dei siti
    cols = ["nome_pdf", "comune", "fattore", "quota_en", "var_2019_2025", "var_relativa"]
    s = out[out.classe == "sottoutilizzato"].sort_values("gap")[cols]
    print("\nSottoutilizzati: quota EN e interesse 2025 rispetto alla media dei siti")
    print(s.round(2).to_string(index=False))
    print("\nInteresse in crescita piu' della media (var_relativa >= 1.3), tutti i siti:")
    print(out[out.var_relativa >= 1.3].sort_values("var_relativa", ascending=False)[cols + ["classe"]].round(2).to_string(index=False))
    return out, mediana


def concentrazione():
    """Numeri di contesto per la slide del problema (tutti gli 81 siti del PDF)."""
    v = pd.read_csv(BASE / "data" / "fruizione_2016_2019.csv")
    media = v[[f"vis_{a}" for a in corr.ANNI]].mean(axis=1)   # media degli anni disponibili
    r = {"siti_pdf": len(v), "siti_sotto_5000_media": int((media < 5000).sum()),
         "siti_oltre_640000_media": int((media > 640000).sum()),
         "siti_oltre_640000": ", ".join(v.loc[media > 640000, "nome_pdf"])}
    print("\nContesto:", r)
    return r


if __name__ == "__main__":
    r = backtest()
    out, med = lingue_e_trend()
    c = concentrazione()
    pd.DataFrame([{**r, **c, "var_mediana_views_2019_2025": med}]).round(4).to_csv(OUT / "approfondimenti_sintesi.csv", index=False)
