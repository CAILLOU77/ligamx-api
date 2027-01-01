"""El ejemplo funciona fuera del clon y rechaza datos sin procedencia sintética."""
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

EJEMPLO = Path(__file__).resolve().parents[1] / "examples" / "consultar_sintetico.py"


@pytest.mark.parametrize(
    ("caso", "correcto", "mensaje"),
    [
        ("valido", True, '"teams": 1'),
        ("sin_cabecera", False, "X-Data-Source"),
        ("no_ficticio", False, "escenario ficticio"),
        ("envoltorio", False, "lista no vacía"),
        ("equipo_invalido", False, "id entero"),
        ("redireccion", False, "302"),
    ],
)
def test_cliente_desde_otra_carpeta(tmp_path, caso, correcto, mensaje):
    llamadas = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            llamadas.append(self.path)
            if caso == "redireccion":
                self.send_response(302)
                self.send_header("Location", "/no-se-debe-seguir")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            if caso != "sin_cabecera":
                self.send_header("X-Data-Source", "synthetic")
            self.end_headers()
            data = {"data_source": "synthetic", "fictional": caso != "no_ficticio"}
            if self.path == "/teams":
                data = [{"id": 7, "name": "Club Ficticio"}]
                if caso == "envoltorio":
                    data = {"teams": data}
                elif caso == "equipo_invalido":
                    data = [{"id": "7", "name": ""}]
            self.wfile.write(json.dumps(data).encode())

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        result = subprocess.run(
            [sys.executable, "-I", str(EJEMPLO), "--base-url", f"http://127.0.0.1:{server.server_port}"],
            cwd=tmp_path, capture_output=True, text=True, timeout=10,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    assert (result.returncode == 0) is correcto, result.stderr
    assert mensaje in result.stdout + result.stderr
    assert llamadas == (["/health", "/teams"] if caso in {"valido", "envoltorio", "equipo_invalido"} else ["/health"])


@pytest.mark.parametrize("url", ["https://example.invalid", "http://usuario@127.0.0.1", "http://127.0.0.1/teams"])
def test_cliente_rechaza_destino_ajeno_sin_conectarse(tmp_path, url):
    result = subprocess.run(
        [sys.executable, "-I", str(EJEMPLO), "--base-url", url],
        cwd=tmp_path, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 1
    assert "Usa http://127.0.0.1:PUERTO" in result.stderr
