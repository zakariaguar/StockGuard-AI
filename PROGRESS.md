# Suivi de progression — StockGuard AI

## État des phases

| Phase | Description | Statut |
|---|---|---|
| Phase 0 | Vérification environnement, Git/GitHub, `.venv` et PuLP 4.3.1 + HiGHS | Terminée |
| Phase 1 | Architecture, structure des dossiers, configuration socle et documentation technique | Terminée |
| Phase 2 | Base de données MySQL (`stockguard_ai`) et connexion SQLAlchemy / PyMySQL | Terminée |
| Phase 3 | Dataset UCI Online Retail II, nettoyage et importation (**F1**) | À faire |
| Phase 4 | Prévision de la demande ML & évaluation (**F2**) | À faire |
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
