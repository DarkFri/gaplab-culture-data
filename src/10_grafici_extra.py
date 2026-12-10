"""
GapLab - Step 10: grafico di stabilita' del gap e mappa dei siti.

Riusa stile, colori e funzioni di 05_grafici.py, cosi' tutti i grafici restano coerenti.

1. Stabilita': dispersione del gap del primo anno (2016) contro l'ultimo (2019), un punto per sito presente in
   entrambi. Sulla diagonale i siti con lo stesso gap; i riquadri grigi sono "stessa classe nei due anni".
   Controlli: siti nella stessa classe e correlazione r ricalcolati qui devono coincidere con 04_gap.py
   (gap_stabilita.csv), sia per la coppia primo/ultimo anno sia per "sempre stessa classe"; altrimenti lo script si ferma.
2. Mappa: i siti dell'indice di gap sul contorno della Sicilia, colorati per classe. Ogni sito sottoutilizzato
   viene collegato al grande attrattore sotto pressione piu' vicino, se entro VICINO_KM.
   Grande attrattore = sito sotto pressione con almeno ATTRATTORE_VISITATORI visitatori medi all'anno.

Input:  data/processed/gap_index.csv, gap_per_anno.csv, gap_stabilita.csv, coordinate_siti.csv (09_coordinate.py)
        data/raw/geo/limits_IT_regions.geojson  confini regionali ISTAT al 1/1/2026, da
        https://github.com/openpolis/geojson-italy (CC BY)
Output: data/processed/vicinanze_attrattori.csv
        output/fig_stabilita.png, fig_mappa.png, slide_stabilita.png, slide_mappa.png
        output/GapLab_CultureData_2_Visualizzazione_p2.png       seconda tavola (stabilita' + mappa)
        output/GapLab_CultureData_2_Visualizzazione.pdf          riscritto con 2 pagine: la pagina 1 e' quella
                                                                 di 05_grafici.py, la pagina 2 questa tavola

Uso: python src/10_grafici_extra.py   (dopo 05_grafici.py e 09_coordinate.py)
"""

import importlib.util
import io
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Polygon, Rectangle
from matplotlib.ticker import FixedLocator, NullLocator
from pypdf import PdfReader, PdfWriter

BASE = Path(__file__).resolve().parent.parent
DATI = BASE / "data" / "processed"
GEO = BASE / "data" / "raw" / "geo" / "limits_IT_regions.geojson"

spec = importlib.util.spec_from_file_location("g5", BASE / "src" / "05_grafici.py")
g5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g5)
OUT, COL, SURF, INK, INK2, MUTED, GRID, AXIS = g5.OUT, g5.COL, g5.SURF, g5.INK, g5.INK2, g5.MUTED, g5.GRID, g5.AXIS

SOTTO, SOPRA = 0.5, 2              # soglie delle classi, le stesse di 04_gap.py
ATTRATTORE_VISITATORI = 100_000    # "grande attrattore": sotto pressione e oltre 100.000 visitatori l'anno
VICINO_KM = 30                     # linea sulla mappa solo entro 30 km in linea d'aria: tappa dello stesso itinerario.
# Il numero di siti "vicini" dipende molto dalla soglia (vedi vicinanze_sensibilita.csv), percio' i testi citano
# le coppie concrete con la loro distanza, non un conteggio.
SOGLIE_SENSIBILITA = [20, 30, 40, 50, 60]
FASCIA = "#f0efec"                 # stesso grigio della fascia "in linea" in 05_grafici.py
# nomi brevi in aggiunta a quelli di 05_grafici.py, per i siti che compaiono solo qui
NOMI = {**g5.BREVE, "eraclea_minoa": "Eraclea Minoa", "castello_eurialo": "Castello Eurialo, Siracusa",
        "miniera_trabia": "Miniera Trabia Tallarita"}


def classe(f):
    return np.select([f < SOTTO, f > SOPRA], ["sottoutilizzato", "sotto pressione"], "in linea")


def km(lat1, lon1, lat2, lon2):
    """Distanza in km sulla sfera (stessa formula di 09_coordinate.py); accetta array."""
    p1, p2, l1, l2 = map(np.radians, (lat1, lat2, lon1, lon2))
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin((l2 - l1) / 2) ** 2
    return 2 * 6371 * np.arcsin(np.sqrt(a))


# ---------------------------------------------------------------- 1. stabilita'

def dati_stabilita():
    pa = pd.read_csv(DATI / "gap_per_anno.csv")
    anni = sorted(pa["anno"].unique())
    w = pa.pivot(index="sito_id", columns="anno", values="resid").dropna()   # solo siti presenti in tutti gli anni
    fatt = 10 ** w
    classi = fatt.apply(classe)
    sempre = int((classi.nunique(axis=1) == 1).sum())

    stab = pd.read_csv(DATI / "gap_stabilita.csv")
    rif = stab[(stab["anno_1"] == anni[0]) & (stab["anno_2"] == anni[-1]) & stab["r_pearson"].isna()].iloc[0]
    if (len(w), sempre) != (int(rif["siti"]), int(rif["stessa_classe"])):
        raise SystemExit(f"Incoerenza con 04_gap.py: qui {sempre}/{len(w)}, in gap_stabilita.csv "
                         f"{rif['stessa_classe']}/{rif['siti']}")
    consec = stab[(stab["anno_2"] - stab["anno_1"] == 1) & stab["r_pearson"].notna()]["r_pearson"]
    g = pd.read_csv(DATI / "gap_index.csv").set_index("sito_id")

    # coppia primo / ultimo anno: tutti i siti presenti in entrambi
    a1, a2 = anni[0], anni[-1]
    coppia = pa.pivot(index="sito_id", columns="anno", values="resid")[[a1, a2]].dropna()
    r12 = float(np.corrcoef(coppia[a1], coppia[a2])[0, 1])
    stessa12 = int((classe(10 ** coppia[a1]) == classe(10 ** coppia[a2])).sum())
    rif12 = stab[(stab["anno_1"] == a1) & (stab["anno_2"] == a2) & stab["r_pearson"].notna()].iloc[0]
    if (len(coppia), stessa12) != (int(rif12["siti"]), int(rif12["stessa_classe"])) or abs(r12 - rif12["r_pearson"]) > 1e-3:
        raise SystemExit(f"Incoerenza con 04_gap.py per {a1}-{a2}: qui {stessa12}/{len(coppia)}, r={r12:.4f}; "
                         f"in gap_stabilita.csv {rif12['stessa_classe']}/{rif12['siti']}, r={rif12['r_pearson']}")
    return {"anni": anni, "sempre": sempre, "n": len(w), "r_min": consec.min(), "r_max": consec.max(), "g": g,
            "a1": a1, "a2": a2, "coppia": 10 ** coppia, "n12": len(coppia), "stessa12": stessa12, "r12": r12}


ETICHETTE_STAB = {  # sito_id: (dx, dy, allineamento) in punti; scritte a mano dopo aver guardato il grafico
    "megara_hyblaea": (8, -4, "left"), "teatro_taormina": (-8, 6, "right"),
    "monte_kronio": (-8, 0, "right"), "palike": (-10, 8, "right"),
}


def stabilita(ax, d):
    f, g, a1, a2 = d["coppia"], d["g"], d["a1"], d["a2"]
    lo, hi = 1 / 90, 15
    # riquadri "stessa classe nei due anni" in grigio chiaro
    for a, b in [(lo, SOTTO), (SOTTO, SOPRA), (SOPRA, hi)]:
        ax.add_patch(Rectangle((a, a), b - a, b - a, facecolor=FASCIA, edgecolor="none", zorder=0))
    for v in (SOTTO, SOPRA):
        ax.axvline(v, color=GRID, lw=0.8, zorder=0); ax.axhline(v, color=GRID, lw=0.8, zorder=0)
    ax.plot([lo, hi], [lo, hi], color=INK2, lw=1, zorder=1)
    for cl in ["in linea", "sottoutilizzato", "sotto pressione"]:   # colore = classe sull'intero periodo
        s = f[g.loc[f.index, "classe"] == cl]
        ax.scatter(s[a1], s[a2], s=40, color=COL[cl], edgecolor=SURF, linewidth=1.3, zorder=3)
    for sid, (dx, dy, ha) in ETICHETTE_STAB.items():
        if sid in f.index:
            ax.annotate(NOMI.get(sid, sid), (f.loc[sid, a1], f.loc[sid, a2]), xytext=(dx, dy),
                        textcoords="offset points", ha=ha, va="center", fontsize=8.5, color=INK,
                        arrowprops=dict(arrowstyle="-", color=AXIS, lw=0.8, shrinkA=0, shrinkB=4))
    ax.set_xscale("log"); ax.set_yscale("log")
    ticks, lab = [1 / 50, 1 / 10, 1 / 2, 1, 2, 10], ["÷50", "÷10", "÷2", "1", "×2", "×10"]
    for asse in (ax.xaxis, ax.yaxis):
        asse.set_major_locator(FixedLocator(ticks)); asse.set_minor_locator(NullLocator())
    ax.set_xticklabels(lab); ax.set_yticklabels(lab)
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi); ax.set_aspect("equal")
    ax.set_xlabel(f"Visitatori reali rispetto agli attesi, {a1} (scala log)")
    ax.set_ylabel(f"Visitatori reali rispetto agli attesi, {a2} (scala log)")
    ax.text(0.03, 0.97, "Sulla diagonale: stesso gap nei due anni\nRiquadri grigi: stessa classe nei due anni",
            transform=ax.transAxes, ha="left", va="top", fontsize=8.5, color=INK2, linespacing=1.5)
    g5.stile_assi(ax)


# ---------------------------------------------------------------- 2. mappa

def dati_mappa():
    c = pd.read_csv(DATI / "coordinate_siti.csv")
    g = pd.read_csv(DATI / "gap_index.csv")
    if len(c) != len(g) or c["lat"].isna().any() or not c["in_sicilia"].all():
        raise SystemExit("coordinate_siti.csv non copre tutti i siti dell'indice: rilanciare 09_coordinate.py")
    c = c.drop(columns="classe").merge(g[["sito_id", "classe", "fattore", "visitatori_medi"]], on="sito_id")

    att = c[(c["classe"] == "sotto pressione") & (c["visitatori_medi"] >= ATTRATTORE_VISITATORI)]
    righe = []
    for _, r in c[c["classe"] == "sottoutilizzato"].sort_values("fattore").iterrows():
        d = km(r["lat"], r["lon"], att["lat"].values, att["lon"].values)
        i = int(d.argmin())
        righe.append({"sito_id": r["sito_id"], "nome": NOMI.get(r["sito_id"], r["nome_pdf"]),
                      "fattore": r["fattore"], "visitatori_medi": round(r["visitatori_medi"]),
                      "attrattore_vicino": att["sito_id"].iloc[i],
                      "attrattore_nome": NOMI.get(att["sito_id"].iloc[i], att["nome_pdf"].iloc[i]),
                      "attrattore_visitatori": round(att["visitatori_medi"].iloc[i]),
                      "km": round(float(d[i]), 1), "entro_soglia": bool(d[i] <= VICINO_KM)})
    vic = pd.DataFrame(righe)
    vic.to_csv(DATI / "vicinanze_attrattori.csv", index=False)
    pd.DataFrame([{"soglia_km": s, "siti_sottoutilizzati_entro": int((vic["km"] <= s).sum()), "su": len(vic)}
                  for s in SOGLIE_SENSIBILITA]).to_csv(DATI / "vicinanze_sensibilita.csv", index=False)
    return c, att, vic


def contorno_sicilia():
    geo = json.loads(GEO.read_text(encoding="utf-8"))
    sic = [f for f in geo["features"] if f["properties"]["reg_name"] == "Sicilia"]
    if len(sic) != 1:
        raise SystemExit("Sicilia non trovata nel GeoJSON dei confini")
    geom = sic[0]["geometry"]
    poligoni = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return [np.array(p[0]) for p in poligoni]   # solo l'anello esterno: [lon, lat]


ETICHETTE_MAPPA = {  # sito_id: (dx, dy, allineamento) in punti; scritte a mano dopo aver guardato il grafico
    "megara_hyblaea": (10, 10, "left"), "castello_eurialo": (-14, -2, "right"), "neapolis": (10, -12, "left"),
    "morgantina": (10, 10, "left"), "villa_casale": (-10, 12, "right"), "miniera_trabia": (0, -26, "center"),
    "eraclea_minoa": (-10, 12, "right"), "valle_templi": (-4, -16, "right"), "teatro_taormina": (10, 6, "left"),
    "segesta": (8, 12, "left"), "himera": (0, -14, "center"), "palike": (10, 8, "left"),
    "monte_adranone": (8, 10, "left"), "museo_eoliano": (10, 0, "left"),
}


def mappa(ax, c, att, vic, etichette=True):
    for anello in contorno_sicilia():
        ax.add_patch(Polygon(anello, closed=True, facecolor=FASCIA, edgecolor=AXIS, lw=0.6, zorder=0))

    for _, v in vic[vic["entro_soglia"]].iterrows():
        a = c[c["sito_id"] == v["sito_id"]].iloc[0]
        b = c[c["sito_id"] == v["attrattore_vicino"]].iloc[0]
        ax.plot([a["lon"], b["lon"]], [a["lat"], b["lat"]], color=INK2, lw=0.9, ls=(0, (2, 2)), zorder=1)

    for cl, s in [("in linea", 22), ("sotto pressione", 46), ("sottoutilizzato", 46)]:
        p = c[c["classe"] == cl]
        ax.scatter(p["lon"], p["lat"], s=s, color=COL[cl], edgecolor=SURF, linewidth=1.2, zorder=3)
    if etichette:
        for sid, (dx, dy, ha) in ETICHETTE_MAPPA.items():
            r = c[c["sito_id"] == sid].iloc[0]
            ax.annotate(NOMI.get(sid, r["nome_pdf"]), (r["lon"], r["lat"]), xytext=(dx, dy),
                        textcoords="offset points", ha=ha, va="center", fontsize=8, color=INK,
                        arrowprops=dict(arrowstyle="-", color=AXIS, lw=0.7, shrinkA=0, shrinkB=3))

    ax.set_xlim(12.25, 15.75); ax.set_ylim(36.55, 38.85)
    ax.set_aspect(1 / np.cos(np.radians(37.6)))   # gradi di longitudine piu' corti alla latitudine della Sicilia
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.legend([Line2D([], [], color=INK2, lw=0.9, ls=(0, (2, 2)))],
              [f"Sito sottoutilizzato → grande attrattore sotto pressione entro {VICINO_KM} km\n"
               f"(oltre {ATTRATTORE_VISITATORI:,} visitatori l'anno)".replace(",", ".")],
              loc="lower left", frameon=False, fontsize=8, labelcolor=INK2, handlelength=2.2)


# ---------------------------------------------------------------- figure

def fonte(fig, testo_extra=""):
    fig.text(0.04, 0.02, f"Fonti: Regione Siciliana, Fruizione dei luoghi della cultura {g5.PERIODO}; Wikimedia Pageviews API, "
             f"CC0; coordinate da Wikipedia e Wikidata; confini ISTAT 2026 (openpolis/geojson-italy, CC BY).{testo_extra} "
             f"Elaborazione GapLab.", fontsize=7.5, color=MUTED, wrap=True)


def main():
    mod = pd.read_csv(DATI / "gap_modelli.csv")
    g5.PERIODO = f"{mod['anno'].min()}–{mod['anno'].max()}"
    d = dati_stabilita()
    c, att, vic = dati_mappa()
    r_txt = f"{d['r_min']:.2f}–{d['r_max']:.2f}".replace(".", ",")
    r12_txt = f"{d['r12']:.2f}".replace(".", ",")
    t_stab = f"Il gap del {d['a2']} è quasi uguale a quello del {d['a1']}"
    s_stab = (f"{d['stessa12']} siti su {d['n12']} nella stessa classe nel {d['a1']} e nel {d['a2']} (r = {r12_txt}); "
              f"{d['sempre']} su {d['n']} in tutti e {len(d['anni'])} gli anni.")
    t_map = "Il potenziale non sfruttato è vicino ai siti saturi"
    # le tre coppie piu' vicine, con nomi e distanze presi dalla tabella
    coppie = vic.nsmallest(3, "km")
    s_map = "Distanze in linea d'aria: " + "; ".join(
        f"{r['nome'].split(',')[0]} e {r['attrattore_nome'].split(',')[0]} {r['km']:.0f} km" for _, r in coppie.iterrows()) + "."

    print(f"Stabilita': {d['sempre']}/{d['n']} sempre nella stessa classe; {d['a1']}-{d['a2']}: {d['stessa12']}/{d['n12']}, "
          f"r = {d['r12']:.3f} (coerenti con 04_gap.py); r consecutivi {r_txt}")
    print(f"Mappa: {len(c)} siti; grandi attrattori sotto pressione: {', '.join(att['sito_id'])}")
    print(vic[["sito_id", "fattore", "attrattore_vicino", "km", "entro_soglia"]].to_string(index=False))
    print(pd.read_csv(DATI / "vicinanze_sensibilita.csv").to_string(index=False))

    # 1. stabilita' da sola
    fig, ax = plt.subplots(figsize=(8.6, 8.4))
    fig.subplots_adjust(left=0.1, right=0.97, top=0.83, bottom=0.1)
    g5.titolo(fig, t_stab, s_stab); g5.legenda(fig, 0.89, breve=True); stabilita(ax, d); fonte(fig)
    g5.salva(fig, "fig_stabilita.png", 200); plt.close(fig)

    # 2. mappa da sola
    fig, ax = plt.subplots(figsize=(10, 7.4))
    fig.subplots_adjust(left=0.03, right=0.97, top=0.83, bottom=0.08)
    g5.titolo(fig, t_map, s_map); g5.legenda(fig, 0.89); mappa(ax, c, att, vic); fonte(fig)
    g5.salva(fig, "fig_mappa.png", 200); plt.close(fig)

    # versioni per le slide: senza titolo
    fig, ax = plt.subplots(figsize=(7.6, 5.4))
    fig.subplots_adjust(left=0.1, right=0.98, top=0.9, bottom=0.11)
    g5.legenda(fig, 0.995, breve=True); stabilita(ax, d)
    g5.salva(fig, "slide_stabilita.png", 220); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7.6, 5.4))
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.01)
    g5.legenda(fig, 0.995, breve=True); mappa(ax, c, att, vic)
    g5.salva(fig, "slide_mappa.png", 220); plt.close(fig)

    # 3. seconda tavola dell'elaborato 2
    fig = plt.figure(figsize=(16.5, 8.6))
    gs = fig.add_gridspec(1, 2, width_ratios=[1, 1.35], left=0.055, right=0.985, top=0.8, bottom=0.08, wspace=0.08)
    g5.titolo(fig, "GapLab · Il gap è stabile, e il potenziale è vicino ai siti saturi",
              f"{s_stab}\n{s_map}")
    g5.legenda(fig, 0.875)
    stabilita(fig.add_subplot(gs[0]), d)
    mappa(fig.add_subplot(gs[1]), c, att, vic)
    fonte(fig)
    g5.salva(fig, "GapLab_CultureData_2_Visualizzazione_p2.png", 200)
    pag2 = io.BytesIO(); fig.savefig(pag2, format="pdf"); plt.close(fig)

    # PDF a 2 pagine: pagina 1 di 05_grafici.py (sempre e solo la prima, cosi' rilanciare non duplica) + pagina 2
    pdf = OUT / "GapLab_CultureData_2_Visualizzazione.pdf"
    w = PdfWriter()
    w.add_page(PdfReader(pdf).pages[0])
    w.add_page(PdfReader(pag2).pages[0])
    tmp = OUT / "_tmp_visualizzazione.pdf"
    with open(tmp, "wb") as f:
        w.write(f)
    tmp.replace(pdf)
    print("Grafici salvati in", OUT, "| elaborato 2:", len(PdfReader(pdf).pages), "pagine")


if __name__ == "__main__":
    main()
