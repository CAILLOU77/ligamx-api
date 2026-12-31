from datetime import datetime, timedelta, timezone
import pytest
from app import models, schemas


@pytest.fixture
def fechas(seeded, monkeypatch):
    fecha = datetime(2026, 7, 20)
    seeded.add_all([
        models.News(title='Prueba', link='https://example.test/noticia', source='prueba', published_at=fecha, created_at=fecha),
        models.TopScorer(player='Prueba', goals=1, season='Apertura 2026', updated_at=fecha),
        models.MatchOdds(home_team='Local', away_team='Visitante', match_date=fecha, captured_at=fecha),
        models.SyncLog(source='prueba', status='success', finished_at=fecha),
        models.Match(id=2, season_id=1, home_team_id=1, away_team_id=2, status='scheduled', match_date=datetime(2099, 7, 20)),
    ])
    seeded.commit()
    monkeypatch.setattr('app.scrapers.scores365_scraper.Scores365Scraper.get_matches', lambda self: [{'match_date': fecha}])


@pytest.mark.parametrize('prefix', ['', '/v1'])
@pytest.mark.parametrize('path, campos', [
    ('/health', [('timestamp',)]),
    ('/season', [('first_match_date',)]),
    ('/sync/status', [('last_sync', 'finished_at'), ('last_successful_sync', 'finished_at'),
                      ('freshness', 'last_successful_sync_at'), ('newest_match_date',)]),
    ('/dashboard?season=Apertura%202026', [('recent_results', 0, 'date'), ('upcoming_matches', 0, 'date'), ('latest_news', 0, 'published_at')]),
    ('/teams/1/form', [('matches', 0, 'date')]),
    ('/teams/1/profile?season=Apertura%202026', [('last_result', 'date'), ('next_match', 'date')]),
    ('/news', [(0, 'published_at'), (0, 'created_at')]),
    ('/top-scorers?season=Apertura%202026', [(0, 'updated_at')]),
    ('/odds', [(0, 'match_date'), (0, 'captured_at')]),
    ('/365scores/matches', [(0, 'match_date')]),
])
def test_fechas_publicas_incluyen_z(client, fechas, prefix, path, campos):
    response = client.get(prefix + path)
    assert response.status_code == 200
    for campo in campos:
        valor = response.json()
        for parte in campo:
            valor = valor[parte]
        assert valor.endswith('Z'), (path, campo, valor)
        assert datetime.fromisoformat(valor.replace('Z', '+00:00')).utcoffset() == timedelta(0)


@pytest.mark.parametrize('value, esperado', [
    (None, None),
    (datetime(2026, 12, 31, 23, 30), '2026-12-31T23:30:00Z'),
    (datetime(2026, 12, 31, 23, 30, tzinfo=timezone(timedelta(hours=-6))), '2027-01-01T05:30:00Z'),
])
def test_serializadores_normalizan_nulos_naive_y_offset(value, esperado):
    assert schemas.NewsResponse(id=1, title='T', link='L', published_at=value, created_at=value).model_dump(mode='json')['published_at'] == esperado
    assert schemas.TopScorerResponse(id=1, player='P', goals=0, updated_at=value).model_dump(mode='json')['updated_at'] == esperado
    odds = schemas.MatchOddsResponse(id=1, home_team='A', away_team='B', match_date=value, captured_at=value).model_dump(mode='json')
    assert odds['match_date'] == odds['captured_at'] == esperado


def test_metadatos_vacios_preservan_null(client):
    assert client.get('/season').json()['first_match_date'] is None
    status = client.get('/sync/status').json()
    assert status['last_sync'] is None
    assert status['freshness']['last_successful_sync_at'] is None
    assert status['newest_match_date'] is None
