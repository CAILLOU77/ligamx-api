"""El arranque rechaza BD ajenas ANTES de crear tablas o intentar conectarse."""
import json
import os
import sqlite3
import subprocess
import sys

import pytest


@pytest.mark.parametrize("url", ["postgresql://no-es-un-servidor.invalid/prueba", "postgres://no-es-un-servidor.invalid/prueba"])
def test_no_intenta_conexion_a_postgres_en_modo_propio(url):
    env = {**os.environ, "LIGAMX_DATA_MODE": "synthetic", "DATABASE_URL": url, "RUN_SCHEDULER": "false"}
    code = '''
import json, socket
attempts = []
def deny(*args, **kwargs):
    attempts.append("network")
    raise AssertionError("No conectar")
socket.getaddrinfo = deny
socket.socket.connect = deny
try:
    import app.database
except ValueError as exc:
    print(json.dumps({"refused": "SQLite" in str(exc), "attempts": attempts}))
else:
    raise AssertionError("No se rechazó PostgreSQL")
'''
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout) == {"refused": True, "attempts": []}


def test_arranque_no_modifica_ni_crea_tablas_en_sqlite_ajena(tmp_path):
    path = tmp_path / "ajena.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE datos_reales (dato TEXT)")
        conn.execute("INSERT INTO datos_reales VALUES ('dato de otra aplicación')")
    before = path.read_bytes()
    env = {**os.environ, "LIGAMX_DATA_MODE": "synthetic", "DATABASE_URL": f"sqlite:///{path}", "RUN_SCHEDULER": "false"}
    result = subprocess.run([sys.executable, "-c", "import app.main"], env=env, capture_output=True, text=True, timeout=15)
    assert result.returncode != 0
    assert "BD con datos no sintéticos" in result.stderr
    assert path.read_bytes() == before
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [("datos_reales",)]
