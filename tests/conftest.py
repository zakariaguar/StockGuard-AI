"""Tests MySQL sur opt-in uniquement, base cible imposée et vérifiée à chaque emprunt."""
from dataclasses import replace

import pytest
from sqlalchemy import event

from src.database import create_mysql_engine
from src.utils.config import get_database_config

TEST_DB = "stockguard_ai_test"


def pytest_addoption(parser):
    parser.addoption("--mysql", action="store_true", help="Inclure les tests sur stockguard_ai_test")


def pytest_configure(config):
    config.addinivalue_line("markers", "mysql: intégration sur stockguard_ai_test exclusivement")


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--mysql"):
        for item in items:
            if item.get_closest_marker("mysql"):
                item.add_marker(pytest.mark.skip(reason="Activer avec --mysql"))


def require_test_database(name):
    if name != TEST_DB:
        raise RuntimeError("Tests interdits hors de stockguard_ai_test")


@pytest.fixture(scope="session")
def mysql_engine(request):
    if not request.config.getoption("--mysql"):
        pytest.skip("Intégration désactivée")
    engine = create_mysql_engine(replace(get_database_config(), database=TEST_DB))
    require_test_database(engine.url.database)

    @event.listens_for(engine, "checkout")
    def verify(conn, record, proxy):
        with conn.cursor() as cursor:
            cursor.execute("SELECT DATABASE()")
            require_test_database(cursor.fetchone()[0])

    try:
        with engine.connect():
            pass
    except Exception:
        pytest.fail("Base de test indisponible ou accès refusé", pytrace=False)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def api_client():
    from fastapi.testclient import TestClient
    from src.api.main import app, factory, store_code

    def create(sf, code):
        app.dependency_overrides[factory] = lambda: sf
        app.dependency_overrides[store_code] = lambda: code
        return TestClient(app, base_url="http://testserver/api/v1/")

    old = app.dependency_overrides.copy()
    try:
        yield create
    finally:
        app.dependency_overrides = old
