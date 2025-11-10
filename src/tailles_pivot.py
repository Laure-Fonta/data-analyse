import re
import numpy as np
import pandas as pd
from pathlib import Path

# ------------ PARAMÈTRES ------------
BASE = Path(".")
SRC = BASE / "exports" / "ventes_2025_lignes.csv"  # fichier lignes déjà généré
OUT_XLSX = BASE / "exports" / "ventes_tailles.xlsx"

# Laisse vide ("") pour ne pas filtrer et générer seulement TOUTES MARQUES
MARQUE_FILTER = ""   # ex: "Prima Donna"

# Équivalences double bonnet -> simple (d’après ton tableau)
EQUIV_CUP = {
    "DD": "E",
    "FF": "G",
    "GG": "H",
    "HH": "I",
    "JJ": "N",
    "KK": "P",
    "LL": "R",
}

BANDS = list(range(70, 150, 5))            # 70,75,...,145
CUPS  = list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") # A..Z (on ré-indexera à A..O surtout)
CUPS = [c for c in CUPS if c <= "O"] + [c for c in CUPS if c > "O"]  # priorité A..O

# ------------ 1) LECTURE ------------
df = pd.read_csv(SRC)

# garde les lignes avec taille + marque
df = df[df["Taille"].notna()].copy()
if "Marque" not in df.columns:
    raise ValueError("La colonne 'Marque' est absente de exports/ventes_2025_lignes.csv")

# calcule CA si absent
if "CA" not in df.columns:
    df["CA"] = df["quantite"] * df["prixu"]

# ------------ 2) PARSE DE LA TAILLE ------------
# format attendu: "95E", "90DD", "110G", etc.
rx = re.compile(r"^\s*(\d{2,3})\s*([A-Z]{1,2})\s*$", flags=re.I)

def split_size(s: str):
    m = rx.match(str(s).strip())
    if not m:
        return np.nan, np.nan
    band = int(m.group(1))
    cup  = m.group(2).upper()
    cup  = EQUIV_CUP.get(cup, cup)  # normalise doubles
    return band, cup

df[["TourDeDos","Bonnet"]] = df["Taille"].apply(lambda x: pd.Series(split_size(x)))
df = df[df["TourDeDos"].isin(BANDS) & df["Bonnet"].notna()].copy()

# ------------ 3) (OPTION) FILTRE MARQUE POUR UN PIVOT DÉDIÉ ------------
if MARQUE_FILTER:
    df_brand = df[df["Marque"].str.lower().str.strip() == MARQUE_FILTER.lower().strip()].copy()
else:
    df_brand = None

# ------------ 4) PIVOTS (quantités) ------------
def make_pivot(d):
    pv = pd.pivot_table(
        d, index="Bonnet", columns="TourDeDos",
        values="quantite", aggfunc="sum", fill_value=0
    )
    pv = pv.reindex(index=sorted(pv.index, key=lambda x: (CUPS.index(x) if x in CUPS else 999)),
                    columns=BANDS)
    # Totaux
    pv["Total"] = pv.sum(axis=1)
    pv.loc["Total"] = pv.sum(axis=0)
    return pv

pivot_all = make_pivot(df)
pivot_brand = make_pivot(df_brand) if df_brand is not None and len(df_brand)>0 else None

# ------------ 5) EXPORT EXCEL + mise en forme conditionnelle si possible ------------
try:
    import xlsxwriter
    engine = "xlsxwriter"
except Exception:
    engine = "openpyxl"

with pd.ExcelWriter(OUT_XLSX, engine=engine) as writer:
    # Données brutes pour TCD
    cols_keep = ["Marque","Collection","Produit","Code article"] if "Code article" in df.columns else ["Marque","Collection","Produit","ref"]
    cols_keep = [c for c in cols_keep if c in df.columns]
    data_out = df[cols_keep + ["Taille","TourDeDos","Bonnet","quantite","CA","date_commande"]].copy() if "date_commande" in df.columns else \
               df[cols_keep + ["Taille","TourDeDos","Bonnet","quantite","CA"]].copy()
    data_out.to_excel(writer, sheet_name="Données", index=False)

    # Pivot toutes marques
    start_row = 0
    pivot_all.to_excel(writer, sheet_name="Pivot_Toutes", startrow=start_row)
    if engine == "xlsxwriter":
        ws = writer.sheets["Pivot_Toutes"]
        # zone sans la dernière ligne/col "Total"
        nrows, ncols = pivot_all.shape
        rng = xlsxwriter.utility.xl_range(start_row+1, 1, start_row+nrows-2, ncols-2)
        ws.conditional_format(rng, {"type":"3_color_scale",
                                    "min_color":"#ffffff",
                                    "mid_color":"#ffcccc",
                                    "max_color":"#8b0000"})  # rouge foncé pour grands volumes

    # Pivot marque spécifique
    if pivot_brand is not None:
        sheet = f"Pivot_{MARQUE_FILTER[:28]}"
        pivot_brand.to_excel(writer, sheet_name=sheet, startrow=start_row)
        if engine == "xlsxwriter":
            ws = writer.sheets[sheet]
            nrows, ncols = pivot_brand.shape
            rng = xlsxwriter.utility.xl_range(start_row+1, 1, start_row+nrows-2, ncols-2)
            ws.conditional_format(rng, {"type":"3_color_scale",
                                        "min_color":"#ffffff",
                                        "mid_color":"#ffcccc",
                                        "max_color":"#8b0000"})

print(f"✅ OK : fichier écrit → {OUT_XLSX}")
print("Onglets : Données, Pivot_Toutes", "+ Pivot_{marque}" if MARQUE_FILTER else "")
print("Astuce : dans Excel, crée un TCD sur l’onglet Données et ajoute 'Marque' en filtre.")

