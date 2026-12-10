"""
GapLab - Step 7: estrazione automatica dei PDF regionali di fruizione e controlli di coerenza.

Ogni PDF della Regione riporta DUE anni affiancati. Usiamo quattro PDF ufficiali
(https://www2.regione.sicilia.it/beniculturali/dirbenicult/musei/museifruizione.html):
  FRUIZIONE_2015_2016.pdf, FRUIZIONE_2016_2017.pdf, FRUIZIONE_2017_2018.pdf, FRUIZIONE_2018_2019.pdf
quindi ogni anno 2016, 2017, 2018 compare in DUE PDF diversi.

Controlli (output in data/processed/validazione_*.csv):
  C1 interno   : PAGANTI + GRATUITI = TOTALE su ogni riga
  C2 provincia : somma dei TOTALI dei siti = riga di subtotale della provincia
  (il confronto tra i due PDF dello stesso anno e' in 08_valida_fruizione.py)

Output: data/processed/fruizione_estratta.csv (formato lungo: pdf, anno, prov_blocco, comune, sito, paganti, gratuiti, totale)
        data/processed/note_pdf.csv  tutte le note dei PDF con la riga a cui si riferiscono (base della regola R2)

Uso: python src/07_estrai_fruizione.py
"""

import re
from pathlib import Path

import numpy as np
import pandas as pd
import pdfplumber

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "data" / "raw" / "fruizione"
OUT = BASE / "data" / "processed"

# per ogni PDF: (anno, indice colonna PAGANTI) per i due anni; TOTALE = PAGANTI + 2
PDF = {
    "FRUIZIONE_2015_2016.pdf": [(2015, 3), (2016, 7)],
    "FRUIZIONE_2016_2017.pdf": [(2016, 3), (2017, 7)],
    "FRUIZIONE_2017_2018.pdf": [(2017, 3), (2018, 7)],
    "FRUIZIONE_2018_2019.pdf": [(2018, 3), (2019, 7)],  # 2019: TOTALE esclusi i "provenienti da altri siti"
}


def num(x):
    """'5 66.181' -> 566181; '---', '-' -> 0 (nessun visitatore); '' o None -> None (cella vuota)."""
    if x is None:
        return None
    s = re.sub(r"[\s.€€�]", "", str(x))
    if s == "":
        return None
    if s in ("-", "--", "---"):
        return 0
    s = s.split(",")[0]
    return int(s) if s.lstrip("-").isdigit() else None


def pulisci(x):
    return re.sub(r"\s+", " ", str(x or "")).strip()


def estrai(nome, anni):
    righe, subtot = [], []
    blocco, comune_prec = 1, ""
    with pdfplumber.open(RAW / nome) as pdf:
        for pag in pdf.pages:
            for tab in pag.extract_tables():
                for r in tab:
                    r = list(r) + [None] * 14
                    comune, sito = pulisci(r[1]), pulisci(r[2])
                    valori = {a: [num(r[c]), num(r[c + 1]), num(r[c + 2])] for a, c in anni}
                    if any("%" in str(v or "") for v in r[3:12]):
                        continue                                   # riga delle variazioni percentuali
                    if all(v[2] is None for v in valori.values()):
                        continue                                   # intestazioni
                    if (sito == "" and comune == "") or "TOTALI" in " ".join(pulisci(x) for x in r[:3]).upper():
                        for a, (p, g, t) in valori.items():
                            subtot.append({"pdf": nome, "anno": a, "prov_blocco": blocco, "subtotale": t})
                        blocco += 1
                        continue
                    comune = comune or comune_prec
                    comune_prec = comune
                    for a, (p, g, t) in valori.items():
                        righe.append({"pdf": nome, "anno": a, "prov_blocco": blocco, "comune": comune, "sito": sito,
                                      "paganti": p, "gratuiti": g, "totale": t})
    return pd.DataFrame(righe), pd.DataFrame(subtot)


# Il PDF 2015-2016 ha le note su pagine a parte (6-10), alla stessa altezza delle righe delle pagine 1-5.
NOTE_SU_PAGINE_SEPARATE = {"FRUIZIONE_2015_2016.pdf": 5}
INTESTAZIONI = ("Regione Siciliana", "Assessorato", "Dipartimento", "FRUIZIONE", "(dati", "NOTE", "pag.")


def righe_testo(pag):
    """Parole della pagina raggruppate per riga (stessa altezza), da sinistra a destra."""
    righe = {}
    for w in pag.extract_words():
        righe.setdefault(round(w["top"]), []).append(w)
    return {y: sorted(ws, key=lambda w: w["x0"]) for y, ws in sorted(righe.items())}


def note(nome):
    """Tutte le note del PDF, ognuna con il testo della riga a cui appartiene (stessa altezza sulla pagina).
    Servono a decidere la regola R2 (siti aperti solo per parte dell'anno) in 03_correlazione.py."""
    out = []
    sep = NOTE_SU_PAGINE_SEPARATE.get(nome)
    with pdfplumber.open(RAW / nome) as pdf:
        for i, pag in enumerate(pdf.pages):
            if sep is not None:
                if i < sep:
                    continue
                dati = righe_testo(pdf.pages[i - sep])
                for y, ws in righe_testo(pag).items():
                    t = " ".join(w["text"] for w in ws)
                    if t.startswith(INTESTAZIONI):
                        continue
                    yd = min(dati, key=lambda v: abs(v - y))
                    out.append({"pdf": nome, "pagina_dati": i - sep + 1, "pagina_nota": i + 1, "scarto_pt": abs(yd - y),
                                "riga_pdf": " ".join(w["text"] for w in dati[yd]), "nota": t})
            else:
                # la nota e' l'ultima colonna della tabella (testata "NOTE")
                comune_prec = ""
                for tab in pag.extract_tables():
                    for r in tab:
                        comune = pulisci(r[1]) or comune_prec
                        comune_prec = comune
                        t = pulisci(r[-1])
                        if t and t.upper() != "NOTE" and not re.fullmatch(r"[-\d.,%€\s]+", t):
                            out.append({"pdf": nome, "pagina_dati": i + 1, "pagina_nota": i + 1, "scarto_pt": 0,
                                        "riga_pdf": f"{comune} {pulisci(r[2])}", "nota": t})
    return out


def main():
    tutte_note = [n for nome in PDF for n in note(nome)]
    pd.DataFrame(tutte_note).to_csv(OUT / "note_pdf.csv", index=False)
    print(f"Note dei PDF: {len(tutte_note)} righe -> note_pdf.csv")
    tutte, tutti_sub = [], []
    for nome, anni in PDF.items():
        r, s = estrai(nome, anni)
        tutte.append(r); tutti_sub.append(s)
        n_siti = r[["comune", "sito"]].drop_duplicates().shape[0]
        print(f"{nome}: {n_siti} siti (comune + nome), {s['prov_blocco'].nunique()} subtotali di provincia")
    df, sub = pd.concat(tutte), pd.concat(tutti_sub)

    # C1: paganti + gratuiti = totale
    df = df[df["totale"].notna()].copy()        # cella vuota = sito non presente quell'anno
    pg = df["paganti"].fillna(0) + df["gratuiti"].fillna(0)
    df["c1_ok"] = (pg == df["totale"]) | (df["totale"] == 0)
    c1 = df[~df["c1_ok"]]
    # C2: somma per blocco = subtotale; l'ultimo subtotale di ogni PDF e' il totale generale
    somma = df.groupby(["pdf", "anno", "prov_blocco"])["totale"].sum().reset_index()
    c2 = somma.merge(sub, on=["pdf", "anno", "prov_blocco"], how="outer")
    ultimo = c2.groupby(["pdf", "anno"])["prov_blocco"].transform("max")
    gen = c2["totale"].isna() & (c2["prov_blocco"] == ultimo)
    c2.loc[gen, "totale"] = c2[gen].apply(lambda r: df[(df.pdf == r.pdf) & (df.anno == r.anno)]["totale"].sum(), axis=1)
    c2["livello"] = np.where(gen, "TOTALE GENERALE", "provincia")
    c2["diff"] = c2["totale"] - c2["subtotale"]

    df.to_csv(OUT / "fruizione_estratta.csv", index=False)
    c1.to_csv(OUT / "validazione_c1_righe.csv", index=False)
    c2.to_csv(OUT / "validazione_c2_province.csv", index=False)

    print(f"\nC1 righe con PAGANTI + GRATUITI != TOTALE: {len(c1)} su {len(df)}")
    if len(c1):
        print(c1[["pdf", "anno", "comune", "sito", "paganti", "gratuiti", "totale"]].to_string(index=False))
    bad = c2[c2["diff"] != 0]
    print(f"\nC2 province con somma != subtotale: {len(bad)} su {len(c2)}")
    if len(bad):
        print(bad.to_string(index=False))


if __name__ == "__main__":
    main()
