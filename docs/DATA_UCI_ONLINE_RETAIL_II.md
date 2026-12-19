# Documentation du dataset — UCI Online Retail II & Importation F1

## 1. Source et licence

- **Dataset** : Online Retail II (Daqing Chen, University of East London)
- **URL officielle** : https://archive.ics.uci.edu/dataset/502/online+retail+ii
- **Licence** : Creative Commons Attribution 4.0 International (**CC BY 4.0**)
- **Téléchargement reproductible** : [scripts/download_uci_dataset.py](file:///c:/Users/pc/Documents/StockGuard-AI/scripts/download_uci_dataset.py) enregistre `online_retail_II.xlsx` (43,51 Mo, SHA-256 `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`) dans `data/raw/` (exclu de Git).

## 2. Colonnes originales

| Colonne | Type Pandas brut | Description |
|---|---|---|
| `Invoice` | `object` | Numéro de facture (préfixe `C` = annulation / avoir) |
| `StockCode` | `object` | Code SKU produit (ou code technique `POST`, `DOT`, `M`, etc.) |
| `Description` | `object` | Libellé du produit (4 382 valeurs manquantes) |
| `Quantity` | `int64` | Quantité commandée (négative pour retours/annulations/ajustements) |
| `InvoiceDate` | `datetime64[us]` | Date et heure de la transaction (`2009-12-01` à `2011-12-09`) |
| `Price` | `float64` | Prix unitaire en livres sterling (£) |
| `Customer ID` | `float64` | Identifiant client (243 007 valeurs manquantes — conservées pour les ventes SKU) |
| `Country` | `str` | Pays du client |

## 3. Statistiques exploratoires et pipeline de nettoyage

Pipeline implémenté dans [src/preprocessing/uci_pipeline.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/preprocessing/uci_pipeline.py) et exécuté par [scripts/prepare_uci_data.py](file:///c:/Users/pc/Documents/StockGuard-AI/scripts/prepare_uci_data.py) :

- **Volume brut** : **1 067 371** lignes (`Year 2009-2010` : 525 461 ; `Year 2010-2011` : 541 910), **5 131** codes normalisés, **53 628** factures.
- **Chevauchement entre les deux feuilles** : la période du 1er au 9 décembre 2010 apparaît dans les deux feuilles (**22 202** doublons inter-feuilles supprimés en priorité).
- **Doublons exacts intra-feuille** : **12 133** lignes exactes dupliquées supprimées (en conservant la première occurrence).
- **Séparation annulations & retours** : **22 497** lignes mises de côté (`19 104` factures `C...` + `3 393` lignes à quantité `<= 0` sans préfixe `C`).
- **Prix invalides et codes non-marchands** : **2 626** lignes à prix `<= 0` et **4 571** lignes de frais/ajustements (`POST`, `DOT`, `M`, `BANK CHARGES`, `AMAZONFEE`, etc.) filtrées.
- **Descriptions manquantes** : **3 914** imputées à partir du libellé le plus fréquent du même `StockCode` (`0` supprimée).
- **Ventes valides finales** : **1 003 342** lignes sur **4 726** produits distincts (`2009-12-01` à `2011-12-09`).
- **Agrégation journalière & calendrier** : **529 862** lignes produit-jour sur **604** jours d'activité du magasin (pour **739** jours calendaires, soit **135** jours sans aucune transaction, ouverture inconnue). `build_product_daily_series` distingue explicitement `zero_sale_open_day` (`0`) de `store_closed_no_data` (`NaN`).

## 4. Mode démonstration et limites méthodologiques

- **Sous-ensemble démonstration** : **35** produits sélectionnés (`min_active_days >= 120`, **19 630** lignes de ventes journalières réelles).
- **Paramètres simulés (identifiés par `is_demo_generated = True`)** : le dataset UCI ne contient ni stocks initiaux, ni coûts d'achat, ni délais fournisseurs, ni stocks de sécurité, ni priorités, ni commandes en cours. Ces paramètres sont générés de façon reproductible (`seed=42`) pour le magasin `DEMO-STORE-01` et ne doivent jamais être présentés comme des données UCI réelles.
- **Approximation de la demande** : les ventes historiques ne reflètent que la demande *satisfaite* ; en cas de rupture de stock passée, les ventes enregistrées sous-estiment la demande réelle (demande censurée).

## 5. Calendrier et limites de l’évaluation F2

Sur 739 jours, 604 comportent une activité et 135 ne comportent aucune transaction. Le samedi est supposé fermé pour les projections démo. Le 5 décembre 2009 fait exception avec 431 unités vendues pour 15 références, conservées dans l’historique. Les 31 dates sans activité hors samedi restent inconnues. L’absence de transaction ne prouve pas une fermeture.

À partir de la première observation du produit, une date active du magasin sans vente de ce produit donne zéro. Une fermeture présumée et une date inconnue ont des statuts distincts, sans cible historique. Une ouverture exceptionnelle observée prévaut sur l’horaire. En évaluation, l’horaire prévu reste fixé avant la fenêtre et les ventes exceptionnelles sont comparées à la prévision de zéro. Les dates inconnues ne changent pas le déroulement récursif de la fenêtre.

Les ventes UCI mesurent la demande satisfaite et peuvent sous-estimer la demande lors de ruptures. Les 35 références ont été choisies pour leur activité sur l’historique complet, ce qui favorise des produits réguliers. La comparaison entre modèles concerne ce sous-ensemble de démonstration uniquement. Les produits mélangent des attributs UCI et des paramètres simulés. Les fiches produits, stocks et fournisseurs simulés portent `is_demo_generated=True`. Les commandes portent `source=demo_generated`.
