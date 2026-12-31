"""Integridad real: TEST_POSTGRES_URL apunta SOLO a un PostgreSQL de pruebas."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
import time
from threading import Event
from uuid import uuid4

import pytest
import requests
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app import models
from app.database import get_db
from app.main import app
from app.services import sync_service as sync


class Source:
    """Datos deportivos ficticios; ninguna consulta HTTP real."""

    def __init__(self, matches=None):
        self.matches = matches if matches is not None else [fixture()]

    def get_stadiums(self):
        return [{"name": "Estadio de prueba", "city": "Prueba"}]

    def get_teams(self):
        return [{"id": 101, "name": "Local de prueba"}, {"id": 102, "name": "Visita de prueba"}]

    def get_players(self):
        return [{"id": 1001, "name": "Jugador de prueba", "team_name": "Local de prueba"}]

    def get_matches(self, **kwargs):
        return deepcopy(self.matches)

    def get_standings(self):
        return sync.compute_standings_from_matches(self.matches)

    def _get_json(self, url):
        return {}

    def get_match_events(self, event_id):
        return []

    def get_match_lineups(self, event_id):
        return []


def fixture(**overrides):
    return {
        "event_id": "TEST-E1", "home_team_id": 101, "away_team_id": 102,
        "home_team": "Local de prueba", "away_team": "Visita de prueba",
        "home_score": 0, "away_score": 0, "status": "scheduled",
        "match_date": datetime(2026, 8, 1, 18), "week": 3,
        "stage_name": "regular", "round_name": "Fecha 3",
        **overrides,
    }


@pytest.fixture(scope="module")
def pg_engine():
    url = os.getenv("TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Requiere TEST_POSTGRES_URL: PostgreSQL aislado, nunca producción")
    if make_url(url).get_backend_name() != "postgresql":
        pytest.fail("TEST_POSTGRES_URL debe usar PostgreSQL real")
    admin = create_engine(url)
    schema = "sync_test_" + uuid4().hex
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    test_url = make_url(url).update_query_dict({"options": f"-csearch_path={schema}"})
    engine = create_engine(test_url)
    try:
        for _ in range(2):
            subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=Path(__file__).resolve().parents[1],
                env={**os.environ, "DATABASE_URL": test_url.render_as_string(hide_password=False)},
                check=True, capture_output=True, text=True,
            )
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


@pytest.fixture
def pg(pg_engine, monkeypatch):
    tables = ", ".join(f'"{name}"' for name in models.Base.metadata.tables)
    with pg_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))

    def forbidden(*args, **kwargs):
        raise AssertionError("La integración no puede consultar Internet")

    monkeypatch.setattr(requests.sessions.Session, "request", forbidden)
    monkeypatch.setenv("EXPECTED_SEASON_YEAR", "2026")
    monkeypatch.setenv("EXPECTED_TOURNAMENT", "Apertura")
    # Solo fuentes externas: WRITE, ENRICH, sesiones y commits son los reales.
    from app.scrapers.scores365_scraper import Scores365Scraper

    monkeypatch.setattr(sync.extras_scraper, "get_team_assets", lambda: [])
    monkeypatch.setattr(sync, "get_sofascore_events", lambda: [])
    monkeypatch.setattr(sync, "fetch_news", lambda **kwargs: [])
    monkeypatch.setattr(Scores365Scraper, "get_matches", lambda self: [])
    monkeypatch.setattr(Scores365Scraper, "get_news", lambda self, **kwargs: [])
    return sessionmaker(bind=pg_engine, autoflush=False)


def backfill(pg, monkeypatch, matches=None, *, year=2026, tournament="Apertura", source="espn"):
    monkeypatch.setattr(sync, "get_scraper", lambda _: Source(matches))
    with pg() as db:
        return sync.run_backfill(db, year, tournament, source)


def read_matches(pg):
    with pg() as db:
        return [
            (m.id, m.espn_event_id, m.season_id, m.home_score, m.away_score, m.status, m.week_number, m.match_date)
            for m in db.query(models.Match).order_by(models.Match.id)
        ]


def test_postgres_migrations_and_unique_espn_constraint(pg, pg_engine):
    indexes = inspect(pg_engine).get_indexes("matches")
    assert any(i["unique"] and i["column_names"] == ["espn_event_id"] for i in indexes)
    with pg() as db:
        db.add(models.Match(espn_event_id="UNIQUE-TEST"))
        db.commit()
        db.add(models.Match(espn_event_id="UNIQUE-TEST"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
        db.add_all([models.Match(), models.Match()])
        db.commit()
        assert db.query(models.Match).count() == 3


@pytest.mark.parametrize("source,eid", [("espn", "TEST-E1"), ("365scores", None)])
def test_identical_batch_is_idempotent(pg, monkeypatch, source, eid):
    backfill(pg, monkeypatch, source=source)
    before = read_matches(pg)
    backfill(pg, monkeypatch, source=source)
    assert read_matches(pg) == before
    assert before[0][1] == eid
    with pg() as db:
        assert db.query(models.Season).count() == 1
        assert db.query(models.Team).count() == 2
        assert db.query(models.Player).count() == 1


def test_duplicate_payload_is_not_inserted_twice(pg, monkeypatch):
    backfill(pg, monkeypatch, [fixture(), fixture()])
    assert len(read_matches(pg)) == 1


def test_espn_identity_survives_every_mutable_field(pg, monkeypatch):
    backfill(pg, monkeypatch)
    before = read_matches(pg)[0]
    moved = fixture(
        home_score=2, away_score=1, status="finished", week=5,
        match_date=datetime(2026, 9, 1, 20), round_name="Fecha 5",
    )
    backfill(pg, monkeypatch, [moved])
    after = read_matches(pg)[0]
    assert after[:3] == before[:3]
    assert after[3:] == (2, 1, "finished", 5, datetime(2026, 9, 1, 20))
    with pg() as db:
        assert db.query(models.Standing).count() == 2
        assert db.query(models.Match).one().external_event_id == "TEST-E1"


@pytest.mark.parametrize("source", ["espn", "365scores"])
def test_postponed_without_espn_id_reuses_fixture_round(pg, monkeypatch, source):
    original = fixture(event_id=None)
    backfill(pg, monkeypatch, [original], source=source)
    before = read_matches(pg)[0]
    moved = {**original, "match_date": datetime(2026, 9, 15, 19), "status": "finished", "home_score": 1}
    backfill(pg, monkeypatch, [moved], source=source)
    after = read_matches(pg)
    assert len(after) == 1
    assert after[0][:3] == before[:3]
    assert after[0][3:] == (1, 0, "finished", 3, datetime(2026, 9, 15, 19))


def test_same_teams_different_round_remain_distinct(pg, monkeypatch):
    first = fixture(event_id=None)
    second = fixture(event_id=None, week=8, round_name="Fecha 8", match_date=datetime(2026, 10, 3))
    backfill(pg, monkeypatch, [first, second], source="365scores")
    backfill(pg, monkeypatch, [first, second], source="365scores")
    assert len(read_matches(pg)) == 2


def test_repeated_fixture_with_different_dates_inside_batch_has_one_identity(pg, monkeypatch):
    first = fixture(event_id=None)
    second = {**first, "match_date": datetime(2026, 9, 1)}
    backfill(pg, monkeypatch, [first, second])
    assert len(read_matches(pg)) == 1
    assert read_matches(pg)[0][-1] == datetime(2026, 9, 1)


def test_other_source_cannot_erase_espn_id_or_references(pg, monkeypatch):
    backfill(pg, monkeypatch)
    before = read_matches(pg)[0]
    with pg() as db:
        db.add(models.MatchEvent(match_id=before[0], event_type="goal", player_name="Jugador ficticio"))
        db.commit()
    backfill(pg, monkeypatch, [fixture(event_id="365-OTHER-ID", status="finished", home_score=1)], source="365scores")
    after = read_matches(pg)
    assert len(after) == 1
    assert after[0][:3] == before[:3]
    with pg() as db:
        assert db.query(models.MatchEvent).one().match_id == before[0]
        assert db.query(models.Match).one().external_event_id == "TEST-E1"


def test_postponed_ambiguous_round_rolls_back(pg, monkeypatch):
    backfill(pg, monkeypatch, [fixture(event_id=None)])
    with pg() as db:
        old = db.query(models.Match).one()
        db.add(models.Match(
            season_id=old.season_id, home_team_id=old.home_team_id, away_team_id=old.away_team_id,
            week_number=old.week_number, stage_name=old.stage_name, round_name=old.round_name,
            match_date=old.match_date + timedelta(days=1), status="scheduled",
        ))
        db.commit()
    before = read_matches(pg)
    with pytest.raises(ValueError, match="ambigua"):
        backfill(pg, monkeypatch, [fixture(event_id=None, match_date=datetime(2026, 9, 15))])
    assert read_matches(pg) == before


def test_aware_and_naive_dates_do_not_duplicate_fixture(pg, monkeypatch):
    match = fixture(event_id=None, match_date=datetime(2026, 8, 1, 12, tzinfo=timezone(timedelta(hours=-6))))
    backfill(pg, monkeypatch, [match])
    first = read_matches(pg)
    backfill(pg, monkeypatch, [match])
    assert read_matches(pg) == first
    assert first[0][-1] == datetime(2026, 8, 1, 18)


def test_live_sync_keeps_known_season_for_postponed_espn_match(pg, monkeypatch):
    backfill(pg, monkeypatch)
    before = read_matches(pg)
    moved = fixture(match_date=datetime(2027, 2, 1))
    monkeypatch.setenv("EXPECTED_SEASON_YEAR", "2027")
    monkeypatch.setenv("EXPECTED_TOURNAMENT", "Clausura")
    monkeypatch.setattr(sync, "get_scraper", lambda _: Source([moved]))
    with pg() as db:
        sync.run_sync(db)
    after = read_matches(pg)
    assert len(after) == 1
    assert after[0][:3] == before[0][:3]
    assert after[0][-1] == datetime(2027, 2, 1)


def test_explicit_backfill_can_correct_season_without_changing_identity(pg, monkeypatch):
    backfill(pg, monkeypatch)
    before = read_matches(pg)
    backfill(pg, monkeypatch, [fixture(match_date=datetime(2027, 2, 1))], year=2027, tournament="Clausura")
    after = read_matches(pg)
    assert after[0][:2] == before[0][:2]
    assert after[0][2] != before[0][2]
    with pg() as db:
        assert db.query(models.Match).one().season.name == "Clausura 2027"


def test_new_espn_id_cannot_replace_known_identity(pg, monkeypatch):
    backfill(pg, monkeypatch)
    before = read_matches(pg)
    with pytest.raises(ValueError, match="identidad"):
        backfill(pg, monkeypatch, [fixture(event_id="DIFFERENT-ID")])
    assert read_matches(pg) == before


@pytest.mark.parametrize("operation", ["sync", "backfill"])
def test_write_failure_rolls_back_whole_core_batch(pg, pg_engine, monkeypatch, operation):
    backfill(pg, monkeypatch, [fixture(status="finished", home_score=1)])
    before = read_matches(pg)

    def fail_after_matches(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO standings"):
            raise RuntimeError("Fallo de escritura controlado después de partidos")

    event.listen(pg_engine, "before_cursor_execute", fail_after_matches)
    try:
        with pytest.raises(RuntimeError, match="controlado"):
            matches = [
                fixture(status="finished", home_score=4),
                fixture(event_id="TEST-E2", week=8, round_name="Fecha 8", match_date=datetime(2026, 10, 2)),
            ]
            monkeypatch.setattr(sync, "get_scraper", lambda _: Source(matches))
            with pg() as db:
                if operation == "sync":
                    sync.run_sync(db)
                else:
                    sync.run_backfill(db, 2026, "Apertura")
    finally:
        event.remove(pg_engine, "before_cursor_execute", fail_after_matches)
    assert read_matches(pg) == before
    with pg() as db:
        assert db.query(models.Standing).filter_by(points=3).one().goals_for == 1
    backfill(pg, monkeypatch, [fixture(status="finished", home_score=4)])
    assert read_matches(pg)[0][3] == 4


def test_first_batch_failure_also_rolls_back_new_season_and_shared_rows(pg, pg_engine, monkeypatch):
    def fail_after_matches(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO standings"):
            raise RuntimeError("Fallo controlado de primer lote")

    event.listen(pg_engine, "before_cursor_execute", fail_after_matches)
    try:
        with pytest.raises(RuntimeError, match="primer lote"):
            backfill(pg, monkeypatch, [fixture(status="finished", home_score=1)])
    finally:
        event.remove(pg_engine, "before_cursor_execute", fail_after_matches)
    with pg() as db:
        for model in (models.Season, models.Team, models.Player, models.Stadium, models.Match, models.Standing):
            assert db.query(model).count() == 0


def test_optional_source_failure_does_not_undo_committed_core(pg, monkeypatch):
    def failure():
        raise RuntimeError("Fuente opcional no disponible")

    monkeypatch.setattr(sync.extras_scraper, "get_team_assets", failure)
    monkeypatch.setattr(sync, "get_scraper", lambda _: Source())
    with pg() as db:
        result = sync.run_sync(db)
    assert result["matches"] == 1
    assert len(read_matches(pg)) == 1


def test_future_zero_draw_and_http_season_filters(pg, monkeypatch):
    backfill(pg, monkeypatch)
    backfill(pg, monkeypatch, [fixture(event_id="TEST-C27", match_date=datetime(2027, 2, 1))], year=2027, tournament="Clausura")

    def override_db():
        with pg() as db:
            yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            aperture = client.get("/matches", params={"season": "Apertura 2026"}).json()
            clausura = client.get("/matches", params={"season": "Clausura 2027"}).json()
            finished = client.get("/matches", params={"status": "finished"}).json()
        assert len(aperture) == len(clausura) == 1
        assert aperture[0]["id"] != clausura[0]["id"]
        assert aperture[0]["status"] == clausura[0]["status"] == "scheduled"
        assert finished == []
        with pg() as db:
            assert db.query(models.Standing).count() == 0
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.parametrize("after_commit", [False, True])
def test_parallel_sync_and_backfill_fail_fast_and_release_lock(pg, monkeypatch, after_commit):
    entered, release = Event(), Event()

    def pause():
        entered.set()
        if not release.wait(15):
            raise RuntimeError("El test no liberó su fuente")
        return []

    class PausingSource(Source):
        def get_matches(self, **kwargs):
            if not after_commit:
                pause()
            return super().get_matches(**kwargs)

    monkeypatch.setattr(sync, "get_scraper", lambda _: PausingSource())
    if after_commit:
        # run_sync ya hizo varios commits al llegar a esta fuente opcional.
        monkeypatch.setattr(sync, "get_sofascore_events", pause)

    def first_sync():
        with pg() as db:
            return sync.run_sync(db) if after_commit else sync.run_backfill(db, 2026, "Apertura")

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(first_sync)
        try:
            assert entered.wait(10), "La primera sincronización no llegó a la fuente"
            monkeypatch.setattr(sync, "get_scraper", lambda _: Source())
            with pg() as db:
                with pytest.raises(RuntimeError, match="sincronización.*curso"):
                    sync.run_backfill(db, 2026, "Apertura")
        finally:
            release.set()
        assert future.result(timeout=20)["matches"] == 1
    # El mismo lote se puede reintentar: sin duplicados de temporada ni partido.
    backfill(pg, monkeypatch)
    assert len(read_matches(pg)) == 1
    with pg() as db:
        assert db.query(models.Season).count() == 1


def test_source_error_releases_transaction_lock(pg, monkeypatch):
    class Broken(Source):
        def get_matches(self, **kwargs):
            raise RuntimeError("Fuente no disponible")

    monkeypatch.setattr(sync, "get_scraper", lambda _: Broken())
    with pg() as db, pytest.raises(RuntimeError, match="Fuente"):
        sync.run_backfill(db, 2026, "Apertura")
    backfill(pg, monkeypatch)
    assert len(read_matches(pg)) == 1


@pytest.fixture
def short_idle_engine(pg_engine):
    """Imita a Neon: corta la transacción que pasa 1 s sin actividad."""
    engine = create_engine(pg_engine.url, connect_args={"options": "-c idle_in_transaction_session_timeout=1000"})
    yield engine
    engine.dispose()


def _hold_lock(engine):
    seen = []

    @sync._serialized_sync
    def operation(db):
        time.sleep(2.5)
        with engine.connect() as other:
            seen.append(other.execute(
                text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": sync._SYNC_LOCK_KEY}).scalar_one())
        return "terminada"

    with sessionmaker(bind=engine)() as db:
        return operation(db), seen[0]


def test_lock_survives_longer_than_provider_idle_timeout(short_idle_engine, monkeypatch):
    monkeypatch.setattr(sync, "_SYNC_LOCK_HEARTBEAT_SECONDS", 0.2)
    assert _hold_lock(short_idle_engine) == ("terminada", False)
    with short_idle_engine.connect() as after:
        assert after.execute(
            text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": sync._SYNC_LOCK_KEY}).scalar_one()


def test_lost_lock_connection_does_not_fail_a_committed_sync(short_idle_engine, monkeypatch):
    monkeypatch.setattr(sync, "_SYNC_LOCK_HEARTBEAT_SECONDS", 60)
    assert _hold_lock(short_idle_engine)[0] == "terminada"
