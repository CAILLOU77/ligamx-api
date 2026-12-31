"""Los ejemplos publicados funcionan contra una API local con datos ficticios."""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONSUMO = ROOT / "docs" / "CONSUMO.md"


def ejecutar(entorno, *comando):
    return subprocess.run(
        comando, cwd=ROOT, env=entorno, capture_output=True, text=True, encoding="utf-8", timeout=60
    )


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    base = tmp_path_factory.mktemp("ejemplos") / "ejemplos.db"
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    entorno = {
        **os.environ, "DATABASE_URL": f"sqlite:///{base.as_posix()}", "REDIS_URL": "", "RUN_SCHEDULER": "false",
        "BASE_URL": f"http://127.0.0.1:{puerto}", "PYTHONIOENCODING": "utf-8",
        "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
    }
    for script in ("scripts/migrate.py", "examples/cargar_datos.py"):
        r = ejecutar(entorno, sys.executable, script)
        assert r.returncode == 0, r.stdout + r.stderr
    servidor = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(puerto)],
        cwd=ROOT, env=entorno, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(120):
            try:
                urlopen(entorno["BASE_URL"] + "/health", timeout=1).close()
                break
            except (URLError, OSError):
                assert servidor.poll() is None, "La API terminó antes de responder"
                time.sleep(0.25)
        else:
            pytest.fail("La API no respondió")
        yield entorno
    finally:
        servidor.terminate()
        servidor.wait(timeout=15)


def leer(entorno, ruta):
    with urlopen(entorno["BASE_URL"] + ruta, timeout=10) as r:
        return json.load(r)


@pytest.mark.parametrize("comando", [
    pytest.param(["bash", "examples/consultar.sh"], id="curl", marks=pytest.mark.skipif(
        os.name == "nt" or not shutil.which("curl"), reason="requiere Bash y cURL")),
    pytest.param([sys.executable, "examples/consultar.py"], id="python"),
    pytest.param(["node", "examples/consultar.mjs"], id="javascript", marks=pytest.mark.skipif(
        not shutil.which("node"), reason="requiere Node.js")),
])
def test_ejemplo(api, comando):
    r = ejecutar(api, *comando)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Club Ejemplo Norte" in r.stdout
    assert "404" in r.stdout


def test_respuestas_publicadas_coinciden_con_la_api(api):
    """Cada bloque JSON precedido por <!-- respuesta: RUTA --> es la respuesta real."""
    texto = CONSUMO.read_text(encoding="utf-8")
    bloques = texto.split("<!-- respuesta: ")[1:]
    assert len(bloques) >= 2
    for bloque in bloques:
        ruta, resto = bloque.split(" -->", 1)
        publicada = json.loads(resto.split("```json\n", 1)[1].split("```", 1)[0])
        assert leer(api, ruta) == publicada, ruta
    # El texto distingue un 0-0 terminado de uno pendiente, y fecha en UTC con Z.
    ceros = {p["id"]: p for p in leer(api, "/matches?season=2026") if p["home_score"] == p["away_score"] == 0}
    assert {id_: p["status"] for id_, p in ceros.items()} == {1002: "finished", 1004: "scheduled"}
    assert ceros[1002]["match_date"] == "2026-01-11T01:00:00Z"


def test_carga_es_repetible_y_protege_otras_bases(api, tmp_path):
    r = ejecutar(api, sys.executable, "examples/cargar_datos.py")
    assert r.returncode == 0 and "ya estaban" in r.stdout

    postgres = {**api, "DATABASE_URL": "postgresql://nadie:nada@127.0.0.1:1/nada"}
    r = ejecutar(postgres, sys.executable, "examples/cargar_datos.py")
    assert r.returncode != 0 and "solo se cargan en SQLite" in r.stderr

    ocupada = {**api, "DATABASE_URL": f"sqlite:///{(tmp_path / 'ocupada.db').as_posix()}"}
    assert ejecutar(ocupada, sys.executable, "scripts/migrate.py").returncode == 0
    insertar = "from app.database import engine\nfrom sqlalchemy import text\n" \
        "with engine.begin() as c: c.execute(text(\"INSERT INTO teams (id, name) VALUES (1, 'Otro')\"))"
    r = ejecutar(ocupada, sys.executable, "-c", insertar)
    assert r.returncode == 0, r.stderr
    r = ejecutar(ocupada, sys.executable, "examples/cargar_datos.py")
    assert r.returncode != 0 and "otros equipos" in r.stderr
