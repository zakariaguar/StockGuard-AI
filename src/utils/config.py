"""Gestion centralisée des chemins et de la configuration applicative."""

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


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
    """Charge la configuration MySQL depuis `.env` sans ouvrir de connexion."""
    target_env = env_path or (PROJECT_ROOT / ".env")
    if target_env.exists():
        load_dotenv(dotenv_path=target_env, override=False)

    raw_port = os.getenv("DB_PORT", "3306").strip() or "3306"
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError(f"Port MySQL invalide dans DB_PORT : {raw_port!r}") from exc

    return DatabaseConfig(
        host=os.getenv("DB_HOST", "localhost").strip(),
        port=port,
        user=os.getenv("DB_USER", "stockguard_user").strip(),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "stockguard_ai").strip(),
    )
