"""Regresión de instalación: dos entornos vírgenes y HTTP fuera del clon.

La descarga de dependencias necesita red. El servidor solo admite conexiones
locales y usa una SQLite nueva; nunca hereda destinos ni claves del entorno.
"""

import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
import venv
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SERVER = """
import socket
import sys
from pathlib import Path

original_connect = socket.socket.connect
def local_only(sock, address):
    if sock.family in (socket.AF_INET, socket.AF_INET6):
        if address[0] not in ("127.0.0.1", "::1"):
            raise AssertionError("Conexión externa bloqueada")
    return original_connect(sock, address)
socket.socket.connect = local_only
import app
location = Path(app.__file__).resolve()
assert location.is_relative_to(Path(sys.prefix).resolve()), location
print("app instalada:", location, flush=True)
import uvicorn
uvicorn.run("app.main:app", host="127.0.0.1", port=int(sys.argv[1]))
"""


def run(*args, cwd, env):
    subprocess.run(args, cwd=cwd, env=env, check=True, timeout=240)


def python_in(directory):
    return directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def main():
    print(platform.platform(), sys.version, flush=True)
    with tempfile.TemporaryDirectory(prefix="ligamx-paquete-") as temporary:
        work = Path(temporary).resolve()
        # Nada de PYTHONPATH, .env, destinos o proveedores heredados.
        env = {
            key: value for key, value in os.environ.items()
            if key in {"PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "TEMP", "TMP",
                       "SSL_CERT_FILE", "SSL_CERT_DIR", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL"}
        }
        direct, installed = work / "directo", work / "wheel"
        for directory in (direct, installed):
            venv.EnvBuilder(with_pip=True).create(directory)
        a, b = python_in(direct), python_in(installed)
        run(str(a), "-m", "pip", "--version", cwd=work, env=env)
        run(str(a), "-m", "pip", "install", str(ROOT), cwd=work, env=env)
        run(str(a), "-m", "pip", "check", cwd=work, env=env)
        wheels = work / "dist"
        run(str(a), "-m", "pip", "wheel", str(ROOT), "--no-deps",
            "--wheel-dir", str(wheels), cwd=work, env=env)
        wheel, = wheels.glob("*.whl")
        with zipfile.ZipFile(wheel) as archive:
            names = archive.namelist()
            metadata, = [name for name in names if name.endswith(".dist-info/WHEEL")]
            print(archive.read(metadata).decode(), flush=True)
        # Lista positiva: solo código propio y metadatos/licencia de construcción.
        for name in names:
            assert (
                (name.startswith("app/") and name.endswith(".py"))
                or name == "sync.py"
                or (name.split("/")[0].endswith(".dist-info") and
                    "/".join(name.split("/")[1:]) in {
                        "METADATA", "WHEEL", "top_level.txt", "RECORD",
                        "licenses/LICENSE", "licenses/NOTICE.md",
                    })
            ), f"Archivo inesperado en wheel: {name}"
        for required in ("app/main.py", "app/services/sync_service.py",
                         "app/providers/dataset.py", "sync.py"):
            assert required in names, f"Falta {required}"
        print("Contenido del wheel:", *names, sep="\n", flush=True)
        run(str(b), "-m", "pip", "install", str(wheel), cwd=work, env=env)
        run(str(b), "-m", "pip", "check", cwd=work, env=env)
        outside = work / "fuera-del-clon"
        outside.mkdir()
        database = outside / "sintetica.db"
        assert not database.exists()
        env.update(
            DATABASE_URL=f"sqlite:///{database.as_posix()}",
            LIGAMX_DATA_MODE="synthetic", RUN_SCHEDULER="false",
            REDIS_URL="", RATE_LIMIT_ENABLED="false",
        )
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        opener = build_opener(ProxyHandler({}))
        log_path = work / "servidor.log"
        with log_path.open("w") as log:
            process = subprocess.Popen(
                [str(b), "-I", "-u", "-c", SERVER, str(port)],
                cwd=outside, env=env, stdout=log, stderr=subprocess.STDOUT,
            )
            try:
                def get(path):
                    with opener.open(f"http://127.0.0.1:{port}{path}", timeout=3) as response:
                        assert response.status == 200
                        assert response.headers["X-Data-Source"] == "synthetic"
                        assert "application/json" in response.headers["Content-Type"]
                        return json.load(response)

                deadline = time.monotonic() + 30
                while True:
                    try:
                        health = get("/health")
                        break
                    except URLError:
                        if process.poll() is not None or time.monotonic() >= deadline:
                            raise AssertionError(log_path.read_text())
                        time.sleep(0.1)
                assert health["status"] == "ok"
                assert health["data_source"] == "synthetic"
                assert health["fictional"] is True
                teams = get("/teams")
                assert isinstance(teams, list) and len(teams) == 10
                assert len({team["id"] for team in teams}) == 10
                for team in teams:
                    assert isinstance(team["id"], int)
                    assert isinstance(team["name"], str) and team["name"]
                    assert {"short_name", "city", "logo_url", "stadium"} <= team.keys()
                assert teams[0]["name"] == "Faros de Bruma"
                assert get("/health/ready")["ready"] is True
                # Los recursos locales de Swagger también vienen de la dependencia.
                with opener.open(f"http://127.0.0.1:{port}/_synthetic/swagger/swagger-ui.css") as response:
                    assert response.status == 200
                    assert len(response.read()) > 100
                print("/health: ok; /teams: 10 equipos ficticios; origen: synthetic", flush=True)
            finally:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
                print(log_path.read_text(), flush=True)
        assert database.exists()
        print("Instalación directa y wheel: correctos; servidor detenido.", flush=True)


if __name__ == "__main__":
    main()
