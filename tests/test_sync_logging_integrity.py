"""Contratos del registro/cache con resultados controlados (sin fuentes reales)."""

from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
from unittest.mock import Mock

import pytest

from app import models
from app.services import sync_service as sync


@pytest.mark.parametrize("backfill", [False, True])
@pytest.mark.parametrize("extra,status,detail", [
    ({}, "success", "ok"),
    ({"data_status": "current", "stale_sources": ["sofascore"]}, "success", "sofascore"),
    ({"data_status": "stale", "stale_sources": ["espn.matches"]}, "partial", "espn.matches"),
])
def test_log_outcome_and_cache_after_committed_sync(db, monkeypatch, backfill, extra, status, detail):
    def result(*args, **kwargs):
        db.add(models.Team(id=100, name="Equipo ficticio"))
        db.commit()
        return {"season": "Apertura 2026", "teams": 1, "matches": 0, **extra}

    def cache():
        # La invalidación ocurre DESPUÉS del commit del lote.
        assert db.query(models.Team).filter_by(id=100).one().name == "Equipo ficticio"

    clear = Mock(side_effect=cache)
    monkeypatch.setattr(sync, "run_backfill" if backfill else "run_sync", result)
    monkeypatch.setattr(sync, "clear_cache", clear, raising=False)
    if backfill:
        sync.run_backfill_with_log(db, 2026, "Apertura")
    else:
        sync.run_sync_with_log(db)
    log = db.query(models.SyncLog).one()
    assert log.status == status
    assert detail in log.detail
    assert log.season == "Apertura 2026"
    clear.assert_called_once_with()


@pytest.mark.parametrize("backfill", [False, True])
def test_cache_untouched_on_rollback(db, monkeypatch, backfill):
    def fail(*args, **kwargs):
        db.add(models.Team(id=100, name="No debe persistir"))
        db.flush()
        raise RuntimeError("Fallo controlado")

    clear = Mock()
    monkeypatch.setattr(sync, "run_backfill" if backfill else "run_sync", fail)
    monkeypatch.setattr(sync, "clear_cache", clear, raising=False)
    with pytest.raises(RuntimeError, match="controlado"):
        if backfill:
            sync.run_backfill_with_log(db, 2026, "Apertura")
        else:
            sync.run_sync_with_log(db)
    assert db.query(models.Team).count() == 0
    assert db.query(models.SyncLog).one().status == "error"
    clear.assert_not_called()


@pytest.mark.parametrize("backfill", [False, True])
def test_cache_failure_does_not_fail_committed_sync(db, monkeypatch, backfill):
    result = {"season": "Apertura 2026"}
    monkeypatch.setattr(sync, "run_backfill" if backfill else "run_sync", lambda *args: result)
    clear = Mock(side_effect=RuntimeError("Cache no disponible"))
    monkeypatch.setattr(sync, "clear_cache", clear, raising=False)
    if backfill:
        assert sync.run_backfill_with_log(db, 2026, "Apertura") == result
    else:
        assert sync.run_sync_with_log(db) == result
    assert db.query(models.SyncLog).one().status == "success"
    clear.assert_called_once_with()


def test_partial_log_does_not_replace_last_successful_sync(client, db):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    db.add_all([
        models.SyncLog(source="espn", status="success", season="Apertura 2026", finished_at=now - timedelta(hours=10)),
        models.SyncLog(source="espn", status="partial", detail="stale_sources=espn.matches", finished_at=now),
    ])
    db.commit()
    data = client.get("/sync/status").json()
    assert data["last_sync"]["status"] == "partial"
    assert data["last_successful_sync"]["status"] == "success"
    assert data["data_age_hours"] >= 10
    assert data["freshness"]["is_stale"] is True


def test_stale_source_detail_only_contains_sanitized_names(db, monkeypatch):
    monkeypatch.setattr(sync, "run_sync", lambda *args: {
        "data_status": "stale", "stale_sources": ["espn.matches", "https://test.invalid/?token=not-a-real-token", 3],
    })
    monkeypatch.setattr(sync, "clear_cache", lambda: None, raising=False)
    sync.run_sync_with_log(db)
    detail = db.query(models.SyncLog).one().detail
    assert detail == "stale_sources=espn.matches"


def test_healthcheck_accepts_status_with_only_partial_sync(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("healthcheck_sync_test", Path(__file__).parents[1] / "scripts" / "healthcheck.py")
    healthcheck = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(healthcheck)

    class Response:
        status_code = 200

        def json(self):
            return {"last_sync": {"status": "partial"}, "last_successful_sync": None, "data_age_hours": None}

    monkeypatch.setattr(healthcheck, "CHECKS", [])
    monkeypatch.setattr(healthcheck, "_get", lambda *args: (Response(), 1))
    monkeypatch.setattr("sys.argv", ["healthcheck.py", "http://test.invalid"])
    healthcheck.main()
    assert "sin sync exitoso registrado" in capsys.readouterr().out
