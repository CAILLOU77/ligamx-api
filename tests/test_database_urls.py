"""Regresiones del driver PostgreSQL sin conexiones ni credenciales reales."""

import os
from pathlib import Path
import runpy

import pytest
from sqlalchemy.engine import make_url


DATABASE_MODULE = Path(__file__).resolve().parents[1] / "app" / "database.py"


@pytest.mark.parametrize(
    "scheme",
    ["postgres", "postgresql", "postgresql+psycopg", "postgresql+psycopg2"],
)
def test_postgresql_uses_installed_driver_preserving_url(monkeypatch, scheme, capsys):
    # Incluye caracteres reservados codificados y parámetros repetidos.
    suffix = (
        "usuario:p%40ss%3A%2F%25%3F%23@localhost:5433/liga%20mx"
        "?sslmode=require&application_name=sync%20local&options=-csearch_path%3Dpublic"
        "&alt_host=uno&alt_host=dos"
    )
    raw = f"{scheme}://{suffix}"
    monkeypatch.setenv("DATABASE_URL", raw)
    isolated = runpy.run_path(str(DATABASE_MODULE))
    engine = isolated["engine"]
    try:
        normalized = isolated["SQLALCHEMY_DATABASE_URL"]
        expected = f"postgresql+psycopg2://{suffix}"
        assert normalized == expected
        assert engine.url == make_url(expected)
        assert engine.url.password == "p@ss:/%?#"
        assert engine.url.query["sslmode"] == "require"
        assert engine.url.query["alt_host"] == ("uno", "dos")
        assert engine.dialect.driver == "psycopg2"
        assert engine.dialect.dbapi.__name__ == "psycopg2"
        assert engine.pool._pre_ping is True
        assert engine.pool._recycle == 300
        assert os.environ["DATABASE_URL"] == raw
        output = capsys.readouterr()
        assert output.out == output.err == ""
    finally:
        engine.dispose()


@pytest.mark.parametrize("raw", [None, "sqlite:///:memory:"])
def test_sqlite_and_default_remain_unchanged(monkeypatch, raw):
    if raw is None:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    else:
        monkeypatch.setenv("DATABASE_URL", raw)
    isolated = runpy.run_path(str(DATABASE_MODULE))
    engine = isolated["engine"]
    try:
        expected = raw if raw is not None else "sqlite:///./ligamx.db"
        assert isolated["SQLALCHEMY_DATABASE_URL"] == expected
        assert engine.url == make_url(expected)
        assert engine.dialect.name == "sqlite"
    finally:
        engine.dispose()
