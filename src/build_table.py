import pandas as pd
from pathlib import Path
import numpy as np
import sys

# --------- Paramètres ---------
BASE = Path(".")
DATA_2025 = BASE / "data" / "2025 YTD"   # attention à l'espace
DATA_2024 = BASE / "data" / "2024"
OUT = BASE / "exports"; OUT.mkdir(exist_ok=True)

# Fenêtres YTD alignées (2025-11-06 exclu ⇒ couvre jusqu'au 05/11)
DATE_FROM_2025 = "2025-01-01"
DATE_TO_2025   = "2025-11-06"
DATE_FROM_2024 = "2024-01-01"
DATE_TO_2024   = "2024-11-06"

SEP = ","  # mets ";" si tu as exporté au point-virgule

# --------- Fonctions utilitaires ---------
def load_dataset(folder: Path) -> dict:
    """
    Charge tous les CSV attendus depuis folder (avec en-têtes),
    et retourne un dict de DataFrames.
    """
    dfs = {}
    def r(name, **kw):
        return pd.read_csv(folder / name, sep=SEP, **kw)

    dfs["cmd"]   = r("commande.csv", parse_dates=["date"])
    dfs["vp"]    = r("venteprod.csv", dtype={"ref":"string"})
    dfs["vdd"]   = r("ventedeclidisp.csv")
    dfs["dd"]    = r("declidisp.csv")
    dfs["dnd"]   = r("declinaisondesc.csv")   # declinaison, type_declinaison
    dfs["ddd"]   = r("declidispdesc.csv")     # declidisp, val_declinaison
    dfs["prod"]  = r("produit.csv", dtype={"ref":"string"})
    dfs["prodd"] = r("produitdesc.csv")       # produit, Produit
    dfs["rub"]   = r("rubrique.csv")          # id, parent
    dfs["rubd"]  = r("rubriquedesc.csv")      # rubrique, titre
    return dfs

def enrich_lines(dfs: dict, date_from: str, date_to: str) -> pd.DataFrame:
    """Reconstruit les lignes de vente enrichies + CA, filtrées sur la fenêtre date."""
    cmd, vp, vdd, dd, dnd, ddd, prod, prodd, rub, rubd = (
        dfs["cmd"], dfs["vp"], dfs["vdd"], dfs["dd"], dfs["dnd"], dfs["ddd"],
        dfs["prod"], dfs["prodd"], dfs["rub"], dfs["rubd"]
    )

    # Filtre YTD sur commande
    cmd_ytd = cmd[(cmd["date"] >= pd.Timestamp(date_from)) & (cmd["date"] < pd.Timestamp(date_to))]

    # Tailles / Couleurs
    vdd2 = (
        vdd
        .merge(dd.rename(columns={"id":"declidisp_id"}), left_on="declidisp", right_on="declidisp_id", how="left")
        .merge(dnd, on="declinaison", how="left")
        .merge(ddd, left_on="declidisp", right_on="declidisp", how="left")
    )
    vdd2["type_declinaison"] = vdd2["type_declinaison"].astype(str).str.lower().str.strip()

    vals = (
        vdd2.pivot_table(
            index="venteprod",
            columns="type_declinaison",
            values="val_declinaison",
            aggfunc=lambda s: s.iloc[0]
        )
        .rename_axis(None, axis=1)
    )

    def pick(row, keys):
        for k in keys:
            if k in row and pd.notna(row[k]):
                return row[k]
        return np.nan

    vals["Taille"]  = vals.apply(lambda r: pick(r, ["tailles hauts","tailles bas"]), axis=1)
    vals["Couleur"] = vals.get("couleurs")
    tailles_couleurs = vals[["Taille","Couleur"]].reset_index()  # index=venteprod

    # Produit -> libellés + collection + marque
    prod_full = (
        prod
        .merge(prodd, left_on="id", right_on="produit", how="left")
        .merge(rub.rename(columns={"id":"rubrique_id","parent":"marque_id"}), left_on="rubrique", right_on="rubrique_id", how="left")
    )
    coll_lbl = rubd.rename(columns={"rubrique":"rubrique_id","titre":"Collection"})
    marq_lbl = rubd.rename(columns={"rubrique":"marque_id","titre":"Marque"})
    prod_full = (
        prod_full
        .merge(coll_lbl[["rubrique_id","Collection"]], on="rubrique_id", how="left")
        .merge(marq_lbl[["marque_id","Marque"]], on="marque_id", how="left")
    )

    # Lignes enrichies + filtre sur les commandes YTD
    lines = (
        vp
        .merge(tailles_couleurs, left_on="id", right_on="venteprod", how="left")
        .merge(prod_full[["ref","Produit","Collection","Marque"]], on="ref", how="left")
        .merge(cmd_ytd[["id","date"]], left_on="commande", right_on="id", suffixes=("","_cmd"), how="inner")
        .rename(columns={"date":"date_commande"})
    )
    lines["CA"] = lines["quantite"] * lines["prixu"]
    lines["Mois"] = pd.to_datetime(lines["date_commande"]).dt.to_period("M").astype(str)
    return lines

def aggregate(lines: pd.DataFrame, dims: list) -> pd.DataFrame:
    return (
        lines.groupby(dims, dropna=False)
             .agg(**{
                 "Total quantités vendues": ("quantite","sum"),
                 "Chiffre d'affaires total": ("CA","sum"),
             })
             .reset_index()
    )

def compare(df24: pd.DataFrame, df25: pd.DataFrame, keys: list) -> pd.DataFrame:
    a = df24.rename(columns={
        "Total quantités vendues": "Qté 2024 YTD",
        "Chiffre d'affaires total": "CA 2024 YTD"
    })
    b = df25.rename(columns={
        "Total quantités vendues": "Qté 2025 YTD",
        "Chiffre d'affaires total": "CA 2025 YTD"
    })
    comp = a.merge(b, on=keys, how="outer").fillna(0)
    comp["Δ CA"] = comp["CA 2025 YTD"] - comp["CA 2024 YTD"]
    comp["Δ CA %"] = np.where(comp["CA 2024 YTD"]>0, comp["Δ CA"]/comp["CA 2024 YTD"], np.nan)
    comp["Δ Qté"] = comp["Qté 2025 YTD"] - comp["Qté 2024 YTD"]
    return comp

# --------- Pipeline 2024 / 2025 ---------
dfs_2025 = load_dataset(DATA_2025)
dfs_2024 = load_dataset(DATA_2024)

lines_2025 = enrich_lines(dfs_2025, DATE_FROM_2025, DATE_TO_2025)
lines_2024 = enrich_lines(dfs_2024, DATE_FROM_2024, DATE_TO_2024)

# Agrégats
dims_prod = ["Marque","Collection","Produit","ref","Taille","Couleur"]
dims_coll = ["Marque","Collection"]
dims_marq = ["Marque"]

agg25_prod = aggregate(lines_2025, dims_prod)
agg24_prod = aggregate(lines_2024, dims_prod)

agg25_coll = aggregate(lines_2025, dims_coll)
agg24_coll = aggregate(lines_2024, dims_coll)

agg25_marq = aggregate(lines_2025, dims_marq)
agg24_marq = aggregate(lines_2024, dims_marq)

# Comparaisons
cmp_prod = compare(agg24_prod, agg25_prod, keys=dims_prod).sort_values("CA 2025 YTD", ascending=False)
cmp_coll = compare(agg24_coll, agg25_coll, keys=dims_coll).sort_values("CA 2025 YTD", ascending=False)
cmp_marq = compare(agg24_marq, agg25_marq, keys=dims_marq).sort_values("CA 2025 YTD", ascending=False)

# Exports
cmp_prod.rename(columns={"ref":"Code article"}, inplace=True)
cmp_prod.to_csv(OUT/"compare_2024_2025_YTD_produit.csv", index=False)
cmp_coll.to_csv(OUT/"compare_2024_2025_YTD_collection.csv", index=False)
cmp_marq.to_csv(OUT/"compare_2024_2025_YTD_marque.csv", index=False)

# Sanity check console
def months_list(lines):
    return sorted(lines["Mois"].dropna().unique().tolist())
print("✅ OK : comparaisons écrites dans /exports")
print(" - compare_2024_2025_YTD_produit.csv")
print(" - compare_2024_2025_YTD_collection.csv")
print(" - compare_2024_2025_YTD_marque.csv")
print("Mois 2024 présents :", months_list(lines_2024))
print("Mois 2025 présents :", months_list(lines_2025))
