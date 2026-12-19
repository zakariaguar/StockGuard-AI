# Architecture technique — StockGuard AI

## 1. Vue d'ensemble et séparation des responsabilités

StockGuard AI suit une **architecture modulaire en couches** afin de séparer strictement l'interface utilisateur, la logique métier, les calculs scientifiques (Machine Learning et Recherche Opérationnelle) et la persistance MySQL :

1. **Couche Présentation (`app.py`, `pages/`, `.streamlit/`)** :
   - Interface Streamlit multipage en français (extensible vers l'anglais via `src/utils/i18n.py`).
   - Collecte les paramètres utilisateur, déclenche les services métier et affiche les graphiques interactifs Plotly sans contenir de requêtes SQL ni de formules mathématiques complexes.
2. **Couche Domaine & Calculs (`src/`)** :
   - `src/preprocessing/` (**F1**) : validation de schéma, nettoyage, déduplication, gestion des retours/annulations, normalisation des imports CSV/Excel et génération de rapports d'importation.
   - `src/forecasting/` (**F2**) : création de variables temporelles sans fuite de données, entraînement Random Forest et baselines (moyenne mobile, prévision naïve saisonnière), prévision récursive à 7, 14 et 30 jours.
   - `src/inventory/` (**F3, F4, F5**) : projection journalière des stocks, détection des ruptures, calcul du surstock et du capital immobilisé, calcul du point de commande, du stock de sécurité et des recommandations de réapprovisionnement.
   - `src/optimization/` (**F6**) : modélisation MILP avec **PuLP 4.3.1** et résolution via **HiGHS (`highspy`)** selon 4 stratégies budgétaires.
   - `src/simulation/` (**F7**) : recalcul complet de la chaîne (demande ajustée → projection stock → optimisation) pour des scénarios de risque combinables.
   - `src/explainability/` (**F8**) : génération déterministe d'explications textuelles chiffrées à partir des résultats réels des modules précédents (sans LLM).
   - `src/evaluation/` (**F2, F9**) : calcul de MAE, RMSE, WAPE et comparaison des 3 stratégies de gestion sur des périodes hors-échantillon.
   - `src/utils/` : configuration `.env`, chemins normalisés et internationalisation (`i18n`).
3. **Couche Persistance (`src/database/`, `sql/`)** :
   - Modèles SQLAlchemy 2.x et moteur PyMySQL connectés à MySQL 8.0 (`stockguard_ai`).
   - Cloisonnement natif par `store_id` dès la conception.

## 2. Flux de données principal

```mermaid
flowchart LR
    U["Fichiers CSV/Excel & UCI Online Retail II"] --> P["src/preprocessing (F1)"]
    P --> DB[("MySQL 8.0 : stockguard_ai")]
    DB --> F["src/forecasting : ML & Baselines (F2)"]
    F --> DB
    DB --> INV["src/inventory : Ruptures, Surstock, Reappro (F3-F5)"]
    F --> INV
    INV --> OPT["src/optimization : PuLP 4.3.1 + HiGHS (F6)"]
    OPT --> DB
    INV --> SIM["src/simulation (F7)"]
    OPT --> SIM
    OPT --> EXP["src/explainability (F8)"]
    INV --> EXP
    F --> EV["src/evaluation (F2, F9)"]
    OPT --> EV
    DB --> UI["Interface Streamlit (app.py & pages/)"]
    EXP --> UI
    SIM --> UI
    EV --> UI
```

## 3. Matrice de cohérence (Fonctionnalités ↔ Modules ↔ Données ↔ UI)

| Fonctionnalité | Module `src/` | Tables MySQL principales | Page Streamlit dédiée |
|---|---|---|---|
| **F1** Importation intelligente | `src/preprocessing/` | `imports`, `products`, `suppliers`, `sales`, `inventory` | Importation des données |
| **F2** Prévision de la demande | `src/forecasting/`, `src/evaluation/` | `sales`, `forecasts` | Prévision de la demande |
| **F3** Anticipation des ruptures | `src/inventory/` | `inventory`, `forecasts`, `purchase_orders`, `alerts` | Alertes de stock |
| **F4** Détection du surstock | `src/inventory/` | `inventory`, `forecasts`, `products`, `alerts` | Gestion des produits et stocks |
| **F5** Réapprovisionnement | `src/inventory/` | `products`, `suppliers`, `inventory`, `forecasts`, `purchase_orders` | Réapprovisionnement |
| **F6** Optimisation budgétaire | `src/optimization/` | `products`, `suppliers`, `forecasts`, `optimization_results` | Optimisation budgétaire |
| **F7** Simulateur de scénarios | `src/simulation/` | `simulations`, `forecasts`, `inventory`, `optimization_results` | Simulation de scénarios |
| **F8** Explication des décisions | `src/explainability/` | `alerts`, `optimization_results`, `purchase_orders` | Tableau de bord / Optimisation / Réappro |
| **F9** Comparaison des stratégies | `src/evaluation/` | `sales`, `inventory`, `products`, `suppliers` | Comparaison des stratégies |
| Paramètres & Démonstration | `src/utils/`, `src/database/` | `stores`, `users` | Paramètres / Tableau de bord |

## 4. Spécificités techniques validées (Python 3.15.2 & PuLP 4.3.1)

L'environnement technique impose deux conventions strictes pour le module `src/optimization/` :
- **Syntaxe PuLP 4.3.1** : création des variables exclusivement via `prob.add_variable(name, lowBound=..., upBound=..., cat=...)` ; lecture du statut via `LpSolveStatus` (`res.status == pulp.LpSolveStatus.Optimal`).
- **Solveur HiGHS explicite** : `LpSolverDefault` vaut `None` sans CBC. Toujours résoudre via `prob.solve(pulp.HiGHS(msg=False))` (ou `prob.setSolver(...)`).
- **Tolérance numérique entière** : convertir les quantités entières optimales avec `int(round(val))` après vérification explicite de l'écart à l'entier le plus proche (`abs(val - round(val)) <= 1e-6`).

## 5. Règles méthodologiques transverses

- **Séparation temporelle stricte** : aucun mélange aléatoire train/test ; les variables retardées et moyennes mobiles sont calculées uniquement à partir du passé connu.
- **Approximation de la demande** : les ventes historiques ne capturent pas les ventes perdues lors des ruptures passées ; cette limite est documentée dans l'interface et les rapports.
- **Transparence des données** : les paramètres absents du dataset UCI Online Retail II (stocks initiaux, coûts d'achat, délais fournisseurs) générés pour le mode démonstration sont explicitement marqués comme simulés (`is_demo` / `source_type`).

## 6. Protocole F2 et persistance

Le service charge les ventes et le catalogue du magasin en filtrant les deux identifiants de magasin. La dernière date de transaction du magasin ancre toutes les projections. Un produit sans historique est signalé sans insertion. Sous sept observations, le repli utilise la moyenne historique. Sinon, si l’apprentissage contient moins de 28 observations exploitables ou la validation est vide, la moyenne mobile prend le relais sans scores.

Le découpage en jours calendaires précède le filtrage des cibles inconnues. Les retards et moyennes historiques utilisent des observations disponibles. La naïve saisonnière utilise un cycle de 7 moins le nombre de jours fermés par semaine, approximation sensible aux dates manquantes. Pour chaque fenêtre, les trois modèles avancent récursivement selon l’horaire prévu. Seules les observations connues servent aux scores. Les données de test ne déterminent ni les variables passées, ni les jours projetés, ni le choix du modèle. Après sélection sur validation, les candidats sont réajustés sur apprentissage et validation pour le test. Le modèle retenu utilise ensuite tout l’historique pour produire une trajectoire commune à 7, 14 et 30 jours.

La MAE et la RMSE sont exprimées en unités. Le WAPE est la somme des erreurs absolues divisée par la somme des valeurs absolues observées. Il est indéfini si le dénominateur est nul. Un score par horizon porte sur les observations des H premiers jours calendaires. Il reste absent si la fenêtre ne couvre pas H jours ou si aucune cible n’y est connue.

Les identifiants F2H distinguent les nouvelles insertions des anciennes. La transaction ajoute 51 lignes par produit prévu. Les colonnes de scores portent sur le test de chaque horizon, avec WAPE en ratio et NULL si indisponible. Les scores globaux et ceux de validation restent en mémoire. Les anciens enregistrements restent intacts. Les modèles RF sont séparés par magasin et exécution. Aucun changement de schéma.
