import pytest
from unittest.mock import Mock
from app.scrapers import sofascore_scraper as sofa


@pytest.mark.parametrize('config', ['', '{}', '{"Apertura 2026": 123}', 'no-json', '[]', '{"Clausura 2027": -1}', '{"Clausura 2027": true}'])
def test_temporada_sin_id_valido_no_sale_a_red(monkeypatch, config):
    monkeypatch.setenv('SOFASCORE_SEASON_IDS', config)
    # El reloj se fija sin depender de una función nueva de implementación.
    monkeypatch.setattr('app.season.current_season_name', lambda: 'Clausura 2027')
    fetch = Mock(return_value={'events': []})
    monkeypatch.setattr(sofa, '_get', fetch)
    assert sofa.get_events() == []
    assert sofa.get_player_stats() == []
    fetch.assert_not_called()


def test_id_seleccionado_por_torneo_sin_adivinar(monkeypatch):
    monkeypatch.setenv('SOFASCORE_SEASON_IDS', '{"Apertura 2026": 123, "Clausura 2027": 456}')
    monkeypatch.setattr('app.season.current_season_name', lambda: 'Clausura 2027')
    fetch = Mock(return_value={'events': []})
    monkeypatch.setattr(sofa, '_get', fetch)
    assert sofa.get_events() == []
    assert '/season/456/' in fetch.call_args.args[0]
    monkeypatch.setattr('app.season.current_season_name', lambda: 'Apertura 2027')
    fetch.reset_mock()
    assert sofa.get_events() == []
    fetch.assert_not_called()
