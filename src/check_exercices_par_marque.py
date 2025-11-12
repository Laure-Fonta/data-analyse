import pandas as pd
from pathlib import Path
import numpy as np

BASE = Path(".")
SEP = ","   # mets ";" si besoin

DATA_2023 = BASE/"data"/"2023"
DATA_2024 = BASE/"data"/"2024"
DATA_2025 = BASE/"data"/"2025 YTD"
OUT = BASE/"exports"; OUT.mkdir(exist_ok=True)

EX2324 = ("2023-09-01","2024-09-01")
EX2425 = ("2024-09-01","2025-09-01")
LANG = 1  # pour les libellés, seulement à la fin

def load(folder: Path, name: str, **kw):
    return pd.read_csv(folder/f"{name}.csv", sep=SEP, **kw)

# 1) Charger uniquement le minimum “safe”
# - CA = venteprod.quantite * venteprod.prixu + date via commande
# - Marque = parent(rubrique du produit) sans texte
def load_min(folder: Path):
    cmd  = load(folder, "commande", parse_dates=["date"])[["id","date"]]
    vp   = load(folder, "venteprod", usecols=["id","commande","ref","quantite","prixu"])
    prod = load(folder, "produit",  usecols=["id","ref","rubrique"])
    rub  = load(folder, "rubrique", usecols=["id","parent"])
    return cmd, vp, prod, rub

cmd23, vp23, prod23, rub23 = load_min(DATA_2023)
cmd24, vp24, prod24, rub24 = load_min(DATA_2024)
cmd25, vp25, prod25, rub25 = load_min(DATA_2025)

# Concat des 3 années (pour couvrir les 2 exercices)
cmd  = pd.concat([cmd23, cmd24, cmd25], ignore_index=True)
vp   = pd.concat([vp23,  vp24,  vp25 ], ignore_index=True)
prod = pd.concat([prod23, prod24, prod25], ignore_index=True)
rub  = pd.concat([rub23,  rub24,  rub25 ], ignore_index=True)

# 2) Lignes de vente + date
lines = vp.merge(cmd, left_on="commande", right_on="id", how="inner", suffixes=("","_cmd"))
lines.rename(columns={"date":"date_commande"}, inplace=True)
lines["CA"] = lines["quantite"] * lines["prixu"]

# 3) Rattacher la marque SANS libellés (pas de *_desc ici)
#    produit.ref -> produit.rubrique (collection) -> rubrique.parent (marque_id)
prod_min = prod[["ref","rubrique"]].drop_duplicates("ref")
rub_min  = rub.rename(columns={"id":"rubrique_id","parent":"marque_id"})

lines = (lines
    .merge(prod_min, on="ref", how="left")
    .merge(rub_min, left_on="rubrique", right_on="rubrique_id", how="left")
)

# 4) Fenêtres d’exercice
def mask_period(df, p):
    a, b = map(pd.Timestamp, p)
    return (df["date_commande"]>=a) & (df["date_commande"]<b)

ex2324 = lines.loc[mask_period(lines, EX2324)].copy()
ex2425 = lines.loc[mask_period(lines, EX2425)].copy()

# 5) Agrégats par marque_id
m2324 = ex2324.groupby("marque_id", as_index=False)["CA"].sum().rename(columns={"CA":"CA Ex 23/24"})
m2425 = ex2425.groupby("marque_id", as_index=False)["CA"].sum().rename(columns={"CA":"CA Ex 24/25"})

cmp = m2324.merge(m2425, on="marque_id", how="outer").fillna(0)
cmp["Δ CA"]   = cmp["CA Ex 24/25"] - cmp["CA Ex 23/24"]
cmp["Δ CA %"] = np.where(cmp["CA Ex 23/24"]>0, cmp["Δ CA"]/cmp["CA Ex 23/24"], np.nan)

# 6) Option : ajouter les LIBELLÉS de marque (filtré LANG)
rubd_23 = load(DATA_2023, "rubriquedesc")
rubd_24 = load(DATA_2024, "rubriquedesc")
rubd_25 = load(DATA_2025, "rubriquedesc")
rubd = pd.concat([rubd_23, rubd_24, rubd_25], ignore_index=True)

if "lang" in rubd.columns:
    rubd = rubd[rubd["lang"]==LANG].copy()
rubd = rubd.drop_duplicates(subset=["rubrique"])[["rubrique","titre"]]

# libellé de la marque = titre(rubrique == marque_id)
cmp = cmp.merge(rubd.rename(columns={"rubrique":"marque_id","titre":"Marque"}), on="marque_id", how="left")
cmp = cmp[["Marque","marque_id","CA Ex 23/24","CA Ex 24/25","Δ CA","Δ CA %"]].sort_values("CA Ex 24/25", ascending=False)

# 7) Export
cmp.to_csv(OUT/"compare_exercices_par_marque.csv", index=False)
print("✅ Export :", str(OUT/"compare_exercices_par_marque.csv"))

# 8) (facultatif) par Marque x Collection — toujours sans *_desc pour le calcul
#    On ajoute juste un label de collection à la fin si besoin
coll2324 = ex2324.groupby(["marque_id","rubrique"], as_index=False)["CA"].sum().rename(columns={"CA":"CA Ex 23/24"})
coll2425 = ex2425.groupby(["marque_id","rubrique"], as_index=False)["CA"].sum().rename(columns={"CA":"CA Ex 24/25"})
coll_cmp = coll2324.merge(coll2425, on=["marque_id","rubrique"], how="outer").fillna(0)
coll_cmp["Δ CA"]   = coll_cmp["CA Ex 24/25"] - coll_cmp["CA Ex 23/24"]
coll_cmp["Δ CA %"] = np.where(coll_cmp["CA Ex 23/24"]>0, coll_cmp["Δ CA"]/coll_cmp["CA Ex 23/24"], np.nan)

# Libellés (optionnel)
coll_lbl = rubd.rename(columns={"rubrique":"rubrique","titre":"Collection"})
coll_cmp = (coll_cmp
    .merge(rubd.rename(columns={"rubrique":"marque_id","titre":"Marque"}), on="marque_id", how="left")
    .merge(coll_lbl, on="rubrique", how="left")
    [["Marque","Collection","marque_id","rubrique","CA Ex 23/24","CA Ex 24/25","Δ CA","Δ CA %"]]
    .sort_values(["Marque","CA Ex 24/25"], ascending=[True,False])
)
coll_cmp.to_csv(OUT/"compare_exercices_marque_collection.csv", index=False)
print("✅ Export :", str(OUT/"compare_exercices_marque_collection.csv"))
