from datetime import datetime, timezone
from app import models
from app.services import sync_service as sync


def test_rotacion_no_sobrescribe_historico_ni_otro_partido(seeded, monkeypatch):
    historico = seeded.get(models.Match, 1)
    historico.sofascore_event_id = 111
    seeded.add_all([
        models.Season(id=2, name='Clausura 2027', year=2027, tournament_type='Clausura'),
        models.Season(id=3, name='Apertura 2027', year=2027, tournament_type='Apertura'),
        models.Season(id=4, name='Clausura 2026', year=2026, tournament_type='Clausura'),
    ])
    seeded.add_all([
        models.Match(id=2, season_id=2, home_team_id=1, away_team_id=2, match_date=datetime(2027, 1, 18)),
        models.Match(id=3, season_id=2, home_team_id=1, away_team_id=2, match_date=datetime(2027, 1, 25)),
        # Misma fecha: cada filtro de temporada debe proteger por sí solo.
        models.Match(id=4, season_id=3, home_team_id=1, away_team_id=2, match_date=datetime(2027, 1, 18), sofascore_event_id=777),
        models.Match(id=5, season_id=4, home_team_id=1, away_team_id=2, match_date=datetime(2027, 1, 18), sofascore_event_id=888),
    ])
    seeded.commit()
    monkeypatch.setattr(sync, 'current_tournament', lambda: ('Clausura', 2027))
    event = {'id': 222, 'homeTeam': {'name': 'América'}, 'awayTeam': {'name': 'Chivas'},
             'startTimestamp': datetime(2027, 1, 18, tzinfo=timezone.utc).timestamp()}
    monkeypatch.setattr(sync, 'get_sofascore_events', lambda: [event])
    assert sync._sync_sofascore_event_ids(seeded)
    assert historico.sofascore_event_id == 111
    assert seeded.get(models.Match, 2).sofascore_event_id == 222
    assert seeded.get(models.Match, 3).sofascore_event_id is None
    assert seeded.get(models.Match, 4).sofascore_event_id == 777
    assert seeded.get(models.Match, 5).sofascore_event_id == 888
    # Una respuesta ambigua o sin fecha nunca reemplaza una identidad verificada.
    monkeypatch.setattr(sync, 'get_sofascore_events', lambda: [event, {**event, 'id': 333}])
    sync._sync_sofascore_event_ids(seeded)
    assert seeded.get(models.Match, 2).sofascore_event_id == 222
    monkeypatch.setattr(sync, 'get_sofascore_events', lambda: [{**event, 'id': 444, 'startTimestamp': None}])
    sync._sync_sofascore_event_ids(seeded)
    assert seeded.get(models.Match, 2).sofascore_event_id == 222
