"""Tests automatisés de validation de la Phase 1 (architecture, config, doc, socle PuLP)."""

import importlib
import subprocess
from pathlib import Path

import pulp

from src.utils.config import PROJECT_ROOT, get_app_paths, get_database_config
from src.utils.i18n import SUPPORTED_LANGUAGES, translate


def test_required_project_structure_exists() -> None:
    """Vérifie la présence de l'arborescence et des fichiers attendus en Phase 1."""
    required_dirs = [
        "frontend/src",
        "src/database",
        "src/preprocessing",
        "src/forecasting",
        "src/inventory",
        "src/optimization",
        "src/simulation",
        "src/explainability",
        "src/evaluation",
        "src/utils",
        "data/raw",
        "data/processed",
        "data/templates",
        "models",
        "scripts",
        "sql",
        "tests",
        "docs",
        "src/api",
    ]
    for rel_dir in required_dirs:
        assert (PROJECT_ROOT / rel_dir).is_dir(), f"Dossier manquant : {rel_dir}"

    required_files = [
        "src/api/main.py",
        ".env.example",
        ".gitignore",
        "requirements.txt",
        "README.md",
        "PROGRESS.md",
        "frontend/src/main.tsx",
        "frontend/package.json",
        "frontend/src/lib/utils.ts",
        "docs/ARCHITECTURE.md",
        "docs/DATABASE_DESIGN.md",
        "docs/IMPLEMENTATION_PLAN.md",
        "docs/POSITIONING.md",
    ]
    for rel_file in required_files:
        assert (PROJECT_ROOT / rel_file).is_file(), f"Fichier manquant : {rel_file}"


def test_src_packages_import_cleanly() -> None:
    """Vérifie l'importation sans erreur de tous les sous-modules `src`."""
    modules = [
        "src",
        "src.database",
        "src.preprocessing",
        "src.forecasting",
        "src.inventory",
        "src.optimization",
        "src.simulation",
        "src.explainability",
        "src.evaluation",
        "src.utils",
        "src.utils.config",
        "src.utils.i18n",
    ]
    for mod in modules:
        imported = importlib.import_module(mod)
        assert imported is not None


def test_env_example_has_expected_keys_and_no_secret() -> None:
    """Vérifie que `.env.example` expose la structure attendue sans mot de passe."""
    content = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    lines = dict(
        line.split("=", 1)
        for line in content.splitlines()
        if line.strip() and not line.strip().startswith("#")
    )
    assert lines == {
        "DB_HOST": "localhost",
        "DB_PORT": "3306",
        "DB_USER": "stockguard_user",
        "DB_PASSWORD": "",
        "DB_NAME": "stockguard_ai",
    }


def test_config_loaders(tmp_path: Path, monkeypatch) -> None:
    """Vérifie les helpers `get_app_paths` et `get_database_config` sans connexion MySQL."""
    paths = get_app_paths()
    assert paths.root == PROJECT_ROOT
    assert paths.data_raw == PROJECT_ROOT / "data" / "raw"

    for key in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME"):
        monkeypatch.delenv(key, raising=False)

    fake_env = tmp_path / ".env"
    fake_env.write_text(
        "DB_HOST=127.0.0.1\nDB_PORT=3307\nDB_USER=tester\nDB_PASSWORD=demo\nDB_NAME=stockguard_ai\n",
        encoding="utf-8",
    )
    cfg = get_database_config(env_path=fake_env)
    assert cfg.host == "127.0.0.1"
    assert cfg.port == 3307
    assert cfg.user == "tester"
    assert cfg.database == "stockguard_ai"
    assert cfg.is_configured is True


def test_i18n_translations_and_fallback() -> None:
    """Vérifie le support français/anglais et le repli sur clé inconnue."""
    assert "fr" in SUPPORTED_LANGUAGES and "en" in SUPPORTED_LANGUAGES
    assert translate("app.title", lang="fr") == "StockGuard AI"
    assert translate("nav.dashboard", lang="fr") == "Tableau de bord"
    assert translate("nav.dashboard", lang="en") == "Dashboard"
    assert translate("nav.dashboard", lang="es") == "Tableau de bord"
    assert translate("cle.inexistante", lang="fr") == "cle.inexistante"


def test_gitignore_security_and_templates_rules() -> None:
    """Vérifie via `git check-ignore` l'exclusion des secrets/données et l'autorisation des modèles."""
    ignored_paths = [
        ".env",
        ".venv",
        "data/raw/online_retail_II.csv",
        "data/processed/sales_daily.parquet",
        "models/rf_model.pkl",
        "backup_dump.sql",
        "sql/prod_dump.sql",
    ]
    allowed_paths = [
        ".env.example",
        "sql/create_tables.sql",
        "data/templates/products_template.csv",
        "data/raw/.gitkeep",
        "models/.gitkeep",
    ]
    for path in ignored_paths:
        res = subprocess.run(["git", "check-ignore", "-q", path], cwd=PROJECT_ROOT)
        assert res.returncode == 0, f"Devrait être ignoré par Git : {path}"

    for path in allowed_paths:
        res = subprocess.run(["git", "check-ignore", "-q", path], cwd=PROJECT_ROOT)
        assert res.returncode == 1, f"Devrait être autorisé par Git : {path}"


def test_pulp_highs_smoke() -> None:
    """Vérifie la compatibilité runtime PuLP 4.3.1 + HiGHS sur un mini problème entier."""
    assert "HiGHS" in pulp.listSolvers(onlyAvailable=True)
    prob = pulp.LpProblem("Phase1_Smoke", pulp.LpMinimize)
    q = prob.add_variable("q", lowBound=0, cat="Integer")
    prob += 10 * q
    prob += q >= 5
    res = prob.solve(pulp.HiGHS(msg=False))
    assert res.status == pulp.LpSolveStatus.Optimal
    raw_val = q.value()
    assert abs(raw_val - round(raw_val)) <= 1e-6
    assert int(round(raw_val)) == 5
