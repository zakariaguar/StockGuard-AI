# Suivi de progression — StockGuard AI

## État des phases

| Phase | Description | Statut |
|---|---|---|
| Phase 0 | Vérification environnement, Git/GitHub, `.venv` et PuLP 4.3.1 + HiGHS | Terminée |
| Phase 1 | Architecture, structure des dossiers, configuration socle et documentation technique | Terminée |
| Phase 2 | Base de données MySQL (`stockguard_ai`) et connexion SQLAlchemy / PyMySQL | Terminée |
| Phase 3 | Dataset UCI Online Retail II, nettoyage et importation (**F1**) | Terminée |
| Phase 4 | Prévision de la demande ML & évaluation (**F2**) | Terminée |
| Phase 5 | Ruptures, surstock et réapprovisionnement (**F3, F4, F5**) | À faire |
| Phase 6 | Optimisation budgétaire PuLP / HiGHS (**F6**) | À faire |
| Phase 7 | Simulateur de scénarios (**F7**) | À faire |
| Phase 8 | Explication des décisions et comparaison des stratégies (**F8, F9**) | À faire |
| Phase 9 | Interface Streamlit complète (10 pages) et intégration | À faire |
| Phase 10 | Authentification Argon2, sessions et isolation multi-magasins | À faire |
| Phase 11 | Documentation finale, démonstration et préparation hackathon | À faire |

---

## Journal des décisions techniques

### Phase 0 — Environnement (2026-12-17)
- **Python 3.15.2** et environnement virtuel `.venv` validés.
- **PuLP 4.3.1 + HiGHS (`highspy 1.16.1`)** : PuLP 4.x ne contient pas de solveur par défaut sans extra. HiGHS a été installé et validé en LP et ILP avec `prob.add_variable(...)`, `prob.solve(pulp.HiGHS(msg=False))` et `LpSolveStatus`.

### Phase 1 — Architecture et documentation (2026-12-17)
- Création de l'arborescence complète (`app.py`, `pages/`, `src/*`, `data/*`, `models/`, `scripts/`, `sql/`, `tests/`, `docs/`, `.streamlit/`).
- Ajout de [.env.example](file:///c:/Users/pc/Documents/StockGuard-AI/.env.example), [.streamlit/config.toml](file:///c:/Users/pc/Documents/StockGuard-AI/.streamlit/config.toml), `src/utils/config.py` et `src/utils/i18n.py` (`fr` par défaut, socle `en` prêt).
- Ajustement de [.gitignore](file:///c:/Users/pc/Documents/StockGuard-AI/.gitignore) pour conserver les dossiers vides via `.gitkeep` tout en continuant d'exclure les fichiers de données et modèles entraînés.
- Rédaction de l'architecture ([docs/ARCHITECTURE.md](file:///c:/Users/pc/Documents/StockGuard-AI/docs/ARCHITECTURE.md)), du modèle relationnel à 12 entités ([docs/DATABASE_DESIGN.md](file:///c:/Users/pc/Documents/StockGuard-AI/docs/DATABASE_DESIGN.md)), du plan d'implémentation ([docs/IMPLEMENTATION_PLAN.md](file:///c:/Users/pc/Documents/StockGuard-AI/docs/IMPLEMENTATION_PLAN.md)) et du positionnement ([docs/POSITIONING.md](file:///c:/Users/pc/Documents/StockGuard-AI/docs/POSITIONING.md)).

### Phase 2 — Base de données MySQL et connexion (2026-12-17)
- Création des scripts SQL idempotents dans `sql/` (`01_create_database.sql`, `02_create_tables.sql`, `03_seed_demo_store.sql`).
- Implémentation des 12 modèles ORM SQLAlchemy 2.x (`src/database/models.py`), de la connexion PyMySQL sécurisée par `URL.create` (`src/database/connection.py`) et du dépôt cloisonné par `store_id` (`src/database/repository.py`).
- Correction de `get_database_config` (`src/utils/config.py`) avec `dotenv_values` afin de ne jamais muter `os.environ` lors du chargement d'un `.env` de test.
- Configuration locale via utilisateur dédié `stockguard_user` et `.env` (exclu de Git), création des 12 tables (21 FK, 37 `CHECK`, 35 index) et du magasin démo `DEMO-STORE-01`.
- Validation complète par 13 tests `pytest` (Phases 1 et 2 : connexion réelle, schéma, CRUD, isolation multi-magasins, réexécution idempotente).

### Phase 3 — Dataset UCI Online Retail II & Importation intelligente F1 (2026-12-17)
- Script reproductible de téléchargement ([scripts/download_uci_dataset.py](file:///c:/Users/pc/Documents/StockGuard-AI/scripts/download_uci_dataset.py)) vers `data/raw/` (exclu de Git).
- Pipeline EDA, nettoyage et agrégation ([src/preprocessing/uci_pipeline.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/preprocessing/uci_pipeline.py), [scripts/prepare_uci_data.py](file:///c:/Users/pc/Documents/StockGuard-AI/scripts/prepare_uci_data.py)) : 1 067 371 lignes brutes → 1 003 342 ventes valides (4 726 produits, 529 862 lignes produit-jour), distinction jours ouverts sans vente (604 jours) vs jours fermés (135 jours).
- Sous-ensemble démonstration de 35 produits (19 630 lignes de ventes réelles) + paramètres simulés (`is_demo_generated=True`) générés de façon reproductible et chargés dans `DEMO-STORE-01`.
- Importateur intelligent F1 ([src/preprocessing/importer.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/preprocessing/importer.py), [src/preprocessing/templates.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/preprocessing/templates.py)) : 5 modèles CSV vides dans `data/templates/`, lecture CSV/Excel, validation, détection d'erreurs/doublons, upsert transactionnel isolé par `store_id`.
- Page Streamlit fonctionnelle [pages/01_Importation_des_donnees.py](file:///c:/Users/pc/Documents/StockGuard-AI/pages/01_Importation_des_donnees.py).
- Validation complète par 19 tests `pytest` (Phases 1, 2 et 3).
- **Tests manuels F1 validés dans Streamlit (2026-12-18)** : téléchargement des modèles CSV, chargement du jeu démo UCI, validation et réimportation des produits (`Import #22 enregistré : 0 insertion(s), 3 mise(s) à jour, 0 ligne(s) rejetée(s)`). Vérification MySQL effectuée : aucun doublon sur `TEST-P001`, `TEST-P002`, `TEST-P003`, suppression propre de ces 3 produits fictifs et intégrité confirmée des 35 produits UCI (`19 630` lignes de ventes, `3` fournisseurs, `35` stocks, `7` commandes).

### Phase 4 — Machine Learning & Évaluation F2 (2026-12-18)
- Métriques d'évaluation ([src/evaluation/metrics.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/evaluation/metrics.py)) : `MAE`, `RMSE` et `WAPE` (retourne `None` lorsque la demande réelle cumulée est nulle).
- Ingénierie de variables causales sans fuite ([src/forecasting/features.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/forecasting/features.py)) : variables calendaires/cycliques (`day_of_week`, `month`, `sin`/`cos`), retards (`lag_1`..`lag_28`), moyennes mobiles décalées (`rolling_mean_7/14/28`, `rolling_std_7`), tendance et détection des jours de fermeture récurrents (ex. samedis dans UCI).
- Modèles et sélection chronologique ([src/forecasting/models.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/forecasting/models.py), [src/forecasting/service.py](file:///c:/Users/pc/Documents/StockGuard-AI/src/forecasting/service.py)) : comparaison récursive de `RandomForestRegressor` vs moyenne mobile (7 j) et naïve saisonnière sur fenêtre chronologique hors-échantillon ; sélection honnête par plus faible `RMSE`/`MAE`.
- Résultats réels mesurés sur les 35 produits démo UCI (fenêtre test 30 j) : **19 produits** retenus avec `random_forest`, **15** avec `moving_average` et **1** avec `seasonal_naive`.
- Page Streamlit [pages/02_Prevision_de_la_demande.py](file:///c:/Users/pc/Documents/StockGuard-AI/pages/02_Prevision_de_la_demande.py) avec graphiques Plotly interactifs (historique, test, prévisions 7/14/30 j) et sauvegarde dans MySQL (`forecasts`).
- Validation complète par 24 tests `pytest` (Phases 1 à 4).
