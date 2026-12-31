"""Regresiones opt-in, procedencia propia y contratos de adaptadores locales."""
import importlib
import inspect
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import models
from app.providers import get_provider
from app.providers.config import ROLES, data_mode, adapter_name, validate_configuration
from app.providers.dataset import build_dataset, CLUBS
from app.providers.storage import load_synthetic
from app.services import sync_service


def clean_env(monkeypatch):
    for key in list(os.environ):
        if key.startswith("LIGAMX_"):
            monkeypatch.delenv(key)


def test_configuracion_predeterminada_identica(monkeypatch):
    clean_env(monkeypatch)
    from app.scrapers.espn_requests_scraper import ESPNRequestsScraper
    from app.scrapers.scores365_scraper import Scores365Scraper
    from app.scrapers.demo_scraper import DemoScraper
    from app.scrapers.factory import get_scraper
    from app.scrapers import sofascore_scraper, extras_scraper, news_scraper
    assert data_mode() == "providers"
    assert {role: adapter_name(role) for role in ROLES} == dict.fromkeys(ROLES, "legacy")
    assert type(get_provider("espn")) is ESPNRequestsScraper
    assert type(get_provider("365scores")) is Scores365Scraper
    assert get_provider("sofascore") is sofascore_scraper
    assert get_provider("extras") is extras_scraper
    assert get_provider("news") is news_scraper
    assert type(get_scraper()) is DemoScraper
    assert type(get_scraper("espn")) is ESPNRequestsScraper
    assert type(get_scraper("365scores")) is Scores365Scraper
    for function in (sync_service.run_sync, sync_service.run_sync_with_log,
                     sync_service.run_backfill, sync_service.run_backfill_with_log):
        assert inspect.signature(function).parameters["source"].default == "espn"
    validate_configuration()


@pytest.mark.parametrize("key,value", [("LIGAMX_DATA_MODE", "typo"),
    ("LIGAMX_PROVIDER_ESPN", "synthetic")])
def test_config_invalida_no_cambia_proveedores(monkeypatch, key, value):
    clean_env(monkeypatch)
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError):
        validate_configuration()


def test_config_sintetica_no_admite_mezcla(monkeypatch):
    clean_env(monkeypatch)
    monkeypatch.setenv("LIGAMX_DATA_MODE", "synthetic")
    assert all(adapter_name(role) == "synthetic" for role in ROLES)
    monkeypatch.setenv("LIGAMX_PROVIDER_NEWS", "legacy")
    with pytest.raises(ValueError, match="exige"):
        validate_configuration()
    monkeypatch.delenv("LIGAMX_PROVIDER_NEWS")
    monkeypatch.setenv("RUN_SCHEDULER", "true")
    with pytest.raises(ValueError, match="RUN_SCHEDULER"):
        validate_configuration()
    with pytest.raises(ValueError, match="Rol desconocido"):
        adapter_name("arbitrario")
    monkeypatch.setenv("LIGAMX_DATA_MODE", "providers")
    monkeypatch.setenv("LIGAMX_PROVIDER_ESPN", "no-registrado")
    with pytest.raises(ValueError, match="no registrado"):
        get_provider("espn")


def test_dataset_determinista_sin_activos_reales():
    first, second = build_dataset(), build_dataset()
    assert first == second
    assert len(first["teams"]) == 10
    assert len(first["players"]) == 120
    assert len(first["seasons"]) == 2
    assert len(first["matches"]) == 102
    assert {m["status"] for m in first["matches"]} == {"scheduled", "finished", "live"}
    assert all(not t.get("logo_url") for t in first["teams"])
    assert all(not p.get("photo_url") and not p.get("flag_url") for p in first["players"])
    assert "https://" not in str(first) and "http://" not in str(first)
    for m in first["matches"]:
        if m["status"] == "scheduled":
            assert m["home_score"] is None and m["away_score"] is None
            continue
        for tid, score in ((m["home_team_id"], m["home_score"]), (m["away_team_id"], m["away_score"])):
            assert score == sum(e["event_type"] == "goal" for e in first["match_events"] if e["match_id"] == m["id"] and e["team_id"] == tid)
            assert score == sum(p["goals"] for p in first["player_match_stats"] if p["match_id"] == m["id"] and p["team_id"] == tid)
    for sid in (1, 2):
        rows = [r for r in first["standings"] if r["season_id"] == sid]
        assert len(rows) == 10
        assert sum(r["goals_for"] for r in rows) == sum(r["goals_against"] for r in rows)
        assert all(r["points"] == 3*r["won"] + r["drawn"] for r in rows)


def test_carga_idempotente_y_no_escribe_sobre_datos_reales(db, monkeypatch):
    monkeypatch.setenv("LIGAMX_DATA_MODE", "synthetic")
    one = load_synthetic(db)
    assert load_synthetic(db) == one
    assert db.query(models.Match).count() == 102
    db.add(models.Team(id=9999, name="Equipo ajeno"))
    db.commit()
    for action in (load_synthetic, sync_service.run_sync_with_log):
        with pytest.raises(ValueError, match="no corresponde"):
            action(db)
    assert db.query(models.Team).count() == 11
    assert db.query(models.SyncLog).count() == 0


def test_rechaza_base_ajena_aunque_no_tenga_equipos(db, monkeypatch):
    monkeypatch.setenv("LIGAMX_DATA_MODE", "synthetic")
    db.execute(text("DROP TABLE IF EXISTS _ligamx_synthetic"))
    db.add(models.News(title="Noticia externa", link="fuente-ajena", source="externa"))
    db.commit()
    with pytest.raises(ValueError, match="no sintéticos"):
        sync_service.run_backfill_with_log(db, 2099, "Apertura")
    assert db.query(models.SyncLog).count() == 0
    assert db.query(models.Team).count() == 0
    assert db.query(models.News).count() == 1


@pytest.mark.parametrize("tamper", ["photo", "missing", "odds", "log", "unknown"])
def test_rechaza_mezcla_incluso_con_marca(db, monkeypatch, tamper):
    monkeypatch.setenv("LIGAMX_DATA_MODE", "synthetic")
    load_synthetic(db)
    if tamper == "photo":
        db.query(models.Player).first().photo_url = "https://externo.invalid/foto.png"
    elif tamper == "missing":
        db.query(models.Player).delete()
    elif tamper == "odds":
        db.query(models.MatchOdds).first().source = "externa"
    elif tamper == "log":
        db.add(models.SyncLog(source="espn", status="success"))
    else:
        db.execute(text("CREATE TABLE ajena (valor TEXT)"))
        db.execute(text("INSERT INTO ajena VALUES ('dato ajeno')"))
    db.commit()
    with pytest.raises(ValueError):
        load_synthetic(db)
    if tamper == "unknown":
        db.execute(text("DROP TABLE ajena"))
        db.commit()


def test_cada_adaptador_funciona_sin_red(db, monkeypatch):
    monkeypatch.setenv("LIGAMX_DATA_MODE", "synthetic")
    deny = Mock(side_effect=AssertionError("No acceder a red"))
    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket, "getaddrinfo", deny)
    from app.scrapers.factory import get_scraper
    from app.scrapers.source_http import fetch
    load_synthetic(db)
    assert get_scraper("365scores").source_name == "synthetic"
    with pytest.raises(ValueError):
        get_scraper("fuente-desconocida")
    with pytest.raises(RuntimeError, match="deshabilitado"):
        fetch("https://no-debe-usarse.invalid", source="prueba")
    espn = get_provider("espn")
    assert len(espn.get_stadiums()) == 10
    assert len(espn.get_players()) == 120
    assert len(espn.get_matches(season_id=1)) == 51
    assert len(espn.get_matches(season_id=2099, tournament="Clausura")) == 51
    assert espn.get_matches(season_id=2020) == []
    assert espn.get_match_stats("101")
    assert espn.get_match_events("101", strict=True)
    assert espn.get_match_cards("101")
    assert len(espn.get_match_lineups("101")["teams"][0]["starters"]) == 11
    assert len(espn.get_matches_by_date("20991215")) == 1
    assert espn.get_matches_by_date("20000101") == []
    assert espn.get_team_season_stats(1)["categories"]
    assert espn.get_match_live("141")["status"] == "live"
    with pytest.raises(HTTPException) as error:
        espn.get_match_live("99999")
    assert error.value.status_code == 404
    # Mutar una respuesta no contamina la próxima.
    espn.get_teams()[0]["name"] = "mutado"
    assert espn.get_teams()[0]["name"] == CLUBS[0]
    scores = get_provider("365scores")
    assert scores.get_match_info(101)["venue"]
    assert len(scores.get_match_lineups(101)["teams"][0]["players"]) == 12
    assert not scores.get_probable_lineup(101)["disponible"]
    assert scores.get_probable_lineup(142)["disponible"]
    assert len(scores.get_probable_lineup(142)["equipos"][0]["titulares_probables"]) == 11
    assert scores.get_match_events(101)[0]["subtype"] is None
    assert scores.get_match_player_stats(101)["teams"][0]["players"][0]["stats"]
    assert len(scores.get_player_season_leaders()) == 2
    assert len(scores.get_player_season_leaders(1)) == 1
    assert len(scores.get_team_season_leaders()) == 1
    assert scores.get_team_season_leaders(999) == []
    assert scores.get_news(1)[0]["url"].startswith("data:")
    assert scores.get_goalkeepers()[0]["saves"] > 0
    assert scores.get_match_shots(101)["totals"]["home"]["xg"] > 0
    assert scores.get_match_top_performers(101)["categories"][0]["home"]
    assert scores.get_match_top_performers(142)["categories"][0]["home"] is None
    assert scores.get_match_heatmaps(101)["teams"][0]["players"][0]["heatmap_url"].startswith("data:image/svg+xml;base64,")
    assert scores.get_transfers()["disponible"]
    assert not scores.get_transfers(status="confirmado")["disponible"]
    assert not scores.get_transfers(year=2026)["disponible"]
    sofa = get_provider("sofascore")
    assert sofa.get_events()[0]["homeTeam"]["name"] in CLUBS
    assert sofa.get_match_details(101)["event"]["id"] == 101
    assert sofa.get_match_incidents(101)["incidents"]
    assert sofa.get_lineups(101)["home"]["players"]
    assert len(sofa.get_player_stats(limit=2)) == 2
    extras = get_provider("extras")
    assert extras.get_highlights() and extras.get_upcoming_events()
    assert extras.get_team_assets_by_espn(1)["badge"] is None
    assert extras.get_team_assets_by_espn(999) == {}
    assert get_provider("news").fetch_news(1)[0]["source"] == "Sintético propio"
    deny.assert_not_called()


def test_arranque_sintetico_api_y_proteccion_de_escrituras(db, monkeypatch):
    import app.main as main
    with monkeypatch.context() as context:
        context.setenv("LIGAMX_DATA_MODE", "synthetic")
        try:
            main = importlib.reload(main)
            with TestClient(main.app) as client:
                headers = {"X-API-Key": "test-key"}
                assert client.get("/health").json()["data_source"] == "synthetic"
                assert client.get("/stadiums/1").json()["maps_url"] is None
                assert client.get("/teams").headers["X-Data-Source"] == "synthetic"
                assert "MODO SINTÉTICO" in client.get("/openapi.json").json()["info"]["description"]
                assert "cdn.jsdelivr.net" not in client.get("/docs").text
                assert client.get("/redoc", follow_redirects=False).status_code == 307
                assert client.post("/sync", headers=headers).json()["source"] == "synthetic"
                assert client.post("/sync/backfill?year=2099&tournament=Clausura", headers=headers).status_code == 200
                assert client.post("/sync/backfill?year=2026&tournament=Clausura", headers=headers).status_code == 422
                assert client.post("/players/9/link-365?external_365_id=9", headers=headers).status_code == 200
                assert client.post("/players/9/link-365?external_365_id=10", headers=headers).status_code == 200
                assert client.post("/sync/player-identity?force=true", headers=headers).status_code == 200
                db.expire_all()
                assert db.get(models.Player, 9).external_365_id == 9
                assert client.post("/players/9/link-365?external_365_id=999", headers=headers).status_code == 422
                assert client.post("/odds", headers=headers, json=[{"home_team": "Ajeno", "away_team": CLUBS[1], "source": "externa"}]).status_code == 422
                assert client.post("/odds", headers=headers, json=[{"home_team": CLUBS[0], "away_team": CLUBS[1], "source": "synthetic"}]).status_code == 200
                assert load_synthetic(db)["teams"] == 10
                db.query(models.Player).first().photo_url = "https://ajeno.invalid/foto"
                db.commit()
                assert client.post("/sync/player-identity", headers=headers).status_code == 409
                assert client.post("/odds", headers=headers, json=[]).status_code == 409
                assert client.post("/players/9/link-365?external_365_id=9", headers=headers).status_code == 409
        finally:
            context.delenv("LIGAMX_DATA_MODE")
            importlib.reload(main)


def test_proceso_nuevo_todas_las_rutas_con_red_cortada(tmp_path):
    output = tmp_path / "proof.json"
    result = subprocess.run([sys.executable, "scripts/probar_sin_red.py", "--output", str(output)],
                            text=True, capture_output=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr[-3000:]
    proof = json.loads(output.read_text())
    assert proof["documented_operations"] == proof["passed"] == 217
    assert proof["failed"] == proof["outgoing_attempts"] == []
    assert Path("docs/ENDPOINTS.md").exists()


def test_puerto_agregados_conserva_legacy_y_no_exige_http_a_otro_adaptador():
    from app.providers import aggregate_snapshot
    snapshot = {"boxscore": {"teams": []}, "keyEvents": []}
    legacy = type("Legacy", (), {})()
    legacy._get_json = Mock(return_value=snapshot)
    assert aggregate_snapshot(legacy, "123") is snapshot
    legacy._get_json.assert_called_once_with("https://site.api.espn.com/apis/site/v2/sports/soccer/mex.1/summary?event=123")
    other = type("OtroAdaptador", (), {})()
    other.get_aggregate_snapshot = Mock(return_value=snapshot)
    assert aggregate_snapshot(other, "123") is snapshot
    other.get_aggregate_snapshot.assert_called_once_with("123")
