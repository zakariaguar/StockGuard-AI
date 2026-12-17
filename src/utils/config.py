"""Gestion centralisée des chemins et de la configuration applicative."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import dotenv_values


PROJECT_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class AppPaths:
    """Chemins normalisés des principaux dossiers du projet."""

    root: Path = PROJECT_ROOT
    data_raw: Path = PROJECT_ROOT / "data" / "raw"
    data_processed: Path = PROJECT_ROOT / "data" / "processed"
    data_templates: Path = PROJECT_ROOT / "data" / "templates"
    models: Path = PROJECT_ROOT / "models"
    sql: Path = PROJECT_ROOT / "sql"
    docs: Path = PROJECT_ROOT / "docs"


@dataclass(frozen=True)
class DatabaseConfig:
    """Paramètres de connexion MySQL chargés depuis l'environnement local."""

    host: str
    port: int
    user: str
    password: str
    database: str

    @property
    def is_configured(self) -> bool:
        """Indique si les informations minimales de connexion sont renseignées."""
        return bool(self.host and self.user and self.database)


def get_app_paths() -> AppPaths:
    """Retourne l'ensemble des chemins standard du projet."""
    return AppPaths()


def get_database_config(env_path: Path | None = None) -> DatabaseConfig:
    """Charge la configuration MySQL depuis `.env` sans muter `os.environ` ni ouvrir de connexion."""
    if env_path is not None:
        file_values = dotenv_values(env_path) if env_path.exists() else {}
        merged = {k: v for k, v in file_values.items() if v is not None}
    else:
        default_env = PROJECT_ROOT / ".env"
        file_values = dotenv_values(default_env) if default_env.exists() else {}
        merged = {k: v for k, v in file_values.items() if v is not None}
        for key in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME"):
            if key in os.environ:
                merged[key] = os.environ[key]

    raw_port = str(merged.get("DB_PORT", "3306")).strip() or "3306"
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError(f"Port MySQL invalide dans DB_PORT : {raw_port!r}") from exc

    return DatabaseConfig(
        host=str(merged.get("DB_HOST", "localhost")).strip(),
        port=port,
        user=str(merged.get("DB_USER", "stockguard_user")).strip(),
        password=str(merged.get("DB_PASSWORD", "")),
        database=str(merged.get("DB_NAME", "stockguard_ai")).strip(),
    )
