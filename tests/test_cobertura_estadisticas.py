"""Integración del agregador histórico con SQLite y resúmenes sintéticos."""
from types import SimpleNamespace
from unittest.mock import Mock

from app import models
from app.scrapers.sync_all_stats import sync_all_stats


def test_estadisticas_agregan_datos_validos_sin_contar_dos_veces_el_partido(db, monkeypatch):
    db.add_all([models.Team(id=101, name="Local sintético"), models.Team(id=102, name="Visitante sintético")])
    db.commit()
    goleador = {"athlete": {"id": "501", "displayName": "Goleador sintético"}}
    asistente = {"athlete": {"id": "502", "displayName": "Asistente sintético"}}
    resumen = {
        "boxscore": {"teams": [{
            "team": {"displayName": "Local sintético"},
            "statistics": [
                {"name": "possessionPct", "displayValue": " 58.5% "},
                {"name": "totalShots", "displayValue": "12"},
                {"name": "accuratePasses", "displayValue": "1,000"},
                {"name": "blockedShots", "displayValue": "-"},
            ],
        }, {
            "team": {"displayName": "Visitante sintético"},
            "statistics": [{"name": "totalShots", "displayValue": "5"}],
        }]},
        "keyEvents": [
            {"scoringPlay": True, "team": {"displayName": "Local sintético"}, "participants": [goleador, asistente]},
            {"scoringPlay": True, "team": {"displayName": "Local sintético"}, "participants": [goleador]},
            {"type": {"text": "Yellow Card"}, "team": {"displayName": "Local sintético"}, "participants": [goleador]},
            {"type": {"text": "Red Card"}, "team": {"displayName": "Local sintético"}, "participants": [asistente]},
        ],
    }
    transport = Mock(return_value=resumen)
    monkeypatch.setattr("app.scrapers.sync_all_stats.time.sleep", lambda _: None)
    sync_all_stats(db, [
        {"status": "scheduled", "event_id": "futuro"},
        {"status": "finished"},
        {"status": "finished", "event_id": "resumen-1", "home_team": "Local sintético",
         "away_team": "Visitante sintético", "home_score": 2, "away_score": 0},
    ], SimpleNamespace(_get_json=transport), {"Local sintético": 101, "Visitante sintético": 102}, season="Apertura 2026")
    transport.assert_called_once()
    assert transport.call_args.args[0].endswith("summary?event=resumen-1")
    assert db.query(models.MatchStat).filter_by(team_id=102).one().shots == 5
    marcador = db.query(models.MatchStat).filter_by(team_id=101).one()
    assert marcador.event_id == "resumen-1" and marcador.team_id == 101
    assert marcador.season == "Apertura 2026"
    assert marcador.possession == 58.5 and marcador.shots == 12 and marcador.passes == 1000
    assert marcador.blocked_shots is None and marcador.saves is None
    goleadores = db.query(models.TopScorer).one()
    assert goleadores.player == "Goleador sintético" and goleadores.goals == 2
    stats = {s.player_id: s for s in db.query(models.PlayerStat).all()}
    assert stats[501].goals == 2 and stats[501].yellow_cards == 1 and stats[501].matches_played == 1
    assert stats[502].assists == 1 and stats[502].red_cards == 1 and stats[502].matches_played == 1
    assert db.query(models.Player).count() == 2
