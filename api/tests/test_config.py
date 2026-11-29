import pytest

from lguitou_api import config

DATABASE_VARIABLES = (
    "DATABASE_URL",
    "POSTGRES_USER",
    "POSTGRES_PASSWORD",
    "POSTGRES_DB",
    "POSTGRES_HOST",
    "POSTGRES_PORT",
)


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Keep the developer's .env values out of these tests."""
    for name in DATABASE_VARIABLES:
        monkeypatch.delenv(name, raising=False)


def test_builds_url_with_local_defaults(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret123")

    assert config.database_url() == (
        "postgresql://lguitou:secret123@127.0.0.1:5432/lguitou"
    )


def test_uses_postgres_variables(monkeypatch):
    monkeypatch.setenv("POSTGRES_USER", "alice")
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret123")
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_PORT", "6000")
    monkeypatch.setenv("POSTGRES_DB", "offers")

    assert config.database_url() == "postgresql://alice:secret123@db:6000/offers"


def test_escapes_special_characters_in_password(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss:w/rd")

    assert config.database_url() == (
        "postgresql://lguitou:p%40ss%3Aw%2Frd@127.0.0.1:5432/lguitou"
    )


def test_explicit_database_url_wins(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "ignored")
    monkeypatch.setenv("DATABASE_URL", "postgresql://bob@elsewhere/other")

    assert config.database_url() == "postgresql://bob@elsewhere/other"


def test_missing_password_is_an_error():
    with pytest.raises(RuntimeError, match="POSTGRES_PASSWORD"):
        config.database_url()
