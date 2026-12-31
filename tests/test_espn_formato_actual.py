"""Cambios reales de ESPN vistos el 31-12-2026, reproducidos sin Internet."""
from datetime import datetime, timedelta
from itertools import combinations

import pytest

from app import models
from app.scrapers.espn_requests_scraper import ESPNRequestsScraper
from app.scrapers.sync_all_stats import drop_superseded_goals
from app.services import sync_service as ss

NAMES = ["Uno", "Dos", "Tres", "Cuatro"]


def match(eid, home, away, date, *, goals=(1, 0), phase="torneo-apertura", status="finished"):
    return {
        "event_id": eid, "home_team": home, "away_team": away,
        "home_team_id": NAMES.index(home) + 1, "away_team_id": NAMES.index(away) + 1,
        "home_score": goals[0], "away_score": goals[1], "status": status,
        "match_date": date, "week": None, "phase": phase,
    }


def regular_season():
    return [match(f"R{n}", a, b, datetime(2026, 8, 1) + timedelta(days=7 * n))
            for n, (a, b) in enumerate(combinations(NAMES, 2), 1)]


class Source:
    def __init__(self, matches, standings=()):
        self.matches, self.standings = matches, standings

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


def standing(name, position, played):
    return dict(team_name=name, position=position, played=played, won=0, drawn=0, lost=0,
                goals_for=0, goals_against=0, goal_difference=0, points=0)


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr("requests.sessions.Session.request", lambda *a, **k: pytest.fail("sin Internet"))
    for name in ("sync_all_stats", "_enrich_team_assets", "_sync_sofascore_event_ids",
                 "_sync_365_match_details", "_sync_events_and_lineups"):
        monkeypatch.setattr(ss, name, lambda *a, **k: None)
    monkeypatch.setattr(ss, "fetch_news", lambda **k: [])
    monkeypatch.setattr("app.scrapers.scores365_scraper.Scores365Scraper.get_news", lambda self, **k: [])
    monkeypatch.setenv("EXPECTED_SEASON_YEAR", "2026")
    monkeypatch.setenv("EXPECTED_TOURNAMENT", "Apertura")


def table(db):
    return {db.get(models.Team, r.team_id).name: (r.played, r.points) for r in db.query(models.Standing)}


@pytest.mark.parametrize("tournament,months", [("Apertura", range(7, 13)), ("Clausura", range(1, 7))])
def test_partidos_se_piden_por_mes_y_no_por_rango(monkeypatch, tournament, months):
    urls = []
    scraper = ESPNRequestsScraper()
    scraper._teams = [{"id": 1, "name": "Uno"}]
    monkeypatch.setattr("app.scrapers.espn_requests_scraper.time.sleep", lambda _: None)
    monkeypatch.setattr(scraper, "_get_json", lambda url, *a, **k: urls.append(url) or {"events": []})
    assert scraper.get_matches(season_id=2026, tournament=tournament) == []
    assert [u.split("dates=")[1].split("&")[0] for u in urls if "scoreboard" in u] == [f"2026{m:02d}" for m in months]


def test_tabla_en_ceros_del_torneo_siguiente_no_borra_la_vigente(db, monkeypatch, offline):
    final = match("F1", "Dos", "Uno", datetime(2026, 12, 12), goals=(5, 0), phase="apertura---finals")
    zeros = [standing(name, i, 0) for i, name in enumerate(NAMES, 1)]
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source([*regular_season(), final], zeros))
    result = ss.run_sync(db)
    assert table(db) == {"Uno": (3, 9), "Dos": (3, 6), "Tres": (3, 3), "Cuatro": (3, 0)}
    assert "espn:standings" not in result["stale_sources"]
    assert db.query(models.Match).count() == 7


def test_tabla_con_un_partido_de_retraso_se_respeta(db, monkeypatch, offline):
    official = [standing("Uno", 1, 2), *(standing(name, i, 3) for i, name in enumerate(NAMES[1:], 2))]
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source(regular_season(), official))
    ss.run_sync(db)
    assert table(db)["Uno"] == (2, 0)


def test_la_fase_oficial_decide_aunque_la_liguilla_no_supere_el_tope():
    regular = regular_season()[:2]
    playin = match("P1", "Tres", "Cuatro", datetime(2026, 11, 25), phase="apertura---8th-seed-game")
    assert ss._regular_season_matches([playin, *regular], len(NAMES)) == regular


def test_aplazado_conserva_su_jornada_si_la_nueva_es_deducida(db, monkeypatch):
    games = regular_season()
    games[0]["status"] = "scheduled"
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source(games))
    ss.run_backfill(db, 2026, "Apertura")
    moved = dict(games[0], match_date=datetime(2026, 11, 14), status="finished")
    for _ in range(2):
        monkeypatch.setattr(ss, "get_scraper", lambda _: Source([moved, *games[1:]]))
        ss.run_backfill(db, 2026, "Apertura")
        row = db.query(models.Match).filter_by(espn_event_id="R1").one()
        assert (row.week_number, row.match_date, row.status) == (1, datetime(2026, 11, 14), "finished")
    official = dict(moved, week=4)
    monkeypatch.setattr(ss, "get_scraper", lambda _: Source([official, *games[1:]]))
    ss.run_backfill(db, 2026, "Apertura")
    assert db.query(models.Match).filter_by(espn_event_id="R1").one().week_number == 4


def goal(text, clock, kind="Goal"):
    return {"scoringPlay": True, "text": text, "wallclock": clock, "type": {"text": kind},
            "participants": [{"athlete": {"id": "1", "displayName": clock}}]}


DUPLICATED = [
    goal("Goal! Toluca 1, Atlético San Luis 0. Gol corregido.", "2026-10-18T13:56:27Z", "Goal - Header"),
    goal("Goal! Toluca 1, Atlético San Luis 0. Gol original.", "2026-10-18T02:26:51Z"),
    {"type": {"text": "Yellow Card"}, "text": "Amonestado"},
    goal("Goal! Toluca 1, Atlético San Luis 1. Gol corregido.", "2026-10-18T14:05:16Z", "Goal - Header"),
    goal("Goal! Toluca 1, Atlético San Luis 1. Gol original.", "2026-10-18T02:32:59Z"),
]


def test_goles_corregidos_por_espn_no_se_cuentan_dos_veces(monkeypatch):
    assert drop_superseded_goals(DUPLICATED, 2) == [DUPLICATED[0], DUPLICATED[2], DUPLICATED[3]]
    scraper = ESPNRequestsScraper()
    payload = {"keyEvents": DUPLICATED, "header": {"competitions": [{"competitors": [{"score": "1"}, {"score": "1"}]}]}}
    monkeypatch.setattr(scraper, "_get_json", lambda url, *a, **k: payload)
    assert [e["category"] for e in scraper.get_match_events("1")] == ["goal", "yellow_card", "goal"]


@pytest.mark.parametrize("events,total", [
    (DUPLICATED, 4), (DUPLICATED, 3), (DUPLICATED, None),
    ([*DUPLICATED[:2], goal("Sin marcador", "2026-10-18T02:00:00Z")], 2),
])
def test_no_se_descarta_ningun_gol_si_la_evidencia_no_cuadra(events, total):
    assert drop_superseded_goals(events, total) == events
