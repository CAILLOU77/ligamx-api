"""Instalación aislada: SQLite siempre; PostgreSQL/Redis si se configuran.

No usa las conexiones de app.main ni las fuentes deportivas. Los subprocesos
reciben su propia URL porque conftest configura SQLite para la suite habitual.
"""

import json
import os
from pathlib import Path
import socket
import shutil
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen
import uuid

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url


ROOT = Path(__file__).resolve().parents[1]
TARGETS = ["sqlite"] + (["postgresql"] if os.getenv("INSTALL_DATABASE_URL") else [])


@pytest.fixture(params=TARGETS)
def installation_db(request, tmp_path):
    if request.param == "sqlite":
        url = f"sqlite:///{tmp_path / 'installation.db'}"
        yield url
        return
    # Esquema desechable: nunca se borran tablas de una base preexistente.
    admin = create_engine(os.environ["INSTALL_DATABASE_URL"])
    schema = f"installation_{uuid.uuid4().hex}"
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    url = make_url(os.environ["INSTALL_DATABASE_URL"]).update_query_dict(
        {"options": f"-csearch_path={schema}"}
    ).render_as_string(hide_password=False)
    try:
        yield url
    finally:
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def run_python(url, *args, check=True):
    result = subprocess.run(
        [sys.executable, *args], cwd=ROOT,
        env={**os.environ, "DATABASE_URL": url, "RUN_SCHEDULER": "false"},
        text=True, capture_output=True, timeout=45,
    )
    if check:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


def migrate(url, check=True):
    return run_python(url, "scripts/migrate.py", check=check)


def test_empty_database_and_repeated_migration(installation_db):
    migrate(installation_db)
    migrate(installation_db)
    run_python(installation_db, "-m", "alembic", "check")
    engine = create_engine(installation_db)
    try:
        with engine.connect() as conn:
            assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "d9e0f1a2b3c4"
            assert "espn_event_id" in {c["name"] for c in inspect(conn).get_columns("matches")}
    finally:
        engine.dispose()


def test_previous_version_preserves_data_and_upgrades(installation_db):
    run_python(installation_db, "-m", "alembic", "upgrade", "c8d9e0f1a2b3")
    engine = create_engine(installation_db)
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO teams (id, name) VALUES (901, 'Equipo fixture')"))
            conn.execute(text("INSERT INTO matches (id, external_event_id, status, home_score, away_score) "
                              "VALUES (902, 'fixture-902', 'finished', 2, 1)"))
        migrate(installation_db)
        migrate(installation_db)
        with engine.connect() as conn:
            assert conn.execute(text("SELECT name FROM teams WHERE id=901")).scalar_one() == "Equipo fixture"
            assert tuple(conn.execute(text("SELECT id, external_event_id, home_score, away_score FROM matches")).one()) == (
                902, "fixture-902", 2, 1,
            )
    finally:
        engine.dispose()


def test_unversioned_current_schema_can_be_stamped_without_data_loss(installation_db):
    run_python(installation_db, "-c", "from app.database import Base, engine; "
               "from app import models; Base.metadata.create_all(engine)")
    engine = create_engine(installation_db)
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO teams (id, name) VALUES (901, 'Conservar')"))
        migrate(installation_db)
        migrate(installation_db)
        with engine.connect() as conn:
            assert conn.execute(text("SELECT name FROM teams WHERE id=901")).scalar_one() == "Conservar"
            assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "d9e0f1a2b3c4"
    finally:
        engine.dispose()


def test_unversioned_old_schema_fails_without_stamping_or_changing_data(installation_db):
    run_python(installation_db, "-m", "alembic", "upgrade", "83844ed514f6")
    engine = create_engine(installation_db)
    try:
        with engine.begin() as conn:
            conn.execute(text("INSERT INTO teams (id, name) VALUES (901, 'Conservar')"))
            conn.execute(text("DROP TABLE alembic_version"))
        before = set(inspect(engine).get_table_names())
        result = migrate(installation_db, check=False)
        assert result.returncode != 0, "Un esquema antiguo no puede etiquetarse como head"
        assert "sin version" in result.stderr.lower()
        assert set(inspect(engine).get_table_names()) == before
        with engine.connect() as conn:
            assert conn.execute(text("SELECT name FROM teams WHERE id=901")).scalar_one() == "Conservar"
            assert "espn_event_id" not in {c["name"] for c in inspect(conn).get_columns("matches")}
    finally:
        engine.dispose()


def test_partial_schema_without_teams_fails_without_writes(installation_db):
    engine = create_engine(installation_db)
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE news (id INTEGER PRIMARY KEY, title VARCHAR)"))
            conn.execute(text("INSERT INTO news (id, title) VALUES (1, 'Conservar')"))
        result = migrate(installation_db, check=False)
        assert result.returncode != 0
        assert "sin version" in result.stderr.lower()
        assert set(inspect(engine).get_table_names()) == {"news"}
        with engine.connect() as conn:
            assert conn.execute(text("SELECT title FROM news")).scalar_one() == "Conservar"
    finally:
        engine.dispose()


def test_real_server_smoke_and_restart(installation_db, tmp_path):
    migrate(installation_db)
    # No se usan fuentes ni demo: una instalación nueva responde listas vacías.
    for attempt in range(2):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = {
            **os.environ, "DATABASE_URL": installation_db,
            "REDIS_URL": os.getenv("INSTALL_REDIS_URL", ""),
            "RUN_SCHEDULER": "false", "RATE_LIMIT_ENABLED": "false",
        }
        log_path = tmp_path / f"uvicorn-{attempt}.log"
        with log_path.open("w") as log:
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
            )
            try:
                def get(path):
                    with urlopen(f"http://127.0.0.1:{port}{path}", timeout=3) as response:
                        assert response.status == 200
                        assert "application/json" in response.headers["content-type"]
                        return json.load(response)

                deadline = time.monotonic() + 20
                while True:
                    try:
                        assert get("/health")["status"] == "ok"
                        break
                    except URLError:
                        if time.monotonic() >= deadline or proc.poll() is not None:
                            pytest.fail(log_path.read_text())
                        time.sleep(0.1)
                ready = get("/health/ready")
                assert ready["ready"] is True
                assert ready["checks"]["database"] == "ok"
                assert ready["checks"]["redis"] == ("ok" if env["REDIS_URL"] else "disabled")
                assert get("/version")["current"] == "v1"
                for path in ("/teams", "/matches", "/players", "/standings"):
                    assert get(path) == []
                    assert get("/v1" + path) == []
                assert get("/openapi.json")["paths"]["/teams"]["get"]["responses"]["200"]
            finally:
                proc.terminate()
                proc.wait(timeout=10)


def test_migration_loads_dotenv_from_checkout_without_exported_url(tmp_path):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    for directory in ("app", "alembic", "scripts"):
        shutil.copytree(ROOT / directory, checkout / directory, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(ROOT / "alembic.ini", checkout)
    db_path = tmp_path / "dotenv.db"
    (checkout / ".env").write_text(f"DATABASE_URL=sqlite:///{db_path}\n")
    env = dict(os.environ)
    env.pop("DATABASE_URL", None)
    result = subprocess.run(
        [sys.executable, str(checkout / "scripts/migrate.py")], cwd=tmp_path,
        env=env, capture_output=True, text=True, timeout=45,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    engine = create_engine(f"sqlite:///{db_path}")
    try:
        with engine.connect() as conn:
            assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "d9e0f1a2b3c4"
    finally:
        engine.dispose()
