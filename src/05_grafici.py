"""
GapLab - Step 5: grafici per l'elaborato 2 e per le slide.

Output (cartella output/):
  fig_dispersione.png        visitatori reali vs visualizzazioni Wikipedia, scala log-log, retta attesa
  fig_classifica_gap.png     i 10 siti piu' sottoutilizzati e i 10 piu' sotto pressione
  GapLab_CultureData_2_Visualizzazione.pdf / .png   i due grafici in un'unica tavola (elaborato 2)
  slide_dispersione.png, slide_classifica_gap.png   versioni senza titolo per le slide

Uso: python src/05_grafici.py   (dopo 04_gap.py)
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "output"
OUT.mkdir(exist_ok=True)

# Palette (dataviz reference, light): diverging blu <-> rosso con grigio neutro
SURF, INK, INK2, MUTED = "#fcfcfb", "#0b0b0b", "#52514e", "#898781"
GRID, AXIS = "#e1e0d9", "#c3c2b7"
COL = {"sottoutilizzato": "#2a78d6", "in linea": "#b5b3ab", "sotto pressione": "#e34948"}
LEG = {"sottoutilizzato": "Sottoutilizzato (meno della metà dei visitatori attesi)",
       "in linea": "In linea con l'interesse online",
       "sotto pressione": "Sotto pressione (più del doppio dei visitatori attesi)"}

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "text.color": INK, "axes.labelcolor": INK2,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": AXIS, "figure.facecolor": SURF,
                     "axes.facecolor": SURF, "savefig.facecolor": SURF})

BREVE = {
    "megara_hyblaea": "Megara Hyblaea, Augusta", "himera": "Himera, Termini Imerese",
    "monte_adranone": "Monte Adranone, Sambuca", "palike": "Palikè, Mineo",    "maredolce": "Castello di Maredolce, Palermo", "castello_a_mare": "Castello a Mare, Palermo",
    "solunto": "Solunto, Santa Flavia", "morgantina": "Morgantina", "cave_cusa": "Cave di Cusa, Campobello",
    "halaesa": "Halaesa, Tusa", "villino_florio": "Villino Florio, Palermo",
    "teatro_taormina": "Teatro antico, Taormina", "valle_templi": "Valle dei Templi, Agrigento",
    "neapolis": "Neapolis, Siracusa", "villa_casale": "Villa Romana del Casale", "selinunte": "Selinunte",
    "segesta": "Segesta", "museo_lilibeo": "Museo Lilibeo, Marsala", "museo_eoliano": "Museo eoliano, Lipari",
    "teatro_romano_catania": "Teatro romano, Catania", "museo_agrigento": "Museo archeologico, Agrigento",
    "museo_enna": "Museo Varisano, Enna", "palazzo_aumale": "Palazzo D'Aumale, Terrasini",
    "palazzo_riso": "Palazzo Riso, Palermo", "kamarina": "Museo di Camarina", "monte_kronio": "Monte Kronio, Sciacca",
    "museo_ceramica": "Museo della Ceramica, Caltagirone",
}


BLOCCATI = []


def salva(fig, nome, dpi):
    """Salva in un file temporaneo e poi sostituisce: se il file e' aperto in un visualizzatore, riprova e poi avvisa."""
    import os, time
    tmp = OUT / f"_tmp_{nome}"
    fig.savefig(tmp, dpi=dpi)
    for _ in range(10):
        try:
            os.replace(tmp, OUT / nome)
            return
        except OSError:
            time.sleep(1)
    BLOCCATI.append(nome)
    print(f"ATTENZIONE: {nome} e' aperto in un altro programma e non e' stato aggiornato (nuova versione in {tmp.name})")


def stile_assi(ax):
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)


def dispersione(ax, g, mod):
    a, b = mod["intercetta"].mean(), mod["pendenza"].mean()
    x = np.logspace(2.6, 5.5, 50)
    atteso = 10 ** (a + b * np.log10(x))
    ax.fill_between(x, atteso / 2, atteso * 2, color="#f0efec", zorder=0, lw=0)
    ax.plot(x, atteso, color=INK2, lw=1.5, zorder=1)
    ax.text(0.03, 0.97, "Linea scura: visitatori attesi, cioè quelli che hanno in media i siti\ncon lo stesso interesse online\n"
            "Fascia grigia: da metà al doppio degli attesi",
            transform=ax.transAxes, ha="left", va="top", fontsize=8.5, color=INK2, linespacing=1.5)

    for cl in ["in linea", "sottoutilizzato", "sotto pressione"]:
        s = g[g["classe"] == cl]
        ax.scatter(s["views_medie"], s["visitatori_medi"], s=46, color=COL[cl], edgecolor=SURF, linewidth=1.5, zorder=3)

    for sid, (dx, dy, ha) in ETICHETTE.items():
        r = g[g["sito_id"] == sid]
        if r.empty:
            continue
        r = r.iloc[0]
        testo = "Monte Adranone e Palikè" if sid == "monte_adranone" else BREVE.get(sid, r.nome_pdf)
        ax.annotate(testo, (r.views_medie, r.visitatori_medi), xytext=(dx, dy),
                    textcoords="offset points", ha=ha, va="center", fontsize=8.5, color=INK,
                    arrowprops=dict(arrowstyle="-", color=AXIS, lw=0.8, shrinkA=0, shrinkB=4))

    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(500, 3.2e5); ax.set_ylim(400, 2e6)
    fmt = FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", "."))
    ax.xaxis.set_major_formatter(fmt); ax.yaxis.set_major_formatter(fmt)
    ax.xaxis.set_minor_locator(NullLocator()); ax.yaxis.set_minor_locator(NullLocator())
    ax.grid(True, color=GRID, lw=0.6, zorder=0)
    ax.set_xlabel(f"Visualizzazioni Wikipedia all'anno (IT + EN, media {PERIODO}, scala log)")
    ax.set_ylabel(f"Visitatori reali all'anno (media {PERIODO}, scala log)")
    stile_assi(ax)


ETICHETTE = {  # sito_id: (dx, dy, allineamento) in punti
    "megara_hyblaea": (10, -6, "left"), "himera": (8, -14, "left"), "monte_adranone": (-8, -10, "right"),
    "maredolce": (10, -10, "left"), "solunto": (10, -2, "left"),
    "teatro_taormina": (-10, -12, "right"), "valle_templi": (-10, 12, "right"), "neapolis": (8, 2, "left"),
    "villa_casale": (12, -14, "left"), "selinunte": (-12, -8, "right"), "segesta": (-12, 6, "right"),
    "museo_lilibeo": (-10, 6, "right"), "museo_eoliano": (-10, -4, "right"), "teatro_romano_catania": (-10, 8, "right"),
}


def tondo(x):
    """Arrotonda a due cifre significative e formatta all'italiana: 1431 -> '1.400', 41180 -> '41.000'."""
    from math import floor, log10
    x = round(x, -int(floor(log10(abs(x)))) + 1)
    return f"{x:,.0f}".replace(",", ".")


def classifica(ax, g, n=10):
    sel = pd.concat([g.nsmallest(n, "gap"), g.nlargest(n, "gap").iloc[::-1]]).iloc[::-1].reset_index(drop=True)
    y = np.arange(len(sel))
    y = np.where(sel["gap"] < 0, y + 0.6, y)  # piccolo stacco tra i due gruppi
    for yi, (_, r) in zip(y, sel.iterrows()):
        c = COL[r["classe"]]
        ax.plot([1, r["fattore"]], [yi, yi], color=c, lw=2, solid_capstyle="round", zorder=2)
        ax.scatter(r["fattore"], yi, s=46, color=c, edgecolor=SURF, linewidth=1.5, zorder=3)
        val = (f"{tondo(r['visitatori_medi'])} su {tondo(r['visitatori_attesi'])} attesi" if r["fattore"] < 1
               else f"{r['fattore']:.1f} volte gli attesi".replace(".", ","))
        ax.text(r["fattore"] * (0.82 if r["fattore"] < 1 else 1.2), yi, val, va="center",
                ha="right" if r["fattore"] < 1 else "left", fontsize=8, color=INK2)
    ax.set_yticks(y)
    ax.set_yticklabels([BREVE.get(s, n_) for s, n_ in zip(sel["sito_id"], sel["nome_pdf"] + " (" + sel["comune"] + ")")],
                       fontsize=8.5, color=INK)
    ax.axvline(1, color=INK2, lw=1, zorder=1)
    ax.set_xscale("log")
    ticks = [1 / 50, 1 / 10, 1 / 2, 1, 2, 5, 10]
    ax.xaxis.set_major_locator(FixedLocator(ticks)); ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xticklabels(["÷50", "÷10", "÷2", "1", "×2", "×5", "×10"])
    ax.set_xlim(1 / 400, 60)
    ax.grid(True, axis="x", color=GRID, lw=0.6, zorder=0)
    ax.set_xlabel("Visitatori reali rispetto agli attesi (scala log)\n"
                  "Attesi = visitatori stimati dal modello in base alle letture Wikipedia del sito")
    ax.set_ylim(-0.8, len(sel) + 0.2)
    stile_assi(ax); ax.spines["left"].set_visible(False)


LEG_BREVE = {"sottoutilizzato": "Sottoutilizzato (< metà degli attesi)", "in linea": "In linea",
             "sotto pressione": "Sotto pressione (> doppio degli attesi)"}


def legenda(fig, y, breve=False):
    h = [Line2D([], [], marker="o", ls="", markersize=7, color=COL[k], markeredgecolor=SURF) for k in COL]
    fig.legend(h, [(LEG_BREVE if breve else LEG)[k] for k in COL], loc="upper left", bbox_to_anchor=(0.04, y), ncol=3, frameon=False,
               fontsize=9, handletextpad=0.3, columnspacing=1.6, labelcolor=INK2)


def titolo(fig, t, s, y=0.975):
    fig.text(0.04, y, t, fontsize=15, weight="semibold", color=INK, va="top")
    fig.text(0.04, y - 0.045, s, fontsize=10, color=INK2, va="top")


def fonte(fig):
    fig.text(0.04, 0.02, f"Fonti: Regione Siciliana, Fruizione dei luoghi della cultura {PERIODO} ({N_SITI} siti con voce "
             f"Wikipedia, aperti tutto l'anno); Wikimedia Pageviews API, CC0. Attesi: regressione log-log per anno, "
             f"R² = {R2}. Elaborazione GapLab.", fontsize=7.5, color=MUTED, wrap=True)


PERIODO, N_SITI, R2 = "", 0, ""   # impostati in main() dai dati


def main():
    global PERIODO, N_SITI, R2
    g = pd.read_csv(BASE / "data" / "processed" / "gap_index.csv")
    mod = pd.read_csv(BASE / "data" / "processed" / "gap_modelli.csv")
    PERIODO = f"{mod['anno'].min()}–{mod['anno'].max()}"
    N_SITI = len(g)
    r2 = mod["r2"].round(2)
    R2 = (f"{r2.min():.2f}–{r2.max():.2f}" if r2.min() != r2.max() else f"{r2.min():.2f}").replace(".", ",")
    n_sotto = (g["classe"] == "sottoutilizzato").sum()

    # 1. dispersione da sola
    fig, ax = plt.subplots(figsize=(10, 6.6))
    fig.subplots_adjust(left=0.1, right=0.97, top=0.8, bottom=0.12)
    titolo(fig, "Più un sito è cercato online, più è visitato. Ma non sempre.",
           f"Siti culturali regionali siciliani. {n_sotto} siti hanno meno della metà dei visitatori che il loro interesse online farebbe prevedere.")
    legenda(fig, 0.87); dispersione(ax, g, mod); fonte(fig)
    salva(fig, "fig_dispersione.png", 200); plt.close(fig)

    # 2. classifica da sola
    fig, ax = plt.subplots(figsize=(10, 7.6))
    fig.subplots_adjust(left=0.27, right=0.97, top=0.85, bottom=0.16)
    titolo(fig, "Dove l'interesse online non si traduce in visite",
           "I 10 siti più sottoutilizzati e i 10 più sotto pressione, rispetto ai visitatori attesi.")
    legenda(fig, 0.9); classifica(ax, g); fonte(fig)
    salva(fig, "fig_classifica_gap.png", 200); plt.close(fig)

    # versioni per le slide: senza titolo (il titolo sta sulla slide)
    fig, ax = plt.subplots(figsize=(8.8, 5.6))
    fig.subplots_adjust(left=0.12, right=0.86, top=0.9, bottom=0.12)
    legenda(fig, 0.995, breve=True); dispersione(ax, g, mod)
    salva(fig, "slide_dispersione.png", 220); plt.close(fig)
    fig, ax = plt.subplots(figsize=(9.6, 5.0))
    fig.subplots_adjust(left=0.25, right=0.97, top=0.91, bottom=0.17)
    legenda(fig, 0.995); classifica(ax, g)
    salva(fig, "slide_classifica_gap.png", 220); plt.close(fig)

    # 3. tavola unica per l'elaborato 2
    fig = plt.figure(figsize=(16.5, 8.6))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.15, 1], left=0.055, right=0.985, top=0.8, bottom=0.14, wspace=0.42)
    titolo(fig, "GapLab · Famosi online, vuoti dal vivo?",
           f"Interesse su Wikipedia e visitatori reali di {N_SITI} siti culturali regionali siciliani ({PERIODO}). "
           f"{n_sotto} siti ricevono meno della metà dei visitatori attesi: è potenziale turistico non sfruttato.")
    legenda(fig, 0.875)
    dispersione(fig.add_subplot(gs[0]), g, mod)
    classifica(fig.add_subplot(gs[1]), g)
    fonte(fig)
    for ext in ["pdf", "png"]:
        salva(fig, f"GapLab_CultureData_2_Visualizzazione.{ext}", 200)
    plt.close(fig)
    print("Grafici salvati in", OUT)


if __name__ == "__main__":
    main()
