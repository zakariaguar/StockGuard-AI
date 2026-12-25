"""Connexion SQLAlchemy + PyMySQL, gestion de session et initialisation idempotente."""

import os
import ssl
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from src.database.models import Base, Store
from src.utils.config import DatabaseConfig, get_database_config

DEMO_STORE_CODE = "DEMO-STORE-01"
DEMO_STORE_NAME = "Magasin de démonstration StockGuard"


def build_mysql_url(config: DatabaseConfig) -> URL:
    """Construit une URL SQLAlchemy sécurisée pour `mysql+pymysql`."""
    return URL.create(
        drivername="mysql+pymysql",
        username=config.user,
        password=config.password,
        host=config.host,
        port=config.port,
        database=config.database,
        query={"charset": "utf8mb4"},
    )


def create_mysql_engine(config: DatabaseConfig | None = None, env_path: Path | None = None) -> Engine:
    """Crée un moteur SQLAlchemy connecté à la base `stockguard_ai`."""
    db_config = config or get_database_config(env_path=env_path)
    options = {}
    if os.getenv("STOCKGUARD_ENV") == "production":
        options["ssl"] = ssl.create_default_context(cafile=os.getenv("DB_CA_FILE") or None)
        options["connect_timeout"] = 8
    return create_engine(
        build_mysql_url(db_config),
        connect_args=options,
        hide_parameters=True,
        pool_pre_ping=True,
        pool_recycle=1800,
        future=True,
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Retourne une fabrique de sessions SQLAlchemy configurée."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Fournit une session transactionnelle avec commit/rollback automatique."""
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_connection(engine: Engine) -> tuple[bool, str]:
    """Vérifie la connexion réelle au serveur MySQL et retourne (succès, version/message)."""
    try:
        with engine.connect() as conn:
            version = conn.execute(text("SELECT VERSION()")).scalar_one()
            db_name = conn.execute(text("SELECT DATABASE()")).scalar_one()
        return True, f"Connecté à MySQL {version} (base: {db_name})"
    except Exception as exc:
        return False, f"Échec de connexion MySQL : {exc}"


def ensure_demo_store(session: Session) -> Store:
    """Crée le magasin de démonstration s'il n'existe pas encore, sans toucher aux données."""
    existing = session.query(Store).filter(Store.code == DEMO_STORE_CODE).one_or_none()
    if existing is not None:
        return existing

    demo_store = Store(
        code=DEMO_STORE_CODE,
        name=DEMO_STORE_NAME,
        currency="EUR",
        timezone="Europe/Paris",
        default_overstock_days=60,
        is_demo=True,
    )
    session.add(demo_store)
    session.flush()
    return demo_store


def initialize_database(engine: Engine) -> Store:
    """Crée les tables manquantes de façon idempotente et garantit le magasin de démonstration."""
    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)
    with session_scope(session_factory) as session:
        return ensure_demo_store(session)
