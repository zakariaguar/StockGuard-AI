"""Connexion SQLAlchemy + PyMySQL, gestion de session et initialisation idempotente."""

import logging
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


def _production_tls(config: DatabaseConfig) -> ssl.SSLContext:
    """Require TLS. Only an explicit Railway opt-in may skip server authentication."""
    mode = os.getenv("DB_TLS_MODE", "verify-full")
    ca_file = os.getenv("DB_CA_FILE") or None
    ca_pem = os.getenv("DB_CA_PEM") or None
    if mode == "verify-full":
        if ca_file and ca_pem:
            raise ValueError("Set only one of DB_CA_FILE or DB_CA_PEM")
        return ssl.create_default_context(cafile=ca_file, cadata=ca_pem)
    if mode != "railway-private":
        raise ValueError("DB_TLS_MODE must be verify-full or railway-private")
    if ca_file or ca_pem:
        raise ValueError("Use verify-full with DB_CA_FILE or DB_CA_PEM")
    if (config.host != "mysql.railway.internal" or config.port != 3306
            or not all(os.getenv(key, "").strip() for key in (
                "RAILWAY_PROJECT_ID", "RAILWAY_ENVIRONMENT_ID", "RAILWAY_SERVICE_ID"
            ))):
        raise ValueError("railway-private requires Railway and mysql.railway.internal:3306")

    # PyMySQL requires TLS when passed an explicit SSLContext. Never retry in plaintext.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    logging.getLogger(__name__).warning(
        "Railway private MySQL: TLS required, server certificate and hostname not verified"
    )
    return context


def create_mysql_engine(config: DatabaseConfig | None = None, env_path: Path | None = None) -> Engine:
    """Crée un moteur SQLAlchemy connecté à la base `stockguard_ai`."""
    db_config = config or get_database_config(env_path=env_path)
    options = {}
    if os.getenv("STOCKGUARD_ENV") == "production":
        options["ssl"] = _production_tls(db_config)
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
