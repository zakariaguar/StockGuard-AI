# StockGuard AI

**StockGuard AI** est une application d'aide à la décision pour la gestion des stocks des commerçants et PME, combinant prévision de la demande par Machine Learning, anticipation des risques (ruptures et surstock), simulation de scénarios et optimisation mathématique des achats sous contrainte budgétaire.

## Architecture et pile technique

- **Interface** : Streamlit & Plotly
- **Données & ML** : Python 3.15.2, Pandas, NumPy, Scikit-learn, Joblib
- **Optimisation (RO)** : PuLP 4.3.1 & solveur HiGHS (`highspy`)
- **Base de données** : MySQL 8.0, SQLAlchemy & PyMySQL
- **Tests** : Pytest

## Structure du projet

- `app.py` et `pages/` : interface utilisateur Streamlit
- `src/` : logique métier modulaire (`database`, `preprocessing`, `forecasting`, `inventory`, `optimization`, `simulation`, `explainability`, `evaluation`, `utils`)
- `pages/` : pages Streamlit (`01_Importation_des_donnees.py` pour F1, `02_Prevision_de_la_demande.py` pour F2)
- `sql/` : scripts SQL idempotents de création de la base `stockguard_ai`, des 12 tables et du magasin de démonstration
- `scripts/` : scripts utilitaires (`setup_local_mysql.py`, `init_db.py`, `download_uci_dataset.py`, `prepare_uci_data.py`)
- `data/` : données locales exclues de Git (`raw/`, `processed/`) et 5 modèles CSV vides (`templates/`)
- `docs/` : documentation technique ([Architecture](docs/ARCHITECTURE.md), [Base de données](docs/DATABASE_DESIGN.md), [Dataset UCI & F1](docs/DATA_UCI_ONLINE_RETAIL_II.md), [Plan d'implémentation](docs/IMPLEMENTATION_PLAN.md), [Positionnement](docs/POSITIONING.md))
- `tests/` : suite de tests automatisés (`pytest`)

## Mise en route locale

1. Activer l'environnement virtuel : `.\.venv\Scripts\Activate.ps1`
2. Configurer localement MySQL et `.env` (sans jamais publier `.env`) :
   - soit via `.\.venv\Scripts\python.exe scripts\setup_local_mysql.py` ;
   - soit en copiant `.env.example` vers `.env` et en exécutant les scripts de `sql/`.
3. Initialiser les tables et le magasin de démonstration (idempotent) :
   `.\.venv\Scripts\python.exe scripts\init_db.py`
4. Télécharger et préparer le dataset UCI Online Retail II dans `data/raw/` et `data/processed/` :
   `.\.venv\Scripts\python.exe scripts\prepare_uci_data.py`
5. Lancer tous les tests :
   `.\.venv\Scripts\python.exe -m pytest -v`
6. Lancer l'application Streamlit :
   `.\.venv\Scripts\python.exe -m streamlit run app.py`

## Suivi

Voir [PROGRESS.md](PROGRESS.md) pour l'avancement détaillé par phase.
