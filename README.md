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
- `sql/` : scripts SQL de création du schéma (Phase 2)
- `scripts/` : scripts utilitaires (téléchargement et préparation du dataset UCI Online Retail II)
- `data/` : données locales exclues de Git (`raw/`, `processed/`) et modèles CSV (`templates/`)
- `docs/` : documentation technique ([Architecture](docs/ARCHITECTURE.md), [Base de données](docs/DATABASE_DESIGN.md), [Plan d'implémentation](docs/IMPLEMENTATION_PLAN.md), [Positionnement](docs/POSITIONING.md))
- `tests/` : suite de tests automatisés (`pytest`)

## Mise en route locale (environnement préparé)

1. Activer l'environnement virtuel : `.\.venv\Scripts\Activate.ps1`
2. Copier `.env.example` vers `.env` et renseigner localement vos identifiants MySQL (lors de la Phase 2).
3. Lancer les tests : `.\.venv\Scripts\python.exe -m pytest`

## Suivi

Voir [PROGRESS.md](PROGRESS.md) pour l'avancement détaillé par phase.
