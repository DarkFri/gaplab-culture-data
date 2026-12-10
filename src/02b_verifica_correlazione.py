"""
GapLab - Verifica "a mano" della correlazione di Spearman e del p-value.

Usa gli stessi siti e le stesse regole di inclusione di 03_correlazione.py (set completo)
e ricalcola rho e p-value in 3 modi indipendenti:
  1) formula dei ranghi:  rho = 1 - 6*sum(d^2) / (n*(n^2-1))
  2) pandas .corr(method="spearman")  e  scipy.stats.spearmanr
  3) p-value con test di permutazione: mescolo a caso i visitatori 100.000 volte e conto
     quante volte, per puro caso, esce una correlazione forte almeno quanto quella vera.

Nota: la formula 1 è esatta solo senza pareggi nei ranghi; qui i pareggi sono rarissimi.

Uso: python src/02b_verifica_correlazione.py [anno]     (default 2018)
"""

import importlib.util
import sys
from pathlib import Path

import numpy as np
from scipy import stats

ANNO = int(sys.argv[1]) if len(sys.argv) > 1 else 2018

# riuso la preparazione dati di 03_correlazione.py (stesse regole R1-R3)
spec = importlib.util.spec_from_file_location("corr", Path(__file__).with_name("03_correlazione.py"))
corr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(corr)
df, passi = corr.prepara(ANNO)
n = len(df)

# --- 1) Formula dei ranghi, passo per passo ---
df["rango_vis"] = df["visitatori"].rank(ascending=False)
df["rango_wiki"] = df["views_tot"].rank(ascending=False)
df["d"] = df["rango_wiki"] - df["rango_vis"]
rho_formula = 1 - 6 * (df["d"] ** 2).sum() / (n * (n ** 2 - 1))

print(f"Anno {ANNO}, n = {n} siti\n")
print(df.sort_values("rango_vis")[["sito_id", "visitatori", "rango_vis", "views_tot", "rango_wiki", "d"]]
      .to_string(index=False))

# --- 2) pandas e scipy ---
rho_pandas = df["views_tot"].corr(df["visitatori"], method="spearman")
rho_scipy, p_scipy = stats.spearmanr(df["views_tot"], df["visitatori"])

# --- 3) p-value con permutazioni ---
rng = np.random.default_rng(42)
N_PERM = 100_000
rw = df["views_tot"].rank().to_numpy()
rv = df["visitatori"].rank().to_numpy()
rho_casuali = np.array([np.corrcoef(rw, rng.permutation(rv))[0, 1] for _ in range(N_PERM)])
quante = (np.abs(rho_casuali) >= abs(rho_scipy)).sum()
p_perm = (quante + 1) / (N_PERM + 1)

print("\nCONFRONTO")
print(f"rho  formula ranghi = {rho_formula:.4f}")
print(f"rho  pandas         = {rho_pandas:.4f}")
print(f"rho  scipy          = {rho_scipy:.4f}")
print(f"p    scipy          = {p_scipy:.2e}")
print(f"p    permutazioni   < {p_perm:.2e}  ({quante} casi su {N_PERM:,} con |rho| >= {abs(rho_scipy):.3f})")
print(f"rho massimo ottenuto per puro caso: {np.abs(rho_casuali).max():.3f}")
