# Analyse System Pay — Exercice comptable 2024–2025

Ce dépôt contient un notebook Jupyter pour analyser les transactions **System Pay** et produire :
- un **récap mensuel** (encaissements, remboursements, nombre de transactions),
- un **contrôle des mois manquants**,
- un **récap exercice** du **01/09/2024 au 31/08/2025**,
- un **export Excel** multi-onglets.

> ⚠️ **Confidentialité** : **ne versionnez pas** vos CSV System Pay (les fichiers sources contiennent des données sensibles). Ils sont ignorés par défaut via `.gitignore`.

---

## 🚀 Setup rapide

### 1) Créer/activer l’environnement virtuel (macOS)
```bash
cd ~/Documents/data-analyse/systempay_analyse
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt  # ou: pip install jupyter pandas numpy matplotlib
```

### 2) Lancer Jupyter Notebook
```bash
jupyter notebook
```
Ouvrir `Analyse_System_Pay_EX_Comptable.ipynb` et exécuter les cellules dans l’ordre.

### 3) Placer les fichiers CSV (non versionnés)
Placer vos exports System Pay dans le dossier du projet (même niveau que le notebook), par exemple :
- `Listing_transactions_remisees 2024.csv`
- `Listing_transactions_remisees 2025 YTD.csv`

> Les noms peuvent être adaptés dans les cellules de lecture (`pd.read_csv(...)`).

---

## 📊 Sorties attendues

- **`recap_mensuel`** : totaux par `(annee, mois)` : `total_paiement`, `total_rembourse`, `nb_transactions`  
- **`controle_mois`** : liste des mois **manquants ou vides** selon la période couverte par vos données  
- **`recap_exercice`** : synthèse sur l’intervalle **01/09/2024 → 31/08/2025**  
- **Export Excel** : `recap_systempay_2024_2025.xlsx` (onglets `Mensuel`, `Exercice_2024_2025`, `Controle_mois`)

---

## 🧱 Structure recommandée du projet

```
systempay_analyse/
├─ venv/                            # environnement virtuel (non versionné)
├─ Analyse_System_Pay_EX_Comptable.ipynb
├─ requirements.txt
├─ .gitignore
├─ recap_systempay_2024_2025.xlsx   # export généré par le notebook
└─ Listing_transactions_remisees 2024.csv      # (ignoré par git)
└─ Listing_transactions_remisees 2025 YTD.csv  # (ignoré par git)
```

---

## 🧪 Commandes utiles (Terminal)

### Vérifier que Jupyter utilise le bon Python
Dans une cellule du notebook :
```python
import sys; print(sys.executable)
```
Doit pointer vers `.../systempay_analyse/venv/bin/python`.

### Export Excel (exemple de cellule)
```python
nom_fichier_excel = "recap_systempay_2024_2025.xlsx"
with pd.ExcelWriter(nom_fichier_excel) as writer:
    recap_mensuel.to_excel(writer, sheet_name="Mensuel", index=False)
    recap_exercice.to_excel(writer, sheet_name="Exercice_2024_2025", index=False)
    controle_mois.to_excel(writer, sheet_name="Controle_mois", index=False)
print(f"✅ Fichier Excel créé : {nom_fichier_excel}")
```

---

## 🌳 Git — init, commit & push

> ⚠️ Assurez-vous de **ne pas ajouter** vos CSV (ils sont ignorés).

### 1) Initialiser le dépôt
```bash
cd ~/Documents/data-analyse/systempay_analyse
git init
git branch -M main
```

### 2) Ajouter les fichiers sûrs
```bash
git add .gitignore requirements.txt Analyse_System_Pay_EX_Comptable.ipynb recap_systempay_2024_2025.xlsx README.md
git commit -m "Initial commit: notebook d'analyse System Pay + README + export"
```

### 3) Créer le repo distant sur GitHub
- Via l’interface GitHub : **New repository** → `systempay_analyse` (ou le nom de votre choix)
- Puis associer le remote :

**Option HTTPS**
```bash
git remote add origin https://github.com/<VOTRE_USERNAME>/systempay_analyse.git
```

**Option SSH**
```bash
git remote add origin git@github.com:<VOTRE_USERNAME>/systempay_analyse.git
```

### 4) Push initial
```bash
git push -u origin main
```

### 5) Mises à jour
```bash
git add Analyse_System_Pay_EX_Comptable.ipynb recap_systempay_2024_2025.xlsx
git commit -m "MAJ analyses et export"
git push
```

---

## 🔒 Bonnes pratiques & confidentialité

- **Ne commitez jamais** vos fichiers CSV System Pay ni tout fichier contenant des données personnelles.
- Si vous avez besoin de stocker des exports, préférez un stockage interne chiffré (drive d’entreprise, coffre-fort, etc.).
- Ce dépôt ne contient **aucune clé API** ni secrets (inutile ici).

---

## 🧷 Dépendances

Voir `requirements.txt`. Si besoin de regénérer :
```bash
source venv/bin/activate
pip freeze > requirements.txt
```

---

## 📎 Notes

- Période de l’exercice : **01/09/2024 → 31/08/2025** (modifiable dans le notebook).
- Les exports System Pay peuvent varier (séparateur `;`, dates au format FR, virgules comme décimales). Le notebook inclut des parsings robustes.
- En cas d’erreur de parsing (NaT), vérifier `dayfirst=True` et les noms de colonnes.
