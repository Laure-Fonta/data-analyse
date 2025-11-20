import pandas as pd
from pathlib import Path

print(">>> Début du script analyse_ventes_2023.py")


def load_year(year: int) -> pd.DataFrame:
    """Charge les données d'une année, fait toutes les jointures et renvoie le détail des ventes enrichies."""
    print(f"\n--- Chargement de l'année {year} ---")

    # Dossier de base selon l'année
    if year == 2025:
        base = Path("data/2025 YTD")
    else:
        base = Path(f"data/{year}")

    # Chargement des fichiers
    commande = pd.read_csv(base / "commande.csv")
    venteprod = pd.read_csv(base / "venteprod.csv")
    produit = pd.read_csv(base / "produit.csv")
    produitdesc = pd.read_csv(base / "produitdesc.csv")
    rubrique = pd.read_csv(base / "rubrique.csv")
    rubriquedesc = pd.read_csv(base / "rubriquedesc.csv")
    ventedeclidisp = pd.read_csv(base / "ventedeclidisp.csv")
    declidisp = pd.read_csv(base / "declidisp.csv")
    declidispdesc = pd.read_csv(base / "declidispdesc.csv")
    declinaisondesc = pd.read_csv(base / "declinaisondesc.csv")

    # Convertir date en datetime
    commande["date"] = pd.to_datetime(commande["date"])

    # 1) Jointure commandes + lignes de ventes
    ventes = venteprod.merge(
        commande[["id", "date"]],
        left_on="commande",
        right_on="id",
        how="left"
    ).rename(columns={"id_x": "id_venteprod", "id_y": "id_commande"})

    # 2) Jointure produit (id, ref, rubrique)
    ventes = ventes.merge(produit, on="ref", how="left")
    ventes = ventes.rename(columns={"id": "id_produit"})

    # 3) Nom du produit
    ventes = ventes.merge(
        produitdesc,
        left_on="id_produit",
        right_on="produit",
        how="left"
    )

    # 4) Arbre marque / collection
    rubrique_full = rubrique.merge(
        rubriquedesc,
        left_on="id",
        right_on="rubrique",
        how="left"
    ).rename(columns={"titre": "nom_rubrique"})

    # Marques = parent = 0
    marques = rubrique_full[rubrique_full["parent"] == 0][["id", "nom_rubrique"]]
    marques = marques.rename(columns={"id": "id_marque", "nom_rubrique": "marque"})

    # Collections = rubriques avec parent = id_marque
    collections = rubrique_full.rename(columns={
        "id": "id_collection",
        "parent": "id_marque",
        "nom_rubrique": "collection"
    }).merge(marques, on="id_marque", how="left")

    # Rattacher ventes à collection + marque
    ventes = ventes.merge(
        collections[["id_collection", "collection", "marque"]],
        left_on="rubrique",
        right_on="id_collection",
        how="left"
    )

    # 5) Déclinaisons : taille / couleur
    decli = (
        ventedeclidisp
        .merge(declidisp, left_on="declidisp", right_on="id", how="left")
        .merge(declinaisondesc, on="declinaison", how="left")
        .merge(declidispdesc, left_on="declidisp", right_on="declidisp", how="left")
    )

    decli["type_lower"] = decli["type_declinaison"].str.lower()

    taille = decli[
        decli["type_lower"].str.contains("taille", na=False)
    ][["venteprod", "val_declinaison"]].rename(columns={"val_declinaison": "taille"})

    couleur = decli[
        decli["type_lower"].str.contains("couleur", na=False)
    ][["venteprod", "val_declinaison"]].rename(columns={"val_declinaison": "couleur"})

    ventes = ventes.merge(
        taille,
        left_on="id_venteprod",
        right_on="venteprod",
        how="left"
    ).drop(columns=["venteprod"], errors="ignore")

    ventes = ventes.merge(
        couleur,
        left_on="id_venteprod",
        right_on="venteprod",
        how="left"
    ).drop(columns=["venteprod"], errors="ignore")

    # 6) Année + mois
    ventes["annee"] = ventes["date"].dt.year
    ventes["mois"] = ventes["date"].dt.month

    # 7) CA par ligne : quantite * prixu
    ventes["CA_ligne"] = ventes["quantite"] * ventes["prixu"]

    print(f"Lignes chargées pour {year} : {len(ventes)}")
    return ventes


# ------ MAIN ------

annees = [2023, 2024, 2025]
ventes_list = []

for an in annees:
    try:
        v = load_year(an)
        ventes_list.append(v)
    except FileNotFoundError as e:
        print(f"⚠️ Problème pour l'année {an} : {e}")

if len(ventes_list) == 0:
    print("⚠️ Aucune année chargée, vérifie que les dossiers data/2023, data/2024 et 'data/2025 YTD' existent.")
else:
    ventes_all = pd.concat(ventes_list, ignore_index=True)

    # Filtre : pour 2025, on ne garde que les mois <= 10 (jusqu'à octobre inclus)
    ventes_all = ventes_all[~((ventes_all["annee"] == 2025) & (ventes_all["mois"] > 10))]

    # Grands totaux par année
    totaux_annee = ventes_all.groupby("annee").agg(
        quantite_totale=("quantite", "sum"),
        CA_total=("CA_ligne", "sum")
    ).reset_index()

    print("\n=== GRANDS TOTAUX PAR ANNÉE (avec 2025 tronquée à octobre) ===")
    print(totaux_annee)

    # ==============================
    # Tableau détaillé par dimensions
    # ==============================
    resultat = ventes_all.groupby(
        ["annee", "mois", "marque", "collection", "Produit", "taille", "couleur"]
    ).agg(
        quantite_totale=("quantite", "sum"),
        CA_total=("CA_ligne", "sum")
    ).reset_index()

    # Fichier global toutes années
    resultat.to_excel("ventes_detail_2023_2025.xlsx", index=False)

    # Fichiers par année
    for an in [2023, 2024, 2025]:
        res_an = resultat[resultat["annee"] == an]
        if not res_an.empty:
            res_an.to_excel(f"ventes_detail_{an}.xlsx", index=False)
            print(f"Fichier ventes_detail_{an}.xlsx créé avec {len(res_an)} lignes.")

print("\n>>> Fin du script.")



