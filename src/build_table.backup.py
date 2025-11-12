import pandas as pd
import unicodedata
from pathlib import Path

# ---------- Normalisation colonnes & lecture ----------

def _norm_cols(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise les noms de colonnes (minuscules, sans accents, espaces -> underscore)."""
    def norm(s: str) -> str:
        s = s.strip().lower()
        s = ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))
        s = s.replace(' ', '_')
        return s
    df = df.copy()
    df.columns = [norm(c) for c in df.columns]
    return df

def _read_csv(path: Path) -> pd.DataFrame:
    # sep=None + engine='python' => auto-détection ; ou ,
    return pd.read_csv(path, sep=None, engine='python', encoding='utf-8', dtype=str)

def load_year_folder(folder: Path) -> dict:
    """
    Charge les 10 fichiers d'un dossier année (ou YTD) et normalise les colonnes.
    Retourne un dict {'commande': df, 'venteprod': df, 'produit': df, ...}
    """
    names = ['commande','venteprod','ventedeclidisp','declidisp','declidispdesc',
             'declinaisondesc','produit','produitdesc','rubrique','rubriquedesc']
    data = {}
    for n in names:
        f = folder / f"{n}.csv"
        if f.exists():
            df = _read_csv(f)
            data[n] = _norm_cols(df)
        else:
            data[n] = pd.DataFrame()
    return data

# ---------- Helpers conversion ----------

def parse_date_series(s: pd.Series) -> pd.Series:
    # gère 'DD/MM/YYYY', 'YYYY-MM-DD HH:MM:SS', etc.
    # (on ne passe plus infer_datetime_format, devenu inutile)
    return pd.to_datetime(s, errors='coerce', dayfirst=True)

def to_num(x):
    try:
        if pd.isna(x):
            return None
    except Exception:
        pass
    if isinstance(x, str):
        x = x.replace('\u00A0','').replace(' ','').replace(',','.')
    try:
        return float(x)
    except Exception:
        return None

def _pick_col(cols, preferred, aliases=(), fuzzy_keys=()):
    """
    Choisit une colonne dans 'cols' :
    - d'abord un nom exact (preferred)
    - sinon un alias exact (aliases)
    - sinon heuristique fuzzy: colonne contenant *tous* les 'fuzzy_keys'
    Retourne (colname or None).
    """
    s = set(cols)
    if preferred in s:
        return preferred
    for a in aliases:
        if a in s:
            return a
    # fuzzy: ex. keys ('id','comm') match 'idcommande', 'commande_id', etc.
    for c in cols:
        name = c.lower()
        if all(k in name for k in fuzzy_keys):
            return c
    return None

# ---------- Constructions de tables ----------

def build_lines(df_cmd: pd.DataFrame, df_vp: pd.DataFrame) -> pd.DataFrame:
    """
    Construit les lignes de ventes = venteprod x commande
    Colonnes de sortie minimales : id_commande, ref, quantite, prixu, date, montant_ligne
    """
    if df_cmd.empty or df_vp.empty:
        return pd.DataFrame(columns=['id_commande','ref','quantite','prixu','date','montant_ligne'])

    # --- commande : id + date/date_commande
    if 'id' not in df_cmd.columns:
        raise SystemExit("La table 'commande' doit contenir une colonne 'id'.")
    date_col = _pick_col(
        df_cmd.columns,
        preferred='date',
        aliases=('date_commande','datecmd','date_order'),
        fuzzy_keys=('date',)
    )
    if not date_col:
        raise SystemExit("La table 'commande' doit contenir 'date' ou 'date_commande'.")
    df_cmd = df_cmd.copy()
    df_cmd['date'] = parse_date_series(df_cmd[date_col])

    # --- venteprod : id_commande, ref, quantite, prixu (avec variantes)
    df_vp = df_vp.copy()

    idc_col = _pick_col(
        df_vp.columns,
        preferred='id_commande',
        aliases=('id commande','commande_id','idcommande','id_comm','id_cmd','id_order','order_id'),
        fuzzy_keys=('id','comm')
    )
    if not idc_col:
        raise SystemExit("La table 'venteprod' doit contenir l'id de commande (ex: 'id_commande', 'id commande', 'commande_id').")
    if idc_col != 'id_commande':
        df_vp.rename(columns={idc_col:'id_commande'}, inplace=True)

    ref_col = _pick_col(
        df_vp.columns,
        preferred='ref',
        aliases=('reference','code_article','code','ref_produit'),
        fuzzy_keys=('ref',)
    )
    if not ref_col:
        raise SystemExit("La table 'venteprod' doit contenir 'ref' (ou 'reference', 'code_article').")
    if ref_col != 'ref':
        df_vp.rename(columns={ref_col:'ref'}, inplace=True)

    qte_col = _pick_col(
        df_vp.columns,
        preferred='quantite',
        aliases=('qte','qté','quantity','qty'),
        fuzzy_keys=('qt',)
    )
    if not qte_col:
        raise SystemExit("La table 'venteprod' doit contenir 'quantite' (ou 'qte').")
    if qte_col != 'quantite':
        df_vp.rename(columns={qte_col:'quantite'}, inplace=True)

    pu_col = _pick_col(
        df_vp.columns,
        preferred='prixu',
        aliases=('prix_u','prix_unitaire','pu','price','unit_price'),
        fuzzy_keys=('prix',)
    )
    if not pu_col:
        raise SystemExit("La table 'venteprod' doit contenir 'prixu' (ou 'prix_unitaire', 'pu', 'price').")
    if pu_col != 'prixu':
        df_vp.rename(columns={pu_col:'prixu'}, inplace=True)

    df_vp['quantite'] = df_vp['quantite'].apply(to_num).fillna(0).astype(float)
    df_vp['prixu']    = df_vp['prixu'].apply(to_num).fillna(0).astype(float)
    df_vp['montant_ligne'] = df_vp['quantite'] * df_vp['prixu']

    # --- jointure
    out = df_vp.merge(df_cmd[['id','date']], left_on='id_commande', right_on='id', how='left')
    out = out.drop(columns=['id'])
    return out

def attach_product_attrs(lines: pd.DataFrame,
                         df_produit: pd.DataFrame,
                         df_produitdesc: pd.DataFrame,
                         df_rubrique: pd.DataFrame,
                         df_rubriquedesc: pd.DataFrame) -> pd.DataFrame:
    """
    Enrichit les lignes avec Marque / Collection / Produit (best effort).
    Fallback -> 'INCONNU' quand info absente.
    """
    res = lines.copy()

    # Champs cibles
    if 'ref' not in res.columns:
        res['ref'] = 'INCONNU'
    res['marque'] = 'INCONNU'
    res['collection'] = 'INCONNU'
    res['produit_libelle'] = 'INCONNU'
    if 'taille' not in res.columns:   res['taille'] = 'INCONNU'
    if 'couleur' not in res.columns:  res['couleur'] = 'INCONNU'

    # ----- Produit_libelle depuis produitdesc si possible
    if not df_produitdesc.empty and 'ref' in df_produitdesc.columns:
        for col in ['titre','libelle','nom','titre_produit','product_name']:
            if col in df_produitdesc.columns:
                try:
                    tmp = df_produitdesc[['ref', col]].rename(columns={col:'_lib'})
                    res = res.merge(tmp, on='ref', how='left')
                    res['produit_libelle'] = res['_lib'].fillna(res['produit_libelle'])
                    res.drop(columns=['_lib'], inplace=True)
                    break
                except Exception:
                    pass

    # ----- Marque depuis produit (ou rubrique)
    if not df_produit.empty and 'ref' in df_produit.columns:
        for mcol in ['marque','brand']:
            if mcol in df_produit.columns:
                res = res.merge(df_produit[['ref', mcol]].rename(columns={mcol:'_marque'}), on='ref', how='left')
                res['marque'] = res['_marque'].fillna(res['marque'])
                res.drop(columns=['_marque'], inplace=True)
                break

    # ----- Collection depuis produit
    if not df_produit.empty and 'ref' in df_produit.columns:
        for ccol in ['collection','ligne','sous_rubrique']:
            if ccol in df_produit.columns:
                res = res.merge(df_produit[['ref', ccol]].rename(columns={ccol:'_collection'}), on='ref', how='left')
                res['collection'] = res['_collection'].fillna(res['collection'])
                res.drop(columns=['_collection'], inplace=True)
                break

    # ----- Si produit référence une rubrique par id, essayer libellé dans rubriquedesc
    rub_key = None
    for rk in ['id_rubrique','rubrique','idrubrique']:
        if rk in df_produit.columns:
            rub_key = rk
            break
    if rub_key and not df_rubriquedesc.empty and 'id' in df_rubriquedesc.columns:
        lib_col = None
        for c in ['titre','libelle','nom']:
            if c in df_rubriquedesc.columns:
                lib_col = c; break
        if lib_col:
            try:
                tmp = df_produit[['ref', rub_key]].merge(
                    df_rubriquedesc[['id', lib_col]], left_on=rub_key, right_on='id', how='left'
                ).rename(columns={lib_col:'_rub_lib'}).drop(columns=['id'])
                res = res.merge(tmp[['ref','_rub_lib']], on='ref', how='left')
                # si collection toujours INCONNU, mettre libellé rubrique
                res['collection'] = res['collection'].where(res['collection']!='INCONNU', res['_rub_lib'])
                res.drop(columns=['_rub_lib'], inplace=True)
            except Exception:
                pass

    # Nettoyage final
    for col in ['marque','collection','produit_libelle','taille','couleur']:
        if col not in res.columns:
            res[col] = 'INCONNU'
        res[col] = res[col].fillna('INCONNU').astype(str)

    return res
