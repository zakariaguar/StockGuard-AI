# Conception de la base de données MySQL (`stockguard_ai`)

> **Statut Phase 2 :** Schéma créé et validé sur MySQL Server 8.0.46 (`stockguard_ai`) avec 12 tables, 21 clés étrangères, 37 contraintes `CHECK`, 35 index, scripts SQL idempotents (`sql/`), modèles ORM SQLAlchemy 2.x (`src/database/models.py`) et magasin de démonstration (`DEMO-STORE-01`).

## 1. Principes de modélisation

- **SGBD cible** : MySQL Server 8.0.46 (`InnoDB`, encodage `utf8mb4_unicode_ci`).
- **Isolation multi-magasins dès le départ** : toutes les tables opérationnelles portent une clé étrangère `store_id` référençant `stores(id)`. En phase initiale (avant la Phase 10 d'authentification), un magasin de démonstration unique (`is_demo = TRUE`) est utilisé par défaut.
- **Traçabilité des données réelles vs simulées** : les tables `products`, `inventory`, `suppliers` et `simulations` distinguent les données importées des paramètres générés pour le mode démonstration.

## 2. Inventaire des 12 entités

| # | Table | Rôle principal | Clés étrangères principales |
|---|---|---|---|
| 1 | `users` | Comptes utilisateurs (hachage Argon2 en Phase 10) | `default_store_id -> stores.id` |
| 2 | `stores` | Magasins / points de vente (isolation logique) | `owner_user_id -> users.id` (nullable en phase démo) |
| 3 | `suppliers` | Fournisseurs, délais de livraison (`lead_time_days`), minimum de commande | `store_id -> stores.id` |
| 4 | `products` | Catalogue SKU : prix de vente, coût d'achat, priorité, stock de sécurité, seuil max | `store_id -> stores.id`, `supplier_id -> suppliers.id` |
| 5 | `sales` | Ventes journalières agrégées (ou transactions nettoyées) par produit et date | `store_id -> stores.id`, `product_id -> products.id`, `import_id -> imports.id` |
| 6 | `inventory` | État des stocks disponibles, réservés et date de dernière mise à jour | `store_id -> stores.id`, `product_id -> products.id` |
| 7 | `forecasts` | Prévisions à J+7, J+14, J+30, modèle retenu et métriques (MAE, RMSE, WAPE) | `store_id -> stores.id`, `product_id -> products.id` |
| 8 | `purchase_orders` | Commandes en cours et recommandées, quantités et dates de livraison estimées | `store_id -> stores.id`, `product_id -> products.id`, `supplier_id -> suppliers.id` |
| 9 | `alerts` | Alertes automatiques (rupture imminente, surstock) avec niveau d'urgence et explication | `store_id -> stores.id`, `product_id -> products.id` |
| 10 | `simulations` | Scénarios simulés (variations de demande, retard fournisseur, budget, coût) et résultats | `store_id -> stores.id` |
| 11 | `optimization_results` | Résultats des exécutions PuLP/HiGHS (stratégie, budget alloué/restant, statut, justifications) | `store_id -> stores.id`, `product_id -> products.id` |
| 12 | `imports` | Historique et rapport qualité des fichiers CSV/Excel importés | `store_id -> stores.id`, `uploaded_by -> users.id` |

## 3. Contraintes d'intégrité et indexation prévues

### Contraintes d'intégrité (`CHECK` / `UNIQUE`)
- `users.email` : `UNIQUE NOT NULL`.
- `(store_id, sku)` sur `products` : `UNIQUE` (un même SKU ne peut pas être dupliqué dans un même magasin).
- `(store_id, product_id, sale_date)` sur `sales` : `UNIQUE` lors de l'agrégation journalière par produit.
- `(store_id, product_id)` sur `inventory` : `UNIQUE` (un enregistrement de stock courant par produit et par magasin).
- Contraintes de positivité : `unit_price >= 0`, `purchase_cost >= 0`, `lead_time_days >= 0`, `quantity_on_hand >= 0`, `safety_stock >= 0`, `budget >= 0`.
- Règle d'intégrité des prévisions : `horizon_days IN (7, 14, 30)` et `predicted_qty >= 0`.

### Index pertinents
- Index composites systématiques `(store_id, product_id)` sur `sales`, `inventory`, `forecasts`, `purchase_orders`, `alerts`, `optimization_results`.
- Index temporels : `(store_id, sale_date)` sur `sales` ; `(store_id, forecast_date, horizon_days)` sur `forecasts` ; `(store_id, expected_delivery_date, status)` sur `purchase_orders`.
- Index de filtrage opérationnel : `(store_id, severity, is_resolved)` sur `alerts` ; `(store_id, run_id)` sur `optimization_results`.

## 4. Configuration de connexion (`.env`)

Les identifiants restent strictement locaux dans `.env` (exclu par `.gitignore`). Le modèle [.env.example](file:///c:/Users/pc/Documents/StockGuard-AI/.env.example) expose uniquement la structure attendue :
- `DB_HOST=localhost`
- `DB_PORT=3306`
- `DB_USER=stockguard_user`
- `DB_PASSWORD=` (à renseigner localement par l'utilisateur)
- `DB_NAME=stockguard_ai`

## Phase 5 — journal sans migration

Le service filtre chaque source par store_id. Il retient par produit et horizon la série F2H la plus récente recouvrant la fenêtre et exige toutes les dates de J+1 à J+H. Les anciennes prévisions restent intactes. Le service ne crée ni commande ni mouvement de stock.

Le bouton d’enregistrement ajoute à alerts les types stockout, overstock, replenishment ou data_gap. Le champ explanation contient le détail JSON du calcul avec origine, paramètres, référence de prévision, fiabilité et justification. Le verrou du magasin et la comparaison du contenu des alertes ouvertes rendent la répétition identique sans effet. Une nouvelle analyse différente conserve l’historique. La résolution des anciennes alertes reste manuelle. Les valeurs répétées dans plusieurs types d’alerte ne doivent pas être cumulées.

## Phase 6 — plans F6 sans migration

Chaque sauvegarde insère une ligne par produit analysé dans optimization_results, avec un identifiant F6 unique par exécution. recommended_qty est la quantité retenue après optimisation. expected_margin est la marge totale prévue du produit sur les ventes satisfaites. unmet_demand_qty est la demande perdue sur l’horizon. Les colonnes monétaires sont arrondies à la précision du schéma. Le JSON de explanation conserve le détail avant et après, le besoin F5, les paramètres, l’origine, la série F2H, la fiabilité, les exclusions, le statut et le temps. Le résumé global répété est à lire une seule fois par exécution. La table ne contient pas de copie des séries journalières.

La transaction vérifie l’instantané et le magasin, puis ajoute le plan sans modifier les anciennes lignes ni purchase_orders. Les requêtes de consultation filtrent le magasin et le préfixe F6. Aucun champ de conditionnement n’existe dans le catalogue actuel. Le pas est donc une unité.

## Phase 7 — simulations sans migration

La clé primaire id identifie la simulation et created_at sa création. Les colonnes numériques conservent la variation globale demandée et l’horizon. baseline_metrics_json contient l’état de départ sérialisé, les produits, les engagements actifs, les dates et prévisions et la situation A. simulated_metrics_json conserve la version, le type, les filtres, les paramètres F6, les résultats B et C, les écarts, avertissements, recommandations, sensibilités éventuelles et temps. Les quantités décimales de l’instantané sont conservées comme chaînes exactes.

Les écritures sont des insertions explicites, sans mise à jour des archives ni appel à la sauvegarde F6. Les lectures sont filtrées par store_id et la sauvegarde contrôle l’appartenance des produits. Les données de démonstration restent distinctes de la base principale.
