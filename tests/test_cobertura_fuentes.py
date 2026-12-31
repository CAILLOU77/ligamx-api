"""Regresiones con datos sintéticos: parseo real, transporte siempre simulado."""
from time import strptime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from app.scrapers import extras_scraper as extras
from app.scrapers import news_scraper as news
from app.scrapers import sofascore_scraper as sofa


def test_rss_deduplica_ordena_y_conserva_metadatos(monkeypatch):
    anterior = strptime("2026-07-01", "%Y-%m-%d")
    reciente = strptime("2026-07-02", "%Y-%m-%d")
    feeds = [
        SimpleNamespace(entries=[
            {"link": "https://example.test/1", "title": "  Nota  uno ", "summary": " x " * 400,
             "published_parsed": anterior, "source": {"title": " Medio   de prueba "},
             "media_thumbnail": [{"url": "https://example.test/imagen"}]},
            {"link": "https://example.test/2", "title": "Nota dos", "updated_parsed": reciente,
             "links": [{"rel": "enclosure", "type": "image/jpeg", "href": "https://example.test/2.jpg"}]},
            {"title": "sin enlace"}, {"link": "https://example.test/vacia", "title": " "},
        ]),
        SimpleNamespace(entries=[
            {"link": "https://example.test/1", "title": "Duplicada"},
            {"link": "https://example.test/3", "title": "Sin fecha"},
        ]),
        SimpleNamespace(entries=[]),
    ]
    parse = Mock(side_effect=feeds)
    monkeypatch.setattr(news.feedparser, "parse", parse)
    result = news.fetch_news(limit=3)
    assert [n["title"] for n in result] == ["Nota dos", "Nota uno", "Sin fecha"]
    assert result[0]["description"] == "Nota dos"
    assert result[0]["image_url"] == "https://example.test/2.jpg"
    assert result[1]["source"] == "Medio de prueba"
    assert result[1]["image_url"] == "https://example.test/imagen"
    assert len(result[1]["description"]) == 500
    assert result[2]["published_at"] is None
    assert result[2]["source"] == news.RSS_FEEDS[1][1]
    assert parse.call_count == len(news.RSS_FEEDS)


def test_rss_limite_y_feed_caido_no_ocultan_otro_feed(monkeypatch):
    monkeypatch.setattr(news.feedparser, "parse", Mock(side_effect=[
        requests.Timeout("timeout sintético"),
        SimpleNamespace(entries=[{"link": "https://example.test/1", "title": "Válida"}]),
        SimpleNamespace(entries=[{"link": "https://example.test/2", "title": "Otra"}]),
    ]))
    assert [n["title"] for n in news.fetch_news(limit=1)] == ["Válida"]


@pytest.mark.parametrize("entry,expected", [
    ({"media_content": [{"url": "https://example.test/a"}]}, "https://example.test/a"),
    ({"media_thumbnail": [{}], "links": [{"rel": "alternate", "type": "text/html"}]}, None),
    ({"links": None}, None),
])
def test_rss_imagenes_opcionales(entry, expected):
    assert news._entry_image(entry) == expected


@pytest.mark.parametrize("value", [None, "fecha inválida"])
def test_rss_fecha_invalida_es_opcional(value):
    assert news._published_to_dt({"published_parsed": value}) is None


def mock_transport(monkeypatch, module, payload):
    response = Mock()
    response.json.return_value = payload
    get = Mock(return_value=response)
    monkeypatch.setattr(module.requests, "get", get)
    return get, response


def test_highlights_transforman_campos_y_no_necesitan_fallback(monkeypatch):
    event = {
        "idEvent": "e1", "strEvent": "Local vs Visitante", "intRound": "3", "strSeason": "2026",
        "strHomeTeam": "Local", "strAwayTeam": "Visitante", "intHomeScore": "2", "intAwayScore": "0",
        "dateEvent": "2026-07-02", "strTime": "21:00:00", "strTimestamp": "2026-07-02T21:00:00",
        "strVenue": "Estadio sintético", "strStatus": "Match Finished",
        "strThumb": "https://example.test/imagen", "strVideo": "https://example.test/video",
        "strPoster": "",
    }
    get, response = mock_transport(monkeypatch, extras, {"events": [event, {"idEvent": "sin-multimedia"}]})
    result = extras.get_highlights()
    assert result == [{
        "event_id": "e1", "title": "Local vs Visitante", "round": "3", "season": "2026",
        "home_team": "Local", "away_team": "Visitante", "home_score": 2, "away_score": 0,
        "date": "2026-07-02", "time": "21:00:00", "timestamp": "2026-07-02T21:00:00",
        "venue": "Estadio sintético", "status": "Match Finished", "thumbnail": "https://example.test/imagen",
        "video": "https://example.test/video", "poster": None, "source": "thesportsdb",
    }]
    get.assert_called_once_with(f"{extras.THESPORTSDB_BASE}/eventspastleague.php",
                                headers=extras._HEADERS, params={"id": extras.LIGA_MX_LEAGUE_ID}, timeout=20)
    response.raise_for_status.assert_called_once()


def test_highlights_fallback_filtra_competicion(monkeypatch):
    get, response = mock_transport(monkeypatch, extras, {})
    response.json.side_effect = [
        {"events": []},
        {"response": [
            {"competition": "England", "title": "No incluir"},
            {"competition": None}, {"competition": "MEXICO: Liga MX", "title": "Local vs Visitante",
                                     "matchviewUrl": "https://example.test/video"},
            {"competition": "Liga MX", "title": "Segundo"},
        ]},
    ]
    result = extras.get_highlights()
    assert [r["title"] for r in result] == ["Local vs Visitante", "Segundo"]
    assert result[0]["video"] == "https://example.test/video"
    assert result[0]["source"] == "scorebat"
    assert get.call_count == 2


@pytest.mark.parametrize("score,expected", [("0", 0), ("2", 2), (None, None), ("-", None)])
def test_calendario_convierte_marcadores_sin_inventarlos(monkeypatch, score, expected):
    mock_transport(monkeypatch, extras, {"events": [{"idEvent": "e1", "intHomeScore": score}]})
    result = extras.get_upcoming_events()
    assert result[0]["event_id"] == "e1"
    assert result[0]["home_score"] == expected
    assert result[0]["away_score"] is None


def test_assets_numeros_opcionales_y_busqueda_por_id(monkeypatch):
    mock_transport(monkeypatch, extras, {"teams": [
        {"idESPN": "42", "strTeam": "Equipo sintético", "intFormedYear": "1900",
         "intStadiumCapacity": "50000", "strDescriptionES": "Descripción", "strEquipment": "camiseta"},
        {"idESPN": "no", "intFormedYear": "?", "intStadiumCapacity": ""},
        {},
    ]})
    result = extras.get_team_assets()
    assert result[0]["espn_team_id"] == 42
    assert result[0]["founded"] == 1900
    assert result[0]["stadium_capacity"] == 50000
    assert result[0]["description_es"] == "Descripción"
    assert result[0]["jersey"] == "camiseta"
    assert all(r["espn_team_id"] is None and r["founded"] is None and r["stadium_capacity"] is None for r in result[1:])
    assert extras.get_team_assets_by_espn(42) == result[0]
    assert extras.get_team_assets_by_espn(999) == {}


def test_sofascore_pagina_rondas_hasta_vacia(monkeypatch):
    get, response = mock_transport(monkeypatch, sofa, {})
    response.json.side_effect = [{"events": [{"id": 1}]}, {"events": [{"id": 2}]}, {"events": []}]
    monkeypatch.setattr(sofa.time, "sleep", lambda _: None)
    assert sofa.get_events(season_id=123) == [{"id": 1}, {"id": 2}]
    assert [call.args[0].split("/")[-1] for call in get.call_args_list] == ["1", "2", "3"]
    assert all("/season/123/" in call.args[0] and call.kwargs["timeout"] == 30 for call in get.call_args_list)
    assert response.raise_for_status.call_count == 3


@pytest.mark.parametrize("status", [404, 503])
def test_sofascore_solo_404_termina_paginacion(monkeypatch, status):
    get, response = mock_transport(monkeypatch, sofa, {})
    response.status_code = status
    response.raise_for_status.side_effect = requests.HTTPError(response=response)
    if status == 404:
        assert sofa.get_events() == []
    else:
        with pytest.raises(requests.HTTPError):
            sofa.get_events()
    assert get.call_count == 1


@pytest.mark.parametrize("method,suffix", [
    ("get_match_details", ""), ("get_match_incidents", "/incidents"), ("get_lineups", "/lineups"),
])
def test_sofascore_detalle_conserva_payload(monkeypatch, method, suffix):
    get, response = mock_transport(monkeypatch, sofa, {"fixture": {"id": 321}})
    assert getattr(sofa, method)(321) == {"fixture": {"id": 321}}
    get.assert_called_once_with(f"https://www.sofascore.com/api/v1/event/321{suffix}", headers=sofa.HEADERS, timeout=30)
    response.raise_for_status.assert_called_once()


def test_sofascore_agrega_goles_asistencias_tarjetas_y_partidos_unicos(monkeypatch):
    events = [{"id": eid, "status": {"type": status}, "homeTeam": {"name": "Local"},
               "awayTeam": {"name": "Visitante"}} for eid, status in [(1, "finished"), (2, "finished"), (3, "inprogress")]]
    scorer = {"id": 10, "name": "Goleador"}
    assistant = {"id": 11, "name": "Asistente"}
    get, response = mock_transport(monkeypatch, sofa, {})
    response.json.side_effect = [
        {"events": events}, {"events": []},
        {"incidents": [
            {"incidentType": "goal", "isHome": True, "player": scorer, "assist1": assistant},
            {"incidentType": "goal", "isHome": True, "player": scorer},
            {"incidentType": "card", "isHome": True, "player": scorer, "incidentClass": "yellow"},
            {"incidentType": "card", "isHome": False, "player": {"id": 12, "name": "Defensa"}, "incidentClass": "red"},
        ]},
        {"incidents": [{"incidentType": "goal", "isHome": True, "player": scorer}]},
    ]
    monkeypatch.setattr(sofa.time, "sleep", lambda _: None)
    result = sofa.get_player_stats()
    assert result[0] == {"player_id": 10, "player_name": "Goleador", "team_name": "Local",
                         "goals": 3, "assists": 0, "yellow_cards": 1, "red_cards": 0, "matches_played": 2}
    assert result[1]["assists"] == 1 and result[1]["matches_played"] == 1
    assert result[2]["red_cards"] == 1 and result[2]["team_name"] == "Visitante"
    assert get.call_count == 4  # no se piden incidentes de partidos no finalizados
