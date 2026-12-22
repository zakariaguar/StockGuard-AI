# StockGuard AI

**StockGuard AI** est une application d'aide à la décision pour la gestion des stocks des commerçants et PME, combinant prévision de la demande par Machine Learning, anticipation des risques (ruptures et surstock), simulation de scénarios et optimisation mathématique des achats sous contrainte budgétaire.

## Phase 9.4 · Interface React et FastAPI

Les [douze pages React](docs/REACT_MIGRATION.md#parcours-react-de-la-phase-94) relient le tableau de bord, F1 à F9, les alertes et les paramètres aux services Python. La [charte Industrial Intelligence](docs/INDUSTRIAL_INTELLIGENCE.md) propose un mode sombre par défaut et un mode clair, en français ou anglais. Les anciennes captures et les guides Streamlit concernent le tag publié `backup/streamlit-pre-react`. Aucun contrôle d'accès utilisateur n'est actif. Garder les serveurs sur 127.0.0.1.

[Installation, lancement et contrats REST](docs/REACT_MIGRATION.md)

## Architecture et pile technique

- **Interface** : React, TypeScript, Vite, Tailwind CSS, shadcn/ui, Lucide, ECharts, React Router et TanStack Query
- **Données & ML** : Python 3.15.2, Pandas, NumPy, Scikit-learn, Joblib
- **Optimisation (RO)** : PuLP 4.3.1 & solveur HiGHS (`highspy`)
- **Base de données** : MySQL 8.0, SQLAlchemy & PyMySQL
- **Tests** : Pytest

## Structure du projet

- `frontend/` pour React et `src/api/` pour FastAPI et Pydantic
- `src/` : logique métier modulaire (`application`, `database`, `preprocessing`, `forecasting`, `inventory`, `optimization`, `simulation`, `explainability`, `evaluation`, `utils`)
- `sql/` : scripts SQL idempotents de création de la base `stockguard_ai`, des 12 tables et du magasin de démonstration
- `scripts/` : scripts utilitaires (`setup_local_mysql.py`, `init_db.py`, `download_uci_dataset.py`, `prepare_uci_data.py`)
- `data/` : données locales exclues de Git (`raw/`, `processed/`) et 5 modèles CSV vides (`templates/`)
- `docs/` : documentation technique ([Architecture](docs/ARCHITECTURE.md), [Base de données](docs/DATABASE_DESIGN.md), [Dataset UCI & F1](docs/DATA_UCI_ONLINE_RETAIL_II.md), [Plan d'implémentation](docs/IMPLEMENTATION_PLAN.md), [Positionnement](docs/POSITIONING.md))
- `tests/` : suite de tests automatisés (`pytest`)

## Démarrage sur une installation existante

Depuis la racine, pour la démo de test déjà préparée, ouvrir deux terminaux PowerShell. Dans le premier, lancer l’API.

```powershell
$env:DB_NAME = 'stockguard_ai_test'
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Dans le second, lancer `npm.cmd --prefix frontend run dev` et ouvrir [StockGuard AI](http://127.0.0.1:5173/). Si FastAPI était déjà ouvert avant la mise à jour, le relancer pour charger les nouveaux contrats. Le [guide React](docs/REACT_MIGRATION.md) décrit l’import dans un magasin hors démo, les écritures explicites et les tests Chrome.

## Importer ses fichiers de test

Consulter le [parcours d’import de la phase 9.5](docs/REACT_MIGRATION.md#import-local-séparé-de-la-démo--phase-95). Sur une installation de test existante, `.\.venv\Scripts\python.exe -B -m scripts.prepare_import_store` prépare le magasin local dédié. Recharger ensuite [l’assistant](http://127.0.0.1:5173/data?tab=import) et contrôler la destination **Mon magasin**. La démo UCI reste séparée.

## Première installation uniquement

1. Activer l'environnement virtuel : `.\.venv\Scripts\Activate.ps1`
2. Configurer localement MySQL et `.env` (sans jamais publier `.env`) :
   - soit via `.\.venv\Scripts\python.exe scripts\setup_local_mysql.py` ;
   - soit en copiant `.env.example` vers `.env` et en exécutant les scripts de `sql/`.
3. Initialiser les tables et le magasin de démonstration (idempotent) :
   `.\.venv\Scripts\python.exe scripts\init_db.py`
4. Télécharger et préparer le dataset UCI Online Retail II dans `data/raw/` et `data/processed/` :
   `.\.venv\Scripts\python.exe scripts\prepare_uci_data.py`
5. Lancer les tests locaux :
   `.\.venv\Scripts\python.exe -m pytest -v`
6. Démarrer les deux serveurs selon le [guide local](docs/REACT_MIGRATION.md).

## Suivi

Voir [PROGRESS.md](PROGRESS.md) pour l'avancement détaillé par phase.

## Vérifier F2 sans écrire dans le magasin

Depuis la racine du dépôt, lancer `.\.venv\Scripts\python.exe -m scripts.evaluate_phase4` pour évaluer en mémoire les 35 références du Parquet démo. Les résultats et limites sont dans [PROGRESS.md](PROGRESS.md). POST /api/v1/forecasts avec confirmation enregistre les prévisions. GET /api/v1/forecasts/series relit les exécutions par produit et horizon.

F1 accepte CSV et XLSX. Convertir les anciens fichiers XLS avant import.

Les tests locaux utilisent notamment le client de test FastAPI avec SQLite en mémoire. Les tests MySQL sont désactivés par défaut. Pour les activer, préparer une base **stockguard_ai_test** dédiée avec les permissions locales nécessaires, puis lancer `.\.venv\Scripts\python.exe -m pytest --mysql -v`. Utiliser `-m mysql --mysql` pour les seuls tests d’intégration. Ces tests créent des tables, chargent la démo et manipulent des enregistrements uniquement dans la base de test. Pour les tests de phase 9, préparer la démo F1 puis générer les prévisions F2 sur tout le catalogue dans cette base avant la suite complète. Ne pas y importer de données privées. Ne pas exécuter les scripts SQL manuellement pour préparer cette base, ils ciblent le magasin principal.

## Suivre les stocks et préparer une commande (F3 à F5)

Dans Prévisions, exécuter F2 pour tous les produits du magasin choisi avant de consulter **Ruptures**, **Surstock** et **Réapprovisionnement**. Les anciennes séries FC ne permettent pas de distinguer les scores par horizon. Sans série F2H complète alignée sur la dernière vente, le service signale une prévision indisponible.

Les trois routes proposent les horizons 7, 14 et 30 jours. Dans React, les filtres affinent les graphiques et le tableau exportable. Les indicateurs et la confirmation des alertes couvrent le magasin entier. L’option record_alerts consigne ensemble les résultats F3 à F5 concernés. Il ne passe aucune commande. Vérifier les propositions, les réceptions et les dates avant toute décision.

Pour revoir la démo de test existante sans écrire dans le magasin principal, lancer depuis la racine en PowerShell

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_phase5
```

Pour consulter la même démo via FastAPI, ouvrir un terminal PowerShell dédié puis exécuter

```powershell
$env:DB_NAME = 'stockguard_ai_test'
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Fermer ce terminal après usage. Sur une nouvelle base de test, exécuter d’abord les tests MySQL avec les Parquet locaux, puis générer les prévisions F2 sur cette base. Les règles de calcul et les seuils figurent dans [l’architecture](docs/ARCHITECTURE.md).

## F6 — Optimisation budgétaire

Après F2, utiliser POST /api/v1/optimization. F6 recalcule F5 avec les réglages par défaut sur l’horizon choisi, même sans alertes enregistrées. Les commandes existantes sont prises en compte. Choisir budget et stratégie, régler les coefficients puis lancer HiGHS. Les dates restent celles de F5. Comparer au scénario sans nouvel achat, consulter les références exclues, exporter le CSV et enregistrer le plan si souhaité. L’historique permet de relire les plans du magasin. Aucun ordre réel n’est transmis.

La [note de modélisation](docs/OPTIMIZATION_MODEL.md) explique la formulation entière et présente les 16 mesures. Pour les reproduire sur les 35 références de stockguard_ai_test, avec la démo et les prévisions F2H 30 jours déjà chargées, utiliser les commandes suivantes depuis la racine.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_phase6
.\.venv\Scripts\python.exe -m pytest tests/test_phase6.py --mysql -v
.\.venv\Scripts\python.exe -m pytest --mysql -v
```

Les tests d’intégration nécessitent l’option explicite --mysql et restent cloisonnés sur stockguard_ai_test.

## F7 — Simuler une variation d’activité

La route POST /api/v1/simulation lit les prévisions F2H existantes sans réentraîner le modèle. Utiliser le terminal dédié à la base de test décrit plus haut pour consulter la démo déjà préparée. Sélectionner 30 jours, un budget de 3 500 et la stratégie D. Choisir « Crise combinée », vérifier la portée et les deux options de retard, puis lancer. La référence A est optimisée. B rejoue les décisions de A et signale les plans hors contraintes. C recalcule les achats. Les sensibilités facultatives isolent chaque facteur en remettant les autres variations à zéro.

Exporter le résultat en JSON dans React, demander le CSV via l’API ou enregistrer une simulation pour la consulter dans l’historique. Seule la table simulations reçoit un ajout lors de cette sauvegarde. La [note scientifique F7](docs/SIMULATION_MODEL.md) détaille les conventions et les résultats.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate_phase7
.\.venv\Scripts\python.exe -m pytest tests/test_phase7.py --mysql -v
```

## F8 et F9 — Expliquer et comparer

Dans un terminal PowerShell dédié, utiliser la démo F2H préparée sur la base de test. Le script d’évaluation impose lui-même cette base.

```powershell
$env:DB_NAME = "stockguard_ai_test"
.\.venv\Scripts\python.exe -B -m pytest --mysql -q
.\.venv\Scripts\python.exe -B -m scripts.evaluate_phase8
.\.venv\Scripts\python.exe -B -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Avec POST /api/v1/explainability, choisir 20724, 30 jours, D, 3 500 et l’expérience Budget +10 %. Passer au niveau technique pour lire les preuves. Avec POST /api/v1/comparison, comparer les trois politiques et H, puis choisir Backtesting et deux fenêtres. Prévoir plusieurs minutes pour le réentraînement. Les exports CSV et JSON restent locaux. Aucune commande passée.

Lire [les règles F8](docs/EXPLAINABILITY_MODEL.md) et [le protocole, les résultats et la synthèse jury](docs/STRATEGY_COMPARISON.md). WAPE UCI de 85,01 %. Avantage prospectif conditionnel et aucune amélioration du service historique sur les deux fenêtres comparées aux règles simples.

## Architecture et part de Python

L’[audit des langages](docs/AUDIT_LANGAGES.md) détaille les traitements de FastAPI et React, les mesures avant et après refactorisation avec et sans tests, les limites de l’estimation Linguist et les vérifications scientifiques.
