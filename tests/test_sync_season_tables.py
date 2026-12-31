"""Tabla y agregados por torneo con datos sintéticos, sin Internet."""
from datetime import datetime, timedelta
from itertools import combinations

import pytest

from app import models
from app.services import sync_service as ss

NAMES = ["Uno", "Dos", "Tres", "Cuatro"]


def match(eid, home, away, date, *, week=1, goals=(1, 0), status="finished"):
    return {
        "event_id": eid, "home_team": home, "away_team": away,
        "home_team_id": NAMES.index(home) + 1, "away_team_id": NAMES.index(away) + 1,
        "home_score": goals[0], "away_score": goals[1], "status": status,
        "match_date": date, "week": week,
    }


class Source:
    def __init__(self, matches, standings=None):
        self.matches, self.standings = matches, standings or []

    def get_stadiums(self):
        return []

    def get_teams(self):
        return [{"id": i, "name": name} for i, name in enumerate(NAMES, 1)]

    def get_players(self):
        return []

    def get_matches(self, **kwargs):
        return [dict(m) for m in self.matches]

    def get_standings(self):
        return [dict(s) for s in self.standings]


def regular_season(year=2026, month=8):
    return [match(f"R{n}", a, b, datetime(year, month, 1) + timedelta(days=n), week=n)
            for n, (a, b) in enumerate(combinations(NAMES, 2), 1)]


def table(db, season):
    rows = db.query(models.Standing).join(models.Season).filter(models.Season.name == season).all()
    return {db.get(models.Team, r.team_id).name: (r.played, r.points) for r in rows}


def test_backfill_no_suma_liguilla_en_la_tabla(db, monkeypatch):
    regular = regular_season()
    playoffs = [
        match("P1", "Dos", "Uno", datetime(2026, 12, 1), week=20, goals=(5, 0)),
        match("P2", "Uno", "Dos", datetime(2026, 12, 5), week=1, goals=(0, 5)),
    ]
    # El orden del proveedor no decide qué partido es de fase regular.
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source(playoffs + regular))
    ss.run_backfill(db, 2026, "Apertura")
    assert table(db, "Apertura 2026") == {"Uno": (3, 9), "Dos": (3, 6), "Tres": (3, 3), "Cuatro": (3, 0)}
    assert db.query(models.Match).count() == 8


def test_fase_regular_incompleta_no_se_filtra():
    matches = regular_season()[:3]
    assert ss._regular_season_matches(matches, len(NAMES)) == matches


def test_otro_id_oficial_en_otra_fecha_es_otro_partido(db, monkeypatch):
    first = match("E1", "Uno", "Dos", datetime(2026, 8, 1))
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source([first]))
    ss.run_backfill(db, 2026, "Apertura")
    old_id = db.query(models.Match).one().id
    second = match("E2", "Uno", "Dos", datetime(2026, 12, 1))
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source([first, second]))
    ss.run_backfill(db, 2026, "Apertura")
    assert {m.espn_event_id: m.match_date for m in db.query(models.Match)} == {
        "E1": datetime(2026, 8, 1), "E2": datetime(2026, 12, 1)}
    assert db.query(models.Match).filter_by(espn_event_id="E1").one().id == old_id


def test_mismo_partido_con_otro_id_sigue_rechazado(db, monkeypatch):
    first = match("E1", "Uno", "Dos", datetime(2026, 8, 1))
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source([first]))
    ss.run_backfill(db, 2026, "Apertura")
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source([dict(first, event_id="E2")]))
    with pytest.raises(ValueError, match="identidad"):
        ss.run_backfill(db, 2026, "Apertura")
    assert db.query(models.Match).one().espn_event_id == "E1"


def test_aplazado_de_otro_torneo_no_suma_en_el_nuevo(db, monkeypatch):
    late = match("OLD", "Uno", "Dos", datetime(2026, 11, 1), week=17, status="scheduled")
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source([late]))
    ss.run_backfill(db, 2026, "Apertura")

    played = match("OLD", "Uno", "Dos", datetime(2027, 1, 5), week=17, goals=(4, 0))
    new = [match(f"N{n}", a, b, datetime(2027, 1, 10 + n), week=n, goals=(0, 1))
           for n, (a, b) in enumerate([("Uno", "Dos"), ("Tres", "Cuatro")], 1)]
    # La tabla de ESPN mezcla torneos: obliga a reconstruirla desde los partidos.
    mixed = [dict(team_name=name, position=i, played=2, won=1, drawn=0, lost=1, goals_for=1,
                  goals_against=1, points=3) for i, name in enumerate(NAMES, 1)]
    seen = []
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source([played, *new], mixed))
    monkeypatch.setattr(ss, "sync_all_stats", lambda db, matches, *a: seen.extend(m["event_id"] for m in matches))
    monkeypatch.setattr("requests.sessions.Session.request", lambda *a, **k: pytest.fail("sin Internet"))
    for name in ("_enrich_team_assets", "_sync_sofascore_event_ids", "_sync_365_match_details", "_sync_events_and_lineups"):
        monkeypatch.setattr(ss, name, lambda *a, **k: None)
    monkeypatch.setattr(ss, "fetch_news", lambda **k: [])
    monkeypatch.setattr("app.scrapers.scores365_scraper.Scores365Scraper.get_news", lambda self, **k: [])
    monkeypatch.setenv("EXPECTED_SEASON_YEAR", "2027")
    monkeypatch.setenv("EXPECTED_TOURNAMENT", "Clausura")
    ss.run_sync(db)

    assert db.query(models.Match).filter_by(espn_event_id="OLD").one().season.name == "Apertura 2026"
    assert table(db, "Clausura 2027") == {"Uno": (1, 0), "Dos": (1, 3), "Tres": (1, 0), "Cuatro": (1, 3)}
    assert seen == ["N1", "N2"]
