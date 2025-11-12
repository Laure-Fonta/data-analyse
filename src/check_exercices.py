import pandas as pd
from pathlib import Path

BASE = Path(".")
SEP = ","  # mets ";" si besoin

DATA_2023 = BASE/"data"/"2023"
DATA_2024 = BASE/"data"/"2024"
DATA_2025 = BASE/"data"/"2025 YTD"

# Charge uniquement ce qu’il faut pour un contrôle de CA
def load_cmd_vp(folder: Path):
    cmd = pd.read_csv(folder/"commande.csv", sep=SEP, parse_dates=["date"], usecols=["id","date"])
    vp  = pd.read_csv(folder/"venteprod.csv", sep=SEP, usecols=["id","commande","quantite","prixu"])
    return cmd, vp

cmd23, vp23 = load_cmd_vp(DATA_2023)
cmd24, vp24 = load_cmd_vp(DATA_2024)
cmd25, vp25 = load_cmd_vp(DATA_2025)

cmd = pd.concat([cmd23, cmd24, cmd25], ignore_index=True)
vp  = pd.concat([vp23,  vp24,  vp25 ], ignore_index=True)

# Jointure stricte pour récupérer la date sur chaque ligne de vente
lines = vp.merge(cmd, left_on="commande", right_on="id", how="inner", suffixes=("","_cmd"))
lines.rename(columns={"date":"date_commande"}, inplace=True)

# CA ligne
lines["CA"] = lines["quantite"] * lines["prixu"]

# Fenêtres d'exercices
EX2324 = ("2023-09-01", "2024-09-01")  # [inclus, exclus)
EX2425 = ("2024-09-01", "2025-09-01")

def ca_periode(df, p):
    a, b = map(pd.Timestamp, p)
    m = (df["date_commande"]>=a) & (df["date_commande"]<b)
    return float(df.loc[m, "CA"].sum())

ca_2324 = ca_periode(lines, EX2324)
ca_2425 = ca_periode(lines, EX2425)

print(f"✅ CA Exercice 23/24 (topline, sans libellés) : {ca_2324:,.2f}")
print(f"✅ CA Exercice 24/25 (topline, sans libellés) : {ca_2425:,.2f}")

# Contrôle mensuel (utile pour vérifier Sept→Déc + Jan→Août)
lines["mois"] = pd.to_datetime(lines["date_commande"]).dt.to_period("M").astype(str)
m_2324 = lines[(lines["date_commande"]>=pd.Timestamp(EX2324[0])) & (lines["date_commande"]<pd.Timestamp(EX2324[1]))] \
            .groupby("mois", as_index=False)["CA"].sum().sort_values("mois")
m_2425 = lines[(lines["date_commande"]>=pd.Timestamp(EX2425[0])) & (lines["date_commande"]<pd.Timestamp(EX2425[1]))] \
            .groupby("mois", as_index=False)["CA"].sum().sort_values("mois")

m_2324.to_csv("exports/_controle_ex2324_mensuel.csv", index=False)
m_2425.to_csv("exports/_controle_ex2425_mensuel.csv", index=False)
print("Fichiers mensuels de contrôle écrits dans exports/ (_controle_ex*.csv)")

