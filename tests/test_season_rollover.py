"""Cambio de torneo con fuentes sinteticas; ninguna prueba usa Internet."""
from copy import deepcopy
from datetime import datetime, timezone

import pytest

from app import cache, models, season as season_module
from app.dependencies import find_season, resolve_season_id, resolve_season_label
from app.routers import health
from app.scrapers.scores365_scraper import Scores365Scraper
from app.services import sync_service


@pytest.mark.parametrize(("iso", "expected"), [
    ("2026-05-31T23:59:59", ("Clausura", 2026)),
    ("2026-06-01T00:00:00", ("Apertura", 2026)),
    ("2026-12-31T23:59:59", ("Apertura", 2026)),
    ("2027-01-01T00:00:00", ("Clausura", 2027)),
    ("2026-05-31T20:00:00-06:00", ("Apertura", 2026)),
    ("2026-06-01T01:00:00+05:30", ("Clausura", 2026)),
    ("2026-12-31T20:00:00-06:00", ("Clausura", 2027)),
    ("2027-01-01T01:00:00+05:30", ("Apertura", 2026)),
])
def test_limites_se_deciden_en_utc(iso, expected):
    date = datetime.fromisoformat(iso)
    assert season_module.current_tournament(date) == expected
    assert season_module.tournament_from_matches([{"match_date": date}]) == expected
    assert season_module.current_season_name(date) == f"{expected[0]} {expected[1]}"
    assert season_module.current_season_year(date) == str(expected[1])


@pytest.mark.parametrize("dates", [
    [datetime(2027, 1, 8), datetime(2026, 8, 1)],
    [datetime(2026, 5, 30), datetime(2026, 6, 1)],
])
def test_lote_sin_mayoria_se_rechaza(dates):
    with pytest.raises(ValueError, match="[Tt]emporadas"):
        season_module.tournament_from_matches([{"match_date": d} for d in dates])


def test_sin_fechas_usa_reloj_utc(monkeypatch):
    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2027, 1, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(season_module, "datetime", Frozen)
    assert season_module.current_tournament() == ("Clausura", 2027)
    assert season_module.tournament_from_matches([{}, {"match_date": None}]) == ("Clausura", 2027)


@pytest.mark.parametrize("prefix", ["", "/v1"])
def test_season_ignora_id_del_backfill_y_cuenta_solo_cargada(client, db, monkeypatch, prefix):
    db.add_all([
        models.Season(id=1, name="Clausura 2027", year=2027, tournament_type="Clausura"),
        models.Season(id=2, name="Apertura 2026", year=2026, tournament_type="Apertura"),
        models.Season(id=3, name="Clausura 2026", year=2026, tournament_type="Clausura"),
    ])
    db.add_all([
        models.Match(season_id=1, match_date=datetime(2027, 1, 8), status="scheduled", home_score=0, away_score=0),
        models.Match(season_id=2, match_date=datetime(2026, 8, 1), status="finished"),
        models.Match(season_id=3, match_date=datetime(2026, 1, 1), status="finished"),
    ])
    db.commit()
    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2027, 1, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(health, "datetime", Frozen)
    response = client.get(f"{prefix}/season")
    assert response.status_code == 200
    body = response.json()
    assert body["loaded_season"] == "Clausura 2027"
    assert body["loaded_season_type"] == "Clausura"
    assert body["total_matches"] == 1
    assert body["finished_matches"] == 0
    assert body["has_started"] is False
    assert body["first_match_date"].startswith("2027-01-08")
    assert client.get(f"{prefix}/calendar").json()["season"] == body["loaded_season"]
    assert find_season(db, "2026").name == "Apertura 2026"
    assert resolve_season_id(db, "inexistente") == -1
    assert resolve_season_label(db, "Apertura 2026") == "Apertura 2026"


def test_season_vacia_no_cuenta_partidos_huerfanos(client, db):
    db.add(models.Match(status="finished", match_date=datetime(2025, 1, 1)))
    db.commit()
    body = client.get("/season").json()
    assert body["loaded_season"] is None
    assert body["total_matches"] == body["finished_matches"] == 0
    assert body["first_match_date"] is None
    assert body["has_started"] is False


def test_season_actual_sin_partidos_no_hereda_inicio_historico(client, db):
    db.add_all([
        models.Season(id=1, name="Apertura 2026", year=2026, tournament_type="Apertura"),
        models.Season(id=2, name="Clausura 2027", year=2027, tournament_type="Clausura"),
    ])
    db.add(models.Match(season_id=1, status="finished", match_date=datetime(2026, 8, 1)))
    db.commit()
    body = client.get("/season").json()
    assert body["loaded_season"] == "Clausura 2027"
    assert body["total_matches"] == body["finished_matches"] == 0
    assert body["has_started"] is False
    assert body["first_match_date"] is None


class TournamentSource:
    """Fixtures inventadas de prueba, no resultados ni contratos oficiales ESPN."""
    def __init__(self, year, month, event_prefix, goals):
        self.year, self.month, self.prefix, self.goals = year, month, event_prefix, goals

    def get_stadiums(self):
        return [{"name": "Estadio de prueba", "city": "Prueba"}]

    def get_teams(self):
        return [{"id": 1, "name": "Equipo Uno"}, {"id": 2, "name": "Equipo Dos"}]

    def get_players(self):
        return [{"id": 10, "name": "Jugador Prueba", "team_name": "Equipo Uno"}]

    def get_matches(self, **kwargs):
        return [{
            "event_id": f"{self.prefix}{n}", "home_team": "Equipo Uno", "away_team": "Equipo Dos",
            "home_team_id": 1, "away_team_id": 2, "home_score": self.goals if n == 1 else 0,
            "away_score": 0, "status": "finished" if n == 1 else "scheduled",
            "match_date": datetime(self.year, self.month, 7 * n), "week": n,
        } for n in (1, 2)]

    def get_standings(self):
        return sync_service.compute_standings_from_matches(self.get_matches())

    def _get_json(self, url, *args, **kwargs):
        return {
            "boxscore": {"teams": [
                {"team": {"displayName": "Equipo Uno"}, "statistics": [
                    {"name": "totalShots", "displayValue": str(self.goals + 4)},
                ]},
                {"team": {"displayName": "Equipo Dos"}, "statistics": [
                    {"name": "totalShots", "displayValue": "3"},
                ]},
            ]},
            "keyEvents": [{"scoringPlay": True, "team": {"displayName": "Equipo Uno"},
                           "participants": [{"athlete": {"id": "10", "displayName": "Jugador Prueba"}}]} for _ in range(self.goals)],
        }

    def get_match_events(self, *args, **kwargs):
        return []

    def get_match_lineups(self, *args, **kwargs):
        return {"teams": []}


@pytest.fixture
def isolated_sources(monkeypatch):
    """Solo las fuentes se sustituyen: sync, stats, SQL y routers son reales."""
    from app.scrapers import extras_scraper
    monkeypatch.setattr(extras_scraper, "get_team_assets", lambda: [])
    monkeypatch.setattr(sync_service, "get_sofascore_events", lambda: [])
    monkeypatch.setattr(sync_service, "fetch_news", lambda **kwargs: [])
    monkeypatch.setattr(Scores365Scraper, "get_matches", lambda self, **kwargs: [])
    monkeypatch.setattr(Scores365Scraper, "get_news", lambda self, **kwargs: [])
    def no_network(*args, **kwargs):
        pytest.fail("Las pruebas de cambio de torneo no deben acceder a Internet")
    monkeypatch.setattr("requests.sessions.Session.request", no_network)
    def select(source, tournament):
        monkeypatch.setattr(sync_service, "get_scraper", lambda name: source)
        monkeypatch.setenv("EXPECTED_SEASON_YEAR", str(source.year))
        monkeypatch.setenv("EXPECTED_TOURNAMENT", tournament)
    return select


@pytest.mark.parametrize("prefix", ["", "/v1"])
def test_sync_integral_separa_torneos_y_preserva_historico(client, db, isolated_sources, prefix):
    apertura = TournamentSource(2026, 8, "TEST-A", 2)
    clausura = TournamentSource(2027, 1, "TEST-C", 1)
    isolated_sources(apertura, "Apertura")
    first = sync_service.run_sync(db, "espn")
    assert first["season"] == "Apertura 2026"
    ids_before = {m.espn_event_id: m.id for m in db.query(models.Match).all()}
    # Calienta las mismas rutas antes del cambio: no deben devolver el torneo viejo.
    assert client.get(f"{prefix}/standings").json()[0]["played"] == 1
    assert client.get(f"{prefix}/calendar").json()["season"] == "Apertura 2026"
    assert client.get(f"{prefix}/player-stats").json()[0]["goals"] == 2
    isolated_sources(clausura, "Clausura")
    assert sync_service.run_sync(db, "espn")["season"] == "Clausura 2027"
    assert sync_service.run_sync(db, "espn")["matches"] == 2
    for label, source in [("Apertura 2026", apertura), ("Clausura 2027", clausura)]:
        response = client.get(f"{prefix}/matches", params={"season": label})
        assert response.status_code == 200
        matches = response.json()
        assert {m["espn_event_id"] for m in matches} == {f"{source.prefix}1", f"{source.prefix}2"}
        assert sorted(m["week_number"] for m in matches) == [1, 2]
        scheduled = next(m for m in matches if m["status"] == "scheduled")
        assert scheduled["home_score"] == scheduled["away_score"] == 0
        assert len(client.get(f"{prefix}/matches", params={"season": label, "week": 2}).json()) == 1
        cal = client.get(f"{prefix}/calendar", params={"season": label}).json()
        assert cal["season"] == label and cal["total_matches"] == 2
        assert [j["jornada"] for j in cal["jornadas"]] == [1, 2]
        standings = client.get(f"{prefix}/standings", params={"season": label}).json()
        assert len(standings) == 2 and all(s["played"] == 1 for s in standings)
        assert standings[0]["goals_for"] == source.goals
        stats = client.get(f"{prefix}/player-stats", params={"season": label}).json()
        assert len(stats) == 1 and stats[0]["goals"] == source.goals
        assert stats[0]["season"] == label
        match_stats = db.query(models.MatchStat).filter_by(season=label).all()
        assert {row.team_id: row.shots for row in match_stats} == {1: source.goals + 4, 2: 3}
        assert len(match_stats) == 2
        scorers = client.get(f"{prefix}/top-scorers", params={"season": label}).json()
        assert len(scorers) == 1 and scorers[0]["goals"] == source.goals
    assert client.get(f"{prefix}/calendar").json()["season"] == "Clausura 2027"
    assert client.get(f"{prefix}/player-stats").json()[0]["goals"] == 1
    assert client.get(f"{prefix}/standings").json()[0]["goals_for"] == 1
    assert client.get(f"{prefix}/matches", params={"season": "inexistente"}).json() == []
    assert client.get(f"{prefix}/player-stats", params={"season": "inexistente"}).json() == []
    assert db.query(models.Season).count() == 2
    assert db.query(models.Match).count() == 4
    assert {m.espn_event_id: m.id for m in db.query(models.Match).filter(models.Match.espn_event_id.like("TEST-A%")).all()} == ids_before


def test_sync_lote_mixto_aborta_antes_de_escribir(db, isolated_sources):
    source = TournamentSource(2027, 1, "MIX", 1)
    matches = source.get_matches()
    matches[1]["match_date"] = datetime(2026, 12, 31)
    source.get_matches = lambda **kwargs: deepcopy(matches)
    isolated_sources(source, "Clausura")
    with pytest.raises(ValueError, match="[Tt]emporadas"):
        sync_service.run_sync(db, "espn")
    assert db.query(models.Season).count() == db.query(models.Match).count() == 0


@pytest.mark.parametrize("label", ["Apertura 2026", "Clausura 2027"])
def test_cache_con_argumento_temporada_no_cruza_datos(label):
    calls = []
    @cache.cached(60)
    def fetch(season):
        calls.append(season)
        return {"season": season}
    assert fetch("Apertura 2026") == {"season": "Apertura 2026"}
    assert fetch("Clausura 2027") == {"season": "Clausura 2027"}
    assert fetch(label) == {"season": label}
    assert calls == ["Apertura 2026", "Clausura 2027"]


def test_backfill_explicito_conserva_aplazado_fuera_de_su_mes(client, db, isolated_sources):
    """La identidad explicitada por el operador prima sobre la fecha de juego."""
    current = TournamentSource(2027, 1, "CURRENT", 1)
    isolated_sources(current, "Clausura")
    sync_service.run_sync(db, "espn")
    historical = TournamentSource(2027, 1, "DELAYED", 2)
    isolated_sources(historical, "Apertura")
    result = sync_service.run_backfill(db, 2026, "Apertura", "espn")
    assert result["season"] == "Apertura 2026"
    assert result["matches"] == 2
    assert client.get("/season").json()["loaded_season"] == "Clausura 2027"
    assert client.get("/calendar").json()["season"] == "Clausura 2027"
    matches = client.get("/matches", params={"season": "Apertura 2026"}).json()
    assert {m["espn_event_id"] for m in matches} == {"DELAYED1", "DELAYED2"}
    assert all(m["match_date"].startswith("2027-01") for m in matches)
    assert len(client.get("/matches", params={"season": "Clausura 2027"}).json()) == 2
    assert client.get("/player-stats").json()[0]["season"] == "Clausura 2027"


def test_season_del_mismo_anio_prefiere_apertura_no_id(client, db):
    db.add_all([
        models.Season(id=1, name="Apertura 2026", year=2026, tournament_type="Apertura"),
        models.Season(id=2, name="Clausura 2026", year=2026, tournament_type="Clausura"),
    ])
    db.commit()
    body = client.get("/season").json()
    assert body["loaded_season"] == "Apertura 2026"
    assert find_season(db).name == "Apertura 2026"
    assert resolve_season_id(db, "2026") == 1


@pytest.mark.parametrize(("dates", "expected"), [
    ([datetime(2026, 12, 10), datetime(2026, 12, 20), datetime.fromisoformat("2026-12-31T20:00:00-06:00")], ("Apertura", 2026)),
    ([datetime(2027, 5, 10), datetime(2027, 5, 20), datetime.fromisoformat("2027-05-31T20:00:00-06:00")], ("Clausura", 2027)),
    ([datetime(2027, 1, 8), datetime(2027, 5, 20), datetime(2027, 6, 7)], ("Clausura", 2027)),
])
def test_mayoria_conserva_partido_de_borde_y_registra_fecha(dates, expected, caplog):
    assert season_module.tournament_from_matches([{"match_date": d} for d in dates]) == expected
    assert "1/3 fechas fuera de la ventana" in caplog.text
    assert dates[-1].isoformat() in caplog.text


def test_pluralidad_sin_mayoria_no_depende_del_orden():
    matches = [{"match_date": d} for d in [
        datetime(2026, 8, 1), datetime(2026, 8, 2), datetime(2027, 1, 1), datetime(2025, 8, 1),
    ]]
    for ordered in (matches, list(reversed(matches))):
        with pytest.raises(ValueError, match="sin mayoria estricta"):
            season_module.tournament_from_matches(ordered)


@pytest.mark.parametrize(("year", "month", "iso", "tournament"), [
    (2026, 12, "2026-12-31T20:00:00-06:00", "Apertura"),
    (2027, 5, "2027-05-31T20:00:00-06:00", "Clausura"),
])
def test_sync_conserva_partido_utc_fuera_del_mes(db, isolated_sources, year, month, iso, tournament):
    source = TournamentSource(year, month, "EDGE", 1)
    matches = source.get_matches()
    delayed = dict(matches[-1], event_id="EDGE3", week=17,
                   match_date=season_module.to_naive_utc(datetime.fromisoformat(iso)))
    matches.append(delayed)
    source.get_matches = lambda **kwargs: deepcopy(matches)
    isolated_sources(source, tournament)
    result = sync_service.run_sync(db, "espn")
    assert result["season"] == f"{tournament} {year}"
    assert result["matches"] == 3
    edge = db.query(models.Match).filter_by(espn_event_id="EDGE3").one()
    assert edge.match_date == delayed["match_date"]
    assert edge.week_number == 17
    assert edge.season.name == f"{tournament} {year}"
