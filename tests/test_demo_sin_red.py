"""La fuente demo nunca ejecuta enriquecimientos externos, aunque fallen en silencio."""
import socket
from urllib.parse import urlsplit

import requests

from app import models, cache
from app.services import sync_service


def test_demo_cero_intentos_externos(db, monkeypatch):
    attempts = []

    def deny_request(self, method, url, *args, **kwargs):
        attempts.append(urlsplit(url).hostname)
        raise requests.ConnectionError("Red deshabilitada en la prueba")

    def deny_socket(*args, **kwargs):
        attempts.append("socket")
        raise OSError("Red deshabilitada en la prueba")

    class RemoteRedis:
        def scan_iter(self, *args, **kwargs):
            attempts.append("redis")
            return []

    monkeypatch.setattr(cache, "_redis", RemoteRedis())
    monkeypatch.setattr(requests.sessions.Session, "request", deny_request)
    monkeypatch.setattr(socket.socket, "connect", deny_socket)
    monkeypatch.setattr(socket, "getaddrinfo", deny_socket)
    monkeypatch.setattr("time.sleep", lambda *_: None)
    result = sync_service.run_sync_with_log(db, "demo")
    assert result["teams"] == 4
    assert result["matches"] == 4
    assert db.query(models.SyncLog).one().status == "success"
    assert attempts == [], f"{len(attempts)} intentos a {sorted(set(attempts))}"
