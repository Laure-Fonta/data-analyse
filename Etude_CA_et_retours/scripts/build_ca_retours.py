#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Construit un tableau par période (2023, 2024, 2025YTD) avec :

ref, marque, collection, produit, couleur, taille, qte_vendue, ca, qte_retour, ca_retour
"""

import argparse
from pathlib import Path

import pandas as pd


pd.set_option("display.max_columns", 200)

# ============================================================
#  ARGUMENTS
# ============================================================

parser = argparse.ArgumentParser()
parser.add_argument(
    "--periode",
    type=str,
    required=True,
    help="Nom du sous-dossier dans data/ : 2023, 2024 ou 2025YTD",
)
args = parser.parse_args()

PERIODE = args.periode

# ============================================================
#  CHEMINS
# ============================================================

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data" / PERIODE
META_DIR = BASE / "data" / "2024"   # catalogue de référence
OUT_DIR = BASE / "outputs"
OUT_DIR.mkdir(exist_ok=True)

print(f"\n=== PÉRIODE : {PERIODE} ===")
print(f"Dossier data : {DATA_DIR}")


def load_csv(path: Path, name: str):
    """Lecture simple d'un CSV avec détection automatique du séparateur."""
    if not path.exists():
        raise FileNotFoundError(f"Fichier manquant pour la période {PERIODE} : {path}")
    print(f"Lecture : {name} → {path}")
    return pd.read_csv(path, dtype=str, sep=None, engine="python")


# ============================================================
#  CHARGEMENT DES FICHIERS DE LA PÉRIODE
# ============================================================

commande = load_csv(DATA_DIR / "commande.csv", "commande")
venteprod = load_csv(DATA_DIR / "venteprod.csv", "venteprod")
etatvp = load_csv(DATA_DIR / "etatventeproduit.csv", "etatventeproduit")
ventedisp = load_csv(DATA_DIR / "ventedeclidisp.csv", "ventedeclidisp")
declidisp = load_csv(DATA_DIR / "declidisp.csv", "declidisp")
declidispdesc = load_csv(DATA_DIR / "declidispdesc.csv", "declidispdesc")

# ============================================================
#  MÉTA PRODUITS (catalogue 2024)
# ============================================================

print("\n=== CHARGEMENT MÉTA PRODUITS (2024) ===")

produit_meta = load_csv(META_DIR / "produit.csv", "produit (meta 2024)")
produitdesc_meta = load_csv(META_DIR / "produitdesc.csv", "produitdesc (meta 2024)")
rubrique_meta = load_csv(META_DIR / "rubrique.csv", "rubrique (meta 2024)")
rubriquedesc_meta = load_csv(META_DIR / "rubriquedesc.csv", "rubriquedesc (meta 2024)")
declinaisondesc_meta = load_csv(META_DIR / "declinaisondesc.csv", "declinaisondesc (meta 2024)")

# --- Normalisation types ---
produit_meta["id"] = produit_meta["id"].astype(str)
produit_meta["ref"] = produit_meta["ref"].astype(str)
produit_meta["rubrique"] = produit_meta["rubrique"].astype(str)

produitdesc_meta["produit"] = produitdesc_meta["produit"].astype(str)

rubrique_meta["id"] = rubrique_meta["id"].astype(str)
rubrique_meta["parent"] = rubrique_meta["parent"].astype(str)

rubriquedesc_meta["rubrique"] = rubriquedesc_meta["rubrique"].astype(str)

# ------------------------------------------------------------
# 1) Lier produit.csv et produitdesc.csv → ref + nom produit
# ------------------------------------------------------------

# produit_meta : id, ref, rubrique
# produitdesc_meta : produit, Produit

prod_full = produit_meta.merge(
    produitdesc_meta.rename(columns={"produit": "id", "Produit": "produit"}),
    on="id",
    how="left",
)

# ------------------------------------------------------------
# 2) Construire marque / collection via rubrique + rubriquedesc
# ------------------------------------------------------------

# dictionnaire id rubrique -> titre
rub_title = dict(
    zip(rubriquedesc_meta["rubrique"], rubriquedesc_meta["titre"])
)
# dictionnaire id rubrique -> parent
rub_parent = dict(
    zip(rubrique_meta["id"], rubrique_meta["parent"])
)


def compute_marque_collection(rub_id: str):
    """À partir d'un id de rubrique, renvoie (marque, collection)."""

    if rub_id is None:
        return None, None

    rub_id = str(rub_id)
    titre_rub = rub_title.get(rub_id)

    parent_id = rub_parent.get(rub_id)
    if parent_id is None:
        # pas de parent connu
        return titre_rub, None

    parent_id = str(parent_id)
    if parent_id in ("0", "", "nan"):
        # niveau racine : la rubrique EST la marque
        return titre_rub, None

    titre_parent = rub_title.get(parent_id)
    if titre_parent is None:
        # parent sans titre → on considère que la rubrique est la marque
        return titre_rub, None

    # parent = marque, rubrique = collection
    return titre_parent, titre_rub


marques = []
collections = []
for _, row in prod_full.iterrows():
    m, c = compute_marque_collection(row["rubrique"])
    marques.append(m)
    collections.append(c)

prod_full["marque"] = marques
prod_full["collection"] = collections

# Table méta par ref
meta_ref = (
    prod_full[["ref", "produit", "marque", "collection"]]
    .drop_duplicates(subset=["ref"])
    .reset_index(drop=True)
)

print("\nExemple meta_ref :")
print(meta_ref.head(5).to_string(index=False))


# ============================================================
#  COULEUR / TAILLE PAR LIGNE venteprod
# ============================================================

print("\n=== CONSTRUCTION COULEUR / TAILLE ===")

# Fichiers :
# ventedeclidisp.csv : venteprod, declidisp
# declidisp.csv      : id, declinaison
# declidispdesc.csv  : declidisp, val_declinaison
# declinaisondesc.csv (meta) : declinaison, type_declinaison

ventedisp["venteprod"] = ventedisp["venteprod"].astype(str)
ventedisp["declidisp"] = ventedisp["declidisp"].astype(str)

declidisp["id"] = declidisp["id"].astype(str)
declidisp["declinaison"] = declidisp["declinaison"].astype(str)

declidispdesc["declidisp"] = declidispdesc["declidisp"].astype(str)
declinaisondesc_meta["declinaison"] = declinaisondesc_meta["declinaison"].astype(str)

# jointure ventedeclidisp + declidisp (pour declinaison)
vd = ventedisp.merge(
    declidisp.rename(columns={"id": "declidisp_id"}),
    left_on="declidisp",
    right_on="declidisp_id",
    how="left",
)

# jointure avec declidispdesc (valeur)
vd = vd.merge(
    declidispdesc[["declidisp", "val_declinaison"]],
    on="declidisp",
    how="left",
)

# jointure avec declinaisondesc (type : Couleurs / Tailles Hauts / Tailles Bas)
vd = vd.merge(
    declinaisondesc_meta[["declinaison", "type_declinaison"]],
    on="declinaison",
    how="left",
)

# agrégation par venteprod
vd["type_declinaison"] = vd["type_declinaison"].fillna("")

mask_couleur = vd["type_declinaison"] == "Couleurs"
mask_taille = vd["type_declinaison"].str.startswith("Tailles", na=False)

couleur_map = (
    vd[mask_couleur]
    .groupby("venteprod")["val_declinaison"]
    .agg(lambda s: ", ".join(sorted(set(s.dropna()))))
    .rename("couleur")
    .reset_index()
)

taille_map = (
    vd[mask_taille]
    .groupby("venteprod")["val_declinaison"]
    .agg(lambda s: ", ".join(sorted(set(s.dropna()))))
    .rename("taille")
    .reset_index()
)

print("Exemple couleur_map :")
print(couleur_map.head(5).to_string(index=False))
print("Exemple taille_map :")
print(taille_map.head(5).to_string(index=False))


# ============================================================
#  VENTES
# ============================================================

print("\n=== CALCUL VENTES ===")

venteprod["id"] = venteprod["id"].astype(str)
venteprod["ref"] = venteprod["ref"].astype(str)

venteprod["quantite"] = pd.to_numeric(venteprod["quantite"], errors="coerce").fillna(0)
venteprod["prixu"] = pd.to_numeric(venteprod["prixu"], errors="coerce").fillna(0)

venteprod["ca_ligne"] = venteprod["quantite"] * venteprod["prixu"]

# join couleur / taille
ventes = venteprod.merge(
    couleur_map, left_on="id", right_on="venteprod", how="left"
).merge(
    taille_map, left_on="id", right_on="venteprod", how="left", suffixes=("", "_taille2")
)

ventes["couleur"] = ventes["couleur"].fillna("N/A")
ventes["taille"] = ventes["taille"].fillna("N/A")

# join meta ref (marque, collection, produit)
ventes = ventes.merge(meta_ref, on="ref", how="left")

# agrégation des ventes
group_cols = ["ref", "marque", "collection", "produit", "couleur", "taille"]

ventes_agg = (
    ventes.groupby(group_cols, dropna=False)
    .agg(
        qte_vendue=("quantite", "sum"),
        ca=("ca_ligne", "sum"),
    )
    .reset_index()
)

print("Aperçu ventes_agg :")
print(ventes_agg.head(5).to_string(index=False))


# ============================================================
#  RETOURS (etat = 3)
# ============================================================

print("\n=== CALCUL RETOURS (etat = 3) ===")

etatvp["venteprod"] = etatvp["venteprod"].astype(str)
etatvp["etat"] = etatvp["etat"].astype(str)

ret = etatvp[etatvp["etat"] == "3"].copy()
print(f"Nb lignes etat=3 dans {PERIODE} : {len(ret)}")

# join avec venteprod pour ref + prixu
ret = ret.merge(
    venteprod[["id", "ref", "prixu"]],
    left_on="venteprod",
    right_on="id",
    how="left",
    suffixes=("", "_vp"),
)

ret["ref"] = ret["ref"].astype(str)
ret["prixu"] = pd.to_numeric(ret["prixu"], errors="coerce").fillna(0)

# quantité retour : on part de quantite_retour, fallback = 1 si <=0 ou NaN
ret["quantite_retour"] = pd.to_numeric(ret["quantite_retour"], errors="coerce")
ret["quantite_retour"] = ret["quantite_retour"].fillna(0)
ret.loc[ret["quantite_retour"] <= 0, "quantite_retour"] = 1

ret["ca_retour"] = ret["quantite_retour"] * ret["prixu"]

# join couleur / taille
ret = ret.merge(
    couleur_map, on="venteprod", how="left"
).merge(
    taille_map, on="venteprod", how="left", suffixes=("", "_taille2")
)

ret["couleur"] = ret["couleur"].fillna("N/A")
ret["taille"] = ret["taille"].fillna("N/A")

# join meta ref
ret = ret.merge(meta_ref, on="ref", how="left")

# agrégation retours
retours_agg = (
    ret.groupby(group_cols, dropna=False)
    .agg(
        qte_retour=("quantite_retour", "sum"),
        ca_retour=("ca_retour", "sum"),
    )
    .reset_index()
)

print("Aperçu retours_agg :")
print(retours_agg.head(5).to_string(index=False))


# ============================================================
#  MERGE FINAL & EXPORT
# ============================================================

print("\n=== MERGE VENTES + RETOURS ===")

final = ventes_agg.merge(retours_agg, on=group_cols, how="left")

final["qte_retour"] = final["qte_retour"].fillna(0)
final["ca_retour"] = final["ca_retour"].fillna(0)

final = final[
    [
        "ref",
        "marque",
        "collection",
        "produit",
        "couleur",
        "taille",
        "qte_vendue",
        "ca",
        "qte_retour",
        "ca_retour",
    ]
]

final = final.sort_values("ca", ascending=False).reset_index(drop=True)

out_path = OUT_DIR / f"ca_retours_{PERIODE}.csv"
final.to_csv(out_path, index=False)

print(f"\n✅ Fichier généré : {out_path}")
print(f"Nb lignes : {len(final)}")
print("Terminé.\n")
