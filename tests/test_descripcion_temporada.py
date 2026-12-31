import pytest
from datetime import datetime, timezone
from app.season import current_season_name


@pytest.mark.parametrize('fecha, esperado', [
    (datetime(2027, 1, 1, tzinfo=timezone.utc), 'Clausura 2027'),
    (datetime(2027, 7, 1, tzinfo=timezone.utc), 'Apertura 2027'),
])
def test_descripcion_no_promete_un_torneo_fijo(client, fecha, esperado):
    descripcion = client.get('/openapi.json').json()['info']['description']
    assert 'Apertura 2026' not in descripcion
    assert '/season' in descripcion
    assert current_season_name(fecha) == esperado
