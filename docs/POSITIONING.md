# Positionnement marché et différenciation — StockGuard AI

## 1. Problématique des TPE / PME et commerçants

Les petits commerçants et PME disposent souvent soit d'outils trop simples (tableurs manuels), soit d'ERP complexes coûteux. Ils subissent simultanément :
- des **ruptures de stock** sur les articles à forte rotation (perte de ventes et de clients) ;
- un **surstock** sur les références lentes (immobilisation de trésorerie et risque d'obsolescence) ;
- une **contrainte budgétaire stricte** qui empêche de commander tout ce qui est théoriquement recommandé.

## 2. Comparaison avec les familles de solutions existantes

| Critère | Tableurs (Excel / Sheets) | ERP PME classiques (ex. Odoo, Dolibarr) | Suites Supply Chain d'entreprise | **StockGuard AI (cible PME)** |
|---|---|---|---|---|
| **Coût et déploiement** | Faible, immédiat | Moyen à élevé (paramétrage lourd) | Élevé (licences et intégration) | **Gratuit / local, léger (Python + MySQL)** |
| **Prévision ML évaluée** | Rare ou formules basiques | Souvent absente ou règles fixes | Avancée mais opaque | **Random Forest comparé aux baselines (MAE/RMSE/WAPE)** |
| **Optimisation sous budget** | Manuelle (tâtonnement) | Réapprovisionnement produit par produit | Disponible dans certains modules | **MILP multi-produits PuLP/HiGHS avec 4 stratégies** |
| **Simulation de scénarios** | Complexe à maintenir | Limitée | Oui (coûteuse) | **Recalcul complet et interactif (demande, délais, budget)** |
| **Transparence des décisions** | Dépend de l'auteur | Faible sur le calcul global | Souvent boîte noire | **Explications déterministes chiffrées par produit** |

## 3. Valeur apportée et limites assumées

- **Valeur apportée** : réunir dans une interface unique et accessible aux petits commerçants la prévision statistique/ML, l'optimisation mathématique sous contrainte de trésorerie, la simulation de scénarios et la comparaison quantitative contre les méthodes manuelles ou classiques.
- **Prudence scientifique** : ces concepts (prévision, recherche opérationnelle, simulation) existent déjà dans l'industrie et les logiciels spécialisés. La différenciation de StockGuard AI repose sur leur **intégration cohérente, explicable, vérifiable et accessible sans ERP lourd** pour les TPE/PME.
