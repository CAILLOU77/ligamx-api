"""Contratos HTTP/SSE deterministas, sin esperas reales ni fuentes externas."""
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.routers import live
from app.scrapers import extras_scraper


@pytest.mark.parametrize("path,method,payload", [
    ("/extras/highlights", "get_highlights", [{"event_id": "1", "video": "https://example.test/v"}]),
    ("/extras/calendar", "get_upcoming_events", [{"event_id": "2", "home_score": None}]),
    ("/extras/teams/assets", "get_team_assets", [{"espn_team_id": 42, "name": "Equipo sintético"}]),
    ("/extras/teams/42/assets", "get_team_assets_by_espn", {"espn_team_id": 42, "badge": None}),
])
def test_extras_http_conserva_estructura(client, monkeypatch, path, method, payload):
    monkeypatch.setattr(extras_scraper, method, lambda *args: payload)
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == payload


@pytest.mark.parametrize("query", [
    "interval=0", "interval=61", "max_seconds=0", "max_seconds=7201", "interval=no",
])
def test_live_http_rechaza_limites_invalidos(client, query):
    response = client.get(f"/live/stream?{query}")
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][0] == "query"


@pytest.mark.asyncio
async def test_sse_cambios_keepalive_y_cierre(monkeypatch):
    # Un reloj local evita alterar el reloj global que usa asyncio.
    clock = iter([0, 0, 1, 2, 3])
    monkeypatch.setattr(live, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    monkeypatch.setattr(live.asyncio, "sleep", AsyncMock())
    snapshots = iter([[{"event_id": "1", "home_score": 0}], [{"event_id": "1", "home_score": 0}],
                      [{"event_id": "1", "home_score": 1}], [{"event_id": "1", "home_score": 1}]])
    monkeypatch.setattr(live, "_live_snapshot", lambda: next(snapshots))
    request = SimpleNamespace(is_disconnected=AsyncMock(return_value=False))
    response = await live.live_stream(request, interval=1, max_seconds=3)
    chunks = [chunk async for chunk in response.body_iterator]
    assert response.media_type == "text/event-stream"
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    assert [c.splitlines()[0] for c in chunks] == ["event: live", ": keepalive", "event: live", ": keepalive", "event: end"]
    assert json.loads(chunks[0].split("data: ")[1]) == {"matches": [{"event_id": "1", "home_score": 0}], "count": 1}
    assert json.loads(chunks[2].split("data: ")[1])["matches"][0]["home_score"] == 1
    assert json.loads(chunks[-1].split("data: ")[1]) == {"reason": "max_seconds"}


@pytest.mark.asyncio
async def test_sse_desconexion_termina_sin_consultas_extra(monkeypatch):
    monkeypatch.setattr(live, "time", SimpleNamespace(monotonic=lambda: 0))
    monkeypatch.setattr(live.asyncio, "sleep", AsyncMock())
    calls = []
    monkeypatch.setattr(live, "_live_snapshot", lambda: calls.append(True) or [])
    response = await live.live_stream(SimpleNamespace(is_disconnected=AsyncMock(return_value=True)), interval=1, max_seconds=3)
    chunks = [chunk async for chunk in response.body_iterator]
    assert len(chunks) == 1 and len(calls) == 1
    assert json.loads(chunks[0].split("data: ")[1]) == {"matches": [], "count": 0}
