import pandas as pd
from pathlib import Path
import numpy as np

# --- Chemins ---
BASE = Path(__file__).resolve().parents[1]
DATA_2024 = BASE / "data" / "2024"
DATA_2025 = BASE / "data" / "2025 YTD"
OUT = BASE / "exports"; OUT.mkdir(exist_ok=True)

# --- Paramètres d'import ---
SEP = ","   # mets ";" si tes CSV sont exportés au point-virgule

FILES = [
    "commande.csv", "venteprod.csv", "ventedeclidisp.csv",
    "declidisp.csv", "declidispdesc.csv", "declinaisondesc.csv",
    "produit.csv", "produitdesc.csv", "rubrique.csv", "rubriquedesc.csv"
]

def load_year(path: Path) -> dict:
    r = {}
    for f in FILES:
        r[f.removesuffix(".csv")] = pd.read_csv(path / f, sep=SEP)
    # types utiles
    if "produit" in r: r["produit"]["ref"] = r["produit"]["ref"].astype("string")
    if "venteprod" in r: r["venteprod"]["ref"] = r["venteprod"]["ref"].astype("string")
    if "commande" in r: r["commande"]["date"] = pd.to_datetime(r["commande"]["date"], errors="coerce")
    return r

def enrich_lines(dfs: dict, date_from: str, date_to: str) -> pd.DataFrame:
    cmd, vp, vdd, dd, dnd, ddd, prod, prodd, rub, rubd = (
        dfs["commande"], dfs["venteprod"], dfs["ventedeclidisp"], dfs["declidisp"],
        dfs["declinaisondesc"], dfs["declidispdesc"], dfs["produit"], dfs["produitdesc"],
        dfs["rubrique"], dfs["rubriquedesc"]
    )

    # Filtre période sur commandes
    mask = (cmd["date"] >= pd.Timestamp(date_from)) & (cmd["date"] < pd.Timestamp(date_to))
    cmd_ytd = cmd.loc[mask, ["id","date"]].rename(columns={"date":"date_commande"})

    # ---- Tailles/Couleurs via pivot (comme le script qui marche) ----
    vdd2 = (
        vdd
        .merge(dd.rename(columns={"id":"declidisp_id"}), left_on="declidisp", right_on="declidisp_id", how="left")
        .merge(dnd, on="declinaison", how="left")               # dnd: declinaison, type_declinaison
        .merge(ddd, left_on="declidisp", right_on="declidisp", how="left")  # ddd: declidisp, val_declinaison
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

    # ---- Produit -> libellés + collection + marque ----
    prod_full = (
        prod
        .merge(prodd, left_on="id", right_on="produit", how="left")  # produitdesc: produit, titre (Produit)
        .merge(rub.rename(columns={"id":"rubrique_id","parent":"marque_id"}),
               left_on="rubrique", right_on="rubrique_id", how="left")
    )
    coll_lbl = rubd.rename(columns={"rubrique":"rubrique_id","titre":"Collection"})
    marq_lbl = rubd.rename(columns={"rubrique":"marque_id","titre":"Marque"})
    prod_full = (
        prod_full
        .merge(coll_lbl[["rubrique_id","Collection"]], on="rubrique_id", how="left")
        .merge(marq_lbl[["marque_id","Marque"]], on="marque_id", how="left")
        .rename(columns={"titre":"Produit"})
    )

    # ---- Lignes enrichies sur la période ----
    lines = (
        vp
        .merge(tailles_couleurs, left_on="id", right_on="venteprod", how="left")
        .merge(prod_full[["ref","Produit","Collection","Marque"]], on="ref", how="left")
        .merge(cmd_ytd, left_on="commande", right_on="id", how="inner", suffixes=("","_cmd"))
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
        "Total quantités vendues":"Qté 2024 YTD",
        "Chiffre d'affaires total":"CA 2024 YTD"
    })
    b = df25.rename(columns={
        "Total quantités vendues":"Qté 2025 YTD",
        "Chiffre d'affaires total":"CA 2025 YTD"
    })
    comp = a.merge(b, on=keys, how="outer").fillna(0)
    comp["Δ CA"] = comp["CA 2025 YTD"] - comp["CA 2024 YTD"]
    comp["Δ CA %"] = np.where(comp["CA 2024 YTD"]>0, comp["Δ CA"]/comp["CA 2024 YTD"], np.nan)
    comp["Δ Qté"] = comp["Qté 2025 YTD"] - comp["Qté 2024 YTD"]
    return comp

# --- Fenêtres YTD alignées (jusqu'au 05 inclus, 06 exclus) ---
DATE_FROM_2025, DATE_TO_2025 = "2025-01-01", "2025-11-06"
DATE_FROM_2024, DATE_TO_2024 = "2024-01-01", "2024-11-06"

print("📂 Chargement 2024 / 2025…")
dfs_2024 = load_year(DATA_2024)
dfs_2025 = load_year(DATA_2025)

print("🔧 Enrichissement (YTD aligné)…")
lines_2024 = enrich_lines(dfs_2024, DATE_FROM_2024, DATE_TO_2024)
lines_2025 = enrich_lines(dfs_2025, DATE_FROM_2025, DATE_TO_2025)

dims_prod = ["Marque","Collection","Produit","ref","Taille","Couleur"]
dims_coll = ["Marque","Collection"]
dims_marq = ["Marque"]

agg24_prod = aggregate(lines_2024, dims_prod)
agg25_prod = aggregate(lines_2025, dims_prod)

agg24_coll = aggregate(lines_2024, dims_coll)
agg25_coll = aggregate(lines_2025, dims_coll)

agg24_marq = aggregate(lines_2024, dims_marq)
agg25_marq = aggregate(lines_2025, dims_marq)

cmp_prod = compare(agg24_prod, agg25_prod, keys=dims_prod).sort_values("CA 2025 YTD", ascending=False)
cmp_coll = compare(agg24_coll, agg25_coll, keys=dims_coll).sort_values("CA 2025 YTD", ascending=False)
cmp_marq = compare(agg24_marq, agg25_marq, keys=dims_marq).sort_values("CA 2025 YTD", ascending=False)

cmp_prod.rename(columns={"ref":"Code article"}, inplace=True)

cmp_prod.to_csv(OUT/"compare_2024_2025_YTD_produit.csv", index=False)
cmp_coll.to_csv(OUT/"compare_2024_2025_YTD_collection.csv", index=False)
cmp_marq.to_csv(OUT/"compare_2024_2025_YTD_marque.csv", index=False)

def months(ls): return sorted(ls["Mois"].dropna().unique().tolist())
print("✅ OK : exports/compare_2024_2025_YTD_*")
print("Mois 2024 présents :", months(lines_2024))
print("Mois 2025 présents :", months(lines_2025))
