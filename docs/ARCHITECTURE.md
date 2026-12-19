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
| **F8** Explication des décisions | `src/explainability/` | `sales`, `forecasts`, `inventory`, `purchase_orders`, `products`, `suppliers` | Explicabilité |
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

## 7. Règles de gestion F3 à F5

### Projection et risque

Le jour 0 est la dernière date de vente du magasin. Les stocks simulés sont réputés mesurés à cette date, indépendamment de leur date technique de chargement. Les autres stocks exigent un comptage de même date. Les références sans inventaire exploitable ou sans prévision complète restent indisponibles. L’identifiant F2H marque le protocole, sans garantie de précision ni détection automatique des réimports historiques à date inchangée. Relancer F2 après réimportation.

Disponible initial = physique − réservé. Les réservations sont fixes. Par jour, solde = disponible précédent + réceptions − demande. Disponible final = max(0, solde). Demande non satisfaite = max(0, −solde), sans report. Les commandes pending et in_transit déjà passées sont comptées une fois par référence et produit à la date prévue, avant les ventes. Les commandes échues sont signalées et exclues. Aucune nouvelle proposition ne figure dans la trajectoire de référence.

Épuisement au premier disponible nul, même si la dernière vente est intégralement servie. Sécurité franchie au premier disponible strictement inférieur au seuil, jour 0 inclus. Critique à 2 jours ou moins, élevé ensuite jusqu’au maximum de 7 jours et du délai produit, faible pour tout autre épuisement ou franchissement, normal sinon. Les bornes 2 et 7 sont modifiables.

### Surstock

Moyenne journalière = demande cumulée / jours calendaires. Couverture = disponible / moyenne. Une moyenne nulle rend la couverture indéfinie. Cible = sécurité + plafond(moyenne × jours de couverture), avec seuil du produit puis du magasin, ou surcharge explicite. Cette extrapolation suppose un rythme stable au-delà de la fenêtre. Excédent = max(0, disponible − cible). Capital immobilisé en excès = excédent × coût d’achat. Valeur totale = physique × coût d’achat. Les valeurs simulées sont sans conversion de devise.

Normal sans excès. Avec excès, risque faible sous 1,25 fois la cible, élevé à partir de 1,25 et critique à partir de 2 ou si la cible est nulle. Multiplicateurs configurables.

### Réapprovisionnement

L est le délai fournisseur propre au produit. Position à délai = disponible + réceptions des L premiers jours. Point de commande = sécurité + plafond(demande cumulée pendant L). Ces repères agrégés sont complétés par la trajectoire datée pour ne pas compenser une rupture par une livraison tardive. Si L atteint ou dépasse l’horizon, aucune quantité n’est proposée.

Une commande en fin de journée t devient utilisable au début de t + L + 1. La première date accessible avec perte ou passage sous sécurité détermine la réception requise. Reculer de L + 1 jours donne la dernière date de commande. La revue couvre 7 jours par défaut, bornée par l’horizon. La cible à réception couvre la sécurité et le maximum des besoins nets cumulés depuis la réception sur cette revue. Soustraire le disponible projeté la veille puis arrondir le besoin positif au supérieur. Appliquer lot minimum, maximum et place libre avant ventes à chaque réception. Si le minimum ne tient pas, signaler le blocage. Le montant minimum fournisseur est à vérifier sur le panier. Une seule proposition est produite par produit, sans allocation budgétaire.

Le seuil WAPE de vigilance est réglable, à 50 % par défaut. L’absence de score déclenche une réserve. Ni les dates ni les niveaux de criticité ne constituent une probabilité.

## 8. Plan d’achat global F6

Dans `src/optimization/`, `preparation.py` fixe les entrées à partir de F3–F5 et du catalogue du magasin. `model.py` calcule les plafonds éligibles et assemble `constraints.py` et `objectives.py`. `solver.py` arbitre en deux passes sous limite commune. `validation.py` rejoue chaque réception avec la projection F3 et vérifie les dépenses en centimes. `metrics.py` compare le plan et la référence sans achat. `service.py` contrôle à nouveau les entrées avant écriture, puis relit les plans par magasin. La page 06 sépare le calcul et la sauvegarde. Voir [formulation et expérience](OPTIMIZATION_MODEL.md).

## 9. Simulation F7

Dans src/simulation, scenario définit les entrées et leurs limites, snapshot capture des objets immuables et transform dérive la nouvelle trajectoire sans modifier la référence. engine appelle F6 pour A et C. comparison réutilise le rejeu F3 et F4 sur les trois plans et contrôle B. sensitivity calcule les variations univariées et recommendations formule les constats mesurés. service est le seul module F7 qui ajoute une ligne en base.

Le paramètre facultatif keep_unorderable de la préparation F6 conserve pour F7 les trajectoires sans fenêtre d’achat. Le comportement F6 par défaut reste inchangé. La durée solve_seconds mesure les appels PuLP et HiGHS. Voir [le protocole](SIMULATION_MODEL.md).

## 10. Explicabilité et comparaison

Dans src/explainability, service relie les clés magasin, produit, date et exécution F2H aux résultats de forecast, stock, recommendation et optimization. Le modèle final F2 expose ses importances en mémoire. counterfactual appelle la transformation F7 ou la contrainte optionnelle d’inclusion de F6. Voir [F8](EXPLAINABILITY_MODEL.md).

Dans src/evaluation, backtesting sépare le passé du rejeu. policies construit les références et les paniers. comparison orchestre les décisions. simulator réemploie les indicateurs F7 et complète les compteurs de rupture. ui partage les contrôles des deux pages. Les seuls résultats conservés sont ceux de la session et les exports. Aucun changement du schéma. Voir [F9](STRATEGY_COMPARISON.md).

## 11. Présentation bilingue

La navigation officielle est déclarée dans app.py via src/ui/navigation.py. Les entrées de pages délèguent les vues à src/ui. Les contrôles, cartes, exports et graphiques y sont partagés. L’ancien point d’entrée de src/inventory/dashboard.py délègue aussi à cette couche. Les règles de calcul restent dans les modules métier.

Le contexte actif est résolu une fois par affichage. Les lectures sont filtrées par magasin. La fabrique SQLAlchemy est mutualisée et les résultats sont limités à la session. Les imports et prévisions invalident les indicateurs mémorisés. Le choix du magasin de développement est local, sans authentification. Les règles de présentation, la portée des paramètres et les captures figurent dans [UI_UX_DESIGN.md](UI_UX_DESIGN.md).
