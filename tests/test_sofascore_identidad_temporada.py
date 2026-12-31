from datetime import datetime, timezone
from app import models
from app.services import sync_service as sync


def test_rotacion_no_sobrescribe_historico_ni_otro_partido(seeded, monkeypatch):
    historico = seeded.get(models.Match, 1)
    historico.sofascore_event_id = 111
    seeded.add(models.Season(id=2, name='Clausura 2027', year=2027, tournament_type='Clausura'))
    seeded.add_all([
        models.Match(id=2, season_id=2, home_team_id=1, away_team_id=2, match_date=datetime(2027, 1, 18)),
        models.Match(id=3, season_id=2, home_team_id=1, away_team_id=2, match_date=datetime(2027, 1, 25)),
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
    # Una respuesta ambigua o sin fecha nunca reemplaza una identidad verificada.
    monkeypatch.setattr(sync, 'get_sofascore_events', lambda: [event, {**event, 'id': 333}])
    sync._sync_sofascore_event_ids(seeded)
    assert seeded.get(models.Match, 2).sofascore_event_id == 222
    monkeypatch.setattr(sync, 'get_sofascore_events', lambda: [{**event, 'id': 444, 'startTimestamp': None}])
    sync._sync_sofascore_event_ids(seeded)
    assert seeded.get(models.Match, 2).sofascore_event_id == 222
