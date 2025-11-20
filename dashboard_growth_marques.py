import streamlit as st
import pandas as pd
import altair as alt
import numpy as np


st.set_page_config(page_title="Croissance Marques", layout="wide")

@st.cache_data
def load_data():
    # Ton fichier exporté depuis le script Python
    df = pd.read_excel("ventes_detail_2023_2025.xlsx")
    # Construction d'une colonne date
    df["date"] = pd.to_datetime(
        df["annee"].astype(str) + "-" + df["mois"].astype(str) + "-01"
    )
    return df

df = load_data()

st.title("Dashboard – Croissance des marques depuis 2023")

st.markdown(
    """
Ce dashboard te permet de :
- Suivre le **CA et les quantités** par marque et par année
- Visualiser la **croissance mensuelle vs le même mois de l'année précédente (YOY)**
- Analyser l'**impact de ton module de stock automatique** mis en place à partir de **juillet 2024**
"""
)

# Marques focus pour le module de stock
marques_focus_default = [
    "Freya",
    "Elomi",
    "Fantasie",
    "Wacoal",
    "Maillots de bain Freya",
    "Maillots de bain Fantasie",
    "Maillots de bain Elomi",
]

marques_disponibles = sorted(df["marque"].dropna().unique())
marques_focus_init = [m for m in marques_focus_default if m in marques_disponibles]

st.sidebar.header("Filtres")
marques_sel = st.sidebar.multiselect(
    "Marques à afficher",
    options=marques_disponibles,
    default=marques_focus_init if marques_focus_init else marques_disponibles[:5],
)

annees_dispo = sorted(df["annee"].unique())
annees_sel = st.sidebar.multiselect(
    "Années",
    options=annees_dispo,
    default=annees_dispo,
)

# Filtrage
df_filtre = df[
    (df["marque"].isin(marques_sel)) &
    (df["annee"].isin(annees_sel))
]

# =============================
# 1. Vue annuelle CA et quantités
# =============================

st.subheader("CA et Quantités par année")

annuel = df_filtre.groupby(["annee", "marque"], as_index=False).agg(
    CA_total=("CA_total", "sum"),
    quantite_totale=("quantite_totale", "sum"),
)

col1, col2 = st.columns(2)

with col1:
    st.markdown("**Évolution du CA annuel**")
    chart_ca = (
        alt.Chart(annuel)
        .mark_line(point=True)
        .encode(
            x="annee:O",
            y=alt.Y("CA_total:Q", title="CA total"),
            color="marque:N",
            tooltip=["annee", "marque", "CA_total"],
        )
        .properties(height=350)
    )
    st.altair_chart(chart_ca, use_container_width=True)

with col2:
    st.markdown("**Évolution des quantités annuelles**")
    chart_q = (
        alt.Chart(annuel)
        .mark_line(point=True)
        .encode(
            x="annee:O",
            y=alt.Y("quantite_totale:Q", title="Quantités"),
            color="marque:N",
            tooltip=["annee", "marque", "quantite_totale"],
        )
        .properties(height=350)
    )
    st.altair_chart(chart_q, use_container_width=True)

# =============================
# 2. Croissance mensuelle YOY (vs même mois année précédente)
# =============================

st.subheader("Croissance mensuelle (YOY) – vs même mois de l'année précédente")

# Agrégation mensuelle
mensuel = df.groupby(["marque", "annee", "mois"], as_index=False).agg(
    CA_total=("CA_total", "sum")
)
mensuel["date"] = pd.to_datetime(
    mensuel["annee"].astype(str) + "-" + mensuel["mois"].astype(str) + "-01"
)

# Calcul YOY par marque & mois (CA mois N / CA mois N-1 même mois - 1)
mensuel = mensuel.sort_values(["marque", "mois", "annee"])
mensuel["taux_croissance_yoy"] = (
    mensuel.groupby(["marque", "mois"])["CA_total"].pct_change() * 100
)

# Filtre sur marques sélectionnées
mensuel_focus = mensuel[mensuel["marque"].isin(marques_sel)]

st.markdown(
    "Cette courbe montre le **taux de croissance du CA (%)** par marque, pour chaque mois, "
    "par rapport au **même mois de l'année précédente**. "
    "La ligne verticale marque **juillet 2024** (mise en place du module de stock)."
)

base_yoy = alt.Chart(mensuel_focus).encode(
    x="date:T",
    y=alt.Y("taux_croissance_yoy:Q", title="Croissance YOY (%)"),
    color="marque:N",
    tooltip=["marque", "annee", "mois", "CA_total", "taux_croissance_yoy"],
)

courbe_yoy = base_yoy.mark_line(point=True).properties(height=400)

# Ligne horizontale 0 %
ligne_zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4]).encode(
    y="y:Q"
)

# Ligne verticale juillet 2024
juillet_line = alt.Chart(
    pd.DataFrame({"date": [pd.to_datetime("2024-07-01")]})
).mark_rule(strokeDash=[4, 4]).encode(x="date:T")

st.altair_chart(courbe_yoy + ligne_zero + juillet_line, use_container_width=True)

# =============================
# 3. Analyse AVANT / APRES module stock
# =============================

st.subheader("Analyse Avant / Après module de stock (juillet 2024)")

# Définition des périodes
date_switch = pd.to_datetime("2024-07-01")

mensuel_focus = mensuel_focus.assign(
    periode=lambda d: np.where(d["date"] < date_switch, "Avant module", "Après module")
)


# Moyenne mensuelle de CA par marque & période
uplift = (
    mensuel_focus.groupby(["marque", "periode"], as_index=False)["CA_total"]
    .mean()
    .rename(columns={"CA_total": "CA_moyen_mensuel"})
)

# Pivot pour avoir Avant / Après sur la même ligne
uplift_pivot = uplift.pivot(index="marque", columns="periode", values="CA_moyen_mensuel").reset_index()
if "Avant module" in uplift_pivot.columns and "Après module" in uplift_pivot.columns:
    uplift_pivot["Uplift_%"] = (
        (uplift_pivot["Après module"] - uplift_pivot["Avant module"])
        / uplift_pivot["Avant module"]
        * 100
    )
else:
    uplift_pivot["Uplift_%"] = np.nan


st.markdown("**Tableau de synthèse – CA moyen mensuel avant/après + uplift estimé :**")
st.dataframe(uplift_pivot, use_container_width=True)

# Bar chart d'uplift
uplift_chart_data = uplift_pivot.dropna(subset=["Uplift_%"])

if not uplift_chart_data.empty:
    chart_uplift = (
        alt.Chart(uplift_chart_data)
        .mark_bar()
        .encode(
            x=alt.X("marque:N", sort="-y"),
            y=alt.Y("Uplift_%:Q", title="Uplift CA moyen mensuel (%)"),
            tooltip=["marque", "Avant module", "Après module", "Uplift_%"],
        )
        .properties(height=400)
    )
    st.markdown("**Uplift moyen post-module par marque (CA moyen mensuel)**")
    st.altair_chart(chart_uplift, use_container_width=True)
else:
    st.info("Pas assez de données pour calculer l'uplift avant/après.")

st.markdown(
    """
ℹ️ Pour aller plus loin sur :
- **% de réduction des ruptures**
- **taux de conversion disponibilité**

il faudra connecter une source de données complémentaire :
- logs de ruptures / niveaux de stock
- commandes annulées pour indisponibilité
- sessions / visites par marque.

On pourra ensuite étendre ce dashboard avec un onglet dédié “Disponibilité & ruptures”.
"""
)
