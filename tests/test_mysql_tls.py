"""Exercise SQLAlchemy and the pinned PyMySQL driver without network access."""
from dataclasses import replace
import ssl
from unittest.mock import patch

import certifi
import pymysql
import pytest

from src.database import create_mysql_engine
from src.utils.config import DatabaseConfig


@pytest.fixture
def production_db(monkeypatch):
    monkeypatch.setenv("STOCKGUARD_ENV", "production")
    for key in ("DB_TLS_MODE", "DB_CA_FILE", "DB_CA_PEM"):
        monkeypatch.delenv(key, raising=False)
    for key in ("RAILWAY_PROJECT_ID", "RAILWAY_ENVIRONMENT_ID", "RAILWAY_SERVICE_ID"):
        monkeypatch.setenv(key, "test")
    return DatabaseConfig("mysql.railway.internal", 3306, "tester", "dummy", "merchant")


def driver_options(config):
    engine = create_mysql_engine(config)
    try:
        with patch.object(engine.dialect, "connect", side_effect=RuntimeError("offline")) as connect:
            with pytest.raises(RuntimeError, match="offline"):
                engine.connect()
        return connect.call_args.kwargs
    finally:
        engine.dispose()


def test_production_verifies_by_default(production_db):
    options = driver_options(production_db)
    assert options["connect_timeout"] == 8
    assert options["ssl"].verify_mode == ssl.CERT_REQUIRED
    assert options["ssl"].check_hostname


@pytest.mark.parametrize("source", ["DB_CA_FILE", "DB_CA_PEM"])
def test_custom_ca_keeps_identity_check(monkeypatch, production_db, source):
    first_ca = ssl.create_default_context(cafile=certifi.where()).get_ca_certs(binary_form=True)[0]
    monkeypatch.setenv(source, certifi.where() if source == "DB_CA_FILE" else ssl.DER_cert_to_PEM_cert(first_ca))
    context = driver_options(production_db)["ssl"]
    assert context.get_ca_certs()
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname


def test_invalid_ca_never_falls_back(monkeypatch, production_db):
    monkeypatch.setenv("DB_CA_PEM", "invalid")
    with pytest.raises(ssl.SSLError):
        create_mysql_engine(production_db)
    monkeypatch.setenv("DB_CA_FILE", "ca.pem")
    with pytest.raises(ValueError, match="only one"):
        create_mysql_engine(production_db)


@pytest.mark.parametrize("mode", ["verify-full", "railway-private"])
def test_driver_rejects_server_without_tls(monkeypatch, production_db, mode):
    monkeypatch.setenv("DB_TLS_MODE", mode)
    options = driver_options(production_db)
    driver = pymysql.connect(**options, defer_connect=True)
    assert driver.ctx is options["ssl"]
    assert driver.ctx.minimum_version >= ssl.TLSVersion.TLSv1_2
    assert driver.ctx.check_hostname == (mode == "verify-full")
    # Simulate a MySQL greeting without CLIENT.SSL. Reject before sending credentials.
    driver.server_version = "9.7.4"
    driver.server_capabilities = 0
    with patch.object(driver, "write_packet") as send:
        with pytest.raises(pymysql.OperationalError, match="SSL is required"):
            driver._request_authentication()
        send.assert_not_called()
    assert ssl.create_default_context().verify_mode == ssl.CERT_REQUIRED


@pytest.mark.parametrize("host,port", [
    ("mysql.railway.internal.example.org", 3306), ("localhost", 3306),
    ("other.railway.internal", 3306), ("mysql.railway.internal", 3307),
])
def test_railway_exception_restricted_to_private_endpoint(monkeypatch, production_db, host, port):
    monkeypatch.setenv("DB_TLS_MODE", "railway-private")
    with pytest.raises(ValueError, match="requires Railway"):
        create_mysql_engine(replace(production_db, host=host, port=port))


@pytest.mark.parametrize("key,value", [
    ("RAILWAY_PROJECT_ID", ""), ("RAILWAY_ENVIRONMENT_ID", ""), ("RAILWAY_SERVICE_ID", ""),
    ("DB_TLS_MODE", "disabled"), ("DB_CA_FILE", "ca.pem"), ("DB_CA_PEM", "invalid"),
])
def test_unsafe_or_conflicting_options_rejected(monkeypatch, production_db, key, value):
    monkeypatch.setenv("DB_TLS_MODE", "railway-private")
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        create_mysql_engine(production_db)


def test_local_options_unchanged(monkeypatch, production_db):
    monkeypatch.delenv("STOCKGUARD_ENV")
    monkeypatch.setenv("DB_TLS_MODE", "railway-private")
    options = driver_options(replace(production_db, host="localhost"))
    assert "ssl" not in options
    assert "connect_timeout" not in options
