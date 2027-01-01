"""Fuentes simuladas: protección de snapshots y recuperación, sin Internet."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from unittest.mock import Mock

import pytest
import requests

from app import models
from app.scrapers.espn_requests_scraper import ESPNRequestsScraper
from app.scrapers.scores365_scraper import Scores365Scraper
from app.scrapers.source_http import InvalidSourceData
from app.scrapers.sync_all_stats import sync_all_stats
from app.services import sync_service as ss

SEASON = "Apertura 2026"
MATCHES = [{
    "event_id": "ESP1", "home_team_id": 1, "away_team_id": 2,
    "home_team": "América", "away_team": "Chivas", "home_score": 2,
    "away_score": 1, "status": "finished", "match_date": datetime(2026, 7, 20), "week": 1,
}]
TEAMS = [{"id": 1, "name": "América"}, {"id": 2, "name": "Chivas"}]


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("La prueba intentó salir a Internet")
    monkeypatch.setattr(requests, "get", forbidden)
    monkeypatch.setattr("time.sleep", lambda seconds: None)


def response(status=200, data=None, retry_after=None):
    r = requests.Response()
    r.status_code = status
    r._content = b"{}"
    r.json = Mock(return_value={"ok": True} if data is None else data)
    if retry_after is not None:
        r.headers["Retry-After"] = retry_after
    return r


@pytest.mark.parametrize("scraper,url", [
    (ESPNRequestsScraper, "https://example.test/?token=NO_REGISTRAR"),
    (Scores365Scraper, "games/"),
])
@pytest.mark.parametrize("failure", ["timeout", "disconnect", 429, 500, 503])
def test_transient_failure_bounded_and_recovers(monkeypatch, scraper, url, failure):
    waits = []
    monkeypatch.setattr("time.sleep", waits.append)
    error = requests.Timeout("token=NO_REGISTRAR") if failure == "timeout" else requests.ConnectionError("token=NO_REGISTRAR")
    failures = [error, error] if isinstance(failure, str) else [response(failure), response(failure)]
    get = Mock(side_effect=[*failures, response()])
    monkeypatch.setattr(requests, "get", get)
    assert scraper()._get_json(url) == {"ok": True}
    assert get.call_count == 3
    assert waits == [1, 2]
    assert all(call.kwargs["timeout"] == 20 for call in get.call_args_list)


@pytest.mark.parametrize("scraper", [ESPNRequestsScraper, Scores365Scraper])
@pytest.mark.parametrize("code", [429, 500, 503])
def test_exhausted_retries_do_not_loop(monkeypatch, scraper, code):
    get = Mock(side_effect=lambda *a, **kw: response(code))
    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(requests.HTTPError):
        scraper()._get_json("x", retries=999)
    assert get.call_count == 3


@pytest.mark.parametrize("scraper", [ESPNRequestsScraper, Scores365Scraper])
def test_permanent_http_does_not_retry_or_leak(monkeypatch, caplog, scraper):
    get = Mock(return_value=response(404))
    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(requests.HTTPError):
        scraper()._get_json("https://example.test/?token=NO_REGISTRAR")
    assert get.call_count == 1
    assert "NO_REGISTRAR" not in caplog.text
    assert "duracion=" in caplog.text and "resultado=stale" in caplog.text


@pytest.mark.parametrize("scraper", [ESPNRequestsScraper, Scores365Scraper])
@pytest.mark.parametrize("value", ["7", "Thu, 01 Jan 2099 00:00:00 GMT", "invalid", "-1", "nan"])
def test_retry_after(monkeypatch, scraper, value):
    waits = []
    monkeypatch.setattr("time.sleep", waits.append)
    get = Mock(side_effect=[response(429, retry_after=value), response()])
    monkeypatch.setattr(requests, "get", get)
    if "2099" in value:
        with pytest.raises(requests.HTTPError):
            scraper()._get_json("x")
        assert get.call_count == 1 and waits == []
    else:
        scraper()._get_json("x")
        assert waits == [7 if value == "7" else 1]


def test_retry_after_http_date(monkeypatch):
    waits = []
    monkeypatch.setattr("time.sleep", waits.append)
    date = format_datetime(datetime.now(timezone.utc) + timedelta(seconds=10), usegmt=True)
    monkeypatch.setattr(requests, "get", Mock(side_effect=[response(503, retry_after=date), response()]))
    ESPNRequestsScraper()._get_json("x")
    assert 8 <= waits[0] <= 10


@pytest.mark.parametrize("scraper", [ESPNRequestsScraper, Scores365Scraper])
@pytest.mark.parametrize("data", [{}, [], None, "html"])
def test_invalid_empty_json_terminal(monkeypatch, scraper, data):
    r = response()
    r.json.return_value = data
    get = Mock(return_value=r)
    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(InvalidSourceData):
        scraper()._get_json("x")
    assert get.call_count == 1


@pytest.mark.parametrize("scraper", [ESPNRequestsScraper, Scores365Scraper])
def test_broken_json_terminal(monkeypatch, scraper):
    r = response()
    r.json.side_effect = ValueError("JSON inválido")
    get = Mock(return_value=r)
    monkeypatch.setattr(requests, "get", get)
    with pytest.raises(ValueError):
        scraper()._get_json("x")
    assert get.call_count == 1


def test_missing_espn_team_id_controlled(monkeypatch):
    s = ESPNRequestsScraper()
    monkeypatch.setattr(s, "_get_json", lambda *a: {"sports": [{"leagues": [{"teams": [{"team": {"displayName": "América"}}]}]}]})
    with pytest.raises(InvalidSourceData):
        s.get_teams()


@pytest.mark.parametrize("scraper", [ESPNRequestsScraper, Scores365Scraper])
def test_missing_standing_fields_not_fabricated(monkeypatch, scraper):
    s = scraper()
    payload = {"children": [{"standings": {"entries": [{"team": {"displayName": "América"}}]}}]} if scraper is ESPNRequestsScraper else {
        "standings": [{"rows": [{"competitor": {"name": "América"}}]}]}
    monkeypatch.setattr(s, "_get_json", lambda *a: payload)
    with pytest.raises(InvalidSourceData):
        s.get_standings()


def test_failed_espn_month_is_not_a_partial_season(monkeypatch):
    s = ESPNRequestsScraper()
    s._teams = deepcopy(TEAMS)
    get = Mock(side_effect=[{"events": []}, requests.Timeout("t")])
    monkeypatch.setattr(s, "_get_json", get)
    with pytest.raises(requests.Timeout):
        s.get_matches(2026, "Apertura")
    assert get.call_count == 2


def test_failed_365_results_not_partial_fixtures(monkeypatch):
    s = Scores365Scraper()
    monkeypatch.setattr(s, "_get_json", Mock(side_effect=[{"games": []}, requests.Timeout("t")]))
    with pytest.raises(requests.Timeout):
        s.get_matches()


def test_365_empty_detail_rejected(monkeypatch):
    s = Scores365Scraper()
    monkeypatch.setattr(s, "_get_json", lambda *a: {"game": {}})
    with pytest.raises(InvalidSourceData):
        s.get_game(1)


class FakeSource:
    def __init__(self):
        self.standings = ss.compute_standings_from_matches(MATCHES)
        self.matches = deepcopy(MATCHES)
        self.summary = {}
        self.events = []
        self.lineups = {}

    def get_stadiums(self): return []
    def get_teams(self): return deepcopy(TEAMS)
    def get_players(self): return []
    def get_matches(self): return deepcopy(self.matches)
    def get_standings(self): return deepcopy(self.standings)
    def _get_json(self, *a): return deepcopy(self.summary)
    def get_match_events(self, *a): return deepcopy(self.events)
    def get_match_lineups(self, *a): return deepcopy(self.lineups)


class Fake365:
    failed = True
    malformed = False

    def get_matches(self):
        return [{**MATCHES[0], "event_id": 9}]
    def get_game(self, eid):
        if self.failed:
            raise requests.Timeout("token=NO_REGISTRAR")
        return {"id": eid}
    def get_news(self, limit=30): return []
    def get_match_info(self, *a, **kw): return {"referee": "Árbitro Test"}
    def get_match_player_stats(self, *a, **kw):
        return {"teams": [
            {"home_away": side, "team_name": name, "players": [
                {"player_id": pid, "name": None if self.malformed else f"Jugador {pid}", "stats_by_type": {30: "90", 27: "1"}}
            ]} for side, name, pid in [("home", "América", 10), ("away", "Chivas", 20)]
        ]}


def setup_sources(monkeypatch, source):
    monkeypatch.setenv("EXPECTED_SEASON_YEAR", "2026")
    monkeypatch.setattr(ss, "get_scraper", lambda name: source)
    monkeypatch.setattr(ss, "get_sofascore_events", lambda: [])
    monkeypatch.setattr(ss.extras_scraper, "get_team_assets", lambda: [])
    monkeypatch.setattr(ss, "fetch_news", lambda limit=50: [])
    monkeypatch.setattr("app.scrapers.scores365_scraper.Scores365Scraper", Fake365)
    monkeypatch.setattr(Fake365, "failed", True)
    monkeypatch.setattr(Fake365, "malformed", False)


def seed_details(db):
    db.add(models.TopScorer(player="Henry", team="América", goals=5, season=SEASON))
    db.add(models.PlayerStat(player_id=10, player_name="Henry", goals=5, season=SEASON))
    db.add(models.PlayerMatchStat(match_id=1, player_name="Henry", goals=2, season=SEASON))
    db.add(models.News(title="Anterior", link="https://example.test/anterior", source="RSS"))
    db.commit()


def snapshot(db):
    tables = [models.Standing, models.MatchStat, models.TopScorer, models.PlayerStat,
              models.PlayerMatchStat, models.MatchEvent, models.MatchLineup, models.News]
    return {model.__name__: [tuple(getattr(row, c.name) for c in model.__table__.columns)
                            for row in db.query(model).order_by(model.id).all()] for model in tables}


def good_summary():
    return {"boxscore": {"teams": [
        {"team": {"displayName": name}, "statistics": [{"name": "totalShots", "displayValue": "17"}]}
        for name in ["América", "Chivas"]]},
        "keyEvents": [
            {"scoringPlay": True, "type": {"text": "Goal"}, "team": {"displayName": name},
             "participants": [{"athlete": {"id": str(pid), "displayName": f"Jugador {pid}"}}]}
            for name, pid in [("América", 10), ("América", 10), ("Chivas", 20)]
        ]}


def test_empty_and_failed_sources_preserve_every_snapshot(seeded, db, monkeypatch):
    seed_details(db)
    source = FakeSource()
    source.standings = []
    setup_sources(monkeypatch, source)
    before = snapshot(db)
    result = ss.run_sync(db)
    assert snapshot(db) == before
    assert result["data_status"] == "stale"
    assert {"espn:standings", "espn:aggregates", "365scores:detail", "espn:events-lineups", "rss:news"} <= set(result["stale_sources"])


def test_optional_failure_leaves_core_current(seeded, db, monkeypatch):
    source = FakeSource()
    setup_sources(monkeypatch, source)
    result = ss.run_sync(db)
    assert result["data_status"] == "current"
    assert "espn:aggregates" in result["stale_sources"]


@pytest.mark.parametrize("malformed", [False, True])
def test_365_failure_preserves_then_recovers_by_match(seeded, db, monkeypatch, malformed):
    seed_details(db)
    monkeypatch.setattr("app.scrapers.scores365_scraper.Scores365Scraper", Fake365)
    monkeypatch.setattr(Fake365, "failed", not malformed)
    monkeypatch.setattr(Fake365, "malformed", malformed)
    before = snapshot(db)["PlayerMatchStat"]
    assert ss._sync_365_match_details(db, SEASON, 1) is False
    assert snapshot(db)["PlayerMatchStat"] == before
    monkeypatch.setattr(Fake365, "failed", False)
    monkeypatch.setattr(Fake365, "malformed", False)
    assert ss._sync_365_match_details(db, SEASON, 1) is True
    assert db.query(models.PlayerMatchStat).count() == 2


def test_365_partial_batch_keeps_unavailable_matches(seeded, db, monkeypatch):
    monkeypatch.setattr("app.scrapers.scores365_scraper.Scores365Scraper", Fake365)
    monkeypatch.setattr(Fake365, "failed", False)
    monkeypatch.setattr(Fake365, "malformed", False)
    db.add(models.Match(id=2, season_id=1, home_team_id=1, away_team_id=2,
                        status="finished", match_date=datetime(2026, 8, 20)))
    db.add(models.PlayerMatchStat(match_id=2, player_id=999, player_name="Histórico", goals=5, season=SEASON))
    db.commit()
    assert ss._sync_365_match_details(db, SEASON, 1) is False
    assert db.query(models.PlayerMatchStat).filter(models.PlayerMatchStat.match_id == 2).one().goals == 5
    assert db.query(models.PlayerMatchStat).filter(models.PlayerMatchStat.match_id == 1).count() == 2


def test_365_missing_optional_metric_keeps_previous_value(seeded, db, monkeypatch):
    monkeypatch.setattr("app.scrapers.scores365_scraper.Scores365Scraper", Fake365)
    monkeypatch.setattr(Fake365, "failed", False)
    monkeypatch.setattr(Fake365, "malformed", False)
    db.add(models.PlayerMatchStat(match_id=1, player_id=10, team_id=1, player_name="Jugador 10", goals=5, season=SEASON))
    db.commit()
    original = Fake365.get_match_player_stats

    def missing_metric(self, *args, **kwargs):
        data = original(self, *args, **kwargs)
        del data["teams"][0]["players"][0]["stats_by_type"][27]
        return data
    monkeypatch.setattr(Fake365, "get_match_player_stats", missing_metric)
    assert ss._sync_365_match_details(db, SEASON, 1)
    assert db.query(models.PlayerMatchStat).filter(models.PlayerMatchStat.player_id == 10).one().goals == 5
    assert db.get(models.Match, 1).referee == "Árbitro Test"
    ss._sync_365_match_details(db, SEASON, 1)
    assert db.query(models.PlayerMatchStat).count() == 2


def test_365_unused_bench_does_not_block_valid_participants(seeded, db, monkeypatch):
    monkeypatch.setattr("app.scrapers.scores365_scraper.Scores365Scraper", Fake365)
    monkeypatch.setattr(Fake365, "failed", False)
    monkeypatch.setattr(Fake365, "malformed", False)
    original = Fake365.get_match_player_stats

    def with_bench(self, *args, **kwargs):
        data = original(self, *args, **kwargs)
        data["teams"][0]["players"].append({"player_id": 99, "name": "Suplente sin minutos", "stats_by_type": {}, "starter": False})
        return data
    monkeypatch.setattr(Fake365, "get_match_player_stats", with_bench)
    assert ss._sync_365_match_details(db, SEASON, 1)
    assert db.query(models.PlayerMatchStat).count() == 2


def test_partial_summary_set_never_shrinks_season_totals(seeded, db):
    seed_details(db)
    source = FakeSource()
    source.summary = good_summary()
    second = {**MATCHES[0], "event_id": "ESP2"}
    source._get_json = Mock(side_effect=[good_summary(), requests.ConnectionError("t")])
    before = snapshot(db)
    with pytest.raises(requests.ConnectionError):
        sync_all_stats(db, [*MATCHES, second], source, {"América": 1, "Chivas": 2}, SEASON)
    assert snapshot(db) == before


def test_missing_finished_match_never_shrinks_aggregates(seeded, db):
    seed_details(db)
    db.add(models.Match(season_id=1, espn_event_id="MISSING", status="finished"))
    db.commit()
    source = FakeSource()
    source.summary = good_summary()
    before = snapshot(db)
    with pytest.raises(InvalidSourceData):
        sync_all_stats(db, MATCHES, source, {"América": 1, "Chivas": 2}, SEASON)
    assert snapshot(db) == before


def test_aggregates_recover_with_complete_summaries(seeded, db):
    seed_details(db)
    source = FakeSource()
    source.summary = good_summary()
    assert sync_all_stats(db, MATCHES, source, {"América": 1, "Chivas": 2}, SEASON)
    assert db.query(models.MatchStat).count() == 2
    assert sum(row.goals for row in db.query(models.TopScorer)) == 3
    assert db.query(models.PlayerStat).count() == 2
    assert db.query(models.MatchStat).filter(models.MatchStat.team_id == 1).one().possession == 58


def test_invalid_stat_values_preserve_aggregates(seeded, db):
    source = FakeSource()
    source.summary = good_summary()
    source.summary["boxscore"]["teams"][0]["statistics"][0]["displayValue"] = "N/D"
    before = snapshot(db)
    with pytest.raises(InvalidSourceData):
        sync_all_stats(db, MATCHES, source, {"América": 1, "Chivas": 2}, SEASON)
    assert snapshot(db) == before


def test_missing_goal_player_id_preserves_player_totals(seeded, db):
    seed_details(db)
    source = FakeSource()
    source.summary = good_summary()
    del source.summary["keyEvents"][0]["participants"][0]["athlete"]["id"]
    before = snapshot(db)
    with pytest.raises(InvalidSourceData):
        sync_all_stats(db, MATCHES, source, {"América": 1, "Chivas": 2}, SEASON)
    assert snapshot(db) == before


def test_invalid_detail_preserves_valid_previous_rows(seeded, db):
    source = FakeSource()
    source.events = [{"category": "goal"}]
    source.lineups = {"teams": [{"team_name": "América"}]}
    before = snapshot(db)
    assert ss._sync_events_and_lineups(db, source, {"ESP1": {"match_id": 1, "home": "América"}}, {"América": 1, "Chivas": 2}) is False
    assert snapshot(db) == before


def test_details_recover_after_empty_snapshots(seeded, db):
    source = FakeSource()
    info = {"ESP1": {"match_id": 1, "home": "América"}}
    tmap = {"América": 1, "Chivas": 2}
    assert ss._sync_events_and_lineups(db, source, info, tmap) is False
    source.events = [{"category": "goal", "type": "Goal", "team_name": "América", "player": "Recuperado"}]
    source.lineups = {"teams": [
        {"team_name": name, "starters": [{"name": f"Jugador {pid}", "player_id": pid}], "substitutes": []}
        for name, pid in [("América", 10), ("Chivas", 20)]
    ]}
    assert ss._sync_events_and_lineups(db, source, info, tmap)
    assert db.query(models.MatchEvent).count() == 1
    assert db.query(models.MatchEvent).one().player_name == "Recuperado"
    assert db.query(models.MatchLineup).count() == 2


def test_detail_savepoint_undoes_delete_on_insert_failure(seeded, db, monkeypatch):
    source = FakeSource()
    source.events = [{"category": "goal", "type": "Goal", "team_name": "América"}]
    before = snapshot(db)
    monkeypatch.setattr(db, "add_all", Mock(side_effect=RuntimeError("fallo antes de insertar")))
    assert ss._sync_events_and_lineups(db, source, {"ESP1": {"match_id": 1}}, {"América": 1}) is False
    assert snapshot(db) == before


def test_failed_primary_fetch_never_touches_database(seeded, db, monkeypatch):
    source = FakeSource()
    setup_sources(monkeypatch, source)
    source.get_matches = Mock(side_effect=requests.Timeout("t"))
    before = snapshot(db)
    with pytest.raises(requests.Timeout):
        ss.run_sync(db)
    assert snapshot(db) == before


def test_partial_news_upserts_without_deleting_other_feed(seeded, db, monkeypatch):
    seed_details(db)
    source = FakeSource()
    setup_sources(monkeypatch, source)
    monkeypatch.setattr(ss, "fetch_news", lambda limit: [{"title": "Nueva", "link": "https://example.test/nueva", "source": "RSS"}])
    ss.run_sync(db)
    ss.run_sync(db)
    assert db.query(models.News).count() == 2
    assert {n.title for n in db.query(models.News)} == {"Anterior", "Nueva"}


def test_rss_download_uses_timeout_then_parses_bytes(monkeypatch):
    from app.scrapers import news_scraper
    r = response()
    r._content = b"<rss version='2.0'><channel><title>Fixture</title><item><title>Test</title><link>https://example.test/noticia</link></item></channel></rss>"
    get = Mock(return_value=r)
    monkeypatch.setattr(requests, "get", get)
    assert news_scraper.fetch_news()[0]["title"] == "Test"
    assert all(call.kwargs["timeout"] == 20 for call in get.call_args_list)


def test_rss_partial_failure_reports_stale_and_keeps_other_feed(monkeypatch):
    from app.scrapers import news_scraper
    good = response()
    good._content = b"<rss version='2.0'><channel><title>Test</title><item><title>Test</title><link>https://example.test/n</link></item></channel></rss>"
    bad = response()
    bad._content = b"<not-xml"
    monkeypatch.setattr(requests, "get", Mock(side_effect=[good, bad, good]))
    items = news_scraper.fetch_news()
    assert len(items) == 1
    assert items.stale_sources == ["rss:google-news"]


def test_status_and_healthcheck_tolerate_partial_logs(seeded, db, client, monkeypatch):
    from scripts import healthcheck
    old = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=1)
    db.add(models.SyncLog(status="success", source="espn", finished_at=old))
    db.add(models.SyncLog(status="partial", source="espn", detail="espn:standings",
                          finished_at=old + timedelta(minutes=30)))
    db.commit()
    status = client.get("/sync/status").json()
    assert status["last_sync"]["status"] == "partial"
    assert status["last_successful_sync"]["status"] == "success"
    assert not status["freshness"]["is_stale"]

    def fake_get(base, path):
        payload = status if path == "/sync/status" else (
            {"ready": True, "checks": {"database": "ok"}} if path == "/health/ready"
            else ([{"id": 1}] if path in {"/standings", "/teams"} else {}))
        r = Mock(status_code=200)
        r.json.return_value = payload
        return r, 1
    monkeypatch.setattr(healthcheck, "_get", fake_get)
    monkeypatch.setattr("sys.argv", ["healthcheck.py", "https://example.test"])
    healthcheck.main()


def test_new_season_rejects_previous_tournament_standings(seeded, db, monkeypatch):
    source = FakeSource()
    source.matches = [{**MATCHES[0], "event_id": "NEW", "status": "scheduled",
                       "home_score": 0, "away_score": 0, "match_date": datetime(2027, 1, 20)}]
    setup_sources(monkeypatch, source)
    monkeypatch.setenv("EXPECTED_SEASON_YEAR", "2027")
    before = snapshot(db)["Standing"]
    result = ss.run_sync(db)
    new_season = db.query(models.Season).filter(models.Season.name == "Clausura 2027").one()
    assert db.query(models.Standing).filter(models.Standing.season_id == new_season.id).count() == 0
    assert snapshot(db)["Standing"] == before
    assert result["data_status"] == "current"
    assert "espn:standings" not in result["stale_sources"]


def test_inconsistent_standings_rebuilt_only_before_playoffs(seeded, db, monkeypatch):
    source = FakeSource()
    source.standings[0]["played"] = 20
    setup_sources(monkeypatch, source)
    result = ss.run_sync(db)
    assert result["data_status"] == "current"
    assert max(row.played for row in db.query(models.Standing)) == 1


def test_playoff_batch_cannot_relabel_unverified_standings(seeded, db, monkeypatch):
    source = FakeSource()
    source.matches.append({**MATCHES[0], "event_id": "ESP2", "match_date": datetime(2026, 12, 1)})
    source.standings[0]["played"] = 20
    setup_sources(monkeypatch, source)
    before = snapshot(db)["Standing"]
    result = ss.run_sync(db)
    assert snapshot(db)["Standing"] == before
    assert result["data_status"] == "stale"


def test_lote_valido_fallo_parcial_recuperacion_y_repeticion(seeded, db, monkeypatch):
    """Amplía las pruebas aisladas existentes con la secuencia completa."""
    def prohibido(*args, **kwargs):
        pytest.fail("La secuencia de recuperación no permite conexiones de red")
    monkeypatch.setattr("requests.sessions.Session.request", prohibido)
    monkeypatch.setattr("socket.socket.connect", prohibido)
    monkeypatch.setattr("socket.create_connection", prohibido)
    source = FakeSource()
    setup_sources(monkeypatch, source)
    source.summary = good_summary()
    source.events = [{"category": "yellow_card", "type": "Yellow Card", "team_name": "América", "player": "Inicial"}]
    source.lineups = {"teams": [
        {"team_name": name, "starters": [{"name": f"Jugador {pid}", "player_id": pid}], "substitutes": []}
        for name, pid in [("América", 10), ("Chivas", 20)]
    ]}
    completas = deepcopy(source.lineups)
    assert ss.run_sync(db)["data_status"] == "current"
    assert sum(r.goals for r in db.query(models.TopScorer)) == 3
    alineaciones = snapshot(db)["MatchLineup"]

    # Los eventos válidos sí se actualizan; la ausencia de resumen y de
    # alineaciones no borra la última copia válida ni reduce los totales.
    source.summary = {}
    source.lineups = {}
    source.events[0]["player"] = "Parcial válido"
    parcial = ss.run_sync(db)
    assert {"espn:aggregates", "espn:events-lineups"} <= set(parcial["stale_sources"])
    assert db.query(models.MatchEvent).one().player_name == "Parcial válido"
    assert snapshot(db)["MatchLineup"] == alineaciones
    assert sum(r.goals for r in db.query(models.TopScorer)) == 3

    source.summary = good_summary()
    source.lineups = completas
    source.events[0]["player"] = "Recuperado"
    for _ in range(2):
        resultado = ss.run_sync(db)
        assert "espn:aggregates" not in resultado["stale_sources"]
        assert "espn:events-lineups" not in resultado["stale_sources"]
        assert db.query(models.Match).count() == 1
        assert db.query(models.MatchEvent).count() == 1
        assert db.query(models.MatchEvent).one().player_name == "Recuperado"
        assert db.query(models.MatchLineup).count() == 2
        assert db.query(models.MatchStat).count() == 2
        assert db.query(models.PlayerStat).count() == 2
        assert db.query(models.TopScorer).count() == 2
        assert sum(r.goals for r in db.query(models.TopScorer)) == 3
